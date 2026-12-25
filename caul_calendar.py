"""Parse spoken event details and create calendar draft links."""

import re
import webbrowser
from datetime import datetime, timedelta
from urllib.parse import urlencode


CALENDARS = {
    "google": ("Google Calendar", "https://calendar.google.com/"),
    "outlook": ("Outlook Calendar", "https://outlook.live.com/calendar/0/view"),
}
CALENDAR_ALIASES = {
    "google": "google",
    "google calendar": "google",
    "outlook": "outlook",
    "outlook calendar": "outlook",
    "microsoft": "outlook",
}

STRING = {
    "en": {
        "no_answer": "I didn't receive an answer. Event creation cancelled.",
        "goodbye": "Goodbye!",
        "cancelled": "Event creation cancelled.",
        "unrecognized_answer": "I couldn't understand that answer. Please try again or say cancel.",
        "unrecognized_date": "I couldn't understand the event date.",
        "ask_date": "What date? Say today, tomorrow, or a date with the year.",
        "unrecognized_time": "I couldn't understand the time or it needs AM or PM.",
        "ask_start_time": "What time does it start? Include AM or PM.",
        "ask_end_time": "What time does it end? Include AM or PM.",
        "end_time_order": "The end time must be after the start time on the same day.",
        "ask_title": "What is the event title?",
        "ask_calendar": "Which calendar: Google or Outlook?",
        "open_error": "I couldn't open {calendar}. Please check your browser.",
        "opening_draft": "Opening an event draft in {calendar}. Review the date, time and time zone, then save it.",
        "calendar_google": "Google Calendar",
        "calendar_outlook": "Outlook Calendar",
    },
    "fr": {
        "no_answer": "Je n'ai pas reçu de réponse. Création de l'événement annulée.",
        "goodbye": "Au revoir !",
        "cancelled": "Création de l'événement annulée.",
        "unrecognized_answer": "Je n'ai pas compris. Réessayez ou dites annuler.",
        "unrecognized_date": "Je n'ai pas compris la date de l'événement.",
        "ask_date": "Quelle date ? Dites aujourd'hui, demain ou une date avec l'année.",
        "unrecognized_time": "Je n'ai pas compris l'heure. Précisez AM ou PM.",
        "ask_start_time": "À quelle heure l'événement commence-t-il ? Précisez AM ou PM.",
        "ask_end_time": "À quelle heure l'événement se termine-t-il ? Précisez AM ou PM.",
        "end_time_order": "L'heure de fin doit être après l'heure de début le même jour.",
        "ask_title": "Quel est le titre de l'événement ?",
        "ask_calendar": "Quel calendrier souhaitez-vous utiliser : Google ou Outlook ?",
        "open_error": "Impossible d'ouvrir le calendrier {calendar}. Vérifiez votre navigateur.",
        "opening_draft": "Ouverture d'un brouillon d'événement dans {calendar}. Vérifiez la date, l'heure et le fuseau horaire, puis enregistrez-le.",
        "calendar_google": "Google Agenda",
        "calendar_outlook": "Calendrier Outlook",
    },
}


def _reply(key, language="en", **values):
    return STRING.get(language, STRING["en"])[key].format(**values)


_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
    "zéro": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4,
    "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
    "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
    "seize": 16, "dix-sept": 17, "dix-huit": 18, "dix-neuf": 19,
    "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50,
    "soixante": 60, "soixante-dix": 70, "septante": 70,
    "quatre-vingt": 80, "quatre-vingts": 80, "huitante": 80,
    "quatre-vingt-dix": 90, "nonante": 90,
}
_ORDINAL_WORDS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17,
    "eighteenth": 18, "nineteenth": 19, "twentieth": 20,
    "thirtieth": 30,
    "premier": 1, "première": 1, "second": 2, "seconde": 2,
    "deuxième": 2, "troisième": 3, "quatrième": 4, "cinquième": 5,
    "sixième": 6, "septième": 7, "huitième": 8, "neuvième": 9,
    "dixième": 10, "onzième": 11, "douzième": 12, "treizième": 13,
    "quatorzième": 14, "quinzième": 15, "seizième": 16,
    "dix-septième": 17, "dix-huitième": 18, "dix-neuvième": 19,
    "vingtième": 20, "trentième": 30,
}


def _spoken_number(text):
    # Parse cardinal and ordinal words without accepting arbitrary or malformed
    # phrases, especially for regional French number conventions.
    text = re.sub(r"\s+", " ", text.strip().lower())
    words = text.replace("-", " ").split()
    if not words:
        return None
    if len(words) == 1 and words[0].isdigit():
        return int(words[0])
    numbers = {**_NUMBER_WORDS, **_ORDINAL_WORDS}
    if text in numbers:
        return numbers[text]
    if any(word not in numbers for word in words):
        french_tens = {"vingt", "trente", "quarante", "cinquante", "soixante"}
        french_tens_with_et = (
            len(words) == 3 and words[0] in french_tens and words[1] == "et"
            and words[2] in numbers
        )
        french_compound = (
            (words[0] == "soixante" and len(words) >= 2)
            or (words[:2] == ["quatre", "vingt"] and len(words) >= 2)
            or french_tens_with_et
        )
        if not french_compound:
            return None
    if len(words) == 1:
        return numbers.get(words[0])
    if len(words) == 2 and words[0] in {
        "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"
    } and numbers[words[1]] < 10:
        return numbers[words[0]] + numbers[words[1]]
    if (
        len(words) == 2 and words[0] in {"vingt", "trente", "quarante", "cinquante", "soixante"}
        and words[1] in numbers and 1 <= numbers[words[1]] <= 9
    ):
        return numbers[words[0]] + numbers[words[1]]
    if (
        len(words) == 3 and words[0] in {"vingt", "trente", "quarante", "cinquante", "soixante"}
        and words[1] == "et" and words[2] in numbers and 1 <= numbers[words[2]] <= 9
    ):
        return numbers[words[0]] + numbers[words[2]]
    if words[0] == "soixante":
        remainder = words[1:]
        if remainder[:1] == ["et"]:
            remainder = remainder[1:]
        if remainder and all(word in numbers for word in remainder):
            if len(remainder) == 1 and 10 <= numbers[remainder[0]] <= 19:
                return 60 + numbers[remainder[0]]
            if (
                len(remainder) == 2 and remainder[0] == "dix"
                and 1 <= numbers[remainder[1]] <= 9
            ):
                return 70 + numbers[remainder[1]]
    if words[:2] == ["quatre", "vingt"]:
        remainder = words[2:]
        if not remainder:
            return 80
        if remainder[:1] == ["et"]:
            remainder = remainder[1:]
        if len(remainder) == 1 and remainder[0] in numbers:
            value = numbers[remainder[0]]
            if 1 <= value <= 19:
                return 80 + value
        if (
            len(remainder) == 2 and remainder[0] == "dix"
            and remainder[1] in numbers and 1 <= numbers[remainder[1]] <= 9
        ):
            return 90 + numbers[remainder[1]]
    return None


def _calendar_date(text, now):
    # Relative dates are anchored to the supplied clock, which also makes
    # date parsing deterministic in tests.
    text = text.strip().lower()
    if text in {"today", "tomorrow"}:
        return now.date() + timedelta(days=int(text == "tomorrow"))
    text = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", text)
    words = text.replace(",", "").split()
    for index in range(2, len(words)):
        year_words = words[index:]
        if year_words[:1] == ["twenty"]:
            suffix = _spoken_number(" ".join(year_words[1:]))
        elif year_words[:2] == ["two", "thousand"]:
            suffix = _spoken_number(" ".join(year_words[2:]))
        else:
            continue
        if suffix is not None and 0 <= suffix <= 99:
            # Normalize spoken years like "twenty twenty six" to 2026.
            text = " ".join(words[:index]) + " " + str(2000 + suffix)
            break
    spoken = re.fullmatch(r"([a-z]+)\s+(.+?)\s+(\d{4})", text.replace(",", ""))
    if spoken:
        day = _spoken_number(spoken.group(2))
        if day is not None:
            text = f"{spoken.group(1)} {day} {spoken.group(3)}"
    for form in ("%Y-%m-%d", "%B %d %Y", "%b %d %Y"):
        try:
            return datetime.strptime(text.replace(",", ""), form).date()
        except ValueError:
            continue
    return None


def _calendar_time(text):
    """Parse a spoken or numeric time; bare hours stay ambiguous without AM/PM."""
    text = re.sub(r"\s+", " ", text.strip().lower().replace(".", ""))
    text = re.sub(r"\b([ap])\s+m\b", r"\1m", text)
    match = re.fullmatch(r"(.+?)\s*(am|pm)?", text)
    if not match:
        return None
    value, meridiem = match.groups()
    parts = value.strip().split()
    if len(parts) == 2 and parts[0] in _NUMBER_WORDS and parts[1] in _NUMBER_WORDS:
        hour, minute = _NUMBER_WORDS[parts[0]], _NUMBER_WORDS[parts[1]]
    elif value.strip() in _NUMBER_WORDS:
        hour, minute = _NUMBER_WORDS[value.strip()], 0
    else:
        numeric = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?", value.strip())
        if not numeric:
            return None
        hour, minute = int(numeric.group(1)), int(numeric.group(2) or 0)
    if minute > 59:
        return None
    if meridiem:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if meridiem == "pm" else 0)
    elif not 13 <= hour <= 23 and hour != 0:
        # A value like "4" could mean morning or afternoon, so ask the user.
        return None
    return datetime.min.replace(hour=hour, minute=minute).time()


def _calendar_request(command):
    # Extract optional title, date, and time segments once so the prompt
    # workflow only needs to ask for values that were not supplied.
    match = re.match(
        r"^(?:set (?:up )?(?:a )?|schedule (?:a )?|create (?:an? )?)"
        r"(?P<kind>meeting|event)\b\s*",
        command, re.IGNORECASE,
    )
    if match:
        title = command[match.end():].strip()
        if match.group("kind").lower() == "meeting":
            title = "Meeting " + title
    elif re.match(r"^session\b", command, re.IGNORECASE):
        title = command.strip()
    else:
        return None

    start_text = end_text = date_text = None
    time_part = re.search(r"\s+(?:from|at)\s+(.+)$", title, re.IGNORECASE)
    if time_part:
        title, time_text = title[:time_part.start()].strip(), time_part.group(1).strip()
        interval = re.fullmatch(r"(.+?)\s+(?:to|until)\s+(.+)", time_text, re.IGNORECASE)
        if interval:
            start_text, end_text = interval.groups()
        else:
            start_text = time_text
    date_part = re.search(r"(?:^|\s+)(?:for|on)\s+(.+)$", title, re.IGNORECASE)
    if date_part:
        title, date_text = title[:date_part.start()].strip(), date_part.group(1).strip()
    else:
        date_part = re.search(r"\s+(today|tomorrow)$", title, re.IGNORECASE)
        if date_part:
            title, date_text = title[:date_part.start()].strip(), date_part.group(1)
    return title.strip(), date_text, start_text, end_text


def _event_url(service, title, start, end):
    # Generate provider-native draft URLs; no event is saved until the user
    # reviews and confirms it in the calendar site.
    if service == "google":
        return "https://calendar.google.com/calendar/render?" + urlencode({
            "action": "TEMPLATE",
            "text": title,
            "dates": start.strftime("%Y%m%dT%H%M%S") + "/" + end.strftime("%Y%m%dT%H%M%S"),
        })
    return "https://outlook.live.com/calendar/deeplink/compose?" + urlencode({
        "path": "/calendar/action/compose",
        "rru": "addevent",
        "subject": title,
        "startdt": start.isoformat(timespec="seconds"),
        "enddt": end.isoformat(timespec="seconds"),
    })


def _prepare_calendar_event(request, speaker, listener, browser, now, language="en"):
    title, date_text, start_text, end_text = request

    def ask(prompt, parse):
        # Shared prompt loop keeps cancellation and validation behavior consistent
        # across title, date, time, and calendar choices.
        while True:
            speaker(prompt)
            answer = listener()
            if not answer or not answer.strip():
                speaker(_reply("no_answer", language))
                return None, True
            answer = answer.strip()
            if answer.lower() in {"quit", "exit", "goodbye", "au revoir"}:
                speaker(_reply("goodbye", language))
                return None, False
            if answer.lower() in {"cancel", "annuler"}:
                speaker(_reply("cancelled", language))
                return None, True
            result = parse(answer)
            if result is not None:
                return result, True
            speaker(_reply("unrecognized_answer", language))

    if not title:
        title, keep_going = ask(_reply("ask_title", language), lambda value: value)
        if title is None:
            return keep_going
    event_date = _calendar_date(date_text, now) if date_text else None
    if event_date is None:
        if date_text:
            speaker(_reply("unrecognized_date", language))
        event_date, keep_going = ask(
            _reply("ask_date", language),
            lambda value: _calendar_date(value, now),
        )
        if event_date is None:
            return keep_going

    def get_time(value, prompt):
        parsed = _calendar_time(value) if value else None
        if parsed is not None:
            return parsed, True
        if value:
            speaker(_reply("unrecognized_time", language))
        return ask(prompt, _calendar_time)

    start_time, keep_going = get_time(
        start_text, _reply("ask_start_time", language),
    )
    if start_time is None:
        return keep_going
    while True:
        end_time, keep_going = get_time(
            end_text, _reply("ask_end_time", language),
        )
        if end_time is None:
            return keep_going
        # Event drafts currently support same-day events only.
        if end_time > start_time:
            break
        speaker(_reply("end_time_order", language))
        end_text = None

    service, keep_going = ask(
        _reply("ask_calendar", language),
        lambda value: CALENDAR_ALIASES.get(value.lower()),
    )
    if service is None:
        return keep_going
    start = datetime.combine(event_date, start_time)
    end = datetime.combine(event_date, end_time)
    label = STRING.get(language, STRING["en"])["calendar_" + service]
    open_url = browser if browser is not None else webbrowser.open
    if open_url(_event_url(service, title, start, end)) is False:
        speaker(_reply("open_error", language, calendar=label))
        return True
    speaker(_reply("opening_draft", language, calendar=label))
    return True
