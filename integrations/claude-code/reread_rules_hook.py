"""A prompt hook that re-reads the rules file. No Meko, no Precedent: the control of Experiment 6.

Claude Code runs it before every prompt (`UserPromptSubmit` in `.claude/settings.json`) and adds
what it prints to the context. `REREAD_RULES_FILE` names the file (default `CLAUDE.md` in the
project folder); `REREAD_RULES_LOG` keeps one JSON line per prompt. It never blocks a prompt.
"""
import hashlib, json, os, sys, time

try:
    payload = json.loads(sys.stdin.read() or "{}")
    cwd = str(payload.get("cwd") or os.getcwd())
    path = os.path.join(cwd, os.environ.get("REREAD_RULES_FILE") or "CLAUDE.md")
    text = open(path, encoding="utf-8").read()
    sys.stdout.buffer.write(("## Team rules file, re-read for this prompt\n\n" + text).encode("utf-8"))
    if os.environ.get("REREAD_RULES_LOG"):
        with open(os.environ["REREAD_RULES_LOG"], "a", encoding="utf-8") as log:
            log.write(json.dumps({"ts": round(time.time(), 3), "cwd": cwd, "file": path,
                                  "session_id": payload.get("session_id"), "chars": len(text),
                                  "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}) + "\n")
except Exception as e:  # a hook must never get in the user's way
    sys.stderr.write(f"reread-rules-hook: {e}\n")
