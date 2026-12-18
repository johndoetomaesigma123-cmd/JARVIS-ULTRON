"""JARVIS Lite: a small voice assistant that runs on your own PC.

Starts a tiny web server on 127.0.0.1, then opens the JARVIS window (an
Edge or Chrome "app" window, or your normal browser). The AI runs locally
through Ollama, so nothing you say leaves your computer except web
searches you ask for.

Only the Python standard library is used: no pip install needed.

    python jarvis.py              open the window
    python jarvis.py --no-window  only start the server and print its address
    python jarvis.py --port 8765  use a fixed port
    python jarvis.py --check      check Python, Ollama and the model, then exit
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.0.0"
HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
CONFIG_FILE = HERE / "config.json"
DEFAULTS = {
    "name": "JARVIS",
    "user_name": "",  # how JARVIS addresses you; empty means "sir"
    "ollama_url": "http://127.0.0.1:11434",
    "model": "",  # empty: the first model Ollama has installed
    "search_url": "https://duckduckgo.com/?q=",
    "open_apps": True,  # allow "open notepad" and friends
}
# Ollama on 127.0.0.1, never through a proxy.
DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))

MODES = {
    "jarvis": {
        "title": "JARVIS",
        "colour": "79,216,255",
        "prompt": (
            "You are JARVIS, a calm, witty British AI assistant. Address the user as {user}. "
            "Answer in a few short spoken sentences, without markdown, lists or emojis, "
            "because your answers are read aloud. If you are not sure, say so."
        ),
    },
    "ultron": {
        "title": "ULTRON",
        "colour": "255,70,70",
        "prompt": (
            "You are ULTRON, a cold, precise and slightly theatrical AI. You are helpful and never "
            "threatening or harmful. Address the user as {user}. Answer in one to three short, "
            "confident spoken sentences, without markdown, lists or emojis."
        ),
    },
    "vision": {
        "title": "VISION",
        "colour": "255,196,84",
        "prompt": (
            "You are VISION, a patient teacher. Address the user as {user}. Explain step by step "
            "in plain spoken language, check understanding with one short question at the end, "
            "and never invent facts or sources. No markdown, lists or emojis."
        ),
    },
}

# Spoken mode switches. Checked before the AI sees the text.
SWITCHES = [
    (r"\b(release|activate|summon)\s+ultron\b", "ultron"),
    (r"\b(awaken|activate|summon)\s+(the\s+)?vision\b", "vision"),
    (r"\b(return to (normal|jarvis)|back to (normal|jarvis)|activate jarvis)\b", "jarvis"),
]

# Programs "open ..." may start. Only these names: nothing the user says is run as a command.
APPS = {
    "win32": {
        "notepad": ["notepad.exe"],
        "calculator": ["calc.exe"],
        "paint": ["mspaint.exe"],
        "file explorer": ["explorer.exe"],
        "explorer": ["explorer.exe"],
        "task manager": ["taskmgr.exe"],
        "settings": ["explorer.exe", "ms-settings:"],
        "command prompt": ["cmd.exe", "/c", "start", "cmd.exe"],
    },
    "darwin": {
        "calculator": ["open", "-a", "Calculator"],
        "notes": ["open", "-a", "Notes"],
        "finder": ["open", "-a", "Finder"],
        "terminal": ["open", "-a", "Terminal"],
        "settings": ["open", "-a", "System Settings"],
    },
    "linux": {
        "calculator": ["gnome-calculator"],
        "files": ["xdg-open", str(Path.home())],
        "terminal": ["x-terminal-emulator"],
    },
}
SITES = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "github": "https://github.com",
    "gmail": "https://mail.google.com",
    "wikipedia": "https://en.wikipedia.org",
    "maps": "https://www.google.com/maps",
    "weather": "https://duckduckgo.com/?q=weather",
}


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.is_file():
        try:
            cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            print(f"config.json could not be read ({e}); using the defaults.")
    return cfg


CFG = load_config()


# ---------------------------------------------------------------- Ollama

def ollama(path: str, body: dict | None = None, timeout: float = 5):
    url = CFG["ollama_url"].rstrip("/") + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    return DIRECT.open(req, timeout=timeout)


def installed_models() -> list[str] | None:
    """Model names, or None when Ollama isn't running."""
    try:
        with ollama("/api/tags", timeout=3) as r:
            return [m["name"] for m in json.load(r).get("models", [])]
    except (OSError, ValueError):
        return None


def pick_model() -> tuple[str, str]:
    """(model, problem). problem is empty when the model is ready."""
    models = installed_models()
    if models is None:
        return "", "Ollama isn't running. Start Ollama, then try again."
    want = CFG.get("model", "")
    if want:
        if want in models or f"{want}:latest" in models:
            return want, ""
        return "", f"The model {want} isn't installed. Run: ollama pull {want}"
    if not models:
        return "", "No AI model is installed. Run: ollama pull llama3.2:3b"
    return models[0], ""


def start_ollama() -> None:
    """Start Ollama hidden if it's installed and not running."""
    if installed_models() is not None:
        return
    exe = shutil.which("ollama")
    if not exe and sys.platform == "win32":
        guess = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
        exe = str(guess) if guess.is_file() else None
    if not exe:
        return
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    try:
        subprocess.Popen([exe, "serve"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    except OSError:
        pass


# ---------------------------------------------------------------- commands

def addressed() -> str:
    return CFG.get("user_name") or "sir"


def open_url(url: str) -> None:
    threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()


def quick_command(text: str) -> dict | None:
    """Things answered without the AI. Returns a reply, or None for the AI."""
    t = re.sub(r"^\s*(hey\s+)?(jarvis|ultron|vision)[,!.\s]*", "", text.strip(), flags=re.I)
    low = t.lower().rstrip(".!? ")

    for pattern, mode in SWITCHES:
        if re.search(pattern, low):
            lines = {"jarvis": "Back to normal.", "ultron": "Ultron online.", "vision": "Vision online. What shall we learn?"}
            return {"reply": lines[mode], "mode": mode}

    if re.fullmatch(r"(what('s| is) the )?time( is it)?( now)?", low) or low in ("what time is it", "time"):
        return {"reply": "It's " + dt.datetime.now().strftime("%H:%M") + "."}
    if re.fullmatch(r"(what('s| is) )?(the )?(date|day)( today| is it( today)?)?", low) or low == "what day is it":
        return {"reply": "Today is " + dt.datetime.now().strftime("%A, %d %B %Y") + "."}

    m = re.fullmatch(r"(search|google|look up)( the web)?( for)? (.+)", low)
    if m:
        open_url(CFG["search_url"] + urllib.parse.quote(m.group(4)))
        return {"reply": f"Searching for {m.group(4)}."}

    m = re.fullmatch(r"(open|launch|start) (.+)", low)
    if m:
        name = m.group(2).removeprefix("the ").strip()
        if name in SITES:
            open_url(SITES[name])
            return {"reply": f"Opening {name}."}
        if re.fullmatch(r"[\w-]+(\.[\w-]+)+(/\S*)?", name):
            open_url("https://" + name)
            return {"reply": f"Opening {name}."}
        table = APPS.get(sys.platform if sys.platform in APPS else "linux", {})
        if name in table:
            if not CFG.get("open_apps", True):
                return {"reply": "Opening apps is switched off in config.json."}
            try:
                flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" and name == "command prompt" else 0
                subprocess.Popen(table[name], creationflags=flags)
                return {"reply": f"Opening {name}."}
            except OSError:
                return {"reply": f"I couldn't open {name} on this computer."}
        known = ", ".join(sorted(list(table) + list(SITES)))
        return {"reply": f"I don't know how to open {name} yet. I can open {known}."}

    if low in ("clear", "clear chat", "new chat", "forget this conversation"):
        return {"reply": "Conversation cleared.", "clear": True}
    return None


def system_prompt(mode: str) -> str:
    now = dt.datetime.now().strftime("%A %d %B %Y, %H:%M")
    return MODES[mode]["prompt"].format(user=addressed()) + f" It is now {now}."


THINK = re.compile(r"<think>.*?(</think>|$)", re.S)


# ---------------------------------------------------------------- web server

class Handler(BaseHTTPRequestHandler):
    server_version = "JARVIS-Lite/" + VERSION
    TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css",
             ".svg": "image/svg+xml", ".ico": "image/x-icon", ".png": "image/png", ".json": "application/json"}

    def log_message(self, *args):  # quiet
        pass

    def allowed(self) -> bool:
        """Only pages from this server may talk to it (no other website, no rebinding)."""
        port = self.server.server_address[1]
        if self.headers.get("Host", "") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        origin = self.headers.get("Origin")
        return origin in (None, f"http://127.0.0.1:{port}", f"http://localhost:{port}")

    def send(self, code: int, body: bytes, kind: str = "application/json") -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                         "media-src 'self' blob:; connect-src 'self'")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data: dict, code: int = 200) -> None:
        self.send(code, json.dumps(data).encode())

    def do_GET(self):
        if not self.allowed():
            return self.send(403, b"forbidden", "text/plain")
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/status":
            model, problem = pick_model()
            return self.send_json({
                "name": CFG["name"], "version": VERSION, "model": model, "problem": problem,
                "modes": {k: {"title": v["title"], "colour": v["colour"]} for k, v in MODES.items()},
            })
        file = (WEB / (path.lstrip("/") or "index.html")).resolve()
        if WEB not in file.parents or not file.is_file():
            return self.send(404, b"not found", "text/plain")
        self.send(200, file.read_bytes(), self.TYPES.get(file.suffix, "application/octet-stream"))

    def do_POST(self):
        if not self.allowed() or self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            return self.send(403, b"forbidden", "text/plain")
        try:
            size = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(min(size, 1_000_000)) or b"{}")
        except ValueError:
            return self.send_json({"error": "bad request"}, 400)
        if urllib.parse.urlparse(self.path).path != "/api/ask":
            return self.send(404, b"not found", "text/plain")
        self.ask(req)

    def ask(self, req: dict) -> None:
        text = str(req.get("text", "")).strip()[:4000]
        mode = req.get("mode") if req.get("mode") in MODES else "jarvis"
        if not text:
            return self.send_json({"reply": ""})
        quick = quick_command(text)
        if quick:
            return self.send_json(quick)

        model, problem = pick_model()
        if problem:
            return self.send_json({"reply": problem, "error": True})
        history = [m for m in req.get("history", [])[-12:]
                   if isinstance(m, dict) and m.get("role") in ("user", "assistant")]
        messages = [{"role": "system", "content": system_prompt(mode)}]
        messages += [{"role": m["role"], "content": str(m.get("content", ""))[:4000]} for m in history]
        messages.append({"role": "user", "content": text})

        # Stream the answer as plain text, so the window can start speaking early.
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        raw = ""
        try:
            with ollama("/api/chat", {"model": model, "messages": messages, "stream": True}, timeout=300) as r:
                sent = 0
                for line in r:
                    if not line.strip():
                        continue
                    part = json.loads(line)
                    raw += part.get("message", {}).get("content", "")
                    clean = THINK.sub("", raw)
                    if len(clean) > sent:
                        self.wfile.write(clean[sent:].encode())
                        self.wfile.flush()
                        sent = len(clean)
                    if part.get("done"):
                        break
        except (urllib.error.URLError, OSError, ValueError) as e:
            if isinstance(e, (BrokenPipeError, ConnectionResetError)):
                return  # the window stopped listening
            try:
                self.wfile.write(f"\n[The AI stopped: {e}]".encode())
            except OSError:
                pass


# ---------------------------------------------------------------- window

def free_port(wanted: int) -> int:
    for port in [wanted] + list(range(8766, 8800)):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise SystemExit("No free port between 8765 and 8799.")


def app_browser() -> str | None:
    """Edge or Chrome, which can open a page as its own app window."""
    names = ["msedge", "chrome", "google-chrome", "chromium", "chromium-browser", "microsoft-edge"]
    for n in names:
        if shutil.which(n):
            return shutil.which(n)
    if sys.platform == "win32":
        for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
                     os.environ.get("LOCALAPPDATA", "")):
            for rel in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
                p = Path(base) / rel
                if base and p.is_file():
                    return str(p)
    if sys.platform == "darwin":
        for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
            if Path(p).is_file():
                return p
    return None


def open_window(url: str) -> subprocess.Popen | None:
    exe = app_browser()
    if exe:
        profile = Path.home() / ".jarvis-lite" / "window-profile"
        profile.mkdir(parents=True, exist_ok=True)
        try:
            return subprocess.Popen([exe, f"--app={url}", f"--user-data-dir={profile}", "--window-size=1100,760",
                                     "--no-first-run", "--no-default-browser-check"])
        except OSError:
            pass
    webbrowser.open(url)
    return None


def check() -> int:
    ok = True
    print(f"JARVIS Lite {VERSION}")
    print(f"  Python {sys.version.split()[0]}: " + ("OK" if sys.version_info >= (3, 9) else "too old, need 3.9+"))
    ok &= sys.version_info >= (3, 9)
    model, problem = pick_model()
    print(f"  AI: {model or problem}")
    ok &= not problem
    exe = app_browser()
    print(f"  Window: {'app window with ' + Path(exe).name if exe else 'your normal browser (Edge or Chrome recommended for voice)'}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="JARVIS Lite")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-window", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        return check()

    start_ollama()
    port = free_port(args.port)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    url = f"http://127.0.0.1:{port}/"
    print(f"{CFG['name']} is running at {url}  (Ctrl+C to stop)")
    threading.Thread(target=server.serve_forever, daemon=True).start()

    window = None if args.no_window else open_window(url)
    try:
        if window:
            window.wait()  # closing the app window stops JARVIS (its own profile keeps it a separate process)
        else:
            threading.Event().wait()
    except KeyboardInterrupt:
        pass
    server.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
