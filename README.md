# voicemate

Two local voices, **Aria** (female) and **Max** (male), that read text aloud on your own computer.
No cloud, no account: it uses the open [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) voice model
(54 voices, 9 languages) through `kokoro-onnx`.

- A small background server keeps the voice model loaded, so speech starts in about 2–3 seconds.
- A settings page in your browser lets you try every voice and choose Aria's and Max's.
- Optional Claude Code hookup: say **"hey Aria, summary"** or **"Max, what happened?"** and Claude
  reads you a short spoken summary instead of making you read.

Works on **macOS, Windows and Linux** with Python 3.10–3.13.

## Install

1. Install Python 3.10–3.13 if you don't have it: <https://www.python.org/downloads/>
   (Windows: tick **"Add python.exe to PATH"**.)
2. Get this folder: `git clone https://github.com/taimour1446/voicemate.git && cd voicemate`
   (or **Code → Download ZIP** on GitHub and unzip it).
3. Run the installer from inside the folder:

| System | Command |
|---|---|
| macOS / Linux | `./install.sh` |
| Windows (PowerShell) | `powershell -ExecutionPolicy Bypass -File .\install.ps1` |

Linux also needs the sound library first: `sudo apt install libportaudio2` (Debian/Ubuntu) or
`sudo dnf install portaudio` (Fedora).

The installer downloads the voice model (about 350 MB), starts the server at login, hooks into
Claude Code if it is installed, and says "Setup is complete" out loud. Then it prints the settings
page address: **<http://localhost:2468>**.

Installer options (passed through to `voicemate setup`):
`--no-autostart`, `--no-claude`, `--model int8` (92 MB download; slower on most computers).

## Use

| Command | What it does |
|---|---|
| `voicemate ui` | Open the settings page |
| `aria-say "Hello there"` | Speak with Aria (text can also come on stdin) |
| `max-say "Hello there"` | Speak with Max |
| `shh` | Stop speaking |
| `voicemate voices` | List all voices |
| `voicemate set aria af_bella` | Choose Aria's voice (`set max am_adam`, `set speed 1.1`) |
| `voicemate status` | Is the server running? |
| `voicemate restart` | Restart the server (also a button on the settings page) |
| `voicemate uninstall` | Remove auto-start, Claude hookup and downloaded files |

### Settings page

Type text, pick a voice, press **Play**. **Use for Aria / Use for Max** saves that voice.
Under **Settings**, choose the voice model, start-at-login and the Claude Code hookup, then press
**Apply settings**.

### With Claude Code

Setup adds three things under `~/.claude/`: a `speak-summary` skill, a short rule in `CLAUDE.md`
(between `voicemate:begin/end` markers), and a hook in `settings.json` that stops the voice whenever
you send a new message. `voicemate uninstall` removes all three.

## Files

Everything lives in `~/.voicemate/` (Windows: `%USERPROFILE%\.voicemate\`): the program, the
model, `config.json` and `server.log`. The server only listens on `127.0.0.1` and refuses requests
from other websites.

## Troubleshooting

- **No sound / "server did not start"**: read `~/.voicemate/server.log`.
- **Commands not found**: open a new terminal. On macOS/Linux make sure `~/.local/bin` is on your PATH.
- **Port 2468 already used**: set `"port"` in `~/.voicemate/config.json`, then restart the server
  (log out and in, or `voicemate serve`).

## License

MIT. The Kokoro model is Apache-2.0.
