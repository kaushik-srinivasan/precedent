"""The decision ledger: relational truth that sits beside Meko's semantic memory.

Meko answers "what is relevant to this task?". The ledger answers the
questions a vector index cannot: is this decision still law or was it
superseded, which paths does it govern, how is it checked, and how often has
each agent broken it. It lives in the datapack's own Postgres (Meko AMP);
SQLite is used for tests and for the offline demo. One SQL dialect subset
serves both.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any, Iterable

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS decisions (
        id TEXT PRIMARY KEY, slug TEXT, title TEXT NOT NULL, rule TEXT NOT NULL,
        source TEXT NOT NULL, status TEXT NOT NULL, superseded_by TEXT,
        scope TEXT NOT NULL, ban TEXT NOT NULL, require TEXT NOT NULL, trigger_rx TEXT,
        origin TEXT, memory_id TEXT, kb_doc TEXT, created_by TEXT, collective INTEGER DEFAULT 0, applies_when TEXT,
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS briefs (
        id TEXT PRIMARY KEY, task TEXT, agent TEXT, conversation_id TEXT, decision_ids TEXT,
        match_quality TEXT, context_tokens INTEGER, baseline_tokens INTEGER,
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS reviews (
        id TEXT PRIMARY KEY, change_ref TEXT, agent TEXT, author_agent TEXT, verdict TEXT,
        n_findings INTEGER, artifact_hash TEXT, conversation_id TEXT, context_tokens INTEGER,
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS findings (
        id TEXT PRIMARY KEY, review_id TEXT NOT NULL, decision_id TEXT NOT NULL,
        author_agent TEXT, kind TEXT, file TEXT, line INTEGER, snippet TEXT,
        surfaced_by TEXT, created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS events (
        id TEXT PRIMARY KEY, kind TEXT NOT NULL, ref TEXT, agent TEXT, detail TEXT,
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)""",
    # a recall: the work done under a decision that was later reversed
    """CREATE TABLE IF NOT EXISTS recalls (
        id TEXT PRIMARY KEY, old_id TEXT NOT NULL, new_id TEXT NOT NULL, issued_by TEXT,
        created_at TEXT NOT NULL)""",
    # kind: session | change | shipped.  state: notified | blocked | open | fixed.
    """CREATE TABLE IF NOT EXISTS recall_items (
        id TEXT PRIMARY KEY, recall_id TEXT NOT NULL, kind TEXT NOT NULL, ref TEXT, agent TEXT,
        file TEXT, line INTEGER, snippet TEXT, state TEXT NOT NULL, created_at TEXT NOT NULL)""",
    # an appeal against a decision: a blocked agent's, or a line the model judge waived.
    # source: agent | judge.  state: open | accepted | rejected.
    """CREATE TABLE IF NOT EXISTS appeals (
        id TEXT PRIMARY KEY, decision_id TEXT NOT NULL, agent TEXT, change_ref TEXT, file TEXT,
        line INTEGER, snippet TEXT, reason TEXT, source TEXT NOT NULL, state TEXT NOT NULL,
        created_at TEXT NOT NULL)""",
]

JSON_COLS = {"scope", "ban", "require", "decision_ids"}
_STOP = {"the", "and", "for", "with", "that", "this", "from", "are", "when", "into", "add", "new",
         "create", "returns", "return", "returning", "ledgerline", "dict", "str", "list", "its",
         "has", "have", "must", "not", "each", "every", "all", "one", "per", "which", "then",
         "should", "function", "handler", "request", "file", "code", "use", "using", "can"}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def new_id() -> str:
    return uuid.uuid4().hex[:16]


class Ledger:
    """A small DB-API wrapper that speaks to Postgres (psycopg) or SQLite."""

    def __init__(self, dsn: str = ":memory:"):
        self.dsn = dsn
        self.is_pg = dsn.startswith(("postgres://", "postgresql://")) or "host=" in dsn
        if self.is_pg:
            import psycopg  # imported lazily so SQLite users need no driver

            self._conn = psycopg.connect(dsn, autocommit=True, connect_timeout=30)
            schema = os.environ.get("PRECEDENT_LEDGER_SCHEMA", "")
            if schema:
                # one Postgres, several ledgers: each project or experiment gets a schema
                if not schema.replace("_", "").isalnum():
                    raise ValueError("PRECEDENT_LEDGER_SCHEMA must be alphanumeric")
                cur = self._conn.cursor()
                cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
                cur.execute(f"SET search_path TO {schema}")
                cur.close()
        else:
            if dsn != ":memory:":
                os.makedirs(os.path.dirname(os.path.abspath(dsn)), exist_ok=True)
            self._conn = sqlite3.connect(dsn)
            self._conn.isolation_level = None
        for stmt in SCHEMA:
            self.execute(stmt)

    @classmethod
    def from_env(cls) -> "Ledger":
        """Postgres when AMP_* (or PRECEDENT_LEDGER_DSN) is configured, else SQLite."""
        dsn = os.environ.get("PRECEDENT_LEDGER_DSN")
        if not dsn and os.environ.get("AMP_HOST") and os.environ.get("AMP_PASSWORD"):
            dsn = ("host={AMP_HOST} port={port} user={user} password={AMP_PASSWORD} "
                   "dbname={db} sslmode=require").format(
                port=os.environ.get("AMP_PORT", "5432"), user=os.environ.get("AMP_USER", "admin"),
                db=os.environ.get("AMP_DB", "postgres"), **os.environ)
        return cls(dsn or os.environ.get("PRECEDENT_LEDGER_SQLITE", ".precedent/ledger.db"))

    @property
    def backend(self) -> str:
        return "postgres (Meko AMP)" if self.is_pg else "sqlite"

    # ------------------------------------------------------------- plumbing
    def execute(self, sql: str, params: Iterable[Any] = ()) -> list[dict]:
        if self.is_pg:
            sql = sql.replace("?", "%s")
        cur = self._conn.cursor()
        try:
            cur.execute(sql, tuple(params))
            if cur.description is None:
                return []
            cols = [c[0] for c in cur.description]
            return [self._decode(dict(zip(cols, row))) for row in cur.fetchall()]
        finally:
            cur.close()

    @staticmethod
    def _decode(row: dict) -> dict:
        for k in JSON_COLS & row.keys():
            if isinstance(row[k], str):
                try:
                    row[k] = json.loads(row[k])
                except ValueError:
                    pass
        return row

    def insert(self, table: str, row: dict) -> dict:
        row = dict(row)
        row.setdefault("created_at", now())
        enc = {k: (json.dumps(v) if k in JSON_COLS else v) for k, v in row.items()}
        cols = ", ".join(enc)
        marks = ", ".join("?" for _ in enc)
        self.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(enc.values()))
        return row

    def reset(self) -> None:
        """Delete every row (the demo and the benchmark start from a clean ledger)."""
        for t in ("decisions", "briefs", "reviews", "findings", "events", "meta", "recalls",
                  "recall_items", "appeals"):
            self.execute(f"DELETE FROM {t}")

    def close(self) -> None:
        self._conn.close()

    # ------------------------------------------------------------ decisions
    def upsert_decision(self, d: dict, status: str = "active", memory_id: str | None = None,
                        created_by: str = "seed") -> dict:
        self.execute("DELETE FROM decisions WHERE id = ?", (d["id"],))
        return self.insert("decisions", {
            "id": d["id"], "slug": d.get("slug"), "title": d["title"], "rule": d["rule"],
            "source": d.get("source", "learned"), "status": status, "superseded_by": None,
            "scope": d.get("scope") or [], "ban": d.get("ban") or [],
            "require": d.get("require") or [], "trigger_rx": d.get("trigger"),
            "origin": d.get("origin"), "memory_id": memory_id, "kb_doc": d.get("doc"),
            "created_by": created_by, "applies_when": d.get("when") or "",
            "created_at": d.get("created_at") or now()})

    def decision(self, decision_id: str) -> dict | None:
        rows = self.execute("SELECT * FROM decisions WHERE id = ?", (decision_id,))
        return self._shape(rows[0]) if rows else None

    def decisions(self, statuses: tuple[str, ...] = ("active", "proposed")) -> list[dict]:
        marks = ", ".join("?" for _ in statuses)
        rows = self.execute(
            f"SELECT * FROM decisions WHERE status IN ({marks}) ORDER BY id", statuses)
        return [self._shape(r) for r in rows]

    @staticmethod
    def _shape(row: dict) -> dict:
        row["trigger"] = row.pop("trigger_rx", None)
        row["when"] = row.pop("applies_when", None) or ""
        return row

    def next_decision_id(self) -> str:
        rows = self.execute("SELECT id FROM decisions")
        nums = [int(r["id"][1:]) for r in rows if r["id"][1:].isdigit()]
        return f"D{(max(nums) + 1 if nums else 1):02d}"

    def resolve(self, decision_id: str) -> dict | None:
        """Follow the supersession chain to the decision that is law today."""
        seen: set[str] = set()
        cur = self.decision(decision_id)
        while cur and cur["status"] == "superseded" and cur.get("superseded_by"):
            if cur["id"] in seen:
                break
            seen.add(cur["id"])
            cur = self.decision(cur["superseded_by"])
        return cur

    def supersede(self, old_id: str, new_id_: str, agent: str = "maintainer") -> None:
        self.execute("UPDATE decisions SET status = 'superseded', superseded_by = ? WHERE id = ?",
                     (new_id_, old_id))
        self.event("superseded", old_id, agent, f"superseded by {new_id_}")

    def mark_collective(self, decision_id: str) -> None:
        """The decision's memory was promoted to Meko collective memory."""
        self.execute("UPDATE decisions SET collective = 1 WHERE id = ?", (decision_id,))

    def has_collective(self) -> bool:
        rows = self.execute("SELECT COUNT(*) AS n FROM decisions WHERE collective = 1"
                            " AND status <> 'superseded'")
        return bool(rows[0]["n"])

    def by_memory_id(self, memory_id: str) -> dict | None:
        rows = self.execute("SELECT * FROM decisions WHERE memory_id = ?", (memory_id,))
        return self._shape(rows[0]) if rows else None

    def set_status(self, decision_id: str, status: str, memory_id: str | None = None) -> None:
        if memory_id:
            self.execute("UPDATE decisions SET status = ?, memory_id = ? WHERE id = ?",
                         (status, memory_id, decision_id))
        else:
            self.execute("UPDATE decisions SET status = ? WHERE id = ?", (status, decision_id))

    def export_decisions(self) -> list[dict]:
        """Every decision row, for a snapshot that CI can load without database access."""
        return self.execute("SELECT * FROM decisions ORDER BY id")

    def import_decisions(self, rows: list[dict]) -> int:
        """Replace the decisions table with a snapshot (used with the SQLite ledger in CI)."""
        self.execute("DELETE FROM decisions")
        for r in rows:
            self.insert("decisions", r)
        return len(rows)

    LEXICAL_WORDS = 80   # a whole hook prompt (boilerplate, path, ticket) fits

    @staticmethod
    def lexical_floor(n_words: int) -> float:
        """The lowest Postgres ``ts_rank`` that counts as a match for an OR query of
        ``n_words`` words. ``ts_rank`` divides an OR query's score by the number of query
        words, so a fixed floor (0.02, tuned on five-word tasks) could not be reached by any
        decision when a tool's hook sent its whole prompt. The floor scales with the query:
        unchanged up to five words, the same matched weight (about two matching words) above."""
        return 0.1 / max(5, n_words)

    def lexical(self, text: str, limit: int = 3) -> list[dict]:
        """Decisions whose wording matches ``text``, best first.

        Postgres full-text search over title, rule and applies-when when the
        ledger is in Postgres; a plain word-overlap score in SQLite. Used to
        fill a brief when Meko returns too little, for example for a teammate
        whose account cannot search the author's private memories.
        """
        # in order of appearance, not alphabetical: a cut-off must not depend on spelling
        words = list(dict.fromkeys(w for w in re.findall(r"[a-z][a-z0-9_]{2,}", text.lower())
                                   if w not in _STOP))[:self.LEXICAL_WORDS]
        if not words:
            return []
        if self.is_pg:
            rows = self.execute(
                """SELECT id, ts_rank(to_tsvector('english', title || ' ' || rule || ' ' ||
                                      COALESCE(applies_when, '')), to_tsquery('english', ?)) AS rank
                   FROM decisions WHERE status <> 'superseded'
                   ORDER BY rank DESC, id LIMIT ?""", (" | ".join(words), limit))
            return [r for r in rows if float(r["rank"]) > self.lexical_floor(len(words))]
        scored = []
        for d in self.decisions():
            hay = set(re.findall(r"[a-z][a-z0-9_]{2,}",
                                 f"{d['title']} {d['rule']} {d.get('when') or ''}".lower()))
            overlap = len(hay & set(words))
            if overlap >= 2:
                scored.append({"id": d["id"], "rank": overlap / (len(words) ** 0.5)})
        return sorted(scored, key=lambda r: (-r["rank"], r["id"]))[:limit]

    # --------------------------------------------------------------- events
    def event(self, kind: str, ref: str, agent: str, detail: str = "") -> None:
        self.insert("events", {"id": new_id(), "kind": kind, "ref": ref, "agent": agent,
                               "detail": detail})

    def set_meta(self, key: str, value: Any) -> None:
        self.execute("DELETE FROM meta WHERE key = ?", (key,))
        self.execute("INSERT INTO meta (key, value) VALUES (?, ?)", (key, json.dumps(value)))

    def get_meta(self, key: str, default: Any = None) -> Any:
        rows = self.execute("SELECT value FROM meta WHERE key = ?", (key,))
        return json.loads(rows[0]["value"]) if rows else default

    # -------------------------------------------------------------- metrics
    def hot_decisions(self, limit: int = 3) -> list[dict]:
        """Decisions broken most often: the ones worth repeating in every brief."""
        return self.execute(
            """SELECT f.decision_id AS id, COUNT(*) AS violations,
                      COUNT(DISTINCT f.author_agent) AS agents
               FROM findings f JOIN decisions d ON d.id = f.decision_id
               WHERE d.status <> 'superseded'
               GROUP BY f.decision_id
               HAVING COUNT(*) >= 2
               ORDER BY COUNT(*) DESC, f.decision_id LIMIT ?""", (limit,))

    def repeat_mistakes(self) -> list[dict]:
        """Per decision: how many reviews caught it, and across how many agents."""
        return self.execute(
            """SELECT d.id, d.title, d.source, d.status,
                      COUNT(DISTINCT f.review_id) AS reviews_hit,
                      COUNT(f.id) AS findings,
                      COUNT(DISTINCT f.author_agent) AS agents
               FROM decisions d LEFT JOIN findings f ON f.decision_id = d.id
               GROUP BY d.id, d.title, d.source, d.status ORDER BY findings DESC, d.id""")

    def agent_scorecard(self) -> list[dict]:
        return self.execute(
            """SELECT r.author_agent AS agent, COUNT(*) AS reviews,
                      SUM(CASE WHEN r.verdict = 'pass' THEN 1 ELSE 0 END) AS passed,
                      SUM(r.n_findings) AS findings
               FROM reviews r GROUP BY r.author_agent ORDER BY r.author_agent""")

    def token_summary(self) -> dict:
        rows = self.execute(
            """SELECT COUNT(*) AS briefs, COALESCE(SUM(context_tokens), 0) AS sent,
                      COALESCE(SUM(baseline_tokens), 0) AS baseline FROM briefs""")
        r = rows[0]
        sent, base = int(r["sent"]), int(r["baseline"])
        return {"briefs": int(r["briefs"]), "tokens_sent": sent, "tokens_if_stuffed": base,
                "tokens_saved": base - sent,
                "saved_pct": round(100 * (base - sent) / base, 1) if base else 0.0}
