"""Encrypt dictated notes in the current Windows user's local data folder."""

import base64
import json
import logging
import os
import re
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


logger = logging.getLogger("caul")
PASSWORD_MIN_LENGTH = 8
KDF_ITERATIONS = 600_000
_NOTE_FILENAME = re.compile(r"(\d{8}T\d{6})-[0-9a-f]{32}\.caulnote$")

_STRINGS = {
    "en": {
        "password_title": "Protect your note",
        "new_password": "Choose a password (at least 8 characters):",
        "confirm_password": "Enter the password again to confirm:",
        "password_title_open": "Open protected note",
        "password_open": "Enter the password for this note:",
        "short_password": "Use a password with at least 8 characters.",
        "password_mismatch": "The passwords don't match. Please try again.",
        "select_note": "Choose a protected Caul note",
        "note_type": "Protected Caul notes",
        "view_note": "Protected note",
        "close": "Close",
    },
    "fr": {
        "password_title": "Protéger votre note",
        "new_password": "Choisissez un mot de passe (8 caractères minimum) :",
        "confirm_password": "Saisissez à nouveau le mot de passe pour confirmer :",
        "password_title_open": "Ouvrir une note protégée",
        "password_open": "Saisissez le mot de passe de cette note :",
        "short_password": "Utilisez un mot de passe d'au moins 8 caractères.",
        "password_mismatch": "Les mots de passe ne correspondent pas. Réessayez.",
        "select_note": "Choisissez une note Caul protégée",
        "note_type": "Notes Caul protégées",
        "view_note": "Note protégée",
        "close": "Fermer",
    },
}


def _strings(language):
    return _STRINGS.get(language, _STRINGS["en"])


def _create_root(tk, hidden=False):
    try:
        root = tk.Tk()
        if hidden:
            root.withdraw()
        return root
    except tk.TclError as error:
        raise RuntimeError("Could not open the note dialog.") from error


def _default_notes_path():
    data_root = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(data_root, "Caul", "notes")


def _derive_key(password, salt):
    # Derive a Fernet-compatible key with a fixed-cost password KDF; the
    # per-note salt prevents identical passwords from producing identical keys.
    key_material = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=KDF_ITERATIONS,
    ).derive(password.encode("utf-8"))
    return base64.urlsafe_b64encode(key_material)


@dataclass(frozen=True)
class SavedNote:
    path: str
    created_at: datetime

    @property
    def label(self):
        return self.created_at.strftime("%Y-%m-%d %I:%M %p").lstrip("0")


class NoteStore:
    """Store notes as authenticated ciphertext, with no plaintext files."""

    def __init__(self, path=None):
        self.path = path or _default_notes_path()

    def save(self, content, password):
        if len(password) < PASSWORD_MIN_LENGTH:
            raise ValueError("The password must contain at least 8 characters.")

        # Include a timestamp and random suffix so note names sort predictably
        # without overwriting earlier notes created within the same second.
        created_at = datetime.now().astimezone().replace(microsecond=0)
        filename = "{}-{}.caulnote".format(
            created_at.strftime("%Y%m%dT%H%M%S"), uuid.uuid4().hex
        )
        note_path = os.path.join(self.path, filename)
        salt = os.urandom(16)
        token = Fernet(_derive_key(password, salt)).encrypt(
            content.encode("utf-8")
        )
        payload = {
            "version": 1,
            "salt": base64.b64encode(salt).decode("ascii"),
            "content": token.decode("ascii"),
        }

        os.makedirs(self.path, exist_ok=True)
        temporary_path = None
        try:
            # Write completely before atomically replacing the final note path.
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                prefix=".caul-note-",
                suffix=".tmp",
                dir=self.path,
                delete=False,
            ) as note_file:
                temporary_path = note_file.name
                json.dump(payload, note_file)
                note_file.write("\n")
                note_file.flush()
                os.fsync(note_file.fileno())
            os.replace(temporary_path, note_path)
        except OSError:
            if temporary_path and os.path.exists(temporary_path):
                try:
                    os.remove(temporary_path)
                except OSError:
                    logger.exception("Could not remove an incomplete encrypted note.")
            raise

        return SavedNote(note_path, created_at)

    def list_notes(self):
        if not os.path.isdir(self.path):
            return []

        notes = []
        for filename in os.listdir(self.path):
            match = _NOTE_FILENAME.fullmatch(filename)
            if match is None:
                continue
            try:
                created_at = datetime.strptime(
                    match.group(1), "%Y%m%dT%H%M%S"
                ).astimezone()
            except ValueError:
                continue
            notes.append(SavedNote(os.path.join(self.path, filename), created_at))
        return sorted(notes, key=lambda note: note.created_at, reverse=True)

    def read(self, note, password):
        note_path = os.path.abspath(note.path)
        # Restrict reading to a valid .caulnote file inside this store.
        if (
            os.path.dirname(note_path) != os.path.abspath(self.path)
            or _NOTE_FILENAME.fullmatch(os.path.basename(note_path)) is None
        ):
            raise ValueError("The selected file is not a Caul note.")

        try:
            with open(note_path, encoding="utf-8") as note_file:
                payload = json.load(note_file)
            if not isinstance(payload, dict) or payload.get("version") != 1:
                raise ValueError("Unsupported note format.")
            salt_value = payload["salt"]
            token_value = payload["content"]
            if not isinstance(salt_value, str) or not isinstance(token_value, str):
                raise ValueError("Invalid note content.")
            salt = base64.b64decode(salt_value, validate=True)
            token = token_value.encode("ascii")
            if len(salt) != 16:
                raise ValueError("Invalid note salt.")
        except (OSError, KeyError, TypeError, UnicodeError, ValueError) as error:
            raise ValueError("The saved note is damaged or unreadable.") from error

        try:
            plaintext = Fernet(_derive_key(password, salt)).decrypt(token)
            return plaintext.decode("utf-8")
        except (InvalidToken, UnicodeError) as error:
            raise ValueError(
                "The password is incorrect or the note is damaged."
            ) from error


def ask_new_password(language="en"):
    """Collect and confirm a password in a masked native dialog."""
    import tkinter as tk
    from tkinter import messagebox, simpledialog

    strings = _strings(language)
    root = _create_root(tk, hidden=True)
    try:
        # Repeat until a valid password is confirmed or the dialog is cancelled.
        while True:
            password = simpledialog.askstring(
                strings["password_title"],
                strings["new_password"],
                parent=root,
                show="*",
            )
            if password is None:
                return None
            if len(password) < PASSWORD_MIN_LENGTH:
                messagebox.showwarning(
                    strings["password_title"],
                    strings["short_password"],
                    parent=root,
                )
                continue

            confirmation = simpledialog.askstring(
                strings["password_title"],
                strings["confirm_password"],
                parent=root,
                show="*",
            )
            if confirmation is None:
                return None
            if confirmation == password:
                return password
            messagebox.showwarning(
                strings["password_title"],
                strings["password_mismatch"],
                parent=root,
            )
    except tk.TclError as error:
        raise RuntimeError("Could not display the note password dialog.") from error
    finally:
        root.destroy()


def ask_note_password(language="en"):
    """Collect a note password in a masked native dialog."""
    import tkinter as tk
    from tkinter import simpledialog

    strings = _strings(language)
    root = _create_root(tk, hidden=True)
    try:
        return simpledialog.askstring(
            strings["password_title_open"],
            strings["password_open"],
            parent=root,
            show="*",
        )
    except tk.TclError as error:
        raise RuntimeError("Could not display the note password dialog.") from error
    finally:
        root.destroy()


def choose_note(notes, language="en"):
    """Let the user select one of the known encrypted notes."""
    import tkinter as tk
    from tkinter import filedialog

    if not notes:
        return None

    strings = _strings(language)
    root = _create_root(tk, hidden=True)
    try:
        selected = filedialog.askopenfilename(
            title=strings["select_note"],
            initialdir=os.path.dirname(notes[0].path),
            filetypes=[(strings["note_type"], "*.caulnote")],
            parent=root,
        )
    except tk.TclError as error:
        raise RuntimeError("Could not display the saved-note picker.") from error
    finally:
        root.destroy()

    if not selected:
        return None
    selected_path = os.path.normcase(os.path.abspath(selected))
    for note in notes:
        if os.path.normcase(os.path.abspath(note.path)) == selected_path:
            return note
    return None


def display_note(note, content, language="en"):
    """Show decrypted text in memory without creating a plaintext file."""
    import tkinter as tk
    from tkinter import ttk

    root = _create_root(tk)
    strings = _strings(language)
    try:
        root.title("{} - {}".format(strings["view_note"], note.label))
        root.geometry("640x420")
        text = tk.Text(root, wrap="word")
        text.insert("1.0", content)
        text.configure(state="disabled")
        text.pack(fill="both", expand=True, padx=8, pady=8)
        ttk.Button(root, text=strings["close"], command=root.quit).pack(pady=(0, 8))
        root.protocol("WM_DELETE_WINDOW", root.quit)
        root.mainloop()
    except tk.TclError as error:
        raise RuntimeError("Could not display the decrypted note.") from error
    finally:
        root.destroy()
