# JARVIS-ULTRON

JARVIS Lite: a small, private voice assistant with an Iron Man–style HUD. You talk, it answers out loud, and the AI runs on your own computer through [Ollama](https://ollama.com). No accounts, no API keys, no `pip install`.

![JARVIS Lite](docs/screenshot.png)

## What it does

- **Talk or type.** Click the mic (or press Space in the empty box) and speak. Answers stream in and are read aloud sentence by sentence.
- **"Hey JARVIS" hands-free.** Tick the box and it keeps listening; it only answers when you say its name.
- **Three modes**, each with its own colour, voice and personality:
  - **JARVIS** (blue): the calm British assistant.
  - **ULTRON** (red): cold, precise, a bit theatrical. Say *"Jarvis, release Ultron"*.
  - **VISION** (gold): a patient teacher that explains step by step. Say *"Jarvis, awaken Vision"*.
  - *"Return to normal"* switches back. You can also click the mode buttons.
- **Quick commands** that skip the AI: *"what time is it"*, *"what's the date"*, *"search for …"*, *"open YouTube"*, *"open notepad"*, *"open github.com"*, *"clear chat"*.
- **Private by design.** The server listens on `127.0.0.1` only and refuses requests from other websites. Chats are kept in the window's memory only and are gone when you close it.

## Install (Windows, about 5 minutes)

1. **Python 3.9 or newer**: <https://www.python.org/downloads/> (tick *Add Python to PATH*).
2. **Ollama**: <https://ollama.com/download>.
3. **An AI model.** Open a terminal and run one of these:
   ```
   ollama pull llama3.2:3b     # good default, about 2 GB
   ollama pull llama3.2:1b     # for older or slower PCs
   ollama pull qwen3:4b        # smarter, needs more memory
   ```
4. **Download this repository** (green *Code* button → *Download ZIP*, or `git clone`), then double-click **`start.bat`**.

The JARVIS window opens. Click once to start it (browsers only allow sound after a click), allow the microphone, and say hello.

### macOS / Linux

Same steps, then run `./start.sh` (or `python3 jarvis.py`).

## Settings

Copy `config.example.json` to `config.json` and change what you like. `config.json` is in `.gitignore`, so your settings stay on your PC.

| Setting | What it does | Default |
| --- | --- | --- |
| `name` | What the assistant is called | `JARVIS` |
| `user_name` | How it addresses you | `sir` |
| `model` | Ollama model to use; empty means the first one installed | empty |
| `ollama_url` | Where Ollama runs | `http://127.0.0.1:11434` |
| `search_url` | Search engine for *"search for …"* | DuckDuckGo |
| `open_apps` | Allow *"open notepad"* and the other built-in apps | `true` |

Command-line options:

```
python jarvis.py --check       check Python, Ollama and the model
python jarvis.py --no-window   start only the server, then open the address yourself
python jarvis.py --port 9000   use another port
```

## Voice notes

- **Speech recognition** uses the browser's built-in engine, so use **Microsoft Edge or Google Chrome** (`start.bat` opens Edge or Chrome as an app window automatically). Chrome's recognition sends audio to Google's speech service; Edge uses Microsoft's. Typing always works offline.
- **The spoken voice** is your system's text-to-speech. On Windows, a British voice sounds best: *Settings → Time & language → Speech → Add voices → English (United Kingdom)*. JARVIS picks a British male voice when one is installed.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| "Ollama isn't running" | Start Ollama from the Start menu, then reopen JARVIS. |
| "No AI model is installed" | `ollama pull llama3.2:3b` |
| Mic button does nothing | Use Edge or Chrome, and allow the microphone when asked (or in the site settings by the address bar). |
| "Speech recognition needs an internet connection" | Chrome's recognition is online-only; type instead, or connect. |
| Answers are slow | Try a smaller model, such as `llama3.2:1b`. |

## How it works

```
jarvis.py          tiny web server (Python standard library only) + window launcher
web/index.html     the window
web/app.js         chat, voice in/out, modes, hands-free listening
web/core.js        the animated arc-reactor core and start-up sounds (no image or sound files)
web/style.css      the look
```

`jarvis.py` answers quick commands itself and passes everything else to Ollama's `/api/chat`, streaming the reply back to the window. Adding a mode is a few lines in the `MODES` table in `jarvis.py`.

## Ideas for bigger versions

This is the small core of a much larger personal JARVIS. Things you could add: an offline voice (for example [Kokoro](https://github.com/thewh1teagle/kokoro-onnx)), offline speech recognition (for example [faster-whisper](https://github.com/SYSTRAN/faster-whisper)), camera hand-tracking ([MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)), or a chess mode with [Stockfish](https://stockfishchess.org/download/). None of these are included here, to keep the download small.

## License

MIT. See [LICENSE](LICENSE). JARVIS, ULTRON and VISION are names from Marvel; this is an unofficial fan project and isn't affiliated with Marvel or Disney.
