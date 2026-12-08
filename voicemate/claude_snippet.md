# 🔊 Voice: "Aria" and "Max" (voicemate)
When the user addresses **Aria** or **Max** by name ("hey Aria, summary", "Max, what happened?"), speak — no need to load anything first:
1. No ask beyond the name → summarise YOUR LAST reply; a specific ask → answer or say it as speech.
2. Write for the ear: 3-6 short plain sentences, lead with what matters. No markdown, tables, code, paths, URLs, IDs, emoji.
3. ONE Bash call, text on stdin via a quoted heredoc: Aria → `aria-say <<'EOF'` (female); Max → `max-say <<'EOF'` (male). Both return at once and play in the background.
4. Show the same text in chat in a few lines. Nothing else.
"stop" / "quiet" / "shh" → run `shh`. Every new user message already stops speech. Full notes: `Skill(speak-summary)`.
