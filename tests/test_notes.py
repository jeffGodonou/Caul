import os
import tempfile
import unittest
from datetime import datetime
from unittest.mock import Mock, patch

from caul import Settings, main, respond
from caul_notes import NoteStore, SavedNote, _default_notes_path


class NoteCommandTests(unittest.TestCase):
    def test_dictated_note_is_encrypted_and_saved_without_plaintext_preview(self):
        speaker = Mock()
        listener = Mock(return_value="  Buy tea & café supplies  ")
        with tempfile.TemporaryDirectory() as directory:
            with patch("caul_commands.ask_new_password", return_value="strong passphrase"), patch(
                "caul_commands.NoteStore", return_value=NoteStore(directory)
            ):
                self.assertTrue(respond(
                    "create a note", speaker=speaker, listener=listener,
                ))
            listener.assert_called_once_with()
            files = os.listdir(directory)
            self.assertEqual(len(files), 1)
            self.assertTrue(files[0].endswith(".caulnote"))
            with open(os.path.join(directory, files[0]), encoding="utf-8") as note_file:
                self.assertNotIn("Buy tea & café supplies", note_file.read())
        self.assertIn("encrypted and saved locally", speaker.call_args.args[0])

    def test_cancel_empty_and_exit_do_not_create_note(self):
        for answer, expected in ((None, True), ("  ", True), ("cancel", True), ("goodbye", False)):
            with self.subTest(answer=answer), tempfile.TemporaryDirectory() as directory:
                with patch(
                    "caul_commands.NoteStore", return_value=NoteStore(directory)
                ):
                    self.assertEqual(respond(
                        "take a note", speaker=Mock(), listener=Mock(return_value=answer),
                    ), expected)
                    self.assertEqual(os.listdir(directory), [])

    def test_start_document_opens_blank_notepad(self):
        launcher = Mock()
        speaker = Mock()
        self.assertTrue(respond("start a document", speaker=speaker, app_launcher=launcher))
        launcher.assert_called_once_with(["notepad.exe"])
        speaker.assert_called_once_with("Opening a blank document in Notepad.")

    def test_cancelled_password_does_not_save_note(self):
        speaker = Mock()
        with tempfile.TemporaryDirectory() as directory:
            with patch(
                "caul_commands.NoteStore", return_value=NoteStore(directory)
            ), patch("caul_commands.ask_new_password", return_value=None):
                self.assertTrue(respond(
                    "create a note", speaker=speaker,
                    listener=Mock(return_value="My note"),
                ))
            self.assertEqual(os.listdir(directory), [])
        self.assertIn("cancelled", speaker.call_args.args[0].lower())

    def test_note_save_failure_is_reported(self):
        speaker = Mock()
        store = Mock()
        store.save.side_effect = OSError("disk full")
        with patch("caul_commands.NoteStore", return_value=store), patch(
            "caul_commands.ask_new_password", return_value="strong passphrase"
        ):
            with self.assertLogs("caul", level="ERROR"):
                self.assertTrue(respond(
                    "create a note", speaker=speaker,
                    listener=Mock(return_value="My note"),
                ))
        self.assertIn("couldn't save the protected note", speaker.call_args.args[0])

    def test_open_saved_note_decrypts_only_for_in_memory_viewer(self):
        speaker = Mock()
        with tempfile.TemporaryDirectory() as directory:
            store = NoteStore(directory)
            saved_note = store.save("private note", "strong passphrase")
            with patch("caul_commands.NoteStore", return_value=store), patch(
                "caul_commands.choose_note", return_value=saved_note
            ), patch("caul_commands.ask_note_password", return_value="strong passphrase"), patch(
                "caul_commands.display_note"
            ) as show_note:
                self.assertTrue(respond("open a saved note", speaker=speaker))
            show_note.assert_called_once_with(saved_note, "private note", "en")

    def test_open_saved_note_reports_wrong_password(self):
        speaker = Mock()
        with tempfile.TemporaryDirectory() as directory:
            store = NoteStore(directory)
            saved_note = store.save("private note", "strong passphrase")
            with patch("caul_commands.NoteStore", return_value=store), patch(
                "caul_commands.choose_note", return_value=saved_note
            ), patch("caul_commands.ask_note_password", return_value="wrong passphrase"):
                with self.assertLogs("caul", level="WARNING"):
                    self.assertTrue(respond("open a saved note", speaker=speaker))
        self.assertIn("couldn't unlock that note", speaker.call_args.args[0])

    def test_open_saved_note_reports_empty_vault_without_opening_dialog(self):
        speaker = Mock()
        with tempfile.TemporaryDirectory() as directory, patch(
            "caul_commands.NoteStore", return_value=NoteStore(directory)
        ), patch("caul_commands.choose_note") as choose:
            self.assertTrue(respond("open saved note", speaker=speaker))
        choose.assert_not_called()
        self.assertIn("don't have any saved notes", speaker.call_args.args[0])

    def test_main_uses_current_settings_for_note_dictation(self):
        settings = Settings(microphone_device=2)
        listener = Mock(side_effect=["create a note", "Meeting notes", "goodbye"])
        speaker = Mock()
        with tempfile.TemporaryDirectory() as directory, patch(
            "caul_notes._default_notes_path", return_value=directory
        ), patch("caul_commands.ask_new_password", return_value="strong passphrase"), patch(
            "caul.listen", listener
        ), patch("caul.speak", speaker), patch(
            "caul.respond",
            side_effect=lambda command, **kwargs: respond(command, speaker=speaker, **kwargs),
        ):
            main(settings, alert_manager=Mock())
        self.assertEqual(listener.call_args_list, [unittest.mock.call(settings)] * 3)


class NoteStoreTests(unittest.TestCase):
    def test_saved_note_can_be_listed_and_decrypted_after_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            store = NoteStore(directory)
            store.save("Buy tea & café supplies", "strong passphrase")

            restarted_store = NoteStore(directory)
            saved_notes = restarted_store.list_notes()
            self.assertEqual(len(saved_notes), 1)
            self.assertEqual(
                restarted_store.read(saved_notes[0], "strong passphrase"),
                "Buy tea & café supplies",
            )

    def test_wrong_password_does_not_return_note_content(self):
        with tempfile.TemporaryDirectory() as directory:
            store = NoteStore(directory)
            saved_note = store.save("private note", "strong passphrase")

            with self.assertRaisesRegex(ValueError, "password is incorrect"):
                store.read(saved_note, "wrong passphrase")

    def test_local_path_is_scoped_to_the_current_windows_user(self):
        with patch.dict(os.environ, {"LOCALAPPDATA": r"C:\Users\alice\AppData\Local"}):
            self.assertEqual(
                _default_notes_path(),
                os.path.join(r"C:\Users\alice\AppData\Local", "Caul", "notes"),
            )

    def test_unrelated_files_are_not_listed_as_notes(self):
        with tempfile.TemporaryDirectory() as directory:
            with open(os.path.join(directory, "not-a-note.txt"), "w") as file:
                file.write("plaintext")
            store = NoteStore(directory)
            saved_note = store.save("private note", "strong passphrase")
            self.assertEqual(store.list_notes(), [saved_note])

    def test_note_file_cannot_be_read_from_outside_the_store(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as other:
            outside_note = SavedNote(
                os.path.join(other, "20261217T100000-" + "a" * 32 + ".caulnote"),
                datetime.now(),
            )
            with self.assertRaisesRegex(ValueError, "not a Caul note"):
                NoteStore(directory).read(outside_note, "strong passphrase")


if __name__ == "__main__":
    unittest.main()
