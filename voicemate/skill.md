---
name: speak-summary
description: Read a short spoken summary aloud. Use whenever the user addresses "Aria" or "Max" by name (e.g. "hey Aria, summarise that", "Max, tell me what happened", "aria explain this"). Aria = female voice, Max = male voice, both from the local voicemate server.
---

# Speak a summary aloud

The user wants to LISTEN instead of read. When they call **Aria** or **Max**:

1. Work out what to speak:
   - No specific ask ("hey Max", "Aria, summary") → summarise YOUR LAST reply.
   - A specific ask ("Aria, explain the PR", "ask Sam how they are") → answer or say that, as speech.
2. Write it for the ear, not the eye:
   - Plain spoken English, 3-6 short sentences (about 20-40 seconds). Lead with the one thing that matters.
   - No markdown, tables, bullets, code, file paths, URLs, IDs, or emoji. Say numbers the way a person would ("about three times", "two minutes").
3. Speak it with ONE Bash call, text on stdin via a quoted heredoc:
   - Aria → `aria-say <<'EOF'` … `EOF`
   - Max → `max-say <<'EOF'` … `EOF`
   Both return immediately and play in the background.
4. In the chat, show the same text in a few lines. Nothing else.

"stop", "quiet", "shh" to either → run `shh`. Every new user message already stops speech (UserPromptSubmit hook).
Voices: `voicemate voices`, `voicemate set aria af_bella`, test page `voicemate ui`.
