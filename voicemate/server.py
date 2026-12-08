"""The always-on voice server.

Loads Kokoro once, then listens on 127.0.0.1 for:
  POST /api/speak   {"text": "...", "voice": "af_heart"}  or  {"text": "...", "who": "aria"|"max"}
  POST /api/stop
  GET  /api/health, /api/voices
  GET/POST /api/config
  GET  /               the test page
A new /api/speak interrupts whatever is playing.
"""
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources

import numpy as np
import sounddevice as sd

from . import config

# First letter of a voice name -> espeak language code.
LANGS = {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi",
         "i": "it", "j": "ja", "p": "pt-br", "z": "cmn"}


def split_sentences(text: str) -> list[str]:
    """Short pieces so the first one can play while the rest are still being made."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?;:])\s+|\n+", text) if p.strip()]
    out = []
    for p in parts:
        while len(p) > 300:                     # very long sentence: cut at a comma
            cut = p.rfind(",", 0, 300)
            cut = cut if cut > 50 else 300
            out.append(p[:cut + 1].strip())
            p = p[cut + 1:].strip()
        if p:
            out.append(p)
    # Speed up the FIRST word: if the opening piece is long, start with its first clause.
    if out and len(out[0]) > 60:
        cut = out[0].find(",", 15, 120)
        if cut > 0:
            out[:1] = [out[0][:cut + 1], out[0][cut + 1:].strip()]
    return out


class Voice:
    def __init__(self, cfg: dict):
        from kokoro_onnx import Kokoro
        t0 = time.time()
        self.kokoro = Kokoro(str(config.model_path(cfg)), str(config.voices_path()))
        self.kokoro.create("Ready.", voice=cfg["aria"], lang="en-us")   # warm-up
        self.load_seconds = time.time() - t0
        self.synth_lock = threading.Lock()      # one synthesis at a time
        self.gen = 0                            # bumped on every new request / stop
        self.model = cfg["model"]
        self.last_latency = None                # seconds from request to first sound
        self.busy = ""                          # e.g. "downloading full model"

    def reload(self, model: str) -> None:
        """Switch model quality in the background; keeps speaking with the old one until ready."""
        def run():
            from kokoro_onnx import Kokoro
            from .cli import download
            try:
                self.busy = f"downloading {model} model"
                download(model)
                self.busy = f"loading {model} model"
                cfg = dict(config.load(), model=model)
                new = Kokoro(str(config.model_path(cfg)), str(config.voices_path()))
                with self.synth_lock:
                    self.kokoro, self.model = new, model
                config.save(cfg)
                self.busy = ""
            except Exception as e:              # report on the page, keep the old model
                self.busy = f"model switch failed: {e}"
        threading.Thread(target=run, daemon=True).start()

    def is_valid(self, spec: str) -> bool:
        try:
            self.parse(spec)
            return True
        except (ValueError, KeyError):
            return False

    def parse(self, spec: str) -> list[tuple[str, float]]:
        """'af_heart' or a blend 'af_heart:70+af_bella:30' -> [(name, weight 0..1), ...]."""
        names = set(self.voices())
        parts = []
        for item in str(spec).split("+"):
            name, _, w = item.strip().partition(":")
            if name not in names:
                raise KeyError(name)
            parts.append((name, float(w) if w else 100.0))
        total = sum(w for _, w in parts)
        if not parts or total <= 0:
            raise ValueError(spec)
        return [(n, w / total) for n, w in parts]

    def style(self, spec: str):
        """A voice name, or a weighted mix of voice styles for a blend."""
        parts = self.parse(spec)
        if len(parts) == 1:
            return parts[0][0]
        return sum(w * self.kokoro.get_voice_style(n) for n, w in parts).astype(np.float32)

    def voices(self) -> list[str]:
        return sorted(self.kokoro.get_voices())

    def stop(self) -> None:
        self.gen += 1
        sd.stop()

    def speak(self, text: str, voice: str, speed: float) -> None:
        self.stop()
        gen = self.gen
        self.t_request = time.time()
        threading.Thread(target=self._run, args=(text, voice, speed, gen), daemon=True).start()

    def _run(self, text, voice, speed, gen):
        lang = LANGS.get(voice[:1], "en-us")
        style = self.style(voice)
        ready: list = []
        done = threading.Event()

        def produce():
            with self.synth_lock:
                for piece in split_sentences(text):
                    if gen != self.gen:
                        break
                    t = time.time()
                    samples, rate = self.kokoro.create(piece, voice=style, speed=speed, lang=lang)
                    # A person pauses between sentences, a little longer after a question.
                    gap = 0.38 if piece.endswith("?") else 0.24 if piece[-1:] in ".!" else 0.12
                    samples = np.concatenate([samples, np.zeros(int(rate * gap), dtype=samples.dtype)])
                    ready.append((samples, rate))
                    if len(ready) == 1:
                        self.first_synth = round(time.time() - t, 2)
            done.set()

        threading.Thread(target=produce, daemon=True).start()
        played = 0
        while gen == self.gen:
            if played < len(ready):
                samples, rate = ready[played]
                if played == 0:
                    self.last_latency = round(time.time() - self.t_request, 2)
                played += 1
                sd.play(np.asarray(samples, dtype=np.float32), rate)
                sd.wait()
            elif done.is_set():
                break
            else:
                time.sleep(0.02)


def make_handler(voice: Voice, port: int):
    allowed_origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}", f"http://voicemate.localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass                                # the browser/client gave up; nothing to do

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}")

        def do_GET(self):
            if self.path == "/":
                page = resources.files("voicemate").joinpath("ui.html").read_bytes()
                return self._send(200, page, "text/html; charset=utf-8")
            if self.path == "/api/health":
                return self._send(200, {"ok": True, "load_seconds": round(voice.load_seconds, 1)})
            if self.path == "/api/voices":
                return self._send(200, voice.voices())
            if self.path == "/api/config":
                return self._send(200, config.load())
            if self.path == "/api/status":
                from . import autostart, claude
                return self._send(200, {
                    "model": voice.model, "busy": voice.busy,
                    "load_seconds": round(voice.load_seconds, 1), "last_latency": voice.last_latency,
                    "autostart": autostart.is_enabled(), "claude": claude.is_installed(),
                    "home": str(config.HOME)})
            self._send(404, {"error": "not found"})

        def do_POST(self):
            # A web page on another site must not be able to drive the voice.
            origin = self.headers.get("Origin")
            if origin and origin not in allowed_origins:
                return self._send(403, {"error": "forbidden origin"})
            try:
                body = self._body()
            except ValueError:
                return self._send(400, {"error": "bad json"})
            cfg = config.load()
            if self.path == "/api/speak":
                text = str(body.get("text", "")).strip()
                name = body.get("voice") or cfg.get(body.get("who", "aria"), cfg["aria"])
                if not voice.is_valid(name):
                    return self._send(400, {"error": f"unknown voice {name}"})
                if text:
                    voice.speak(text, name, float(body.get("speed", cfg["speed"])))
                return self._send(200, {"ok": True, "voice": name})
            if self.path == "/api/restart":
                self._send(200, {"ok": True})
                threading.Thread(target=_restart, daemon=True).start()
                return
            if self.path == "/api/stop":
                voice.stop()
                return self._send(200, {"ok": True})
            if self.path == "/api/config":
                for key in ("aria", "max"):
                    if key in body and not voice.is_valid(body[key]):
                        return self._send(400, {"error": f"unknown voice {body[key]}"})
                if "speed" in body:
                    body["speed"] = min(2.0, max(0.5, float(body["speed"])))
                cfg.update({k: v for k, v in body.items() if k in ("aria", "max", "speed")})
                config.save(cfg)
                return self._send(200, cfg)
            if self.path == "/api/settings":
                from . import autostart, claude
                from .cli import _shh_path
                try:
                    for key in ("aria", "max"):
                        if key in body and not voice.is_valid(body[key]):
                            return self._send(400, {"error": f"unknown voice {body[key]}"})
                    updates = {k: body[k] for k in ("aria", "max") if k in body}
                    if "speed" in body:
                        updates["speed"] = min(2.0, max(0.5, float(body["speed"])))
                    if updates:
                        config.save(dict(config.load(), **updates))
                    if "model" in body and body["model"] != voice.model:
                        if body["model"] not in config.MODEL_FILES:
                            return self._send(400, {"error": "model must be int8 or full"})
                        voice.reload(body["model"])
                    if "autostart" in body and bool(body["autostart"]) != autostart.is_enabled():
                        autostart.install(start_now=False) if body["autostart"] else autostart.uninstall(stop_now=False)
                    if "claude" in body and bool(body["claude"]) != claude.is_installed():
                        claude.install(_shh_path()) if body["claude"] else claude.uninstall()
                except Exception as e:
                    return self._send(500, {"error": str(e)})
                return self._send(200, {"ok": True})
            self._send(404, {"error": "not found"})

    return Handler


HTTPD = None


def _restart() -> None:
    """Replace this process with a fresh server (same PID on macOS/Linux, so auto-start keeps tracking it)."""
    import os
    import sys
    time.sleep(0.3)                             # let the HTTP reply go out
    sd.stop()
    HTTPD.socket.close()
    os.execv(sys.executable, [sys.executable, "-m", "voicemate", "serve"])


def serve() -> None:
    global HTTPD
    import errno
    import sys
    cfg = config.load()
    try:                                        # claim the port BEFORE loading the model
        httpd = ThreadingHTTPServer(("127.0.0.1", cfg["port"]), None)
    except OSError as e:
        if e.errno in (errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", -1)):
            print(f"voicemate: already running on port {cfg['port']}", flush=True)
            sys.exit(0)                         # clean exit: auto-start does not restart it
        raise
    voice = Voice(cfg)
    print(f"voicemate: model loaded in {voice.load_seconds:.1f}s, "
          f"listening on http://127.0.0.1:{cfg['port']}", flush=True)
    httpd.RequestHandlerClass = make_handler(voice, cfg["port"])
    HTTPD = httpd
    httpd.serve_forever()
