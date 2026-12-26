"""Translate common French phrases into the existing English command vocabulary."""

import re

# Exact phrases do not need additional parsing; they map directly to one command.
FR_EXACT = {
    "au revoir": "goodbye", "bonjour": "hello", "salut": "hello", "aide": "help", "quelle heure est-il":"what time is it", 
    "ouvre le calendrier": "open calendar", "ouvrir le calendrier": "open calendar", "prends une note": "take a note", 
    "crée une note": "create a note"   
}

# Prefix rules preserve the spoken argument after replacing the French action verb.
FR_PREFIX = [
    (r"^(?:cherche|recherche) sur youtube ", "search youtube for "),
    (r"^(?:cherche|recherche) ", "search for "),
    (r"^(?:calcule|combien font|combien fait|estime|evalue) ", "calculate "),
    (r"^(?:météo à|quel temps fait-il à) ", "weather in "),
    (r"^(?:joue|mets) ", "play "),
    (r"^ouvre ", "open "),
]

def normalize_command(command, language):
    """Normalize French input for the command dispatcher; leave other text alone."""
    if language != "fr" or not command:
        return command
    # Hyphens and apostrophes are separators for phrase matching.
    text = re.sub(r"[-']", " ", command.lower()).strip()
    if text in FR_EXACT:
        return FR_EXACT[text]
    for pattern, replacement in FR_PREFIX:
        if re.match(pattern, text):
            return re.sub(pattern, replacement, text, count=1)
    return command  