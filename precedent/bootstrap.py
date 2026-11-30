"""Bootstrap a ledger from what a repository already has.

A team does not start from nothing: it has ADRs, a CONTRIBUTING file or a
style guide, and review comments that keep repeating the same rule.
``precedent bootstrap <repo>`` reads those and proposes decisions:

* **ADRs** (``adr/``, ``docs/adr/``, ``docs/decisions/``, ``adr-NNN-*.md``): one
  decision per record, with its status. ``Supersedes ADR-N`` or
  ``Superseded by ADR-N`` becomes a supersession link in the ledger, so a
  reversed ADR is never handed to an agent as current.
* **Contributor documents** (CONTRIBUTING, coding style, style guide): each
  sentence that states a rule becomes a *proposed* decision that cites the
  file and line it came from.
* **Review comments** (``--reviews comments.json``, the JSON GitHub returns
  for pull-request review comments): comments that state a rule become
  proposed decisions too, citing the comment.

No model is involved: extraction is by structure and wording, so the output
is a list for a maintainer to prune, not a finished rulebook. Without
``--apply`` nothing is written; with it, the source documents are uploaded to
the Meko knowledge base and each decision becomes a memory and a ledger row.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "build", "dist", ".tox"}
ADR_DIR = re.compile(r"(^|/)(adrs?|decisions|architecture-decisions)(/|$)", re.I)
ADR_NAME = re.compile(r"(^|/)(adr[-_ ]?)?(\d{1,4})[-_ ].+\.(md|rst|txt)$", re.I)
GUIDE_NAME = re.compile(r"(contributing|coding[-_ ]?style|style[-_ ]?guide|code[-_ ]?style|"
                        r"conventions|guidelines|agents|claude)[\w.-]*\.(md|rst|txt)$", re.I)
RULE = re.compile(
    r"\b(must( not)?|never|always|do not|don't|should( not)?|shouldn't|avoid|prefer|"
    r"is required|are required|not allowed|instead of|rather than)\b", re.I)
HEDGE = re.compile(
    r"\b(i wonder|i suppose|i think|i guess|i ended up|i'm|i am|i will|i'll|not sure|maybe|"
    r"perhaps|was necessary|could we|would it|it would|might|hm+|if we|if you|ideally|until we|"
    r"this way|yes,|dropping|the old code)\b", re.I)
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z`\"*:])")


@dataclass
class Candidate:
    title: str
    rule: str
    origin: str
    kind: str                      # "adr" | "guide" | "review"
    status: str = "proposed"
    adr_number: int | None = None
    supersedes: list[int] = field(default_factory=list)
    superseded_by: int | None = None
    source_path: str | None = None

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v not in (None, [], "")}


def _clean(text: str) -> str:
    text = re.sub(r":\w+:`~?([^`<]+)(<[^>]+>)?`", r"\1", text)      # reST roles
    text = re.sub(r"``([^`]+)``", r"`\1`", text)
    text = re.sub(r"\*\*|__", "", text)
    return " ".join(text.split())


def _title(rule: str) -> str:
    words = re.sub(r"[`*]", "", rule).split()
    return " ".join(words[:9]).rstrip(",.;:")


def find_files(repo: Path) -> tuple[list[Path], list[Path]]:
    adrs, guides = [], []
    for p in sorted(repo.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in (".md", ".rst", ".txt"):
            continue
        rel = p.relative_to(repo).as_posix()
        if any(part in SKIP for part in p.relative_to(repo).parts):
            continue
        if GUIDE_NAME.search(p.name):
            guides.append(p)
        elif ADR_DIR.search(rel.rsplit("/", 1)[0] if "/" in rel else "") or (
                ADR_NAME.search(rel) and "adr" in rel.lower()):
            if p.stat().st_size < 200_000 and p.name.lower() not in ("readme.md", "index.md") \
                    and "template" not in p.name.lower():
                adrs.append(p)
    return adrs, guides


def parse_adr(path: Path, repo: Path) -> Candidate | None:
    text = path.read_text(encoding="utf-8", errors="replace")
    rel = path.relative_to(repo).as_posix()
    front = re.match(r"---\n(.*?)\n---\n", text, re.S)     # docs sites keep the title in front matter
    head = ((front and re.search(r"(?m)^title:\s*['\"]?(.+?)['\"]?\s*$", front.group(1)))
            or re.search(r"(?m)^#\s+(.+)$", text) or re.search(r"(?m)^(.+)\n[=]{3,}\s*$", text))
    title = _clean(head.group(1)) if head else path.stem.replace("-", " ")
    num = re.search(r"\b(?:ADR[-_ ]?)?0*(\d{1,4})\b", title) or ADR_NAME.search(rel)
    number = int(num.group(1) if num.re is not ADR_NAME else num.group(3)) if num else None
    title = re.sub(r"^(ADR[-_ ]?)?\d{1,4}[:.\-\s]+", "", title, flags=re.I).strip() or title
    title = re.sub(r"^\[superseded\]\s*", "", title, flags=re.I)
    section = re.search(r"(?ims)^#{2,3}\s*Decision\b[^\n]*\n(.+?)(?=^#{1,3}\s|\Z)", text)
    body = _clean(re.sub(r"```.*?```", " ", section.group(1), flags=re.S)) if section else ""
    if not body:
        paras = [_clean(x) for x in re.split(r"\n\s*\n", text) if RULE.search(x)]
        body = paras[0] if paras else ""
    if not body:
        return None
    status_line = re.search(r"(?im)^[\s*\-]*status\W+(.+)$", text)
    status_text = status_line.group(1).lower() if status_line else "accepted"
    status = ("superseded" if "supersed" in status_text and "by" in status_text else
              "proposed" if any(w in status_text for w in ("proposed", "draft", "rejected",
                                                           "deprecated")) else "active")
    by = re.search(r"(?i)superseded\s+by[^\d\n]*?(\d{1,4})", text)
    sup = [int(n) for n in re.findall(r"(?i)supersedes[^\d\n]*?(\d{1,4})", text)]
    return Candidate(title=title[:90], rule=body[:600], origin=f"ADR in {rel}", kind="adr",
                     status=status, adr_number=number, supersedes=sup,
                     superseded_by=int(by.group(1)) if by else None, source_path=rel)


def parse_guide(path: Path, repo: Path, limit: int) -> list[Candidate]:
    rel = path.relative_to(repo).as_posix()
    out, seen = [], set()
    for lineno, block in _blocks(path.read_text(encoding="utf-8", errors="replace")):
        for sentence in SENTENCE.split(block):
            rule = _clean(sentence).lstrip("-*0123456789. ").strip()
            if not (30 <= len(rule) <= 320) or not RULE.search(rule) or rule.endswith(":"):
                continue
            key = rule[:60].lower()
            if key in seen:
                continue
            seen.add(key)
            out.append(Candidate(title=_title(rule), rule=rule, origin=f"{rel}, line {lineno}",
                                 kind="guide", source_path=rel))
            if len(out) >= limit:
                return out
    return out


def _blocks(text: str):
    """Paragraphs and list items with the line they start on; code blocks are skipped."""
    buf: list[str] = []
    start = 1
    fenced = False
    for i, line in enumerate(text.splitlines() + [""], 1):
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        indented_code = line.startswith("    ") and not re.match(r"\s*([-*]|\d+\.)\s", line) and not buf
        new_item = bool(re.match(r"\s*([-*]|\d+\.)\s", line))
        if fenced or indented_code or not line.strip() or new_item or re.match(r"^[=\-~#]{3,}", line):
            if buf:
                yield start, " ".join(buf)
                buf = []
            if new_item and not fenced:
                buf, start = [line.strip()], i
            continue
        if not buf:
            start = i
        buf.append(line.strip())


def parse_reviews(path: Path, limit: int) -> list[Candidate]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out, seen = [], set()
    for c in data if isinstance(data, list) else []:
        body = re.sub(r"```.*?```", " ", str(c.get("body") or ""), flags=re.S)
        for sentence in SENTENCE.split(_clean(body)):
            rule = sentence.strip()
            if not (45 <= len(rule) <= 300) or not RULE.search(rule) or rule.endswith("?"):
                continue
            if not re.search(r"\b(we|our|please|convention|style|always|never|must)\b", rule, re.I):
                continue
            if HEDGE.search(rule):
                continue  # a reviewer thinking aloud, or explaining one case, is not a rule
            key = rule[:60].lower()
            if key in seen:
                continue
            seen.add(key)
            where = c.get("html_url") or f"review comment {c.get('id', '')}"
            path_hint = f" on {c['path']}" if c.get("path") else ""
            out.append(Candidate(title=_title(rule), rule=rule,
                                 origin=f"Review comment{path_hint}: {where}", kind="review"))
            if len(out) >= limit:
                return out
    return out


def scan(repo: str | Path, reviews: str | Path | None = None, guide_limit: int = 40,
         review_limit: int = 15) -> list[Candidate]:
    repo = Path(repo)
    adrs, guides = find_files(repo)
    found: list[Candidate] = []
    for p in adrs:
        c = parse_adr(p, repo)
        if c:
            found.append(c)
    remaining = guide_limit
    for p in guides:
        got = parse_guide(p, repo, remaining)
        found.extend(got)
        remaining -= len(got)
        if remaining <= 0:
            break
    if reviews:
        found.extend(parse_reviews(Path(reviews), review_limit))
    return found


def apply(p, repo: str | Path, candidates: list[Candidate], log=print) -> dict:
    """Write candidates to Meko and the ledger. ADR supersession becomes ledger links."""
    repo = Path(repo)
    cid = p.meko.new_conversation(f"bootstrap from {repo.name}", {"kind": "bootstrap"})
    p.meko.conversation_id = cid
    uploaded = set()
    for c in candidates:
        if c.source_path and c.source_path not in uploaded:
            src = repo / c.source_path
            if src.suffix.lower() in (".md", ".txt") and src.stat().st_size < 4_000_000:
                p.meko.upload_knowledge(src, cid)
                uploaded.add(c.source_path)
    by_adr: dict[int, str] = {}
    recorded = []
    for c in candidates:
        status = "active" if c.status in ("active", "superseded") else "proposed"
        d = p.learn(c.title, c.rule, origin=c.origin, status=status)
        recorded.append(d["id"])
        if c.adr_number is not None:
            by_adr[c.adr_number] = d["id"]
        log(f"  {d['id']} [{c.kind}, {c.status}] {c.title[:70]}")
    links = 0
    for c in candidates:
        if c.adr_number is None:
            continue
        mine = by_adr[c.adr_number]
        for old in c.supersedes:
            if old in by_adr:
                p.ledger.supersede(by_adr[old], mine, p.agent_id)
                links += 1
        if c.superseded_by in by_adr:
            p.ledger.supersede(mine, by_adr[c.superseded_by], p.agent_id)
            links += 1
    p.ledger.event("bootstrapped", repo.name, p.agent_id,
                   f"{len(recorded)} decisions, {links} supersession links, {len(uploaded)} documents")
    return {"decisions": len(recorded), "supersession_links": links, "documents": len(uploaded),
            "ids": recorded, "conversation_id": cid}
