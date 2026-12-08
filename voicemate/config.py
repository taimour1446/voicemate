"""Where voicemate keeps its files, and its small JSON settings file."""
import json
import os
from pathlib import Path

HOME = Path(os.environ.get("VOICEMATE_HOME", Path.home() / ".voicemate"))
MODELS = HOME / "models"
CONFIG_FILE = HOME / "config.json"
LOG_FILE = HOME / "server.log"

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
MODEL_FILES = {"int8": "kokoro-v1.0.int8.onnx", "full": "kokoro-v1.0.onnx"}
VOICES_FILE = "voices-v1.0.bin"

DEFAULTS = {
    "aria": "af_heart",      # female voice
    "max": "am_michael",     # male voice
    "speed": 1.0,
    "port": 2468,             # easy to remember: http://localhost:2468
    "model": "full",         # full = 325 MB, measured 3x faster than int8 on an Intel Mac; int8 = 92 MB download
}


def load() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_FILE.exists():
        cfg.update(json.loads(CONFIG_FILE.read_text()))
    return cfg


def save(cfg: dict) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2) + "\n")


def model_path(cfg: dict) -> Path:
    return MODELS / MODEL_FILES[cfg["model"]]


def voices_path() -> Path:
    return MODELS / VOICES_FILE
