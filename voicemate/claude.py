"""Hook Aria and Max into Claude Code: a global skill, a short rule in ~/.claude/CLAUDE.md,
and a hook that stops speech whenever the user sends a new message."""
import json
import shutil
from importlib import resources
from pathlib import Path

CLAUDE = Path.home() / ".claude"
SKILL = CLAUDE / "skills" / "speak-summary" / "SKILL.md"
RULES = CLAUDE / "CLAUDE.md"
SETTINGS = CLAUDE / "settings.json"
BEGIN, END = "<!-- voicemate:begin -->", "<!-- voicemate:end -->"


def _strip_block(text: str) -> str:
    if BEGIN in text and END in text:
        head, _, rest = text.partition(BEGIN)
        _, _, tail = rest.partition(END)
        return head.rstrip() + "\n" + tail.lstrip("\n")
    return text


def is_installed() -> bool:
    return SKILL.exists()


def install(shh_path: str) -> list[str]:
    done = []
    SKILL.parent.mkdir(parents=True, exist_ok=True)
    SKILL.write_text(resources.files("voicemate").joinpath("skill.md").read_text())
    done.append(f"skill {SKILL}")

    snippet = resources.files("voicemate").joinpath("claude_snippet.md").read_text().strip()
    old = RULES.read_text() if RULES.exists() else ""
    RULES.write_text(_strip_block(old).rstrip() + f"\n\n{BEGIN}\n{snippet}\n{END}\n")
    done.append(f"rule in {RULES}")

    settings = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
    if SETTINGS.exists():
        shutil.copy(SETTINGS, SETTINGS.with_suffix(".json.bak-voicemate"))
    hooks = settings.setdefault("hooks", {}).setdefault("UserPromptSubmit", [])
    if not any("shh" in h.get("command", "") for e in hooks for h in e.get("hooks", [])):
        hooks.append({"hooks": [{"type": "command", "command": shh_path, "timeout": 5}]})
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(settings, indent=2) + "\n")
    done.append(f"stop-on-new-message hook in {SETTINGS}")
    return done


def uninstall() -> None:
    if SKILL.exists():
        shutil.rmtree(SKILL.parent)
    if RULES.exists():
        RULES.write_text(_strip_block(RULES.read_text()))
    if SETTINGS.exists():
        settings = json.loads(SETTINGS.read_text())
        entries = settings.get("hooks", {}).get("UserPromptSubmit", [])
        keep = [e for e in entries if not any("shh" in h.get("command", "") for h in e.get("hooks", []))]
        if keep:
            settings["hooks"]["UserPromptSubmit"] = keep
        else:
            settings.get("hooks", {}).pop("UserPromptSubmit", None)
        SETTINGS.write_text(json.dumps(settings, indent=2) + "\n")
