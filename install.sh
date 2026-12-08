#!/usr/bin/env bash
# voicemate installer for macOS and Linux. Run from the voicemate folder:  ./install.sh
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
APP="$HOME/.voicemate/app"; BIN="$HOME/.local/bin"

PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(not (3,10) <= sys.version_info[:2] <= (3,13))'; then PY="$c"; break; fi
done
[ -n "$PY" ] || { echo "Need Python 3.10-3.13. Install it from https://www.python.org/downloads/ and re-run."; exit 1; }

if [ "$(uname)" = "Linux" ] && ! ldconfig -p 2>/dev/null | grep -q libportaudio; then
  echo "Linux needs the PortAudio library for sound. Install it first, e.g.:"
  echo "  sudo apt install libportaudio2      (Debian/Ubuntu)"
  echo "  sudo dnf install portaudio          (Fedora)"
  exit 1
fi

echo "Installing voicemate with $($PY --version) ..."
"$PY" -m venv "$APP"
"$APP/bin/pip" install -q --upgrade pip
"$APP/bin/pip" install -q "$SRC"

mkdir -p "$BIN"
for cmd in voicemate aria-say max-say shh; do ln -sf "$APP/bin/$cmd" "$BIN/$cmd"; done
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Add $BIN to your PATH (e.g. in ~/.zshrc or ~/.bashrc):  export PATH=\"$BIN:\$PATH\"";; esac

"$APP/bin/voicemate" setup "$@"
