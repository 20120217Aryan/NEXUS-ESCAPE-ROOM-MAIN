# NEXUS: The Last Experiment

A local, voice-driven escape room where players confront a rogue AI and recover its shutdown failsafe. The current room uses a ten-minute timer and three physical puzzles. It runs in a browser, with local AI, speech recognition and speech synthesis on the host laptop.

![NEXUS player screen](docs/images/nexus-screen.png)

## Features

- Full-screen green CRT interface with a projected 3D face, audio-reactive mouth, idle movement and mouse-reactive phosphor dots.
- Voice conversation and optional typed answers, exact spoken subtitles, replay, hints and sound controls.
- Three configurable entrance labels and keys, managed together on the operator setup page.
- A persistent scientist assignment for each team, chosen from ten hidden ID cards.
- One shared humanoid poster and a final merge-sort pseudocode puzzle.
- Server-validated answers, leading-zero preservation and protection against stale submissions.
- Separate team sessions, conversations, attempts, hints and outcomes saved locally in SQLite.
- An operator desk with team history, exports, settings and a physical prop reference.

## Stack

The current player interface uses HTML, CSS, JavaScript, Canvas and the Web Audio API. The backend is Python/FastAPI. Ollama runs Qwen locally; Kokoro supplies the default male voice, and faster-whisper handles English speech recognition. Retrieved room facts and deterministic game rules guide the model; this project does not fine-tune model weights.

## Setup on Windows

Install Python 3.12, Git and Ollama. Use a microphone and speakers or headphones for voice interaction.

```powershell
git clone https://github.com/20120217Aryan/NEXUS-ESCAPE-ROOM-MAIN.git
cd NEXUS-ESCAPE-ROOM-MAIN
ollama pull qwen2.5-coder:7b
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

If Python is installed under a specific path, pass it with `-Python "C:\path\to\python.exe"` when running setup. Setup creates `.venv`, installs the pinned dependencies and downloads the voice/recognition models into `.runtime/models`. Initial setup requires internet. Ollama and the downloaded models run locally during gameplay.

Double-click **start-nexus.cmd**, keep its server window open, then visit:

- Player screen: http://127.0.0.1:4180/
- Operator desk: http://127.0.0.1:4180/operator

If the terminal reports that the Python environment is missing, run setup first. If the AI cannot respond, make sure Ollama is running and the named Qwen model is installed. The default paths are relative to this repository; no original Codex workspace is required.

## Run a team

1. Open the operator desk and select **Room setup**.
2. Set the first, second and third entrance field labels and their key values. The shipped values are examples, not your event's live settings.
3. Create a new team. Authenticate with all three configured keys to start the clock.
4. Enable the microphone and allow browser access, or use **Type**. Say answers directly or ask for a hint. Recognition listens between NEXUS replies; speaking over NEXUS is not supported.

NEXUS waits two seconds before its introduction and two seconds after the introduction before asking the first question. The current question updates after a verified answer. A **Pseudocode** control appears only in the final question.

## Physical room props

The original twelve supplied photographs are in `data/props/`: ten fictional scientist ID cards, the shared humanoid poster and the system-failure poster. Structured transcriptions are in `story/props.json`. Hide the ID cards and place the posters in the room; NEXUS does not know their physical hiding places. Print the supplied algorithm from `story/merge-sort.txt` if desired.

The repository includes puzzle solutions in its source and organizer references. Read [Room setup](docs/ROOM_SETUP.md) and [Extracted props](docs/EXTRACTED_PROPS.md) as the organizer. Avoid showing the repository or operator desk to players during a game. No physical lighting, door locks or other hardware are connected.

## Local data and models

New team data and live entrance settings are stored in `data/nexus.sqlite3`, which is created automatically and ignored by Git. Installed environments, model weights, speech caches, local credentials, team exports and historical playthrough results are excluded. Raw microphone recordings are not archived. The operator desk is intended for a trusted host laptop; it has no separate operator password, and the server binds to `127.0.0.1`.

Optional path overrides are `NEXUS_DATABASE`, `NEXUS_MODEL_DIR` and `NEXUS_RUNTIME_DIR`. The model name can be changed with `NEXUS_MODEL`; the default is `qwen2.5-coder:7b`. WhisperSpeech is an experimental engine requiring its own separately prepared environment; Kokoro is the supported default setup.

## Verification

After setup, run the current backend suite:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The suite checks all ten scientist assignments with both clue styles, correct and incorrect spoken codes, persistence, leading zeroes, staged question disclosure, configuration, archive behavior and model startup handling. It uses temporary databases and controlled model responses; it does not require downloading a Qwen model for unit tests. Physical microphone acoustics, prop legibility and speaker placement should be rehearsed in the actual room.

See the [room API contract](docs/ROOM_V4_API.md), [entrance key configuration](docs/ENTRANCE_KEYS_API.md), [voice behavior](docs/VOICE_RELIABILITY_API.md), and [OpenAPI description](docs/openapi.json).
