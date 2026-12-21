# Caul

**A private, offline voice assistant for Windows.**

Caul listens for a spoken command, understands it entirely on your machine,
and answers with your computer's own voice. No audio ever leaves your device —
speech recognition runs locally with [Vosk](https://alphacephei.com/vosk/),
and text-to-speech uses the Windows voice engine. An internet connection is
only used when a command opens a web page.

## Features

- **Offline speech recognition** — your voice is never sent to a cloud service
- **Local text-to-speech** — answers through the built-in Windows voice
- **English and French** — select the language and matching Vosk model with
  `CAUL_LANGUAGE`
- **Voice commands** — time, arithmetic, rock-paper-scissors, trivia, dice rolling, Google/YouTube
  search, weather lookup, Spotify search, alerts and timers, notes, preparing calendar
  events, and opening Google or Outlook Calendar and other
  approved apps
- **Safe by default** — only allowlisted apps and sites can be opened; spoken
  input is never executed as a shell command
- **Configurable** — microphone, timing, and logging via environment variables
- **Dependable** — clear recovery from microphone and setup problems

## Install

### Download (no Python required)

1. Download `caul-0.7.0-windows-x64.zip` from
   [Releases](https://github.com/jeffGodonou/Caul/releases).
2. Unzip it and run `caul.exe`.

The speech model is bundled, so it works offline on first run. The executable
is unsigned, so Windows SmartScreen may ask you to confirm.

### From source

Requires Python 3.13 or newer and a microphone.

```powershell
git clone https://github.com/jeffGodonou/Caul.git
cd Caul
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Download the English model (about 40 MB) into the `models` folder:

```powershell
curl.exe -L -o "$env:TEMP\vosk-model.zip" "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
Expand-Archive "$env:TEMP\vosk-model.zip" models
Remove-Item "$env:TEMP\vosk-model.zip"
```

For French speech recognition, download the French model as well:

```powershell
curl.exe -L -o "$env:TEMP\vosk-model-fr.zip" "https://alphacephei.com/vosk/models/vosk-model-small-fr-0.22.zip"
Expand-Archive "$env:TEMP\vosk-model-fr.zip" models
Remove-Item "$env:TEMP\vosk-model-fr.zip"
```

Then start Caul:

```powershell
.\.venv\Scripts\caul.exe
```

## Usage

Start Caul, wait for "Caul is ready", then speak. Say **"goodbye"** (or
"quit" / "exit") to stop.

| Say | Caul does |
| --- | --- |
| "hello" | Greets you |
| "help" | Lists what it can do |
| "what time is it" | Tells the current time |
| "calculate 12 divided by 3" | Answers 4 |
| "calculate square root of 81" | Answers 9 |
| "calculate 20 percent of 50" | Answers 10 |
| "convert 5 kilometres to miles" | Converts the distance |
| "set an alert for 6 PM" | Announces the alert at 6 PM |
| "start a timer for 10 minutes" | Announces when the timer finishes |
| "create a note" | Asks you to dictate a note, then encrypts it with a password and saves it locally |
| "open a saved note" | Lists saved notes, asks for the password, then opens the note in a read-only viewer |
| "start a document" | Opens a blank Notepad document |
| "rock paper scissors rock" | Plays a round |
| "trivia" | Asks a question and checks your spoken answer |
| "roll 3 dice" | Rolls the requested number of dice and reports the total |
| "search for …" / "search YouTube for …" | Opens a Google / YouTube search |
| "what's the weather in Paris" | Opens a weather search |
| "play lo-fi & jazz" | Opens a Spotify search |
| "open calendar" | Asks you to choose Google or Outlook, then opens it in your browser |
| "set a meeting with Seb tomorrow at 4 PM" | Asks for missing details and opens an event draft |
| "session work for tomorrow from 4 PM to 6 PM" | Opens an event draft after you choose a calendar |
| "open calculator" / "open notepad" / "open google" / "open youtube" | Opens the app or site |

Caul defaults to English. To use French, set `CAUL_LANGUAGE` before starting
Caul, and ensure the French Windows voice and Vosk model are available:

```powershell
$env:CAUL_LANGUAGE = "fr"
.\.venv\Scripts\caul.exe
```

French commands include **"bonjour"**, **"aide"**, **"quelle heure est-il"**,
**"calcule deux plus trois"**, **"calcule racine carrée de 81"**,
**"convertis 5 kilomètres en miles"**, **"ouvre le calendrier"**,
**"cherche YouTube pour …"**, and **"au revoir"**. Set `CAUL_LANGUAGE` back
to `en` or remove it to use English again.

Calculations accept arithmetic expressions and fractions (for example `1/2` or
"un demi"), percentages such as "20 percent of 50", scientific functions such
as `sqrt(81)`, `sin(0)`, and `log10(100)`, and common length, mass, volume,
time, Celsius, and Fahrenheit conversions. Trigonometric functions use radians.

After saying "open calendar", say "Google" or "Outlook" when prompted.
Say "cancel" to return without opening a calendar. If Caul does not hear or
recognize your choice, say "open calendar" to try again.

For event drafts, you can also say "schedule a meeting" or "create an event"
followed by a title. Use "today", "tomorrow", or a date with its year, such as
"November fourteenth twenty twenty six". Give times with AM or PM, or use 24-hour times such as
"16:00". Caul asks about missing or ambiguous details; say "cancel" to stop.
Events must start and end on the same day. Caul opens a draft in the selected
service; check the date, time and calendar time zone and save it there. Names
in the title are not automatically invited. Event details are sent to the
selected calendar website in the draft URL.

Alerts accept a time such as "set an alert for 6 PM"; if that time has passed
today, Caul asks for a future date. Timers accept durations such as "start a
timer for one hour and 10 minutes". Multiple alerts and timers are supported
and saved under your user data folder. If Caul is closed when one becomes due,
it announces it the next time Caul starts; alerts do not fire while the app is
closed.

For a note, say "create a note", then dictate one phrase when prompted. Caul
asks for a password in a masked Windows dialog, confirms it, and saves the
encrypted note under your Windows user profile at
`%LOCALAPPDATA%\Caul\notes`. Say **"open a saved note"** to choose a note,
enter its password, and view it without creating a plaintext file. Use a
password of at least eight characters; Caul cannot recover a note if its
password is lost. Cancel either dialog to stop. **"Start a document"** still
opens a blank Notepad window without creating a file.

## Configuration

Caul works out of the box with the default microphone. Optional environment
variables (set in PowerShell before starting):

| Variable | Default | Purpose |
| --- | --- | --- |
| `CAUL_MICROPHONE_DEVICE` | system default | Input device number |
| `CAUL_LISTEN_TIMEOUT` | `5` | Seconds to wait for speech to begin |
| `CAUL_PHRASE_TIME_LIMIT` | `8` | Maximum seconds recorded per phrase |
| `CAUL_SAMPLE_RATE` | `16000` | Microphone sample rate in Hz |
| `CAUL_LOG_LEVEL` | `WARNING` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL` |
| `CAUL_LANGUAGE` | `en` | Speech and response language: `en` or `fr` |
| `CAUL_VOSK_MODEL` | language's bundled model | Path to a Vosk speech model |

The default English model is `vosk-model-small-en-us-0.15`. The French model
is `vosk-model-small-fr-0.22`. Setting `CAUL_LANGUAGE=fr` selects the French
model automatically unless `CAUL_VOSK_MODEL` explicitly provides another path.

To pick a specific microphone, list devices and set its number:

```powershell
.\.venv\Scripts\python.exe -c "import sounddevice as sd; print(sd.query_devices())"
$env:CAUL_MICROPHONE_DEVICE = "2"
```

## Troubleshooting

- **"No input device" / microphone errors** — connect or enable a microphone
  in Windows Sound settings, select its device number as above, and restart.
- **"Vosk model not found"** — run the model download commands above, or point
  `CAUL_VOSK_MODEL` at an unpacked model from the
  [Vosk model list](https://alphacephei.com/vosk/models).
- **Diagnostics** — set `$env:CAUL_LOG_LEVEL = "INFO"` for detailed logs.
  Caul never logs spoken phrases.

## Development

The application entry point is `caul.py`; audio, calendar handling, command
routing, arithmetic, and settings live in separate `caul_*.py` modules.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Every push and pull request runs the test suite on GitHub Actions
(`windows-latest`, Python 3.13). Tests mock speech recognition, so CI needs
no microphone or model.

Pushing a version tag (for example `v0.8.0`) additionally builds the
standalone executable and publishes a GitHub Release with the zipped app
attached — see [.github/workflows/ci.yml](.github/workflows/ci.yml).

To build the standalone executable yourself:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --name caul `
  --add-data "models/vosk-model-small-en-us-0.15;models/vosk-model-small-en-us-0.15" `
  --add-data "models/vosk-model-small-fr-0.22;models/vosk-model-small-fr-0.22" `
  --collect-all vosk --collect-all sounddevice --collect-all pyttsx3 --collect-all comtypes `
  caul.py
```

The result is `dist\caul\caul.exe`.

## Privacy

Caul records audio only while listening for a command, processes it locally,
and discards the audio afterward. Dictated notes are encrypted with the
password you choose and stored locally in your Windows user profile. Note
passwords are not spoken or saved by Caul. Decrypted note content is shown in
memory only; it is not written to a preview file. Alerts and timers are saved
locally without encryption. Web commands open pages in your browser, which
then connect to those services as usual.

## License

[MIT](LICENSE)
