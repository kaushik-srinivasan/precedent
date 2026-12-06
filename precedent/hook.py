"""Prompt hook: put team precedent in front of the agent automatically.

A coding tool with a prompt hook (a ``UserPromptSubmit`` event) runs it before the model
sees a prompt and adds whatever the hook prints to the context. This hook asks Precedent
for a brief and prints it, so the agent follows team decisions without being
told to look them up. When a decision this agent was briefed with has since
been reversed, the recall notice comes first, on every prompt (also on one
that gets no brief, such as "continue"), until the recall is acknowledged.
It never blocks a prompt: on any failure it prints
nothing and exits 0.

Set ``PRECEDENT_HOOK_LOG`` to a file to keep the hook's own log: one JSON line per
prompt (time, agent, the tool's session id, whether a brief and a recall notice were
printed, the decision ids in what was printed, or the error).

hook configuration (JSON):
    {"hooks": {"UserPromptSubmit": [{"hooks": [
        {"type": "command", "command": "precedent-hook"}]}]}}

A tool with no prompt hook and no MCP client (Aider) can still load a file by itself at
every message. For such a tool the same command writes what it would have printed into
that file instead (``--file``), and the tool's own configuration names the file (Aider:
``read:`` in ``.aider.conf.yml``). Something has to start the command before each prompt;
the tool does not. ``--prompt-file`` gives the prompt, ``--notice-only`` asks for the recall
notice alone (no brief, so no Meko search and no conversation turn).

    python -m precedent.hook --agent aider:repo --file PRECEDENT.md --prompt-file ticket.md
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

CODE_WORDS = re.compile(
    r"(?i)\b(add|implement|create|build|write|fix|refactor|change|update|endpoint|handler|"
    r"function|module|test|migrat|api|review|bug|feature)\w*")
NOTICE_HEADING = "## Recall notice"


def wants_brief(prompt: str) -> bool:
    """Only coding-shaped prompts are worth a context search."""
    prompt = prompt.strip()
    if len(prompt) < 25 or prompt.startswith("/"):
        return False
    return bool(CODE_WORDS.search(prompt))


def run(payload: dict, precedent) -> str:
    prompt = str(payload.get("prompt") or "")
    try:
        notice = precedent.recall_notice(precedent.agent_id)
    except Exception:  # a failed lookup must not cost the agent its brief
        notice = None
    out = ""
    if wants_brief(prompt):
        try:
            brief = precedent.brief(prompt, title=f"hook: {prompt[:60]}")
            if brief.decision_ids:
                out = (brief.text + f"\n(Precedent brief from the team's Meko datapack: "
                                    f"{brief.tokens} tokens, match {brief.match_quality}.)\n")
        except Exception:
            if not notice:
                raise
            # the notice comes from the ledger alone: deliver it even when the brief fails
    if notice and not out.startswith(NOTICE_HEADING):   # brief() already puts it first
        precedent.recall_delivered(precedent.agent_id)
        out = f"{NOTICE_HEADING}\n\n{notice}\n" + (f"\n{out}" if out else "")
    return out


FILE_HEAD = ("# Team decisions (Precedent)\n\nThis file is written by `python -m precedent.hook "
             "--file` and replaced each time that command runs. Do not edit it.\n\n")
FILE_EMPTY = "Precedent returned nothing for this prompt.\n"


def file_text(out: str) -> str:
    """The whole text of the file a tool loads by itself: a fixed head, then exactly what
    the hook would have printed (or one line saying there was nothing)."""
    return FILE_HEAD + (out or FILE_EMPTY)


def refresh_file(path: str | os.PathLike, prompt: str, precedent,
                 notice_only: bool = False) -> str:
    """Write what the hook prints for ``prompt`` into ``path`` (replacing the file) and
    return it. ``notice_only``: the recall notice alone, which comes from the ledger, so
    nothing is searched and no Meko conversation turn is used."""
    out = run({"prompt": "" if notice_only else prompt}, precedent)
    tmp = f"{os.fspath(path)}.tmp"
    os.makedirs(os.path.dirname(os.path.abspath(tmp)), exist_ok=True)
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(file_text(out))
    os.replace(tmp, path)
    return out


def log_line(path: str | None, record: dict) -> None:
    """Append one JSON line to a log file; a log that cannot be written is skipped."""
    if not path:
        return
    try:
        import time

        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": round(time.time(), 3), **record}) + "\n")
    except OSError:
        pass


def save_raw_hits(precedent, agent: str | None) -> dict:
    """With ``PRECEDENT_RAW_HITS_DIR`` set: write what Meko returned for the last brief (every
    bucket as returned, the ranking, the decisions kept, which path resolved each superseded
    hit) to one JSON file there, and return a short summary for the hook's log. Without the
    variable, or when no brief was made, nothing is written. Never raises."""
    folder, hits = os.environ.get("PRECEDENT_RAW_HITS_DIR"), getattr(precedent, "last_hits", None)
    if not folder or not hits:
        return {}
    try:
        import time

        os.makedirs(folder, exist_ok=True)
        name = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(agent or "agent")) + f"-{time.time_ns()}.json"
        path = os.path.join(os.path.abspath(folder), name)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump({"agent": agent, "ts": round(time.time(), 3), **hits}, fh, indent=1,
                      default=str)
        return {"file": path, "match_quality": hits.get("match_quality"),
                "hits_per_bucket": {k: len(v) for k, v in (hits.get("buckets") or {}).items()
                                    if isinstance(v, list)},
                "memory_candidates": hits.get("memory_candidates"),
                "memory_echoes": hits.get("memory_echoes"),
                "ranked_decisions": [d for d, _w in hits.get("ranked") or []]}
    except Exception:
        return {}


def describe(out: str) -> dict:
    """What a hook or tool result carries: a brief, a recall notice, which decisions."""
    notice = out.split("## Team precedent", 1)[0] if NOTICE_HEADING in out else ""
    return {"printed_chars": len(out), "brief": "## Team precedent" in out,
            "notice": bool(notice),
            "notice_reversals": re.findall(r"(?m)^([A-Z]{1,5}\d{2,4}) \(.*\) was reversed by "
                                           r"([A-Z]{1,5}\d{2,4})", notice),
            "brief_decisions": re.findall(r"(?m)^- \*\*([A-Z]{1,5}\d{2,4})\b",
                                          out.split("## Team precedent", 1)[-1]
                                          if "## Team precedent" in out else "")}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--agent", default=os.environ.get("PRECEDENT_AGENT_ID"))
    ap.add_argument("--file", help="write the output into this file (for a tool that loads a "
                                   "file by itself) instead of printing it")
    ap.add_argument("--prompt-file", help="with --file: the prompt, read from this file "
                                          "instead of the hook's JSON on standard input")
    ap.add_argument("--notice-only", action="store_true",
                    help="with --file: the recall notice alone, no brief")
    args = ap.parse_args(argv)
    log, payload = os.environ.get("PRECEDENT_HOOK_LOG"), {}
    if args.file:
        return write_file(args, log)
    try:
        payload = json.loads(sys.stdin.read() or "{}")
        if not args.agent:
            repo = os.path.basename(str(payload.get("cwd") or os.getcwd()).rstrip("/\\"))
            args.agent = f"agent:{repo}"
        from .cli import build, save_offline

        p = build(args)
        out = run(payload, p)
        save_offline(p)
        if out:
            sys.stdout.write(out)
        log_line(log, {"event": payload.get("hook_event_name") or "UserPromptSubmit",
                       "agent": args.agent, "session_id": payload.get("session_id"),
                       "prompt_head": str(payload.get("prompt") or "")[:80], **describe(out),
                       "supersession_paths": getattr(p, "last_resolution", []),
                       "raw_hits": save_raw_hits(p, args.agent)})
    except Exception as e:  # a hook must never get in the user's way
        sys.stderr.write(f"precedent-hook: {e}\n")
        log_line(log, {"event": "error", "agent": args.agent,
                       "session_id": payload.get("session_id") if isinstance(payload, dict)
                       else None, "error": str(e)[:300]})
    return 0


def write_file(args, log: str | None) -> int:
    """``--file``: unlike the hook, a failure here is reported (exit 1) and the file is left
    as it was, because whoever started the command must know the tool will load an old file."""
    prompt = ""
    try:
        if not args.agent:
            raise ValueError("--file needs --agent (or PRECEDENT_AGENT_ID)")
        if args.prompt_file and not args.notice_only:
            with open(args.prompt_file, encoding="utf-8") as fh:
                prompt = fh.read()
        from .cli import build, save_offline

        p = build(args)
        out = refresh_file(args.file, prompt, p, args.notice_only)
        save_offline(p)
        log_line(log, {"event": "file", "agent": args.agent, "file": os.path.abspath(args.file),
                       "notice_only": bool(args.notice_only), "prompt_head": prompt[:80],
                       **describe(out),
                       "supersession_paths": getattr(p, "last_resolution", []),
                       "raw_hits": save_raw_hits(p, args.agent)})
        return 0
    except Exception as e:
        sys.stderr.write(f"precedent-hook: {e}\n")
        log_line(log, {"event": "error", "agent": args.agent, "file": args.file,
                       "error": str(e)[:300]})
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
