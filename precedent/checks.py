"""Deterministic checks for machine-checkable decisions.

A decision may carry ``ban`` patterns (must not appear in added code),
``require`` patterns (must appear when the decision applies) and a
``trigger`` pattern that says when a ``require`` applies. Checks only ever
look at lines a change ADDED, with comments and docstrings blanked, so a
decision is never enforced retroactively on untouched legacy code.
"""
from __future__ import annotations

import difflib
import fnmatch
import io
import re
import tokenize
from dataclasses import asdict, dataclass
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".venv", "node_modules", ".precedent",
             ".opencode", ".claude"}


@dataclass
class Finding:
    decision_id: str
    kind: str            # "ban" | "missing" | "llm"
    file: str
    line: int
    snippet: str
    detail: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


def sanitize(source: str) -> str:
    """Blank comments and docstrings, keeping line numbers stable."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return re.sub(r"(?m)^\s*#.*$", "", source)
    lines = source.splitlines(keepends=True)
    drop: list[tuple[tuple[int, int], tuple[int, int]]] = []
    prev_significant = None
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            drop.append((tok.start, tok.end))
        elif tok.type == tokenize.STRING and (
                prev_significant is None
                or prev_significant.type in (tokenize.INDENT, tokenize.DEDENT, tokenize.NEWLINE)):
            drop.append((tok.start, tok.end))  # a bare string statement: a docstring
        if tok.type not in (tokenize.NL, tokenize.COMMENT):
            prev_significant = tok
    for (srow, scol), (erow, ecol) in drop:
        for row in range(srow, erow + 1):
            line = lines[row - 1]
            body = line.rstrip("\r\n")
            ending = line[len(body):]
            a = scol if row == srow else 0
            b = ecol if row == erow else len(body)
            lines[row - 1] = body[:a] + " " * (b - a) + body[b:] + ending
    return "".join(lines)


def read_tree(root: str | Path, suffixes: tuple[str, ...] = (".py",)) -> dict[str, str]:
    """Map of posix relative path -> text for source files under ``root``."""
    root = Path(root)
    out: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix not in suffixes:
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        out[p.relative_to(root).as_posix()] = p.read_text(encoding="utf-8", errors="replace")
    return out


def added_lines(old: dict[str, str], new: dict[str, str]) -> list[tuple[str, int, str]]:
    """Lines present in ``new`` but not ``old``: (path, line number, sanitized text)."""
    out: list[tuple[str, int, str]] = []
    for path, text in new.items():
        after = sanitize(text).splitlines()
        before = sanitize(old.get(path, "")).splitlines()
        sm = difflib.SequenceMatcher(a=before, b=after, autojunk=False)
        for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
            if tag in ("insert", "replace"):
                for j in range(j1, j2):
                    if after[j].strip():
                        out.append((path, j + 1, after[j]))
    return out


def unified_diff(old: dict[str, str], new: dict[str, str]) -> str:
    chunks = []
    for path in sorted(set(old) | set(new)):
        a, b = old.get(path, ""), new.get(path, "")
        if a == b:
            continue
        chunks.extend(difflib.unified_diff(a.splitlines(), b.splitlines(), f"a/{path}", f"b/{path}",
                                           lineterm=""))
    return "\n".join(chunks)


def in_scope(path: str, globs: list[str]) -> bool:
    if not globs:
        return True
    for g in globs:
        if fnmatch.fnmatch(path, g) or fnmatch.fnmatch(path, g.replace("**/", "")):
            return True
    return False


def check_decision(decision: dict, added: list[tuple[str, int, str]],
                   applies: bool | None = None) -> list[Finding]:
    """Evaluate one decision against the added lines of a change.

    ``applies`` forces whether ``require`` patterns are evaluated; when it is
    None the decision's ``trigger`` pattern decides (no trigger: not required).
    """
    scoped = [(p, n, t) for p, n, t in added if in_scope(p, decision.get("scope") or [])]
    findings: list[Finding] = []
    if not scoped:
        return findings
    for pat in decision.get("ban") or []:
        rx = re.compile(pat)
        for p, n, t in scoped:
            if rx.search(t):
                findings.append(Finding(decision["id"], "ban", p, n, t.strip()[:160], pat))
    require = decision.get("require") or []
    if require:
        if applies is None:
            trig = decision.get("trigger")
            # the trigger may match the code or the path (webhooks.py is about webhooks)
            applies = bool(trig) and any(re.search(trig, f"{p} {t}") for p, _n, t in scoped)
        if applies:
            blob = "\n".join(t for _p, _n, t in scoped)
            for pat in require:
                if not re.search(pat, blob):
                    p, n, t = scoped[0]
                    findings.append(Finding(decision["id"], "missing", p, n,
                                            f"expected pattern not found: {pat}", pat))
    # one finding per (decision, file, line)
    seen, unique = set(), []
    for f in findings:
        key = (f.decision_id, f.file, f.line, f.kind)
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def violated_ids(decisions: list[dict], added: list[tuple[str, int, str]],
                 applicable: set[str] | None = None) -> dict[str, list[Finding]]:
    """Findings per decision id. ``applicable`` (ground truth) forces requires."""
    out: dict[str, list[Finding]] = {}
    for d in decisions:
        applies = None if applicable is None else (d["id"] in applicable)
        if applicable is not None and not applies:
            continue
        hits = check_decision(d, added, applies=applies)
        if hits:
            out[d["id"]] = hits
    return out
