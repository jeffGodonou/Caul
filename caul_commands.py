"""Route recognized phrases to Caul's supported actions."""

import logging
import random
import re
import subprocess
import webbrowser
import json
from html import unescape
from urllib.request import urlopen
from datetime import datetime
from urllib.parse import quote, urlencode

from caul_alerts import AlertManager, _alert_request, handle_alert_request
from caul_calendar import (
    CALENDARS,
    CALENDAR_ALIASES,
    _calendar_request,
    _prepare_calendar_event,
)
from caul_math import _format_number, calculate
from caul_notes import (
    NoteStore,
    ask_new_password,
    ask_note_password,
    choose_note,
    display_note,
)


logger = logging.getLogger("caul")

TRIVIA_QUESTIONS = {
    "en": [
        ("What is the capital of France?", ["paris"]),
        ("What planet is known as the Red Planet?", ["mars"]),
        ("How many sides does a triangle have?", ["3", "three"]),
        ("What is the largest ocean on Earth?", ["pacific", "the pacific", "pacific ocean", "the pacific ocean"]),
        ("Which animal is known as man's best friend?", ["dog", "a dog", "the dog"]),
    ],
    "fr": [
        ("Quelle est la capitale de la France ?", ["paris"]),
        ("Quelle planète est surnommée la planète rouge ?", ["mars"]),
        ("Combien de côtés possède un triangle ?", ["3", "trois"]),
        ("Quel est le plus grand océan sur Terre ?", ["pacifique", "l'océan pacifique", "le pacifique"]),
        ("Quel animal est surnommé le meilleur ami de l'homme ?", ["chien", "un chien", "le chien"]),
    ],
}


def _fetch_trivia_question(language="en", timeout=3):
    """Fetch one trivia question from Open Trivia Database.

    Returns (question, accepted_answers), or raises an exception for callers
    that want to fall back to the local question bank.
    """
    url = "https://opentdb.com/api.php?amount=1&type=multiple"
    with urlopen(url, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if payload.get("response_code") != 0:
        raise RuntimeError("Open Trivia Database returned no questions")

    results = payload.get("results")
    if not results:
        raise RuntimeError("Open Trivia Database returned no questions")

    question = unescape(results[0].get("question", "")).strip()
    answer = unescape(results[0].get("correct_answer", "")).strip()
    if not question or not answer:
        raise RuntimeError("Open Trivia Database returned an incomplete question")

    normalized_answer = answer.lower().rstrip(".!?")
    return question, [normalized_answer]

STRING = {
    "en": {
        "goodbye_long": "Goodbye! See you soon...",
        "goodbye": "Goodbye!",
        "greeting": "Hello! I'm Caul. Say goodbye when you want me to stop.",
        "help": "I can greet you, tell you the time, calculate basic arithmetic, play rock-paper-scissors, trivia, or roll dice, search Google or YouTube, check the weather, play music, set alerts and timers, create password-protected local notes, open saved notes, prepare calendar events, open Google or Outlook Calendar, Calculator, Notepad, Google, or YouTube, or stop when you say goodbye.",
        "time": "The current time is {time}.",
        "ask_weather_location": "Tell me which location you want the weather for.",
        "ask_search_query": "Tell me what you'd like me to search for.",
        "ask_note": "What would you like the note to say? You can say cancel to stop.",
        "no_note": "I didn't receive a note. Note creation cancelled.",
        "cancel_note": "Note creation cancelled.",
        "write_note_error": "I couldn't save the protected note. Please check the available storage.",
        "note_saved": "Your note was encrypted and saved locally.",
        "no_saved_notes": "You don't have any saved notes yet.",
        "select_note_cancelled": "Opening the note was cancelled.",
        "note_password_error": "I couldn't unlock that note. Check the password and try again.",
        "note_access_error": "I couldn't access the protected note. Please check the local storage.",
        "open_note": "Opening a protected local note.",
        "open_notepad_error": "I couldn't open Notepad. Please check that it is installed.",
        "blank_document": "Opening a blank document in Notepad.",
        "ask_calculation": "Tell me what you'd like me to calculate.",
        "calculation_error": "I couldn't calculate that. Try arithmetic, a percentage, or a supported unit conversion.",
        "answer": "The answer is {answer}.",
        "ask_move": "Choose rock, paper, or scissors.",
        "invalid_move": "That is not a valid move. Choose rock, paper, or scissors.",
        "tie": "It's a tie.",
        "you_win": "You win!",
        "i_win": "I win!",
        "game_result": "You chose {move}. I chose {computer_move}. {outcome}",
        "trivia_correct": "Correct! The answer is {answer}.",
        "trivia_incorrect": "Not quite. The answer is {answer}.",
        "trivia_no_answer": "I didn't hear an answer. The answer is {answer}.",
        "dice_result": "You rolled {rolls}. Total: {total}.",
        "invalid_dice_count": "Choose between one and ten dice.",
        "searching": "Searching {service} for {query}.",
        "checking_weather": "Checking the weather in {location}.",
        "ask_song": "What song would you like me to play?",
        "playing_song": "Playing {song} on Spotify.",
        "ask_calendar": "Which calendar would you like to open: Google or Outlook?",
        "no_calendar": "No calendar selected. Say open calendar to try again.",
        "cancel_calendar": "Calendar opening cancelled.",
        "invalid_calendar": "I can open Google or Outlook Calendar. Say open calendar to try again.",
        "open_error": "I couldn't open {label}. Please check your browser.",
        "opening": "Opening {label}.",
        "unsupported_app": "I can only open Calculator, Notepad, Google, or YouTube.",
        "unknown_command": "I don't know that command. Say help to hear what I can do.",
        "calendar_google": "Google Calendar",
        "calendar_outlook": "Outlook Calendar",
        "calculator": "Calculator",
        "notepad": "Notepad",
        "google": "Google",
        "youtube": "YouTube",
    },
    "fr": {
        "goodbye_long": "Au revoir ! À bientôt...",
        "goodbye": "Au revoir !",
        "greeting": "Bonjour ! Je suis Caul. Dites au revoir pour arrêter.",
        "help": "Je peux vous saluer, vous donner l'heure, effectuer des calculs simples, jouer à pierre-feuille-ciseaux, aux questions de culture générale ou lancer des dés, rechercher sur Google ou YouTube, consulter la météo, programmer des alertes et des minuteurs, créer des notes locales protégées par mot de passe, ouvrir des notes enregistrées, préparer des événements dans le calendrier, ouvrir Google Agenda ou Outlook, la Calculatrice, le Bloc-notes, Google ou YouTube, ou m'arrêter si vous dites au revoir.",
        "time": "Il est actuellement {time}.",
        "ask_weather_location": "Pour quelle ville souhaitez-vous connaître la météo ?",
        "ask_search_query": "Que souhaitez-vous rechercher ?",
        "ask_note": "Que doit contenir la note ? Dites annuler pour arrêter.",
        "no_note": "Je n'ai pas reçu de note. Création de la note annulée.",
        "cancel_note": "Création de la note annulée.",
        "write_note_error": "Impossible d'enregistrer la note protégée. Vérifiez l'espace de stockage disponible.",
        "note_saved": "Votre note a été chiffrée et enregistrée localement.",
        "no_saved_notes": "Vous n'avez pas encore de note enregistrée.",
        "select_note_cancelled": "Ouverture de la note annulée.",
        "note_password_error": "Impossible de déverrouiller cette note. Vérifiez le mot de passe puis réessayez.",
        "note_access_error": "Impossible d'accéder à la note protégée. Vérifiez le stockage local.",
        "open_note": "Ouverture d'une note locale protégée.",
        "open_notepad_error": "Impossible d'ouvrir le Bloc-notes. Vérifiez qu'il est installé.",
        "blank_document": "Ouverture d'un document vierge dans le Bloc-notes.",
        "ask_calculation": "Que souhaitez-vous que je calcule ?",
        "calculation_error": "Je n'ai pas pu effectuer ce calcul. Essayez une opération, un pourcentage ou une conversion d'unité prise en charge.",
        "answer": "Le résultat est {answer}.",
        "ask_move": "Choisissez pierre, feuille ou ciseaux.",
        "invalid_move": "Ce choix n'est pas valide. Choisissez pierre, feuille ou ciseaux.",
        "tie": "Égalité.",
        "you_win": "Vous avez gagné !",
        "i_win": "J'ai gagné !",
        "game_result": "Vous avez choisi {move}. J'ai choisi {computer_move}. {outcome}",
        "trivia_correct": "Correct ! La réponse est {answer}.",
        "trivia_incorrect": "Pas tout à fait. La réponse est {answer}.",
        "trivia_no_answer": "Je n'ai pas entendu de réponse. La réponse est {answer}.",
        "dice_result": "Vous avez obtenu {rolls}. Total : {total}.",
        "invalid_dice_count": "Choisissez entre un et dix dés.",
        "searching": "Recherche de {query} sur {service}.",
        "checking_weather": "Consultation de la météo à {location}.",
        "ask_song": "Quelle chanson souhaitez-vous écouter ?",
        "playing_song": "Lecture de {song} sur Spotify.",
        "ask_calendar": "Quel calendrier souhaitez-vous ouvrir : Google ou Outlook ?",
        "no_calendar": "Aucun calendrier sélectionné. Dites ouvrir le calendrier pour réessayer.",
        "cancel_calendar": "Ouverture du calendrier annulée.",
        "invalid_calendar": "Je peux ouvrir Google Agenda ou Outlook. Dites ouvrir le calendrier pour réessayer.",
        "open_error": "Impossible d'ouvrir {label}. Vérifiez votre navigateur.",
        "opening": "Ouverture de {label}.",
        "unsupported_app": "Je peux uniquement ouvrir la Calculatrice, le Bloc-notes, Google ou YouTube.",
        "unknown_command": "Je ne connais pas cette commande. Dites aide pour connaître les commandes disponibles.",
        "calendar_google": "Google Agenda",
        "calendar_outlook": "Calendrier Outlook",
        "calculator": "Calculatrice",
        "notepad": "Bloc-notes",
        "google": "Google",
        "youtube": "YouTube",
    },
}


def _reply(key, language="en", **values):
    return STRING.get(language, STRING["en"])[key].format(**values)


def respond(
    command,
    speaker,
    clock=None,
    browser=None,
    app_launcher=None,
    random_choice=random.choice,
    listener=None,
    calculate_function=calculate,
    format_number=_format_number,
    calendar_request=_calendar_request,
    prepare_event=_prepare_calendar_event,
    calendars=CALENDARS,
    calendar_aliases=CALENDAR_ALIASES,
    alert_manager=None,
    language="en",
    trivia_fetcher=None,
):
    """Handle supported commands and return False when asked to exit."""
    # Normalize only for matching; preserve the original text for spoken queries
    # and URLs so it does not lose capitalization or punctuation.
    command = (command or "").strip()
    normalized = command.lower()

    # Handle exact short phrases before prefix-based command matching.
    if normalized in {"quit", "exit", "goodbye"}:
        speaker(_reply("goodbye_long", language))
        return False
    if normalized in {"hello", "hi", "hey"}:
        speaker(_reply("greeting", language))
        return True
    if normalized in {"help", "what can you do"}:
        speaker(_reply("help", language))
        return True
    if normalized in {"time", "what time is it"}:
        current_time = (clock or datetime.now)().strftime("%I:%M %p").lstrip("0")
        speaker(_reply("time", language, time=current_time))
        return True
    if normalized in {"weather", "what's the weather", "what is the weather"}:
        speaker(_reply("ask_weather_location", language))
        return True
    if normalized in {
        "search for",
        "google search for",
        "search youtube for",
        "youtube search for",
    }:
        speaker(_reply("ask_search_query", language))
        return True

    # Note creation requires a separate spoken content prompt and an optional
    # password confirmation before the encrypted file is written.
    if normalized in {"create a note", "create note", "make a note", "take a note"}:
        speaker(_reply("ask_note", language))
        note = listener()
        if not note or not note.strip():
            speaker(_reply("no_note", language))
            return True
        note = note.strip()
        if note.lower() == "cancel":
            speaker(_reply("cancel_note", language))
            return True
        if note.lower() in {"quit", "exit", "goodbye"}:
            speaker(_reply("goodbye", language))
            return False
        try:
            password = ask_new_password(language)
            if password is None:
                speaker(_reply("cancel_note", language))
                return True
            NoteStore().save(note, password)
        except (OSError, RuntimeError, ValueError):
            logger.exception("Could not save an encrypted note.")
            speaker(_reply("write_note_error", language))
            return True

        speaker(_reply("note_saved", language))
        return True

    if normalized in {
        "open a saved note", "open saved note", "read a saved note",
        "ouvrir une note", "lire une note", "ouvrir une note enregistrée",
        "ouvrir une note enregistree",
    }:
        try:
            store = NoteStore()
            notes = store.list_notes()
            if not notes:
                speaker(_reply("no_saved_notes", language))
                return True
            selected_note = choose_note(notes, language)
            if selected_note is None:
                speaker(_reply("select_note_cancelled", language))
                return True
            password = ask_note_password(language)
            if password is None:
                speaker(_reply("select_note_cancelled", language))
                return True
            content = store.read(selected_note, password)
            display_note(selected_note, content, language)
        except ValueError:
            logger.warning("Could not decrypt the selected note.")
            speaker(_reply("note_password_error", language))
            return True
        except (OSError, RuntimeError):
            logger.exception("Could not access a protected note.")
            speaker(_reply("note_access_error", language))
            return True
        speaker(_reply("open_note", language))
        return True

    if normalized in {"start a document", "start document", "create a document", 
                      "create document", "note this"}:
        launch = app_launcher if app_launcher is not None else subprocess.Popen
        try:
            launch(["notepad.exe"])
        except OSError:
            logger.exception("Could not open a document in Notepad.")
            speaker(_reply("open_notepad_error", language))
            return True
        speaker(_reply("blank_document", language))
        return True

    alert_request = _alert_request(command)
    if alert_request is not None:
        if alert_manager is None:
            alert_manager = AlertManager(speaker, language=language)
        else:
            alert_manager.language = language
        return handle_alert_request(
            alert_request,
            alert_manager,
            speaker,
            listener,
            (clock or datetime.now)(),
            language,
        )

    # Calendar phrases can overlap ordinary wording, so parse event details
    # before generic calculation and app-opening fallbacks.
    event_request = calendar_request(command)
    if event_request is not None:
        return prepare_event(
            event_request, speaker, listener, browser, (clock or datetime.now)(),
            language,
        )

    # Strip supported language prefixes so the remaining text can be evaluated
    # by the shared calculator.
    calculation = command
    calculation_prefixes = ("calculate ", "convert ", "what is ", "what's ")
    if language == "fr":
        calculation_prefixes += (
            "calcule ", "calculer ", "evalue ", "évalue ",
            "combien font ", "combien fait ",
            "convertis ", "convertir ",
        )
    is_calculation = False
    empty_calculation_phrases = {"calculate", "convert", "what is", "what's"}
    if language == "fr":
        empty_calculation_phrases.update(
            {
                "calcule", "calculer", "evalue", "évalue", "combien font",
                "combien fait", "convertis", "convertir",
            }
        )
    if normalized in empty_calculation_phrases:
        calculation = ""
        is_calculation = True
    for prefix in calculation_prefixes:
        if normalized.startswith(prefix):
            calculation = command[len(prefix):].strip()
            is_calculation = True
            break
    is_weather_request = normalized.startswith(
        ("what's the weather", "what is the weather")
    )
    if not is_weather_request and is_calculation:
        if not calculation:
            speaker(_reply("ask_calculation", language))
            return True
        try:
            result = calculate_function(calculation)
        except (SyntaxError, ValueError, TypeError, ZeroDivisionError):
            speaker(_reply("calculation_error", language))
            return True
        speaker(_reply("answer", language, answer=format_number(result)))
        return True

    # Compare the spoken move against the random choice using winning pairs.
    if normalized.startswith("rock paper scissors"):
        move = normalized[len("rock paper scissors"):].strip()
        if not move:
            speaker(_reply("ask_move", language))
            return True
        if move not in {"rock", "paper", "scissors"}:
            speaker(_reply("invalid_move", language))
            return True
        computer_move = random_choice(["rock", "paper", "scissors"])
        if move == computer_move:
            outcome = _reply("tie", language)
        elif (move, computer_move) in {
            ("rock", "scissors"),
            ("paper", "rock"),
            ("scissors", "paper"),
        }:
            outcome = _reply("you_win", language)
        else:
            outcome = _reply("i_win", language)
        if language == "fr":
            move_names = {"rock": "pierre", "paper": "feuille", "scissors": "ciseaux"}
            move = move_names[move]
            computer_move = move_names[computer_move]
        speaker(_reply(
            "game_result", language, move=move,
            computer_move=computer_move, outcome=outcome,
        ))
        return True
    trivia_phrases = {
        "trivia", "play trivia", "start trivia", "play a trivia game",
        "quiz", "play quiz", "start quiz",
    }
    if language == "fr":
        trivia_phrases.update({
            "culture générale", "jeu de culture générale",
            "commencer un quiz", "jouer au quiz",
        })
    if normalized in trivia_phrases:
        questions = TRIVIA_QUESTIONS.get(language, TRIVIA_QUESTIONS["en"])
        question_answer = None
        # Prefer the online service when available, but retain a local bank
        # so trivia remains usable while offline or when the service fails.
        fetcher = trivia_fetcher or (
            _fetch_trivia_question if random_choice is random.choice else None
        )
        if fetcher is not None:
            try:
                question_answer = fetcher(language)
            except (OSError, RuntimeError, ValueError, json.JSONDecodeError):
                logger.warning("Could not fetch an online trivia question", exc_info=True)

        if question_answer is None:
            question_answer = random_choice(questions)
        question, accepted_answers = question_answer
        speaker(question)
        if listener is None:
            return True
        answer = listener()
        if not answer or not answer.strip():
            display_answer = accepted_answers[0].capitalize()
            speaker(_reply("trivia_no_answer", language, answer=display_answer))
            return True
        normalized_answer = answer.strip().lower().rstrip(".!?")
        display_answer = accepted_answers[0].capitalize()
        if normalized_answer in accepted_answers:
            speaker(_reply("trivia_correct", language, answer=display_answer))
        else:
            speaker(_reply("trivia_incorrect", language, answer=display_answer))
        return True
    # Dice counts are parsed as words or digits in both supported languages.
    dice_count_words = {
        "en": {
            "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        },
        "fr": {
            "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4,
            "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
            "dix": 10,
        },
    }
    dice_phrases = {
        "dice", "roll dice", "roll a dice", "roll the dice",
        "roll die", "roll a die", "roll the die", "throw dice", "throw a die",
    }
    if language == "fr":
        dice_phrases.update({
            "dé", "dés", "lancer le dé", "lancer les dés",
            "lance le dé", "lance les dés", "jeter les dés",
        })
    dice_count = None
    if normalized in dice_phrases:
        dice_count = 1
    else:
        dice_match = re.fullmatch(
            r"(?:roll|throw)\s+(\w+)\s+(?:dice|dies)",
            normalized,
        )
        if language == "fr":
            dice_match = re.fullmatch(
                r"(?:lancer|lance|jeter)\s+(\w+)\s+d[ée]s?",
                normalized,
            )
        if dice_match:
            count_text = dice_match.group(1)
            if count_text.isdigit():
                dice_count = int(count_text)
            else:
                dice_count = dice_count_words.get(language, {}).get(count_text)
    if dice_count is not None:
        if not 1 <= dice_count <= 10:
            speaker(_reply("invalid_dice_count", language))
            return True
        rolls = [random_choice(list(range(1, 7))) for _ in range(dice_count)]
        rolls_text = ", ".join(str(roll) for roll in rolls)
        speaker(_reply(
            "dice_result",
            language,
            rolls=rolls_text,
            total=sum(rolls),
        ))
        return True
    # Search service prefixes are ordered longest and most specific first.
    search_prefixes = (
        ("search youtube for ", "youtube"),
        ("youtube search for ", "youtube"),
        ("google search for ", "google"),
        ("search for ", "google"),
    )
    for prefix, service in search_prefixes:
        if normalized.startswith(prefix):
            query = command[len(prefix):].strip()
            if not query:
                speaker(_reply("ask_search_query", language))
                return True
            if service == "youtube":
                url = "https://www.youtube.com/results?" + urlencode({"search_query": query})
            else:
                url = "https://www.google.com/search?" + urlencode({"q": query})
            open_url = browser if browser is not None else webbrowser.open
            open_url(url)
            service_name = "YouTube" if service == "youtube" else "Google"
            speaker(_reply("searching", language, service=service_name, query=query))
            return True

    weather_prefixes = (
        "weather in ",
        "what's the weather in ",
        "what is the weather in ",
    )
    for prefix in weather_prefixes:
        if normalized.startswith(prefix):
            location = command[len(prefix):].strip()
            if not location:
                speaker(_reply("ask_weather_location", language))
                return True
            open_url = browser if browser is not None else webbrowser.open
            open_url("https://www.google.com/search?" + urlencode({"q": "weather " + location}))
            speaker(_reply("checking_weather", language, location=location))
            return True

    # Spotify searches open a provider result page instead of controlling playback.
    if normalized.startswith("play "):
        song = command[len("play "):].strip()
        if not song:
            speaker(_reply("ask_song", language))
            return True
        open_url = browser if browser is not None else webbrowser.open
        open_url("https://open.spotify.com/search/" + quote(song, safe=""))
        speaker(_reply("playing_song", language, song=song))
        return True

    if normalized == "open calendar":
        speaker(_reply("ask_calendar", language))
        choice = listener()
        if not choice or not choice.strip():
            speaker(_reply("no_calendar", language))
            return True
        choice = choice.strip().lower()
        if choice in {"quit", "exit", "goodbye"}:
            speaker(_reply("goodbye", language))
            return False
        if choice == "cancel":
            speaker(_reply("cancel_calendar", language))
            return True
        service = calendar_aliases.get(choice)
        if service is None:
            speaker(_reply("invalid_calendar", language))
            return True
        label, url = calendars[service]
        label = STRING.get(language, STRING["en"])["calendar_" + service]
        open_url = browser if browser is not None else webbrowser.open
        if open_url(url) is False:
            speaker(_reply("open_error", language, label=label))
            return True
        speaker(_reply("opening", language, label=label))
        return True

    if normalized.startswith("open "):
        target = normalized[len("open "):].strip()
        # Explicit allowlists prevent spoken text from becoming an arbitrary launch.
        apps = {
            "calculator": ["calc.exe"],
            "notepad": ["notepad.exe"],
        }
        websites = {
            "google": "https://www.google.com/",
            "youtube": "https://www.youtube.com/",
        }
        labels = {
            target: STRING.get(language, STRING["en"])[target]
            for target in ("calculator", "notepad", "google", "youtube")
        }
        if target in apps:
            launch = app_launcher if app_launcher is not None else subprocess.Popen
            launch(apps[target])
            speaker(_reply("opening", language, label=labels[target]))
            return True
        if target in websites:
            open_url = browser if browser is not None else webbrowser.open
            open_url(websites[target])
            speaker(_reply("opening", language, label=labels[target]))
            return True
        speaker(_reply("unsupported_app", language))
        return True
    if command:
        speaker(_reply("unknown_command", language))
    return True
