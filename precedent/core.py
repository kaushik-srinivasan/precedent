"""Precedent: brief, review, learn, supersede, recall, close gaps.

Every operation composes Meko (semantic context, traces, artifacts,
self-learning) with the decision ledger in the datapack's Postgres.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import checks
from .ledger import Ledger, new_id
from .meko import MekoError, find_key
from .tokens import count_tokens

# Decision ids are not always "D12": a bootstrapped ledger uses the project's own (ADR014, K02).
DECISION_RX = re.compile(r"\bDecision ([A-Z]{1,5}\d{2,4})\b")
ADR_RX = re.compile(r"\bADR-(\d{2,3})\b")
DECISION_ID_RX = re.compile(r"Decision ID:\s*([A-Z]{1,5}\d{2,4}?)(?=[A-Z]|\b)")
# The supersession record Precedent writes INTO Meko on every reversal, and reads back.
RECORD_MARK = "Supersession record:"
RECORD_RX = re.compile(r"Supersession record: ([A-Za-z0-9_]+) -> ([A-Za-z0-9_]+)")
_fresh_id = new_id   # recall() takes a ``new_id`` argument, which hides the function there


def memory_text(d: dict, status: str = "active") -> str:
    """The canonical one-fact-per-memory wording for a decision."""
    scope = ", ".join(d.get("scope") or []) or "the whole repository"
    when = (d.get("when") or "").strip().rstrip(".")
    return (f"Decision {d['id']} ({status}): {d['title']}. {d['rule']} "
            + (f"Applies when {when}. " if when else "") + f"Applies to: {scope}.")


@dataclass
class Brief:
    task: str
    text: str
    decision_ids: list[str]
    tokens: int
    baseline_tokens: int
    match_quality: str
    conversation_id: str
    raw_hits: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    # one entry per superseded hit: {"old", "new", "path": "meko" | "postgres", "source"}
    resolution: list[dict] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"task": self.task, "decision_ids": self.decision_ids, "tokens": self.tokens,
                "baseline_tokens": self.baseline_tokens, "match_quality": self.match_quality,
                "conversation_id": self.conversation_id, "notes": self.notes,
                "resolution": self.resolution, "text": self.text}


@dataclass
class Review:
    id: str
    verdict: str
    findings: list[dict]
    report: str
    artifact_hash: str
    conversation_id: str
    surfaced: list[str]
    waived: list[dict] = field(default_factory=list)
    amendments: list[dict] = field(default_factory=list)   # proposed because of these waivers
    resolution: list[dict] = field(default_factory=list)   # superseded hits: which path resolved them

    def as_dict(self) -> dict:
        return {"id": self.id, "verdict": self.verdict, "findings": self.findings,
                "artifact_hash": self.artifact_hash, "conversation_id": self.conversation_id,
                "surfaced": self.surfaced, "waived": self.waived, "amendments": self.amendments,
                "resolution": self.resolution}


class Precedent:
    def __init__(self, meko: Any, ledger: Ledger, agent_id: str | None = None):
        self.meko = meko if agent_id is None else meko.as_agent(agent_id)
        self.ledger = ledger
        self.agent_id = self.meko.agent_id
        # PRECEDENT_AUTO_TIDY=0: a brief never cleans the datapack's memory up by itself (for a
        # datapack other work shares, or an experiment that must leave it as it found it)
        self.auto_tidy = os.environ.get("PRECEDENT_AUTO_TIDY", "1") != "0"
        self.review_max_files = 4   # changed files that get their own Meko retrieval
        self._chain: dict[str, tuple[str | None, str]] = {}   # old id -> (new id, source), from Meko
        self.last_resolution: list[dict] = []

    def as_agent(self, agent_id: str) -> "Precedent":
        return Precedent(self.meko, self.ledger, agent_id)

    # ----------------------------------------------------------------- seed
    def seed(self, standards_dir: str | Path, include_learned: bool = False,
             log: Callable[[str], None] = print) -> dict:
        """Codify a project: documents to the knowledge base, one memory per
        decision, one ledger row per decision."""
        standards_dir = Path(standards_dir)
        decisions = json.loads((standards_dir / "decisions.json").read_text(encoding="utf-8"))
        cid = self.meko.new_conversation("Precedent seed: codify team standards",
                                         {"kind": "seed"})
        self.meko.conversation_id = cid
        docs = sorted(p for p in standards_dir.rglob("*.md"))
        keys = []
        for p in docs:
            info = self.meko.upload_knowledge(p, cid)
            keys.append(info.get("key"))
            log(f"  knowledge  {p.relative_to(standards_dir).as_posix()}"
                f"{'  (already uploaded)' if info.get('already_uploaded') else ''}")
        seeded = 0
        for d in decisions:
            if d["source"] == "learned" and not include_learned:
                continue
            mem_id = self._add_memory(d, "active")
            self.ledger.upsert_decision(d, status="active", memory_id=mem_id, created_by="seed")
            seeded += 1
            log(f"  decision   {d['id']}  {d['title']}")
        self.refresh_baseline(standards_dir)
        self.meko.call("conversation_add_message", conversation_id=cid, agent_id=self.agent_id,
                       input=f"Codify the team standards in {standards_dir.name}",
                       output=f"Uploaded {len(docs)} documents to the knowledge base and recorded "
                              f"{seeded} decisions as memories and ledger rows.",
                       reasoning="Documents go to the knowledge base so agents can search inside "
                                 "them; each decision is also one short memory so it can be "
                                 "recalled as a fact and tied to its ledger row.",
                       plan=["Upload standards documents", "Store one memory per decision",
                             "Insert decisions into the Postgres ledger"])
        self.ledger.event("seeded", standards_dir.name, self.agent_id,
                          f"{len(docs)} docs, {seeded} decisions")
        return {"documents": len(docs), "decisions": seeded, "document_keys": keys,
                "conversation_id": cid}

    def refresh_baseline(self, standards_dir: str | Path) -> int:
        """Record how many tokens the whole corpus costs when stuffed in a prompt."""
        text = self.rules_file(standards_dir)
        n = count_tokens(text)
        self.ledger.set_meta("baseline_tokens", n)
        return n

    def rules_file(self, standards_dir: str | Path | None = None) -> str:
        """The 'stuff everything' baseline: every document plus every decision."""
        parts = ["# Team standards (complete)\n"]
        if standards_dir:
            for p in sorted(Path(standards_dir).rglob("*.md")):
                parts.append(p.read_text(encoding="utf-8"))
        learned = [d for d in self.ledger.decisions() if d["source"] == "learned"]
        if learned:
            parts.append("# Decisions learned in sessions\n")
            parts.extend(f"- {memory_text(d, d['status'])}" for d in learned)
        return "\n\n".join(parts)

    def _add_memory(self, d: dict, status: str) -> str | None:
        res = self.meko.call("memory_add", text=memory_text(d, status), agent_id=self.agent_id,
                             metadata=json.dumps({"decision_id": d["id"], "kind": "decision",
                                                  "source": d.get("source", "learned")}))
        return find_key(res, "id")

    # ---------------------------------------------------------------- brief
    def brief(self, task: str, files: list[str] | None = None, limit: int = 6,
              title: str | None = None) -> Brief:
        """Return the handful of decisions that govern ``task``.

        Meko finds what is relevant; the ledger then drops anything
        superseded, follows supersession chains to current law, and adds the
        decisions that reviews keep catching.
        """
        cid = self.meko.new_conversation(title or f"brief: {task[:70]}",
                                         {"kind": "brief", "agent": self.agent_id})
        query = task if not files else f"{task}\nFiles: {', '.join(files)}"
        res, buckets = self._retrieve(query, cid, task)
        quality = str(res.get("match_quality", "unknown"))
        ranked, excerpts = self._rank_hits(buckets)
        notes: list[str] = []
        chosen: list[dict] = []
        resolution: list[dict] = []
        mems = buckets.get("memory") or []
        echoes = sum(1 for m in mems if not ((m.get("metadata") or {}).get("decision_id")
                                             or DECISION_RX.search(m.get("memory") or "")))
        crowded = len(mems) >= 10 and echoes * 2 > len(mems)
        for did, why in ranked:
            if len(chosen) >= limit:
                break
            cur = self._resolve_hit(did, cid, buckets, resolution)
            if cur is None:
                notes.append(f"{did}: retrieved from Meko but not in the ledger; ignored")
                continue
            if cur["id"] != did:
                notes.append(f"{did} was superseded by {cur['id']}; using {cur['id']}")
            if cur["status"] == "superseded":
                notes.append(f"{did} is superseded with no successor; dropped")
                continue
            if cur["id"] not in [c["id"] for c in chosen]:
                cur["_why"] = why
                chosen.append(cur)
        # Repeat offenders get a second chance: a decision reviews keep catching is added
        # when Meko ranked it just below the cut. It is never injected into unrelated tasks.
        near_miss = {d for d, _w in ranked[:limit + 4]}
        for hot in self.ledger.hot_decisions(limit=2):
            if hot["id"] in near_miss and hot["id"] not in [c["id"] for c in chosen]:
                cur = self.ledger.decision(hot["id"])
                if cur and (not files or any(checks.in_scope(f, cur["scope"]) for f in files)):
                    cur["_why"] = (f"added by the ledger: caught {hot['violations']} times in "
                                   f"review across {hot['agents']} agent(s)")
                    chosen.append(cur)
                    notes.append(f"{cur['id']} added from the ledger (repeat offender)")
        if len(chosen) < min(3, limit):
            # Meko returned little (typical for a teammate whose account cannot search the
            # author's private memories): fill from the ledger's own full-text search.
            for row in self.ledger.lexical(task, limit=3):
                cur = self._resolve_hit(row["id"], cid, buckets, resolution)
                if cur and cur["status"] != "superseded" and cur["id"] not in [
                        c["id"] for c in chosen] and len(chosen) < limit:
                    cur["_why"] = f"ledger full-text match, rank {float(row['rank']):.2f}"
                    chosen.append(cur)
                    notes.append(f"{cur['id']} added by ledger full-text search")
        text = self._render_brief(task, chosen, excerpts, quality)
        notice = self.recall_notice(self.agent_id)
        if notice:
            # this agent was briefed with a decision that has since been reversed
            text = f"## Recall notice\n\n{notice}\n\n{text}"
            notes.append("recall notice prepended")
            self.recall_delivered(self.agent_id)
        tokens = count_tokens(text)
        baseline = int(self.ledger.get_meta("baseline_tokens", 0) or 0)
        ids = [c["id"] for c in chosen]
        notes.extend(self._resolution_notes(resolution))
        self.last_resolution = resolution     # for the hook's and the MCP server's own logs
        self._log_resolution(resolution, "brief")
        # what Meko returned, before the ledger join: kept so that a brief that misses a
        # decision can be diagnosed (the hook saves it when PRECEDENT_RAW_HITS_DIR is set)
        self.last_hits = {"query": query[:1500], "match_quality": quality, "buckets": buckets,
                          "ranked": [[d, w] for d, w in ranked], "decision_ids": ids,
                          "notes": list(notes), "resolution": resolution,
                          "memory_candidates": len(mems), "memory_echoes": echoes}
        reasoning = ("Meko context_search returned match quality '%s'. Kept %s. %s" % (
            quality, ", ".join(f"{c['id']} ({c['_why']})" for c in chosen) or "no decisions",
            " ".join(notes)))[:1500]
        # PRECEDENT_BRIEF_TURN=0: the brief is not saved as a Meko conversation turn (read at
        # call time, so a hook process started with it set saves none). Default: saved.
        if os.environ.get("PRECEDENT_BRIEF_TURN", "1") != "0":
            self.meko.call("conversation_add_message", conversation_id=cid,
                           agent_id=self.agent_id, input=task[:4000], output=text[:8000],
                           reasoning=reasoning,
                           plan=["Search Meko memory, knowledge and past conversations",
                                 "Resolve each hit against the Postgres decision ledger",
                                 "Return only decisions that are law today"],
                           metadata=json.dumps({"decision_ids": ids, "context_tokens": tokens,
                                                "baseline_tokens": baseline,
                                                "supersession_paths": resolution}))
        self.ledger.insert("briefs", {"id": new_id(), "task": task[:500], "agent": self.agent_id,
                                      "conversation_id": cid, "decision_ids": ids,
                                      "match_quality": quality, "context_tokens": tokens,
                                      "baseline_tokens": baseline})
        if crowded and self.auto_tidy:
            # more than half the memory candidates were extracted echoes: clean up so the
            # next brief ranks decisions, not past tickets
            done = self.tidy()
            notes.append(f"memory was crowded ({echoes}/{len(mems)} echoes); tidied "
                         f"{done['removed']}")
        return Brief(task, text, ids, tokens, baseline, quality, cid, raw_hits=res, notes=notes,
                     resolution=resolution)

    # ------------------------------------------- supersession, read from Meko
    def _record_in_hits(self, old_id: str, buckets: dict | None) -> tuple[str | None, str]:
        """A supersession record for ``old_id`` among hits Meko already returned."""
        for name, key, label in (("memory", "memory", "memory hit"),
                                 ("knowledge_direct", "chunk_text", "knowledge hit"),
                                 ("knowledge_base", "chunk_text", "knowledge hit")):
            for h in (buckets or {}).get(name) or []:
                text = h.get(key) or h.get("data") or ""
                for m in RECORD_RX.finditer(text):
                    if m.group(1) == old_id:
                        return m.group(2), f"Meko {label} in this search"
        return None, ""

    def _meko_supersession(self, old_id: str, cid: str | None,
                           buckets: dict | None = None) -> tuple[str | None, str]:
        """What replaced ``old_id`` according to the supersession record stored in Meko.

        First the hits of the search in hand, then one knowledge-base search for the record
        by its exact id line (documents and promoted memories), then one memory search (a
        record that was not promoted). ``PRECEDENT_MEKO_LOOKUP=0`` skips the two extra
        searches (each is metered). Returns (new id or None, where it was read).
        """
        new_id, src = self._record_in_hits(old_id, buckets)
        if new_id:
            return new_id, src
        if old_id in self._chain:
            return self._chain[old_id]
        found: tuple[str | None, str] = (None, "")
        if os.environ.get("PRECEDENT_MEKO_LOOKUP", "1") != "0":
            query = f"{RECORD_MARK} {old_id} ->"
            for tool, bucket, label in (
                    ("knowledgebase_search", "knowledge_direct", "knowledge-base lookup by record id"),
                    ("memory_search", "memory", "memory lookup by record id")):
                try:
                    res = self.meko.call(tool, conversation_id=cid, query=query,
                                         agent_id=self.agent_id, limit=5)
                except Exception:
                    continue
                hits = (res.get("results") or []) if isinstance(res, dict) else []
                new_id, _src = self._record_in_hits(old_id, {bucket: hits})
                if new_id:
                    found = (new_id, f"Meko {label}")
                    break
            self._chain[old_id] = found
        return found

    def _resolve_hit(self, decision_id: str, cid: str | None, buckets: dict | None,
                     trace: list[dict]) -> dict | None:
        """Follow a hit to the decision that is law today, Meko first.

        Whether a decision is superseded, and its row (rule text, scope, check patterns), come
        from the Postgres index. WHAT replaced it is read from the supersession record in
        Meko; the index's ``superseded_by`` column is used only when Meko returns no record
        (or names a decision the index does not hold). ``trace`` gets one entry per link.
        """
        cur = self.ledger.decision(decision_id)
        seen: set[str] = set()
        while cur and cur["status"] == "superseded" and cur["id"] not in seen:
            seen.add(cur["id"])
            new_id, src = self._meko_supersession(cur["id"], cid, buckets)
            nxt = self.ledger.decision(new_id) if new_id else None
            path = "meko"
            if nxt is None:
                path = "postgres"
                src = ("Postgres index (Meko names %s, which the index does not hold)" % new_id
                       if new_id else "Postgres index (Meko returned no supersession record)")
                nxt = self.ledger.decision(cur.get("superseded_by") or "")
                if nxt is None:
                    break
            link = {"old": cur["id"], "new": nxt["id"], "path": path, "source": src}
            if cur.get("superseded_by") and cur["superseded_by"] != nxt["id"]:
                link["index_says"] = cur["superseded_by"]
            if link not in trace:
                trace.append(link)
            cur = nxt
        return cur

    @staticmethod
    def _resolution_notes(resolution: list[dict]) -> list[str]:
        return [f"supersession {x['old']} -> {x['new']} read from "
                + ("Meko" if x["path"] == "meko" else "the Postgres index (fallback)")
                + f": {x['source']}" for x in resolution]

    def _log_resolution(self, resolution: list[dict], via: str) -> None:
        """One ledger event per superseded hit a brief or review met, saying which path gave
        the successor: the record in Meko or the index's column (the fallback). This is what
        ``stats`` counts and ``explain`` prints. Append-only; never breaks the caller."""
        for x in resolution:
            try:
                self.ledger.event("resolved", x["old"], self.agent_id, json.dumps({
                    "new": x["new"], "path": x["path"], "source": x["source"], "via": via}))
            except Exception:
                pass

    def resolution_counts(self, decision_id: str | None = None) -> dict:
        """How superseded hits were resolved, counted from the ledger's ``resolved`` events:
        ``meko`` (the supersession record stored in Meko named the successor) against
        ``postgres`` (the index's ``superseded_by`` column, used only when Meko returned no
        record). ``links`` has one row per old -> new pair with both counts and the last
        source. With ``decision_id``: only links that start or end at that decision."""
        rows = self.ledger.execute(
            "SELECT ref, detail, created_at FROM events WHERE kind = 'resolved'"
            " ORDER BY created_at")
        links: dict[tuple[str, str], dict] = {}
        for r in rows:
            try:
                d = json.loads(r["detail"] or "")
            except ValueError:
                continue
            if decision_id and decision_id not in (r["ref"], d.get("new")):
                continue
            row = links.setdefault((r["ref"], d.get("new")), {
                "old": r["ref"], "new": d.get("new"), "meko": 0, "postgres": 0})
            path = "meko" if d.get("path") == "meko" else "postgres"
            row[path] += 1
            row.update(last_path=path, last_source=d.get("source") or "",
                       last_via=d.get("via") or "", last_when=str(r["created_at"])[:16])
        out = sorted(links.values(), key=lambda x: (x["old"], x["new"] or ""))
        return {"meko": sum(x["meko"] for x in out), "postgres": sum(x["postgres"] for x in out),
                "links": out}

    def supersessions(self, search: bool = True) -> list[dict]:
        """The supersession chain as read from Meko (not from the ledger).

        Lists the datapack's memories, private and collective (``memory_get_all``), and,
        when ``search``, asks the knowledge base once for the record documents. Each link
        says where it was found; ``index`` says what the Postgres index holds for the same
        old decision, for comparison only.
        """
        links: dict[tuple[str, str], dict] = {}

        def take(text: str, source: str) -> None:
            for m in RECORD_RX.finditer(text or ""):
                key = (m.group(1), m.group(2))
                row = links.setdefault(key, {"old": key[0], "new": key[1], "sources": [],
                                             "statement": ""})
                if source not in row["sources"]:
                    row["sources"].append(source)
                if not row["statement"]:
                    row["statement"] = " ".join(text[m.start():].split())[:400]

        cid = self.meko.new_conversation("supersessions: read the chain from Meko",
                                         {"kind": "supersessions"})
        for promoted, source in ((None, "memory"), (True, "collective memory")):
            page = 1
            while page <= 20:
                try:
                    res = self.meko.call("memory_get_all", conversation_id=cid, promoted=promoted,
                                         page=page, page_size=100)
                except MekoError:
                    break
                res = res if isinstance(res, dict) else {}
                rows = res.get("promoted_memories") if promoted else res.get("memories")
                for r in rows or []:
                    take(r.get("data") or r.get("memory") or "", source)
                if promoted or page >= int(res.get("total_pages") or 1) or not rows:
                    break
                page += 1
        if search:
            try:
                res = self.meko.call("knowledgebase_search", conversation_id=cid,
                                     query=RECORD_MARK, agent_id=self.agent_id, limit=50)
                for k in (res.get("results") or []) if isinstance(res, dict) else []:
                    meta = k.get("metadata_filters") or {}
                    promoted_hit = isinstance(meta, dict) and meta.get("memory_id")
                    take(k.get("chunk_text") or "",
                         "collective memory" if promoted_hit or k.get("promoted")
                         else "knowledge document")
            except MekoError:
                pass
        out = []
        for row in sorted(links.values(), key=lambda r: (r["old"], r["new"])):
            idx = self.ledger.decision(row["old"])
            row["index"] = (idx or {}).get("superseded_by")
            row["agrees_with_index"] = row["index"] == row["new"]
            out.append(row)
        return out

    CANDIDATES = 25   # Meko's own skills fetch about 25 candidates and keep the best few
    KB_STRONG = 0.3   # rerank score at which a knowledge passage counts as evidence

    def _retrieve(self, query: str, cid: str, prompt: str) -> tuple[dict, dict]:
        """One combined context search plus one knowledge-base search.

        ``context_search`` covers memory, documents and past conversations.
        The direct knowledge-base search is needed for two reasons measured on
        Meko Cloud: it ranks ADR passages without the combined search's
        distance cutoff, and it is the only call that returns a memory after
        it has been promoted to collective memory.
        """
        res = self.meko.call("context_search", conversation_id=cid, query=query[:1500],
                             agent_id=self.agent_id, limit=self.CANDIDATES, prompt=prompt[:500])
        res = res if isinstance(res, dict) else {}
        buckets = dict(res.get("results") or {})
        try:
            kb = self.meko.call("knowledgebase_search", conversation_id=cid, query=query[:1500],
                                agent_id=self.agent_id, limit=10)
            buckets["knowledge_direct"] = (kb.get("results") or []) if isinstance(kb, dict) else []
        except MekoError:
            buckets["knowledge_direct"] = []
        return res, buckets

    def _rank_hits(self, buckets: dict) -> tuple[list[tuple[str, str]], list[str]]:
        """Turn Meko's hits into one ranking of decision ids.

        Decision memories are ranked by Meko's fused memory score; a strong
        knowledge-base passage for the same decision lifts it, and a passage
        that came from a promoted memory counts as a direct hit. Memories Meko
        extracted on its own from saved turns carry no decision id and are
        skipped here.
        """
        mem_rank: list[tuple[str, float]] = []
        for m in buckets.get("memory") or []:
            text = m.get("memory") or m.get("data") or ""
            did = (m.get("metadata") or {}).get("decision_id")
            if not did:
                hit = DECISION_RX.search(text)
                did = hit.group(1) if hit else None
            if did and did not in [d for d, _s in mem_rank]:
                mem_rank.append((did, float(m.get("score") or 0)))
        kb_rank: list[tuple[str, float]] = []
        collective: dict[str, float] = {}
        excerpts: list[str] = []
        seen_chunks: set = set()
        for k in (buckets.get("knowledge_direct") or []) + (buckets.get("knowledge_base") or []):
            if k.get("id") in seen_chunks:
                continue
            seen_chunks.add(k.get("id"))
            chunk = k.get("chunk_text") or ""
            score = float(k.get("rerank_score") or 0)
            mem_id = (k.get("metadata_filters") or {}).get("memory_id")
            if mem_id:
                d = self.ledger.by_memory_id(mem_id)
                if d:
                    collective[d["id"]] = max(score, collective.get(d["id"], 0.0))
                continue
            hit = DECISION_ID_RX.search(chunk) or DECISION_RX.search(chunk)
            did = hit.group(1) if hit else None
            if not did:
                adr = ADR_RX.search(chunk)
                did = f"D{adr.group(1)}" if adr else None
            if did:
                if did not in [d for d, _s in kb_rank]:
                    kb_rank.append((did, score))
            elif score >= 0.5:
                excerpts.append(chunk.strip()[:500])
        # A decision's score is its memory score. A strong knowledge-base passage for the
        # same decision lifts it; a weak one is ignored (weak passages were noise in tuning).
        fused: dict[str, float] = {}
        why: dict[str, list[str]] = {}
        for i, (did, score) in enumerate(mem_rank):
            fused[did] = score
            why.setdefault(did, []).append(f"memory #{i + 1}, score {score:.2f}")
        for did, score in kb_rank:
            if score >= self.KB_STRONG:
                fused[did] = max(fused.get(did, 0.0), score) + 0.05
                why.setdefault(did, []).append(f"knowledge base, rerank {score:.2f}")
        for did, score in collective.items():
            fused[did] = fused.get(did, 0.0) + 1.0
            why.setdefault(did, []).append(f"collective memory, rerank {score:.2f}")
        conv = buckets.get("conversation") or {}
        for h in (conv.get("hits") or [])[:2]:
            for did in set(DECISION_RX.findall(json.dumps(h))):
                fused[did] = fused.get(did, 0.0) + 0.02
                why.setdefault(did, []).append("past conversation")
        ranked = sorted(fused.items(), key=lambda kv: (-kv[1], kv[0]))
        return [(did, "; ".join(why[did])) for did, _s in ranked], excerpts[:2]

    @staticmethod
    def _render_brief(task: str, chosen: list[dict], excerpts: list[str], quality: str) -> str:
        if not chosen and not excerpts:
            return ("## Team precedent for this task\n\nNo recorded team decision matches this "
                    "task. Follow the conventions visible in the code; if you make a new "
                    "architectural choice, record it with `precedent learn`.\n")
        lines = ["## Team precedent for this task",
                 "",
                 "These decisions are binding for this change. Cite the ID when you apply one.",
                 ""]
        for c in chosen:
            tag = "" if c["status"] == "active" else f" [{c['status']}]"
            lines.append(f"- **{c['id']}{tag} {c['title']}** - {c['rule']}")
        if excerpts:
            lines += ["", "Related notes from the knowledge base:"]
            lines += [f"> {e}" for e in excerpts]
        return "\n".join(lines) + "\n"

    # --------------------------------------------------------------- review
    def review(self, old: dict[str, str], new: dict[str, str], change_ref: str,
               author_agent: str = "unknown", judge: Callable[[str], str] | None = None) -> Review:
        """Review a change against team precedent and write the trail to Meko."""
        added = checks.added_lines(old, new)
        diff = checks.unified_diff(old, new)
        cid = self.meko.new_conversation(f"review: {change_ref}",
                                         {"kind": "review", "author": author_agent})
        files = sorted({p for p, _n, _t in added})
        surfaced: dict[str, str] = {}
        resolution: list[dict] = []
        for path in files[:self.review_max_files]:
            code = "\n".join(t.strip() for p, _n, t in added if p == path)[:900]
            _res, hits = self._retrieve(
                f"Team decisions that apply to this change in {path}:\n{code}", cid,
                f"review {change_ref} {path}")
            ranked, _ex = self._rank_hits(hits)
            ranked = ranked[:8]
            for did, why in ranked:
                cur = self._resolve_hit(did, cid, hits, resolution)
                if cur and cur["status"] != "superseded":
                    surfaced.setdefault(cur["id"], why)
        findings: list[checks.Finding] = []
        for d in self.ledger.decisions():
            hits = checks.check_decision(d, added)
            findings.extend(hits)
        decisions = {d["id"]: d for d in self.ledger.decisions()}
        waived: list[dict] = []
        if judge:
            # a model's second opinion on each flagged line: an exception the decision allows
            # is waived with its reason; a real break or an unclear answer still blocks
            from . import judge as judge_mod

            flagged = [f for f in findings if f.kind == "ban"]
            ops = judge_mod.opinions(judge, [
                {"decision_id": f.decision_id, "title": decisions[f.decision_id]["title"],
                 "rule": decisions[f.decision_id]["rule"], "file": f.file, "code": f.snippet}
                for f in flagged])
            for f, op in zip(flagged, ops):
                f.opinion = op
                if op["verdict"] == "exception":
                    waived.append({**f.as_dict(), "reason": op["reason"],
                                   "title": decisions[f.decision_id]["title"]})
            findings = [f for f in findings if getattr(f, "opinion", {}).get("verdict") != "exception"]
            findings.extend(self._llm_judge(judge, diff, surfaced, findings + flagged, decisions))
        # every waiver is an appeal against the decision, filed by the judge with its reason;
        # a decision that keeps being waived gets an amendment proposed for a maintainer
        amendments: list[dict] = []
        try:
            settled = {e["ref"] for e in self.ledger.execute(
                "SELECT ref FROM events WHERE kind = 'amendment_proposed'")} if waived else set()
            for w in waived:
                did = w["decision_id"]
                if self.EXCEPTIONS_MARK in (decisions[did].get("rule") or ""):
                    continue   # already amended: its exceptions note covers the judge's waivers
                self._file_appeal(did, w["reason"], change_ref, w["file"], w["line"],
                                  w["snippet"], "judge", author_agent)
                prop = None if did in settled else self._propose_amendment(did)
                if prop:
                    settled.add(did)
                    amendments.append({"decision_id": did, "proposal_id": prop["id"],
                                       "rule": prop["rule"], "appeals": prop["appeals"]})
        except Exception:   # the appeals trail is extra; it must never break a review
            pass
        rid = new_id()
        rows = []
        for f in findings:
            d = decisions.get(f.decision_id, {})
            row = f.as_dict()
            row.update(title=d.get("title", ""), rule=d.get("rule", ""), origin=d.get("origin", ""),
                       memory_id=d.get("memory_id"),
                       surfaced_by="meko" if f.decision_id in surfaced else "ledger scope")
            rows.append(row)
            self.ledger.insert("findings", {
                "id": new_id(), "review_id": rid, "decision_id": f.decision_id,
                "author_agent": author_agent, "kind": f.kind, "file": f.file, "line": f.line,
                "snippet": f.snippet, "surfaced_by": row["surfaced_by"]})
        verdict = "block" if rows else "pass"
        report = self._render_report(change_ref, author_agent, verdict, rows, surfaced, files)
        self._log_resolution(resolution, "review")
        if resolution:
            report += "\n## Superseded decisions met by this review\n\n" + "\n".join(
                f"- {x['old']} -> {x['new']}: read from "
                + ("the supersession record in Meko" if x["path"] == "meko"
                   else "the Postgres index (fallback)") + f" ({x['source']})"
                for x in resolution) + "\n"
        if waived:
            report += "\n## Waived by the model judge\n\n" + "\n".join(
                f"- {w['decision_id']} `{w['file']}`: `{w['snippet'][:90]}`. {w['reason']}"
                for w in waived) + "\n"
            self.ledger.event("waived", rid, self.agent_id,
                              f"{len(waived)} flagged lines judged to be allowed exceptions")
        for a in amendments:
            report += (f"\nAmendment {a['proposal_id']} to {a['decision_id']} was proposed because "
                       f"its lines keep being waived; a maintainer accepts or rejects it with "
                       f"`precedent amend {a['proposal_id']} --accept|--reject`.\n")
        digest = self.meko.put_artifact(f"review-{change_ref}.md".replace("/", "-"),
                                        report.encode("utf-8"), "text/markdown", cid)
        violated = sorted({r["decision_id"] for r in rows})
        self.meko.call(
            "conversation_add_message", conversation_id=cid, agent_id=self.agent_id,
            input=f"Review change {change_ref} by {author_agent} "
                  f"({len(files)} files, {len(added)} added lines)",
            output=report[:8000],
            reasoning=(f"Meko surfaced {', '.join(sorted(surfaced)) or 'no decisions'} for the "
                       f"changed files. Checked every active ledger decision in scope. "
                       f"Verdict {verdict}: " + (", ".join(violated) if violated else
                                                 "no decision is violated") + ". "
                       + " ".join(self._resolution_notes(resolution)))[:1500],
            plan=["Retrieve applicable precedent from Meko per changed file",
                  "Run each decision's check on the added lines",
                  "Store the report as an artifact and the findings in the ledger"],
            metadata=json.dumps({"review_id": rid, "verdict": verdict, "violated": violated,
                                 "artifact_hash": digest, "supersession_paths": resolution}))
        self.ledger.insert("reviews", {
            "id": rid, "change_ref": change_ref, "agent": self.agent_id,
            "author_agent": author_agent, "verdict": verdict, "n_findings": len(rows),
            "artifact_hash": digest, "conversation_id": cid,
            "context_tokens": count_tokens(report)})
        if verdict == "pass":
            # the author's work now follows the rules in force: close its recall notices
            self.recall_ack(author_agent)
        return Review(rid, verdict, rows, report, digest, cid, sorted(surfaced), waived,
                      amendments, resolution)

    @staticmethod
    def _llm_judge(judge: Callable[[str], str], diff: str, surfaced: dict[str, str],
                   known: list[checks.Finding], decisions: dict | None = None) -> list[checks.Finding]:
        """Ask a model about surfaced decisions the regex checks did not flag (a pattern
        cannot see a banned value hidden behind a constant, for example)."""
        already = {f.decision_id for f in known}
        todo = [d for d in surfaced if d not in already]
        if not todo or not diff.strip():
            return []
        known_d = decisions or {}
        rules = "\n".join(f"{d}: {known_d.get(d, {}).get('title', '')}. "
                          f"{known_d.get(d, {}).get('rule', '')}" for d in todo)
        prompt = ("You are a careful code reviewer. Team decisions to check:\n" + rules +
                  "\n\nReply with ONLY a JSON list of objects {\"decision_id\", \"file\", "
                  "\"line\", \"quote\"}, one for each decision that this change clearly breaks "
                  "(quote the line that breaks it), or [] if it breaks none. A decision that does "
                  "not apply to this change is not broken.\n\n" + diff[:6000])
        try:
            raw = judge(prompt)
            data = json.loads(raw[raw.index("["):raw.rindex("]") + 1])
        except (ValueError, TypeError):
            return []
        out = []
        for item in data if isinstance(data, list) else []:
            if isinstance(item, dict) and item.get("decision_id") in todo:
                out.append(checks.Finding(item["decision_id"], "llm", str(item.get("file", "")),
                                          int(item.get("line") or 0),
                                          str(item.get("quote", ""))[:160], "model judgement"))
        return out

    @staticmethod
    def _render_report(change_ref: str, author: str, verdict: str, rows: list[dict],
                       surfaced: dict[str, str], files: list[str]) -> str:
        lines = [f"# Precedent review: {change_ref}", "",
                 f"- Author agent: {author}",
                 f"- Verdict: **{verdict.upper()}**",
                 f"- Files: {', '.join(files) or 'none'}",
                 f"- Precedent surfaced by Meko: {', '.join(sorted(surfaced)) or 'none'}", ""]
        if not rows:
            lines.append("No team decision is violated by this change.")
        for r in rows:
            lines += [f"## {r['decision_id']} {r['title']}",
                      f"`{r['file']}:{r['line']}`  ({r['kind']}, surfaced by {r['surfaced_by']})",
                      "", f"    {r['snippet']}", "",
                      f"Rule: {r['rule']}", f"Why it exists: {r['origin']}",
                      (f"Meko record: memory {r['memory_id']} in the team datapack."
                       if r.get("memory_id") else
                       "Meko record: none stored for this decision (index only)."),
                      f"If this line is a legitimate exception, appeal with a written reason: "
                      f"`precedent appeal {r['decision_id']} --reason \"...\"` (MCP tool "
                      f"precedent_appeal).", ""]
        return "\n".join(lines) + "\n"

    # ---------------------------------------------------------------- learn
    def learn(self, title: str, rule: str, scope: list[str] | None = None,
              ban: list[str] | None = None, require: list[str] | None = None,
              trigger: str | None = None, origin: str = "", decision_id: str | None = None,
              status: str = "proposed", when: str = "") -> dict:
        """Record a decision made in an agent session so every agent inherits it."""
        d = {"id": decision_id or self.ledger.next_decision_id(), "title": title.rstrip("."),
             "rule": rule, "scope": scope or [], "ban": ban or [], "require": require or [],
             "trigger": trigger, "origin": origin, "source": "learned", "when": when,
             "slug": re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")}
        cid = self.meko.new_conversation(f"decision {d['id']}: {title[:60]}",
                                         {"kind": "decision", "agent": self.agent_id})
        self.meko.conversation_id = cid
        mem_id = self._add_memory(d, status)
        # PRECEDENT_RECORD_TURN=0: the trace turn is not saved (the memory, the ledger row and
        # the events are written as before). Default: saved.
        if os.environ.get("PRECEDENT_RECORD_TURN", "1") != "0":
            self.meko.call("conversation_add_message", conversation_id=cid,
                           agent_id=self.agent_id, input=f"Record a team decision: {title}",
                           output=memory_text(d, status),
                           reasoning=(origin or "Recorded during an agent session.")[:1500],
                           plan=["Store the decision as a Meko memory",
                                 "Insert it into the Postgres ledger as " + status],
                           metadata=json.dumps({"decision_id": d["id"]}))
        self.ledger.upsert_decision(d, status=status, memory_id=mem_id, created_by=self.agent_id)
        self.ledger.event("learned", d["id"], self.agent_id, origin[:300])
        self.ledger.event("trace", d["id"], self.agent_id, cid)
        d.update(status=status, memory_id=mem_id, conversation_id=cid)
        return d

    def promote(self, decision_id: str) -> dict:
        """Maintainer step: make a proposed decision law and share it with the team.

        The memory is promoted to Meko collective memory (one-way). Promotion
        is done by the datapack owner or a maintainer.
        """
        d = self.ledger.decision(decision_id)
        if not d:
            raise MekoError(f"unknown decision {decision_id}")
        promoted = False
        detail = ""
        if d.get("memory_id"):
            try:
                self.meko.call("memory_update", memory_id=d["memory_id"],
                               text=memory_text(d, "active"), agent_id=d.get("created_by"))
                res = self.meko.call("memory_promote", memory_ids=[d["memory_id"]],
                                     agent_id=d.get("created_by"))
                promoted = bool(find_key(res, "inserted_ids") or find_key(res, "updated_ids"))
                detail = json.dumps(res)[:200]
            except MekoError as e:
                detail = str(e)[:200]
        self.ledger.set_status(decision_id, "active")
        if promoted:
            self.ledger.mark_collective(decision_id)
        published = self.publish(decision_id)
        self.ledger.event("promoted", decision_id, self.agent_id, detail)
        return {"id": decision_id, "status": "active", "collective_memory": promoted,
                "published": published}

    def publish(self, decision_id: str) -> bool:
        """Put a decision in the shared knowledge base as a one-page record.

        A teammate's agent runs under another Meko account. It cannot search
        the author's private memory, and a promoted memory is only matched by
        keyword. A short document is embedded like any other knowledge file,
        so every member's agent finds the decision by meaning. The record
        carries the decision id; the ledger still decides whether it is law.
        """
        d = self.ledger.decision(decision_id)
        if not d:
            raise MekoError(f"unknown decision {decision_id}")
        when = (d.get("when") or "").strip().rstrip(".")
        text = (f"# Decision {d['id']}: {d['title']}\n\n- Decision ID: {d['id']}\n"
                f"- Applies to: {', '.join(d['scope']) or 'the whole repository'}\n\n"
                f"## Decision\n\nDecision {d['id']}: {d['rule']}\n\n"
                + (f"## Applies when\n\n{when[0].upper() + when[1:]}.\n\n" if when else "")
                + (f"## Why\n\n{d['origin']}\n" if d.get("origin") else ""))
        import tempfile

        folder = Path(tempfile.mkdtemp(prefix="precedent-"))
        path = folder / f"decision-{d['id'].lower()}-{d.get('slug') or 'record'}.md"
        path.write_text(text, encoding="utf-8", newline="\n")
        try:
            cid = self.meko.new_conversation(f"publish {d['id']} to shared knowledge",
                                             {"kind": "publish"})
            self.meko.upload_knowledge(path, cid)
            self.ledger.event("published", decision_id, self.agent_id, path.name)
            return True
        except MekoError:
            return False
        finally:
            path.unlink(missing_ok=True)
            folder.rmdir()

    def supersede(self, old_id: str, title: str, rule: str, **kw: Any) -> dict:
        """Replace a decision. The old memory is rewritten so no agent can
        mistake it for current law, and the ledger records the chain."""
        old = self.ledger.decision(old_id)
        if not old:
            raise MekoError(f"unknown decision {old_id}")
        kw.setdefault("scope", old["scope"])
        new = self.learn(title, rule, status="active",
                         origin=kw.pop("origin", f"Supersedes {old_id}."), **kw)
        self.ledger.supersede(old_id, new["id"], self.agent_id)
        if os.environ.get("PRECEDENT_WRITE_BACK", "1") != "0":
            try:   # teach Meko the reversal; a Meko error must never undo the supersession
                new["write_back"] = self.write_back(old_id)
            except Exception as e:
                new["write_back"] = {"error": str(e)[:200]}
        try:
            r = self.recall(old_id, new["id"])
            new["recall"] = {k: r[k] for k in ("id", "counts", "conversation_id", "artifact_hash")}
        except Exception as e:  # a failed recall must never undo or block the supersession
            new["recall"] = {"error": str(e)[:200]}
        return new

    # ----------------------------------------------------------- write back
    def write_back(self, old_id: str, retire: bool | None = None,
                   verify: int | None = None, records_only: bool = False) -> dict:
        """Teach Meko that a decision was reversed, so its own search says so.

        The ledger already knows; this changes what Meko returns without it:

        - ``memory_update``: the old decision's memory is rewritten to say what replaced it
          (Meko refuses this for a memory that was promoted to collective memory);
        - ``document``: a knowledge-base document is uploaded whose title and first lines
          read "SUPERSEDED by <new id>: <new title>. <new rule>", with the old text below
          as history;
        - ``retire``: only when asked (``retire=True`` or PRECEDENT_WRITE_BACK_RETIRE=1), the
          old decision's own record documents are deleted with
          ``knowledgebase_delete_document``, which cannot be undone;
        - ``memory_add``: when the old memory could not be rewritten, one short memory
          states the reversal;
        - ``verify``: only when asked (``verify=N`` or PRECEDENT_WRITE_BACK_VERIFY=N), up to
          N recent weak searches on the topic are replayed with ``selflearning_verify``
          (each replay is a metered context search);
        - ``record_document`` and ``record_memory``: the supersession record itself, which
          ``brief`` and ``review`` read back: a knowledge document and a memory that both
          begin "Supersession record: <old id> -> <new id>" and give the old rule, the new
          rule, the reason, who reversed it and when. The memory is ADDED, never an edit;
        - ``record_promote``: when the old decision was in collective memory, that added
          record memory is promoted to collective memory too.

        ``records_only`` (used by ``backfill_supersessions``): only the three record steps
        run, for a reversal made before the record existed; the others are reported skipped.

        Every step is guarded and reported; nothing here can undo the supersession.
        """
        led = self.ledger
        old = led.decision(old_id)
        if not old:
            raise MekoError(f"unknown decision {old_id}")
        new = led.resolve(old_id)   # the end of the chain: what is law today
        if not new or new["id"] == old_id or new["status"] == "superseded":
            new = led.decision(old.get("superseded_by") or "")
        if not new:
            raise MekoError(f"{old_id} has not been superseded; there is nothing to write back")
        if retire is None:
            retire = os.environ.get("PRECEDENT_WRITE_BACK_RETIRE") == "1"
        if verify is None:
            raw = os.environ.get("PRECEDENT_WRITE_BACK_VERIFY", "0")
            verify = int(raw) if raw.isdigit() else 0
        cid = None
        try:
            cid = self.meko.new_conversation(f"write back: {old_id} superseded by {new['id']}",
                                             {"kind": "write_back", "agent": self.agent_id})
        except Exception:
            pass   # each step below then fails on its own and says so

        def attempt(fn: Callable[[], dict]) -> dict:
            try:
                out = fn()
                return {"ok": not out.get("failed"), **out}
            except Exception as e:   # a Meko error (or anything else) is a result, not a crash
                return {"ok": False, "error": str(e)[:200]}

        def update_memory() -> dict:
            if not old.get("memory_id"):
                raise MekoError("the old decision has no Meko memory")
            self.meko.call(
                "memory_update", memory_id=old["memory_id"], agent_id=old.get("created_by"),
                conversation_id=cid,
                text=(f"Decision {old_id} (SUPERSEDED by {new['id']}): {old['title']}. No longer "
                      f"in force; follow Decision {new['id']} ({new['title']}): {new['rule']}"))
            return {}

        def upload_record() -> dict:
            import tempfile

            folder = Path(tempfile.mkdtemp(prefix="precedent-"))
            path = folder / f"superseded-{old_id.lower()}-by-{new['id'].lower()}.md"
            path.write_text(self._superseded_record(old, new), encoding="utf-8", newline="\n")
            try:
                info = self.meko.upload_knowledge(
                    path, cid or self.meko.new_conversation(f"write back: {old_id}"))
            finally:
                path.unlink(missing_ok=True)
                folder.rmdir()
            return {"file": path.name, "key": info.get("key"),
                    "already_uploaded": bool(info.get("already_uploaded"))}

        def add_memory() -> dict:
            res = self.meko.call(
                "memory_add", agent_id=self.agent_id, conversation_id=cid,
                text=(f"Decision {old_id} ({old['title']}) is superseded by Decision {new['id']} "
                      f"({new['title']}): {new['rule']}"),
                metadata=json.dumps({"decision_id": new["id"], "kind": "superseded",
                                     "supersedes": old_id}))
            return {"memory_id": find_key(res, "id")}

        steps: dict[str, dict] = {}
        only = {"skipped": "records only: the supersession record is all that is written"}
        steps["memory_update"] = dict(only) if records_only else attempt(update_memory)
        steps["document"] = dict(only) if records_only else attempt(upload_record)
        if records_only:
            steps["retire"] = dict(only)
        elif retire:
            steps["retire"] = attempt(lambda: self._retire_documents(old, cid))
        else:
            steps["retire"] = {"skipped": "the old documents are kept; retire=True (or "
                                          "PRECEDENT_WRITE_BACK_RETIRE=1) deletes them for good"}
        before = [json.loads(e["detail"]) for e in led.execute(
            "SELECT detail FROM events WHERE kind = 'written_back' AND ref = ? ORDER BY created_at",
            (old_id,)) if (e["detail"] or "").startswith("{")]
        if records_only:
            steps["memory_add"] = dict(only)
        elif steps["memory_update"]["ok"]:
            steps["memory_add"] = {"skipped": "the old memory itself now states the reversal"}
        elif any(b.get("memory_add") for b in before):
            steps["memory_add"] = {"skipped": "an earlier write-back already added the memory"}
        else:
            steps["memory_add"] = attempt(add_memory)
        if records_only:
            steps["verify"] = dict(only)
        elif verify:
            steps["verify"] = attempt(lambda: self._verify_searches(old, new, int(verify), cid))
        else:
            steps["verify"] = {"skipped": "each replay is a metered context search; verify=N (or "
                                          "PRECEDENT_WRITE_BACK_VERIFY=N) replays N weak searches"}
        who, when = self._reversal(old_id, new)
        statement = self._supersession_statement(old, new, who, when)

        def record_document() -> dict:
            import tempfile

            folder = Path(tempfile.mkdtemp(prefix="precedent-"))
            path = folder / f"supersession-record-{old_id.lower()}-to-{new['id'].lower()}.md"
            path.write_text(self._supersession_document(old, new, who, when), encoding="utf-8",
                            newline="\n")
            try:
                info = self.meko.upload_knowledge(
                    path, cid or self.meko.new_conversation(f"write back: {old_id}"))
            finally:
                path.unlink(missing_ok=True)
                folder.rmdir()
            return {"file": path.name, "key": info.get("key"),
                    "already_uploaded": bool(info.get("already_uploaded"))}

        def record_memory() -> dict:
            res = self.meko.call(
                "memory_add", agent_id=self.agent_id, conversation_id=cid, text=statement,
                metadata=json.dumps({"decision_id": new["id"], "kind": "supersession",
                                     "old_id": old_id, "new_id": new["id"]}))
            mid = find_key(res, "id")
            if not mid:
                raise MekoError("memory_add returned no id for the supersession record")
            return {"memory_id": mid}

        def record_promote() -> dict:
            res = self.meko.call("memory_promote", conversation_id=cid, agent_id=self.agent_id,
                                 memory_ids=[steps["record_memory"]["memory_id"]])
            if not (find_key(res, "inserted_ids") or find_key(res, "updated_ids")):
                raise MekoError(f"memory_promote did not take the record: {json.dumps(res)[:120]}")
            return {"memory_id": steps["record_memory"]["memory_id"]}

        steps["record_document"] = attempt(record_document)
        earlier = next((b for b in before if b.get("record_memory")
                        and b.get("new") == new["id"]), None)
        if earlier:
            steps["record_memory"] = {"skipped": "an earlier write-back already added the record"}
            steps["record_promote"] = {"skipped": "nothing new to promote"}
        else:
            steps["record_memory"] = attempt(record_memory)
            if not old.get("collective"):
                steps["record_promote"] = {"skipped": "the old decision was not in collective "
                                                      "memory, so the record stays a memory"}
            elif not steps["record_memory"]["ok"]:
                steps["record_promote"] = {"skipped": "the record memory could not be added"}
            else:
                steps["record_promote"] = attempt(record_promote)
        self._chain.pop(old_id, None)
        led.event("written_back", old_id, self.agent_id, json.dumps({
            "new": new["id"], **{k: v.get("ok") for k, v in steps.items()},
            "record_memory_id": steps["record_memory"].get("memory_id")}))
        return {"old": old_id, "new": new["id"], "steps": steps, "conversation_id": cid}

    def backfill_supersessions(self, dry_run: bool = True) -> dict:
        """Write the Meko supersession record for reversals made before the record existed.

        A reversal made before ``write_back`` wrote the record has none in Meko, so ``brief``
        and ``review`` resolve it from the Postgres index. This lists every superseded
        decision whose ledger events show no record written and, unless ``dry_run``, writes
        the record for each (document, memory, promotion when the old decision was
        collective). The plan is read from the ledger alone: a dry run makes no Meko call.
        It trusts the ledger's events; a record written by other means is not seen.
        """
        led = self.ledger
        done = set()
        for e in led.execute("SELECT ref, detail FROM events WHERE kind = 'written_back'"):
            if (e["detail"] or "").startswith("{") and json.loads(e["detail"]).get("record_memory"):
                done.add(e["ref"])
        plan = []
        for d in led.execute("SELECT id FROM decisions WHERE status = 'superseded' ORDER BY id"):
            old = led.decision(d["id"])
            if old["id"] in done or not led.decision(old.get("superseded_by") or ""):
                continue
            plan.append({"old": old["id"], "new": old["superseded_by"],
                         "collective": bool(old.get("collective"))})
        promotes = sum(1 for x in plan if x["collective"])
        out = {"dry_run": dry_run, "missing": plan, "already_recorded": sorted(done),
               "meko_calls": {"conversation_create": len(plan),
                              "knowledgebase_upload_document": len(plan),
                              "memory_add": len(plan), "memory_promote": promotes,
                              "total": 3 * len(plan) + promotes, "conversation_turns": 0}}
        if not dry_run:
            out["written"] = [self.write_back(x["old"], records_only=True) for x in plan]
        return out

    @staticmethod
    def _supersession_statement(old: dict, new: dict, who: str, when: str) -> str:
        """The one statement of a reversal that is stored in Meko as a memory."""
        def one_line(text: str) -> str:
            return " ".join((text or "").split())

        return (f"{RECORD_MARK} {old['id']} -> {new['id']}. Decision {old['id']} "
                f"({one_line(old['title'])}) was superseded by Decision {new['id']} "
                f"({one_line(new['title'])}). Old rule (no longer in force): "
                f"{one_line(old['rule'])} New rule: {one_line(new['rule'])} "
                f"Reason: {one_line(new.get('origin') or '') or 'not recorded'} "
                f"Reversed by {who} on {when[:16].replace('T', ' ')} UTC.")

    @staticmethod
    def _supersession_document(old: dict, new: dict, who: str, when: str) -> str:
        """The knowledge document of a reversal. Every paragraph carries the record line,
        so whichever passage Meko cuts from it can be matched by its exact ids."""
        def one_line(text: str) -> str:
            return " ".join((text or "").split())

        mark = f"{RECORD_MARK} {old['id']} -> {new['id']}"
        return (f"# {mark}\n\n"
                f"{mark}. Decision {old['id']} ({one_line(old['title'])}) was superseded by "
                f"Decision {new['id']} ({one_line(new['title'])}).\n\n"
                f"- Decision ID: {new['id']}\n- Replaces: {old['id']}\n"
                f"- Reversed by: {who}\n- When: {when[:16].replace('T', ' ')} UTC\n"
                f"- Reason: {one_line(new.get('origin') or '') or 'not recorded'}\n\n"
                f"{mark}. New rule, in force (Decision {new['id']}): {one_line(new['rule'])}\n\n"
                f"{mark}. Old rule, no longer in force (Decision {old['id']}): "
                f"{one_line(old['rule'])}\n")

    @staticmethod
    def _superseded_record(old: dict, new: dict) -> str:
        """The document that replaces an old decision's record in the knowledge base. The
        heading carries the new rule, so every passage cut from the document carries it."""
        def one_line(text: str) -> str:
            return " ".join((text or "").split())

        when = one_line(old.get("when") or "").rstrip(".")
        return (f"# SUPERSEDED by {new['id']}: {one_line(new['title'])}. {one_line(new['rule'])}\n\n"
                f"Decision {old['id']} ({one_line(old['title'])}) is no longer in force. "
                f"Follow Decision {new['id']} ({one_line(new['title'])}).\n\n"
                f"- Decision ID: {new['id']}\n- Replaces: {old['id']}\n\n"
                f"## History (superseded, do not follow)\n\n"
                f"Decision {old['id']} was replaced by Decision {new['id']} and is kept here as "
                f"history only. Until then Decision {old['id']} ({one_line(old['title'])}) said: "
                f"{one_line(old['rule'])}\n"
                + (f"\nIt applied when {when}.\n" if when else "")
                + (f"\nWhy it was recorded: {one_line(old['origin'])}\n" if old.get("origin")
                   else ""))

    def _retire_documents(self, old: dict, cid: str | None) -> dict:
        """Delete the knowledge-base documents that are the old decision's own record.

        A document counts only when one of its passages names the decision as its own
        ("Decision ID: D21", or the "Decision D21:" heading that ``publish`` writes).
        Promoted memories and superseding records are never touched.
        """
        res = self.meko.call("knowledgebase_search", conversation_id=cid, agent_id=self.agent_id,
                             query=f"{old['title']}. {old['rule']}"[:1500], limit=10)
        own = re.compile(rf"Decision ID:\s*{re.escape(old['id'])}\b|"
                         rf"\bDecision {re.escape(old['id'])}:")
        docs: list[str] = []
        for k in (res.get("results") or []) if isinstance(res, dict) else []:
            meta = k.get("metadata_filters") or {}
            if isinstance(meta, str):
                try:
                    meta = json.loads(meta)
                except ValueError:
                    meta = {}
            text = k.get("chunk_text") or ""
            if (not k.get("document_id") or (isinstance(meta, dict) and meta.get("memory_id"))
                    or "SUPERSEDED by" in text):
                continue
            if own.search(text) and k["document_id"] not in docs:
                docs.append(k["document_id"])
        deleted, failed = [], []
        for doc in docs:
            try:
                self.meko.call("knowledgebase_delete_document", document_id=doc,
                               conversation_id=cid)
                deleted.append(doc)
            except MekoError as e:
                failed.append({"document_id": doc, "error": str(e)[:160]})
        return {"found": len(docs), "deleted": deleted, "failed": failed}

    def _verify_searches(self, old: dict, new: dict, limit: int, cid: str | None) -> dict:
        """Replay recent weak searches about the reversed decision (Meko self-learning)."""
        def words(text: str) -> set[str]:
            return set(re.findall(r"[a-z][a-z0-9_]{3,}", text.lower()))

        topic = words(f"{old['title']} {old['rule']} {old.get('when') or ''} "
                      f"{new['title']} {new['rule']}")
        log = self.meko.call("selflearning_query_log", band="all", last="14d",
                             conversation_id=cid)
        out = []
        for r in (log.get("rows") or []) if isinstance(log, dict) else []:
            if len(out) >= limit:
                break
            asked = f"{r.get('query') or ''} {r.get('prompt') or ''}"
            if r.get("band") == "high" or not r.get("id") or len(words(asked) & topic) < 3:
                continue
            v = self.meko.call("selflearning_verify", log_id=r["id"], conversation_id=cid)
            v = v if isinstance(v, dict) else {}
            out.append({"log_id": r["id"], "outcome": v.get("outcome"),
                        "before": (v.get("before") or {}).get("band"),
                        "after": (v.get("after") or {}).get("band")})
        return {"replayed": len(out), "results": out}

    # -------------------------------------------------------------- appeals
    APPEAL_THRESHOLD = 3   # open appeals with a written reason before an amendment is proposed
    PROPOSAL_MARK = " Proposed exception: "
    EXCEPTIONS_MARK = " Exceptions: "

    @classmethod
    def appeal_threshold(cls) -> int:
        try:
            return int(os.environ.get("PRECEDENT_APPEAL_THRESHOLD", cls.APPEAL_THRESHOLD))
        except ValueError:
            return cls.APPEAL_THRESHOLD

    def _file_appeal(self, decision_id: str, reason: str, change_ref: str, file: str, line: int,
                     snippet: str, source: str, agent: str) -> dict:
        return self.ledger.insert("appeals", {
            "id": new_id(), "decision_id": decision_id, "agent": agent,
            "change_ref": change_ref or "", "file": file or "", "line": int(line or 0),
            "snippet": (snippet or "")[:300], "reason": " ".join((reason or "").split())[:500],
            "source": source, "state": "open"})

    def appeal(self, decision_id: str, reason: str, change_ref: str = "", file: str = "",
               line: int = 0, snippet: str = "") -> dict:
        """A blocked agent says why its line is a legitimate exception to a decision.

        The appeal does not unblock the change. It is evidence: when a decision collects
        ``APPEAL_THRESHOLD`` open appeals with written reasons (from agents, or from lines
        the model judge waived), an amendment is proposed for a maintainer.
        """
        d = self.ledger.decision(decision_id)
        if not d:
            raise MekoError(f"unknown decision {decision_id}")
        if d["status"] == "superseded":
            cur = self.ledger.resolve(decision_id)
            raise MekoError(f"{decision_id} is no longer in force" + (
                f"; the rule today is {cur['id']}" if cur and cur["id"] != decision_id else ""))
        reason = " ".join((reason or "").split())
        if not reason:
            raise MekoError("an appeal needs a written reason")
        row = self._file_appeal(decision_id, reason, change_ref, file, line, snippet, "agent",
                                self.agent_id)
        self.ledger.event("appealed", decision_id, self.agent_id, reason[:300])
        where = (f" at {file}:{line}" if file else "") + (f" in {change_ref}" if change_ref else "")
        cid = None
        try:
            cid = self.meko.new_conversation(f"appeal against {decision_id}: {d['title'][:50]}",
                                             {"kind": "appeal", "agent": self.agent_id})
            self.meko.call(
                "conversation_add_message", conversation_id=cid, agent_id=self.agent_id,
                input=f"Appeal against Decision {decision_id} ({d['title']}){where}"
                      + (f": `{snippet[:200]}`" if snippet else ""),
                output=f"Appeal {row['id']} filed against Decision {decision_id}. The change "
                       f"stays blocked until a maintainer amends the decision.",
                reasoning=reason[:1500],
                plan=["Record the appeal and its reason in the Postgres ledger",
                      "Propose an amendment once enough appeals have written reasons"],
                metadata=json.dumps({"decision_id": decision_id, "appeal_id": row["id"]}))
        except MekoError:
            pass   # the appeal is in the ledger; the trace is extra
        prop = self._propose_amendment(decision_id)
        n = int(self.ledger.execute(
            "SELECT COUNT(*) AS n FROM appeals WHERE decision_id = ? AND state = 'open'",
            (decision_id,))[0]["n"])
        return {**row, "conversation_id": cid, "open_appeals": n,
                "amendment": prop["id"] if prop else self._open_amendment(decision_id),
                "amendment_proposed_now": bool(prop)}

    def appeals(self, decision_id: str | None = None, state: str | None = "open") -> list[dict]:
        """Appeals on file, oldest first; ``state=None`` lists every state."""
        where, params = [], []
        if decision_id:
            where.append("decision_id = ?")
            params.append(decision_id)
        if state:
            where.append("state = ?")
            params.append(state)
        return self.ledger.execute(
            "SELECT * FROM appeals" + (" WHERE " + " AND ".join(where) if where else "")
            + " ORDER BY created_at, id", params)

    def _open_amendment(self, decision_id: str) -> str | None:
        """The id of the amendment proposed for a decision, while it awaits a maintainer."""
        for e in self.ledger.execute(
                "SELECT detail FROM events WHERE kind = 'amendment_proposed' AND ref = ?"
                " ORDER BY created_at DESC", (decision_id,)):
            prop = self.ledger.decision(e["detail"] or "")
            if prop and prop["status"] == "proposed":
                return prop["id"]
        return None

    @staticmethod
    def _distinct_reasons(reasons: list[str], most: int = 5) -> list[str]:
        seen: set[str] = set()
        out: list[str] = []
        for r in reasons:
            key = re.sub(r"[^a-z0-9 ]+", "", " ".join(r.lower().split()))
            if key and key not in seen and len(out) < most:
                seen.add(key)
                out.append(r.strip().rstrip(".").strip() + ".")
        return out

    def _propose_amendment(self, decision_id: str) -> dict | None:
        """Propose an amendment once the decision has enough reasoned open appeals.

        At most one proposal is ever made for a decision. The proposal is an ordinary
        decision in status ``proposed`` (so it is a Meko memory in the proposal state) and
        carries no check of its own.
        """
        threshold = self.appeal_threshold()
        d = self.ledger.decision(decision_id)
        if threshold <= 0 or not d or d["status"] == "superseded":
            return None
        if self.ledger.execute("SELECT id FROM events WHERE kind = 'amendment_proposed'"
                               " AND ref = ?", (decision_id,)):
            return None
        rows = self.ledger.execute(
            "SELECT reason FROM appeals WHERE decision_id = ? AND state = 'open'"
            " AND reason IS NOT NULL AND reason <> '' ORDER BY created_at, id", (decision_id,))
        if len(rows) < threshold:
            return None
        reasons = self._distinct_reasons([r["reason"] for r in rows])
        rule = (d["rule"].rstrip() + self.PROPOSAL_MARK
                + " ".join(f"({i}) {r}" for i, r in enumerate(reasons, 1)))
        prop = self.learn(f"Amend {decision_id}: {d['title']}", rule, scope=d["scope"],
                          origin=f"Proposed after {len(rows)} appeals against {decision_id}.",
                          status="proposed", when=d.get("when") or "")
        self.ledger.event("amendment_proposed", decision_id, self.agent_id, prop["id"])
        prop.update(amends=decision_id, appeals=len(rows), exceptions=reasons)
        return prop

    def resolve_amendment(self, proposal_id: str, accept: bool) -> dict:
        """Maintainer step: accept or reject a proposed amendment.

        Accept: the original decision is superseded by the amended rule, which keeps the
        original's checks and states the exceptions in words (no pattern is invented, so
        the check still flags an excepted line and the judge or a person waives it).
        Reject: the proposal is closed and the original stands. Either way the appeals
        that led to the proposal are closed with the outcome.
        """
        led = self.ledger
        src = led.execute("SELECT ref FROM events WHERE kind = 'amendment_proposed' AND detail = ?",
                          (proposal_id,))
        prop = led.decision(proposal_id)
        if not src or not prop:
            raise MekoError(f"{proposal_id} is not a proposed amendment")
        if prop["status"] != "proposed":
            raise MekoError(f"amendment {proposal_id} was already accepted or rejected")
        orig_id = src[0]["ref"]
        orig = led.decision(orig_id)
        if not orig:
            raise MekoError(f"unknown decision {orig_id}")
        n = int(led.execute("SELECT COUNT(*) AS n FROM appeals WHERE decision_id = ?"
                            " AND state = 'open'", (orig_id,))[0]["n"])
        base, _mark, exceptions = prop["rule"].partition(self.PROPOSAL_MARK)
        out = {"id": proposal_id, "amends": orig_id, "accepted": bool(accept), "appeals": n,
               "exceptions": exceptions}
        if accept:
            if orig["status"] == "superseded":
                raise MekoError(f"{orig_id} was superseded after the amendment was proposed; "
                                f"reject {proposal_id} instead")
            rule = base.rstrip() + self.EXCEPTIONS_MARK + exceptions
            new = self.supersede(
                orig_id, orig["title"], rule, decision_id=proposal_id, ban=orig["ban"],
                require=orig["require"], trigger=orig.get("trigger"), when=orig.get("when") or "",
                origin=f"Amends {orig_id}: exceptions accepted after {n} appeals.")
            if prop.get("memory_id"):
                try:   # the proposal's own memory is replaced by the active decision's memory
                    self.meko.call("memory_delete_by_id", memory_id=prop["memory_id"],
                                   agent_id=prop.get("created_by"))
                except MekoError:
                    pass
            state, event = "accepted", "amendment_accepted"
            out.update(status="active", rule=rule, title=new["title"],
                       checks={"ban": orig["ban"], "require": orig["require"],
                               "trigger": orig.get("trigger")},
                       write_back=new.get("write_back"), recall=new.get("recall"))
        else:
            led.set_status(proposal_id, "superseded")   # no successor: briefs drop it
            if prop.get("memory_id"):
                try:
                    self.meko.call(
                        "memory_update", memory_id=prop["memory_id"],
                        agent_id=prop.get("created_by"),
                        text=f"Decision {proposal_id} (REJECTED amendment to {orig_id}): not in "
                             f"force. Decision {orig_id} stands unchanged.")
                except MekoError:
                    pass
            state, event = "rejected", "amendment_rejected"
            out.update(status="rejected")
        led.execute("UPDATE appeals SET state = ? WHERE decision_id = ? AND state = 'open'",
                    (state, orig_id))
        led.event(event, orig_id, self.agent_id, proposal_id)
        return out

    # --------------------------------------------------------------- recall
    def recall(self, old_id: str, new_id: str | None = None, tree: dict[str, str] | None = None,
               changes: dict[str, dict[str, str]] | None = None) -> dict:
        """Find the work already done under a decision that was reversed.

        Three kinds of work: sessions that were briefed with the old decision
        (they are told in their next brief), open changes that break the new
        decision (``changes``: change name -> files), and lines already on the
        main branch that break it (``tree``: path -> text).
        """
        led = self.ledger
        old = led.decision(old_id)
        if not old:
            raise MekoError(f"unknown decision {old_id}")
        new_id = new_id or old.get("superseded_by")
        if not new_id:
            raise MekoError(f"{old_id} has not been reversed; there is nothing to recall")
        new = led.decision(new_id)
        if not new:
            raise MekoError(f"unknown decision {new_id}")
        who, when = self._reversal(old_id, new)
        changes = changes or {}
        items: list[dict] = []

        def item(kind: str, state: str, ref: str | None, agent: str | None = None,
                 file: str | None = None, line: int | None = None,
                 snippet: str | None = None) -> None:
            items.append({"kind": kind, "ref": ref, "agent": agent, "file": file, "line": line,
                          "snippet": snippet, "state": state})

        # sessions in flight: every agent session that was briefed with the old decision
        seen: set = set()
        for b in led.execute("SELECT agent, conversation_id, decision_ids, created_at FROM briefs"
                             " ORDER BY created_at"):
            key = (b["agent"], b["conversation_id"])
            if old_id in (b["decision_ids"] or []) and b["created_at"] <= when and key not in seen:
                seen.add(key)
                item("session", "notified", b["conversation_id"], b["agent"])
        # open changes: run the new decision's check on each one
        reviews = led.execute("SELECT change_ref, author_agent, verdict, created_at FROM reviews"
                              " ORDER BY created_at")
        authors = {r["change_ref"]: r["author_agent"] for r in reviews}
        for ref, files in changes.items():
            for f in checks.check_decision(new, checks.added_lines({}, files)):
                item("change", "blocked", ref, authors.get(ref), f.file, f.line, f.snippet)
        # changes that passed review under the old decision and that we were not given to re-check
        for r in reviews:
            ref = r["change_ref"]
            if (r["verdict"] == "pass" and ref not in changes and ("change", ref) not in seen
                    and old["created_at"] <= r["created_at"] <= when):
                seen.add(("change", ref))
                item("change", "open", ref, r["author_agent"])
        # lines already on the main branch that the new decision bans
        for f in checks.check_decision(new, checks.added_lines({}, tree or {})):
            if f.kind == "ban":
                item("shipped", "open", f"{f.file}:{f.line}", None, f.file, f.line, f.snippet)

        rid = _fresh_id()
        led.insert("recalls", {"id": rid, "old_id": old_id, "new_id": new_id,
                               "issued_by": self.agent_id})
        items = [led.insert("recall_items", {"id": _fresh_id(), "recall_id": rid, **it})
                 for it in items]
        counts = {k: sum(1 for it in items if it["kind"] == k)
                  for k in ("session", "change", "shipped")}
        led.event("recalled", old_id, self.agent_id,
                  f"recall {rid}: reversed by {new_id}; {counts['session']} sessions, "
                  f"{counts['change']} changes, {counts['shipped']} shipped lines")
        receipt = self._render_recall(old, new, who, when, items)
        cid = digest = None
        try:
            cid = self.meko.new_conversation(f"recall: {old_id} reversed by {new_id}",
                                             {"kind": "recall", "agent": self.agent_id})
            # PRECEDENT_RECORD_TURN=0: the receipt is not saved as a conversation turn (the
            # ledger rows, the memory and the artifact are written as before)
            if os.environ.get("PRECEDENT_RECORD_TURN", "1") != "0":
                self.meko.call(
                    "conversation_add_message", conversation_id=cid, agent_id=self.agent_id,
                    input=f"Recall the work done under {old_id}, which was reversed by {new_id}",
                    output=receipt[:8000],
                    reasoning=(f"{old_id} was reversed by {new_id} ({who}, {when[:16]}). Found "
                               f"{counts['session']} sessions briefed with the old decision, "
                               f"{counts['change']} changes and {counts['shipped']} shipped lines "
                               f"that need attention.")[:1500],
                    plan=["List the sessions that were briefed with the old decision",
                          "Run the new decision's check on open changes and on the main branch",
                          "Store the recall, tell the affected sessions and keep the receipt"],
                    metadata=json.dumps({"recall_id": rid, "old_id": old_id, "new_id": new_id,
                                         "counts": counts}))
            self.meko.call(
                "memory_add", agent_id=self.agent_id,
                text=(f"RECALL: Decision {old_id} ({old['title']}) was reversed by Decision "
                      f"{new_id} ({new['title']}). {new['rule']} "
                      f"Reason: {new.get('origin') or 'not recorded'}"),
                metadata=json.dumps({"decision_id": new_id, "kind": "recall", "recalls": old_id}))
            digest = self.meko.put_artifact(f"recall-{old_id}-{new_id}.md", receipt.encode("utf-8"),
                                            "text/markdown", cid)
        except MekoError:
            pass  # the recall and its items are already in the ledger; the trace is extra
        return {"id": rid, "old": old_id, "new": new_id, "counts": counts, "items": items,
                "receipt": receipt, "conversation_id": cid, "artifact_hash": digest}

    def _reversal(self, old_id: str, new: dict) -> tuple[str, str]:
        """Who reversed a decision and when, from the ledger's supersession event."""
        rows = self.ledger.execute(
            "SELECT agent, created_at FROM events WHERE kind = 'superseded' AND ref = ?"
            " ORDER BY created_at DESC", (old_id,))
        if rows:
            return rows[0]["agent"] or "unknown", rows[0]["created_at"]
        return new.get("created_by") or "unknown", new["created_at"]

    def recall_notice(self, agent_id: str, conversation_id: str | None = None) -> str | None:
        """The notice for an agent (or one of its sessions) that was briefed with a
        decision that has since been reversed; None when no recall applies."""
        rows = self.ledger.execute(
            """SELECT DISTINCT r.old_id, r.new_id FROM recall_items i
               JOIN recalls r ON r.id = i.recall_id
               WHERE i.kind = 'session' AND i.state <> 'fixed' AND (i.agent = ? OR i.ref = ?)
               ORDER BY r.old_id, r.new_id""", (agent_id, conversation_id or ""))
        parts = []
        for r in rows:
            old, new = self.ledger.decision(r["old_id"]), self.ledger.decision(r["new_id"])
            if not old or not new:
                continue
            who, when = self._reversal(old["id"], new)
            parts.append(
                f"{old['id']} ({old['title']}) was reversed by {new['id']} ({new['title']}). "
                f"You were briefed with the old rule; check the work you did under it.\n"
                f"Old rule: {old['rule']}\n"
                f"New rule: {new['rule']}\n"
                f"Reason: {new.get('origin') or 'not recorded'}\n"
                f"Reversed by {who} on {when[:16].replace('T', ' ')} UTC.")
        return "\n\n".join(parts) or None

    def recall_delivered(self, agent_id: str, conversation_id: str | None = None) -> int:
        """Record that the open notice was shown to an agent (or one of its sessions).

        One ``recall_delivered`` event per session item, written the first time
        only; the event's time is the delivery time. Returns how many were new.
        """
        rows = self.ledger.execute(
            """SELECT i.id FROM recall_items i
               WHERE i.kind = 'session' AND i.state <> 'fixed' AND (i.agent = ? OR i.ref = ?)
                 AND NOT EXISTS (SELECT 1 FROM events e
                                 WHERE e.kind = 'recall_delivered' AND e.ref = i.id)""",
            (agent_id, conversation_id or ""))
        for r in rows:
            self.ledger.event("recall_delivered", r["id"], agent_id,
                              "recall notice shown to the session")
        return len(rows)

    def recall_ack(self, agent_id: str, recall_id: str | None = None) -> int:
        """Mark an agent's notified sessions ``fixed`` (for one recall, or for all), so
        later briefs stop carrying the notice. Returns how many sessions were closed."""
        where, params = "kind = 'session' AND agent = ? AND state <> 'fixed'", [agent_id]
        if recall_id:
            where, params = where + " AND recall_id = ?", params + [recall_id]
        n = int(self.ledger.execute(
            f"SELECT COUNT(*) AS n FROM recall_items WHERE {where}", params)[0]["n"])
        if n:
            self.ledger.execute(f"UPDATE recall_items SET state = 'fixed' WHERE {where}", params)
            self.ledger.event("recall_acked", recall_id or agent_id, agent_id,
                              f"{n} session(s) marked fixed")
        return n

    @staticmethod
    def _render_recall(old: dict, new: dict, who: str, when: str, items: list[dict]) -> str:
        sessions = [i for i in items if i["kind"] == "session"]
        blocked = [i for i in items if i["kind"] == "change" and i["state"] == "blocked"]
        unchecked = [i for i in items if i["kind"] == "change" and i["state"] == "open"]
        shipped = [i for i in items if i["kind"] == "shipped"]
        lines = [f"# Recall: {old['id']} was reversed by {new['id']}", "",
                 "## What changed and why", "",
                 f"- Old rule ({old['id']} {old['title']}): {old['rule']}",
                 f"- New rule ({new['id']} {new['title']}): {new['rule']}",
                 f"- Why: {new.get('origin') or 'no reason was recorded'}",
                 f"- Reversed by {who} on {when[:16].replace('T', ' ')} UTC", "",
                 "## Who was told", ""]
        if sessions:
            lines.append("These agent sessions were given the old rule. Each one sees a recall "
                         "notice at the top of its next brief.")
            lines += [f"- {i['agent']} (session {i['ref']})" for i in sessions]
        else:
            lines.append("No agent session was given the old rule.")
        lines += ["", "## What was stopped", ""]
        if blocked:
            lines.append("These open changes break the new rule and must be fixed before they "
                         "merge.")
            lines += [f"- {i['ref']}" + (f" by {i['agent']}" if i["agent"] else "")
                      + f": `{i['file']}:{i['line']}`  `{i['snippet']}`" for i in blocked]
        else:
            lines.append("No open change breaks the new rule.")
        if unchecked:
            lines += ["", "These changes passed review while the old rule was in force and were "
                          "not checked again here. Someone should look at them."]
            lines += [f"- {i['ref']} by {i['agent'] or 'unknown'}" for i in unchecked]
        lines += ["", "## What already shipped and where", ""]
        if shipped:
            lines.append("These lines on the main branch break the new rule and are still to "
                         "be fixed.")
            lines += [f"- `{i['file']}:{i['line']}`  `{i['snippet']}`" for i in shipped]
        else:
            lines.append("No line on the main branch breaks the new rule (or the main branch "
                         "was not given to check).")
        return "\n".join(lines) + "\n"

    # ----------------------------------------------------------------- tidy
    def tidy(self, dry_run: bool = False) -> dict:
        """Keep the datapack's memory to decisions.

        Meko extracts memories from every saved turn. For a decision store
        those are echoes of tickets ("User requests implementing ..."), and
        they outrank the decisions themselves on the next similar task. The
        turns stay searchable as conversations; only the echo memories go.
        A memory is kept when the ledger points at it or its text is a
        decision.
        """
        keep_ids = {r["memory_id"] for r in self.ledger.execute(
            "SELECT memory_id FROM decisions WHERE memory_id IS NOT NULL")}
        page, seen, removed, kept = 1, 0, 0, 0
        victims: list[tuple[str, str | None]] = []
        while True:
            res = self.meko.call("memory_get_all", page=page, page_size=100)
            mems = res.get("memories", []) if isinstance(res, dict) else []
            for m in mems:
                seen += 1
                text = m.get("data") or m.get("memory") or ""
                if m.get("id") in keep_ids or DECISION_RX.search(text):
                    kept += 1
                else:
                    victims.append((m["id"], m.get("agent_id")))
            if not mems or page >= int(res.get("total_pages") or 1):
                break
            page += 1
        if not dry_run:
            for mem_id, agent in victims:
                try:
                    self.meko.call("memory_delete_by_id", memory_id=mem_id, agent_id=agent)
                    removed += 1
                except MekoError:
                    pass
            if removed:
                self.ledger.event("tidied", "memory", self.agent_id,
                                  f"removed {removed} extracted echoes, kept {kept} decisions")
        return {"seen": seen, "kept": kept, "echoes": len(victims), "removed": removed}

    # ----------------------------------------------------------------- gaps
    def gaps(self, last: str = "14d") -> dict:
        """Meko self-learning: which agent searches came back short, and why."""
        status = self.meko.call("selflearning_status", last=last)
        log = self.meko.call("selflearning_query_log", band="all", last=last)
        rows = log.get("rows", []) if isinstance(log, dict) else []
        return {"quality": status.get("quality", {}), "breakdown": status.get("breakdown", {}),
                "open_fixes": status.get("open_fixes", []),
                "todos": [t for t in status.get("todos", []) if t.get("state") == "todo"],
                "searches": rows}

    def verify_gap(self, log_id: str) -> dict:
        """Replay one weak search after context was added (before vs after)."""
        return self.meko.call("selflearning_verify", log_id=log_id)

    # ---------------------------------------------------------------- trace
    def trace_run(self, conversation_id: str, prompt: str, result: dict, label: str = "") -> None:
        """Attach a coding agent's turn and its real token usage to the trace."""
        msg = self.meko.call(
            "conversation_add_message", conversation_id=conversation_id, agent_id=self.agent_id,
            input=prompt[:4000], output=(result.get("text") or "(no text output)")[:6000],
            reasoning=(f"{label} Agent {result.get('agent')} / {result.get('model')} finished in "
                       f"{result.get('steps')} steps and {result.get('seconds')}s.")[:1000],
            metadata=json.dumps({k: result.get(k) for k in (
                "agent", "model", "steps", "seconds", "prompt_tokens", "output_tokens")}))
        self.meko.call("track_token_usage", conversation_id=conversation_id, name="LLM Response",
                       input_tokens=int(result.get("prompt_tokens") or 0),
                       output_tokens=int(result.get("output_tokens") or 0),
                       model=str(result.get("model") or ""),
                       message_id=find_key(msg, "message_id"))

    # -------------------------------------------------------------- explain
    PORTAL = "https://cloud.mekodata.ai/datapacks/{dp}/conversations/{cid}"

    def explain(self, decision_id: str) -> dict:
        """Everything needed to answer "why did the agent do that?" for one decision:
        what it says, who recorded it and in which session, what it replaced or was
        replaced by, how it is checked, how often it was broken and by whom, and the
        Meko traces to open."""
        d = self.ledger.decision(decision_id)
        if not d:
            raise MekoError(f"unknown decision {decision_id}")
        led = self.ledger
        events = led.execute("SELECT kind, agent, detail, created_at FROM events WHERE ref = ?"
                             " ORDER BY created_at", (decision_id,))
        trace = next((e["detail"] for e in events if e["kind"] == "trace"), None)
        if trace is None:
            try:  # decisions recorded before traces were kept: find the session by its title
                convs = self.meko.call("conversation_list", limit=200)
                items = convs.get("conversations", convs) if isinstance(convs, dict) else convs
                for c in items or []:
                    if str(c.get("title", "")).startswith(f"decision {decision_id}:"):
                        trace = c.get("id") or c.get("conversation_id")
                        break
            except MekoError:
                trace = None
        replaces = [r["id"] for r in led.execute(
            "SELECT id FROM decisions WHERE superseded_by = ? ORDER BY id", (decision_id,))]
        current = led.resolve(decision_id)
        broken = led.execute(
            """SELECT f.author_agent AS agent, COUNT(DISTINCT f.review_id) AS reviews,
                      COUNT(*) AS findings FROM findings f WHERE f.decision_id = ?
               GROUP BY f.author_agent ORDER BY COUNT(*) DESC""", (decision_id,))
        last = led.execute(
            """SELECT f.file, f.line, f.snippet, r.change_ref, r.conversation_id, r.artifact_hash,
                      f.created_at FROM findings f JOIN reviews r ON r.id = f.review_id
               WHERE f.decision_id = ? ORDER BY f.created_at DESC LIMIT 3""", (decision_id,))
        briefs = led.execute("SELECT decision_ids, agent, conversation_id, created_at FROM briefs"
                             " ORDER BY created_at DESC")
        used = [b for b in briefs if decision_id in (b["decision_ids"] or [])]
        dp = getattr(self.meko, "datapack_id", "") or ""
        appeals = led.execute("SELECT state, COUNT(*) AS n FROM appeals WHERE decision_id = ?"
                              " GROUP BY state", (decision_id,))
        by_state = {a["state"]: int(a["n"]) for a in appeals}

        def link(cid):
            return self.PORTAL.format(dp=dp, cid=str(cid).replace("-", "")) if cid else None

        return {
            "id": d["id"], "title": d["title"], "rule": d["rule"], "status": d["status"],
            "applies_when": d.get("when") or "", "scope": d["scope"],
            "recorded_by": d.get("created_by"), "recorded_at": d.get("created_at"),
            "origin": d.get("origin") or "", "source_trace": link(trace),
            "collective_memory": bool(d.get("collective")), "memory_id": d.get("memory_id"),
            "document": d.get("kb_doc"),
            "superseded_by": d.get("superseded_by"), "replaces": replaces,
            "law_today": current["id"] if current else None,
            "checks": {"ban": d["ban"], "require": d["require"], "trigger": d.get("trigger")},
            "history": [{"when": e["created_at"][:16], "event": e["kind"], "by": e["agent"]}
                        for e in events if e["kind"] not in ("trace", "resolved")],
            "resolution": self.resolution_counts(decision_id)["links"],
            "broken_by": broken,
            "recent_findings": [{"change": f["change_ref"], "where": f"{f['file']}:{f['line']}",
                                 "code": f["snippet"], "review_trace": link(f["conversation_id"]),
                                 "report_artifact": f["artifact_hash"]} for f in last],
            "briefs_that_carried_it": len(used),
            "appeals": sum(by_state.values()), "open_appeals": by_state.get("open", 0),
            "amendment": self._open_amendment(decision_id),
            "last_brief": ({"agent": used[0]["agent"], "trace": link(used[0]["conversation_id"]),
                            "when": used[0]["created_at"][:16]} if used else None),
        }

    @staticmethod
    def render_explain(x: dict) -> str:
        lines = [f"# {x['id']} {x['title']}", "", x["rule"], ""]
        state = x["status"].upper()
        if x["superseded_by"]:
            state += f" - superseded by {x['superseded_by']} (law today: {x['law_today']})"
        lines.append(f"Status       {state}"
                     + ("  [collective memory]" if x["collective_memory"] else ""))
        if x["replaces"]:
            lines.append(f"Replaces     {', '.join(x['replaces'])}")
        lines.append(f"Recorded by  {x['recorded_by']} on {str(x['recorded_at'])[:10]}")
        if x["origin"]:
            lines.append(f"Why          {x['origin']}")
        if x["applies_when"]:
            lines.append(f"Applies when {x['applies_when']}")
        if x["source_trace"]:
            lines.append(f"Source trace {x['source_trace']}")
        chk = x["checks"]
        if chk["ban"] or chk["require"]:
            lines.append("Checked by   " + "; ".join(
                ([f"must not match {p}" for p in chk["ban"]])
                + ([f"must contain {p}" for p in chk["require"]])))
        if x["history"]:
            lines.append("History      " + "  ->  ".join(
                f"{h['event']} by {h['by']} ({h['when'][5:]})" for h in x["history"]))
        for r in x.get("resolution") or []:
            lines.append(
                f"Resolved     {r['old']} -> {r['new']}: {r['meko']} time(s) from the supersession "
                f"record in Meko, {r['postgres']} from the Postgres index (fallback); last in a "
                f"{r['last_via']}: {r['last_source']}")
        if not x.get("resolution") and (x["superseded_by"] or x["replaces"]):
            lines.append("Resolved     no brief or review has met this reversal since the path "
                         "was recorded")
        lines.append("")
        if x["broken_by"]:
            lines.append("Broken by    " + "; ".join(
                f"{b['agent']}: {b['findings']} finding(s) in {b['reviews']} review(s)"
                for b in x["broken_by"]))
            for f in x["recent_findings"]:
                lines.append(f"  {f['change']}  {f['where']}  {f['code'][:80]}")
                if f["review_trace"]:
                    lines.append(f"    review trace {f['review_trace']}")
        else:
            lines.append("Broken by    nobody yet")
        if x.get("appeals"):
            lines.append(f"Appeals      {x['appeals']} filed, {x['open_appeals']} open"
                         + (f"; amendment {x['amendment']} is proposed (precedent amend "
                            f"{x['amendment']} --accept|--reject)" if x.get("amendment") else ""))
        lines.append(f"In briefs    {x['briefs_that_carried_it']} brief(s) carried it"
                     + (f"; last for {x['last_brief']['agent']} ({x['last_brief']['when'][5:]})"
                        f" {x['last_brief']['trace']}" if x["last_brief"] else ""))
        return "\n".join(lines) + "\n"

    def stats(self) -> dict:
        return {"ledger_backend": self.ledger.backend,
                "decisions": self.ledger.execute(
                    "SELECT status, COUNT(*) AS n FROM decisions GROUP BY status ORDER BY status"),
                "tokens": self.ledger.token_summary(),
                "repeat_mistakes": [r for r in self.ledger.repeat_mistakes() if r["findings"]],
                "agents": self.ledger.agent_scorecard(),
                "supersessions_resolved": self.resolution_counts(),
                "events": self.ledger.execute(
                    "SELECT kind, COUNT(*) AS n FROM events GROUP BY kind ORDER BY kind")}
