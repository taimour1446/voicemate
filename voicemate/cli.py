"""voicemate command line.

  voicemate setup        download the voice model, start at login, hook into Claude Code
  voicemate ui           open the test page in the browser
  voicemate say TEXT     speak (--who aria|max, or --voice af_bella)
  voicemate stop         stop speaking            (same as: shh)
  voicemate voices       list voices
  voicemate set aria af_bella | set max am_adam | set speed 1.1
  voicemate status       is the server running?
  voicemate restart      restart the server (only needed after changing the port by hand)
  voicemate serve        run the server in the foreground
  voicemate uninstall    remove auto-start, Claude hookup and downloaded model

  aria-say TEXT / max-say TEXT   (text can also come on stdin)
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from . import config


def _url(path: str) -> str:
    return f"http://127.0.0.1:{config.load()['port']}{path}"


def _call(path: str, body: dict | None = None, timeout: float = 5):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(_url(path), data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def _running() -> bool:
    try:
        return _call("/api/health", timeout=1)["ok"]
    except (urllib.error.URLError, OSError, ValueError):
        return False


def _ensure_server(wait: float = 60) -> None:
    """Start the server in the background if it is not up (auto-start covers the normal case)."""
    from . import autostart
    if _running():
        return
    if autostart.is_enabled():                  # auto-start may be booting it right now
        end = time.time() + 20
        while time.time() < end:
            if _running():
                return
            time.sleep(0.3)
    if not config.voices_path().exists():
        sys.exit("voicemate: voice model not downloaded yet. Run: voicemate setup")
    config.HOME.mkdir(parents=True, exist_ok=True)
    log = open(config.LOG_FILE, "a")
    kw = {"creationflags": 0x00000008 | 0x00000200} if sys.platform == "win32" else {"start_new_session": True}
    subprocess.Popen([sys.executable, "-m", "voicemate", "serve"], stdout=log, stderr=log,
                     stdin=subprocess.DEVNULL, close_fds=True, **kw)
    end = time.time() + wait
    while time.time() < end:
        if _running():
            return
        time.sleep(0.3)
    sys.exit(f"voicemate: server did not start, see {config.LOG_FILE}")


def _text(words: list[str]) -> str:
    if words:
        return " ".join(words)
    return "" if sys.stdin.isatty() else sys.stdin.read()


def speak(text: str, who: str | None = None, voice: str | None = None) -> None:
    text = text.strip()
    if not text:
        return
    _ensure_server()
    r = _call("/api/speak", {"text": text, "who": who or "aria", "voice": voice})
    print(f"{(who or r['voice']).capitalize()} is speaking. Stop with: shh")


def download(model: str) -> None:
    config.MODELS.mkdir(parents=True, exist_ok=True)
    for name in (config.MODEL_FILES[model], config.VOICES_FILE):
        dest = config.MODELS / name
        if dest.exists() and dest.stat().st_size > 0:
            continue
        print(f"downloading {name} ...", flush=True)
        tmp = dest.with_suffix(".part")
        with urllib.request.urlopen(config.MODEL_URL + name) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        tmp.rename(dest)


def _shh_path() -> str:
    found = shutil.which("shh")
    if found:
        return found
    exe = Path(sys.executable).parent / ("shh.exe" if sys.platform == "win32" else "shh")
    return str(exe)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="voicemate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--model", choices=["int8", "full"], default=None)
    s.add_argument("--no-autostart", action="store_true")
    s.add_argument("--no-claude", action="store_true")
    sub.add_parser("serve")
    sub.add_parser("ui")
    p = sub.add_parser("say")
    p.add_argument("words", nargs="*")
    p.add_argument("--who", choices=["aria", "max"])
    p.add_argument("--voice")
    sub.add_parser("stop")
    sub.add_parser("voices")
    st = sub.add_parser("set")
    st.add_argument("key", choices=["aria", "max", "speed"])
    st.add_argument("value")
    sub.add_parser("status")
    sub.add_parser("restart")
    sub.add_parser("uninstall")
    a = ap.parse_args(argv)

    if a.cmd == "serve":
        from .server import serve
        serve()
    elif a.cmd == "setup":
        cfg = config.load()
        if a.model:
            cfg["model"] = a.model
        config.save(cfg)
        download(cfg["model"])
        if not a.no_autostart:
            from . import autostart
            print("auto-start:", autostart.install())
        if not a.no_claude:
            from . import claude
            for line in claude.install(_shh_path()):
                print("claude:", line)
        _ensure_server()
        speak("Hi, I am Aria. Setup is complete.", who="aria")
        print(f"\nDone. Settings page: http://localhost:{config.load()['port']}  (or run: voicemate ui)")
    elif a.cmd == "ui":
        _ensure_server()
        page = f"http://localhost:{config.load()['port']}"
        webbrowser.open(page)
        print(page)
    elif a.cmd == "say":
        speak(_text(a.words), who=a.who, voice=a.voice)
    elif a.cmd == "stop":
        shh()
    elif a.cmd == "voices":
        _ensure_server()
        cfg = config.load()
        for v in _call("/api/voices"):
            tag = " <- Aria" if v == cfg["aria"] else " <- Max" if v == cfg["max"] else ""
            print(v + tag)
    elif a.cmd == "set":
        _ensure_server()
        value = float(a.value) if a.key == "speed" else a.value
        print(_call("/api/config", {a.key: value}))
    elif a.cmd == "restart":
        if _running():
            try:
                _call("/api/restart", {})
            except (urllib.error.URLError, OSError):
                pass
            time.sleep(1)
        _ensure_server()
        print(f"restarted: http://localhost:{config.load()['port']}")
    elif a.cmd == "status":
        print("running" if _running() else "not running", "|", config.load(), "|", config.HOME)
    elif a.cmd == "uninstall":
        from . import autostart, claude
        shh()
        autostart.uninstall()
        claude.uninstall()
        bin_dir = Path.home() / ".local" / "bin"
        for cmd in ("voicemate", "aria-say", "max-say", "shh"):
            link = bin_dir / cmd
            if link.is_symlink() and str(config.HOME) in str(link.resolve()):
                link.unlink()
        shutil.rmtree(config.HOME, ignore_errors=True)
        print("Removed auto-start, Claude hookup and", config.HOME,
              "\nOn Windows, also remove %USERPROFILE%\\.voicemate\\app\\Scripts from your user PATH.")


def aria_say() -> None:
    speak(_text(sys.argv[1:]), who="aria")


def max_say() -> None:
    speak(_text(sys.argv[1:]), who="max")


def shh() -> None:
    try:
        _call("/api/stop", {}, timeout=2)
    except (urllib.error.URLError, OSError):
        pass
