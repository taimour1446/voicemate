"""Start the voice server at login: macOS LaunchAgent, Linux systemd user unit, Windows Startup folder."""
import os
import platform
import subprocess
import sys
from pathlib import Path

from . import config

LABEL = "ai.voicemate.server"
SYSTEM = platform.system()


def _python() -> str:
    exe = Path(sys.executable)
    if SYSTEM == "Windows":                       # no console window at login
        quiet = exe.with_name("pythonw.exe")
        if quiet.exists():
            return str(quiet)
    return str(exe)


def _mac_plist() -> Path:
    return Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"


def _linux_unit() -> Path:
    return Path.home() / ".config/systemd/user/voicemate.service"


def _win_startup() -> Path:
    return (Path(os.environ.get("APPDATA", Path.home())) /
            "Microsoft/Windows/Start Menu/Programs/Startup/voicemate.vbs")


def _mac_stop(uid: int) -> None:
    """bootout returns before the job is gone; bootstrap fails (error 5) until it is."""
    import time
    subprocess.run(["launchctl", "bootout", f"gui/{uid}/{LABEL}"], capture_output=True)
    for _ in range(50):
        if subprocess.run(["launchctl", "print", f"gui/{uid}/{LABEL}"], capture_output=True).returncode:
            return
        time.sleep(0.2)


def is_enabled() -> bool:
    return {"Darwin": _mac_plist, "Linux": _linux_unit, "Windows": _win_startup}.get(SYSTEM, lambda: Path("/nonexistent"))().exists()


def install(start_now: bool = True) -> str:
    py = _python()
    if SYSTEM == "Darwin":
        p = _mac_plist()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>{LABEL}</string>
  <key>ProgramArguments</key><array><string>{py}</string><string>-m</string><string>voicemate</string><string>serve</string></array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardOutPath</key><string>{config.LOG_FILE}</string>
  <key>StandardErrorPath</key><string>{config.LOG_FILE}</string>
</dict></plist>
""")
        uid = os.getuid()
        if start_now:
            _mac_stop(uid)
            subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(p)], check=True)
        return f"LaunchAgent {p}"
    if SYSTEM == "Linux":
        u = _linux_unit()
        u.parent.mkdir(parents=True, exist_ok=True)
        u.write_text(f"""[Unit]
Description=voicemate text-to-speech server

[Service]
ExecStart={py} -m voicemate serve
Restart=on-failure

[Install]
WantedBy=default.target
""")
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "--user", "enable", *(["--now"] if start_now else []), "voicemate.service"], check=True)
        return f"systemd user service {u}"
    if SYSTEM == "Windows":
        s = _win_startup()
        s.parent.mkdir(parents=True, exist_ok=True)
        s.write_text(f'CreateObject("WScript.Shell").Run """{py}"" -m voicemate serve", 0, False\n')
        if start_now:
            flags = 0x00000008 | 0x00000200   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
            subprocess.Popen([py, "-m", "voicemate", "serve"], creationflags=flags, close_fds=True)
        return f"Startup script {s}"
    raise RuntimeError(f"auto-start not supported on {SYSTEM}")


def uninstall(stop_now: bool = True) -> None:
    """Turn off start-at-login. stop_now=False keeps the running server alive (used from the server itself)."""
    if SYSTEM == "Darwin":
        if stop_now:
            _mac_stop(os.getuid())
        _mac_plist().unlink(missing_ok=True)
    elif SYSTEM == "Linux":
        subprocess.run(["systemctl", "--user", "disable", *(["--now"] if stop_now else []), "voicemate.service"], capture_output=True)
        _linux_unit().unlink(missing_ok=True)
    elif SYSTEM == "Windows":
        _win_startup().unlink(missing_ok=True)
