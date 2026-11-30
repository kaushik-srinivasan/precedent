"""A model's second opinion on what the regular-expression checks flagged.

A check written from a decision's text cannot know the decision's exceptions.
``precedent review --judge gemini:<model>`` sends every flagged line, with the
full text of the decision it is said to break, to a model and asks one
question per line: is this a real break, an exception the decision allows, or
unclear? Lines judged to be exceptions are waived (kept in the report, not
counted against the change); a real break or an unclear answer still blocks.

The model never makes a change pass on its own authority: it can only waive a
line with a stated reason, and the reason is written to the review report.

``gemini:<model>`` calls Google's Generative Language API directly with the
key in GEMINI_API_KEY (the free tier is enough). ``<agent>:<model>`` runs a
headless coding agent instead, as before.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Callable

VERDICTS = ("break", "exception", "unclear")
PROMPT = """You are reviewing lines of code that an automatic pattern check flagged as breaking a team decision.
The pattern is crude. For each flagged item decide, from the decision's own text and what you know of the project and its frameworks:

- "break": the line does what the decision forbids, and no exception applies.
- "exception": the decision's text allows this case, or the framework or tool the file is written for requires this form.
- "unclear": you cannot tell from what is shown.

Reply with ONLY a JSON list, one object per item, in the same order:
[{"n": <item number>, "verdict": "break" | "exception" | "unclear", "reason": "<one short sentence>"}]

"""


def gemini(model: str, timeout: int = 240) -> Callable[[str], str]:
    def ask(prompt: str) -> str:
        key = os.environ.get("GEMINI_API_KEY") or ""
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        body = json.dumps({"contents": [{"parts": [{"text": prompt}]}],
                           "generationConfig": {"temperature": 0}}).encode()
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=body, headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"judge model returned {e.code}: {e.read().decode()[:200]}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise RuntimeError(f"judge model did not answer: {e}") from None
        parts = data["candidates"][0]["content"].get("parts") or []
        return "".join(p.get("text", "") for p in parts)
    return ask


def make(spec: str, workdir: str = ".") -> Callable[[str], str]:
    """``gemini:<model>`` or ``<agent>:<model>`` -> a function from prompt to text."""
    kind, model = spec.split(":", 1)
    if kind == "gemini":
        return gemini(model)
    from .agents import run_agent
    return lambda prompt: run_agent(kind, prompt, workdir, model, timeout=300).text


def build_prompt(items: list[dict]) -> str:
    """items: {decision_id, title, rule, file, code} (one per flagged line)."""
    decisions: dict[str, dict] = {}
    for it in items:
        decisions.setdefault(it["decision_id"], it)
    out = [PROMPT, "DECISIONS\n"]
    for did, d in decisions.items():
        out.append(f"{did}: {d.get('title', '')}\n{(d.get('rule') or '')[:1500]}\n")
    out.append("\nFLAGGED ITEMS\n")
    for n, it in enumerate(items, 1):
        out.append(f"{n}. decision {it['decision_id']} | file {it['file']} | code: {it['code'][:200]}")
    return "\n".join(out)


def opinions(judge: Callable[[str], str], items: list[dict]) -> list[dict]:
    """One {"verdict", "reason"} per item. Anything unparseable is "unclear", which blocks."""
    blank = [{"verdict": "unclear", "reason": "no usable answer from the judge"} for _ in items]
    if not items:
        return []
    try:
        raw = judge(build_prompt(items))
        data = json.loads(raw[raw.index("["):raw.rindex("]") + 1])
    except (ValueError, TypeError, RuntimeError, KeyError, IndexError):
        return blank
    for row in data if isinstance(data, list) else []:
        try:
            n = int(row.get("n")) - 1
        except (TypeError, ValueError, AttributeError):
            continue
        if 0 <= n < len(items) and row.get("verdict") in VERDICTS:
            blank[n] = {"verdict": row["verdict"], "reason": str(row.get("reason") or "")[:200]}
    return blank
