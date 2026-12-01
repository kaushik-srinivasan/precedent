"""Precedent as an MCP server (stdio), for any coding agent.

Exposes tools on top of the Meko datapack: ``precedent_brief``,
``precedent_review``, ``precedent_appeal``, ``precedent_learn``, ``precedent_explain``,
``precedent_recall_notice``, ``precedent_recall_ack`` and ``precedent_stats``. The agent
identity is taken from ``PRECEDENT_AGENT_ID`` so every trace in Meko shows
which tool acted.

    claude mcp add precedent -- precedent-mcp
    # opencode.json: {"mcp": {"precedent": {"type": "local", "command": ["precedent-mcp"]}}}
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from . import __version__, checks

TOOLS = [
    {"name": "precedent_brief",
     "description": "Call BEFORE writing or changing code. Returns the team decisions (with IDs) "
                    "that govern the task, retrieved from the team's shared Meko memory and "
                    "checked against the decision ledger so nothing superseded is returned. "
                    "It starts with a recall notice when a decision you were given earlier "
                    "has since been reversed.",
     "inputSchema": {"type": "object", "required": ["task"], "properties": {
         "task": {"type": "string", "description": "What you are about to build or change."},
         "files": {"type": "array", "items": {"type": "string"},
                   "description": "Paths you expect to touch."}}}},
    {"name": "precedent_review",
     "description": "Review a change against team precedent. Give the directory holding the code "
                    "before the change and the directory holding it after. Returns findings with "
                    "the decision each one violates and why that decision exists.",
     "inputSchema": {"type": "object", "required": ["base", "head"], "properties": {
         "base": {"type": "string"}, "head": {"type": "string"},
         "ref": {"type": "string", "description": "Name of the change, e.g. PR-42."},
         "author": {"type": "string", "description": "Agent that wrote the change."}}}},
    {"name": "precedent_appeal",
     "description": "Call when a review blocked your change on a decision and the line is a "
                    "legitimate exception (the framework requires this form, the decision's "
                    "own text allows it). Give the decision id and a written reason. The "
                    "change stays blocked; when a decision collects enough reasoned appeals, "
                    "an amendment is proposed for a maintainer.",
     "inputSchema": {"type": "object", "required": ["decision", "reason"], "properties": {
         "decision": {"type": "string", "description": "Decision id, e.g. D12."},
         "reason": {"type": "string", "description": "Why this case is an exception."},
         "ref": {"type": "string", "description": "Name of the change, e.g. PR-42."},
         "file": {"type": "string"}, "line": {"type": "integer"},
         "snippet": {"type": "string", "description": "The blocked line."}}}},
    {"name": "precedent_learn",
     "description": "Record a decision the team just made (from a review comment, an incident or "
                    "a design discussion) so that every other coding agent follows it. It is "
                    "stored as proposed until a maintainer promotes it.",
     "inputSchema": {"type": "object", "required": ["title", "rule"], "properties": {
         "title": {"type": "string"}, "rule": {"type": "string"},
         "origin": {"type": "string", "description": "Why: the PR, incident or session."},
         "when": {"type": "string", "description": "Situations it applies to, starting with "
                                                   "'code ...', e.g. 'code sends a webhook'."},
         "scope": {"type": "array", "items": {"type": "string"}},
         "ban": {"type": "array", "items": {"type": "string"},
                 "description": "Regexes that must not appear in added code."},
         "require": {"type": "array", "items": {"type": "string"}},
         "trigger": {"type": "string"}}}},
    {"name": "precedent_explain",
     "description": "Explain one team decision: what it says, which agent recorded it and in "
                    "which session, what it replaced or was replaced by, how it is checked, who "
                    "broke it, and the Meko traces to open.",
     "inputSchema": {"type": "object", "required": ["decision"], "properties": {
         "decision": {"type": "string", "description": "Decision id, e.g. D12."}}}},
    {"name": "precedent_recall_notice",
     "description": "Check whether a decision this agent was briefed with has since been "
                    "reversed. Returns the notice (old rule, new rule, reason, who reversed it "
                    "and when) or 'no recall applies'.",
     "inputSchema": {"type": "object", "properties": {
         "agent": {"type": "string", "description": "Agent id (default: the calling agent)."},
         "conversation": {"type": "string",
                          "description": "Trace id of an earlier brief, if known."}}}},
    {"name": "precedent_recall_ack",
     "description": "Call after you have checked the work you did under a reversed decision "
                    "and brought it in line with the new rule. Closes the recall notice so "
                    "later briefs stop carrying it.",
     "inputSchema": {"type": "object", "properties": {
         "agent": {"type": "string", "description": "Agent id (default: the calling agent)."},
         "recall": {"type": "string",
                    "description": "Recall id, to close one recall only."}}}},
    {"name": "precedent_stats",
     "description": "Team memory metrics from the Postgres ledger: tokens saved, repeat mistakes "
                    "per decision, review pass rate per agent.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def handle_tool(p, name: str, a: dict) -> str:
    if name == "precedent_brief":
        b = p.brief(a["task"], files=a.get("files"))
        return (b.text + f"\n(precedent: {b.tokens} tokens instead of {b.baseline_tokens}; "
                         f"match {b.match_quality}; trace {b.conversation_id})")
    if name == "precedent_review":
        r = p.review(checks.read_tree(a["base"]), checks.read_tree(a["head"]),
                     a.get("ref") or os.path.basename(a["head"].rstrip("/\\")),
                     author_agent=a.get("author") or p.agent_id)
        return r.report + f"\nartifact {r.artifact_hash}"
    if name == "precedent_appeal":
        r = p.appeal(a["decision"], a["reason"], change_ref=a.get("ref", ""),
                     file=a.get("file", ""), line=int(a.get("line") or 0),
                     snippet=a.get("snippet", ""))
        return (f"Appeal {r['id']} filed against {a['decision']} ({r['open_appeals']} open). "
                "Your change stays blocked until a maintainer amends the decision."
                + (f" Amendment {r['amendment']} is proposed and awaits a maintainer."
                   if r["amendment"] else ""))
    if name == "precedent_learn":
        d = p.learn(a["title"], a["rule"], scope=a.get("scope"), ban=a.get("ban"),
                    require=a.get("require"), trigger=a.get("trigger"), origin=a.get("origin", ""),
                    when=a.get("when", ""))
        return f"Recorded {d['id']} (proposed): {d['title']}. Every agent's next brief includes it."
    if name == "precedent_explain":
        return p.render_explain(p.explain(a["decision"]))
    if name == "precedent_recall_notice":
        agent = a.get("agent") or p.agent_id
        notice = p.recall_notice(agent, a.get("conversation"))
        if notice and agent == p.agent_id:   # shown to the agent itself, not looked up for it
            p.recall_delivered(agent, a.get("conversation"))
        return notice or "no recall applies"
    if name == "precedent_recall_ack":
        agent = a.get("agent") or p.agent_id
        n = p.recall_ack(agent, a.get("recall"))
        return (f"Acknowledged: {n} recall notice(s) closed for {agent}." if n
                else f"no open recall notice for {agent}")
    if name == "precedent_stats":
        return json.dumps(p.stats(), indent=2, default=str)
    raise ValueError(f"unknown tool {name}")


def serve(p, stdin=sys.stdin, stdout=sys.stdout) -> None:
    """Speak newline-delimited JSON-RPC 2.0 (the MCP stdio transport)."""
    def send(msg: dict) -> None:
        stdout.write(json.dumps(msg) + "\n")
        stdout.flush()

    from .hook import NOTICE_HEADING, describe, log_line

    # PRECEDENT_MCP_TOOLS: offer only these tools (comma-separated). PRECEDENT_MCP_LOG: a file
    # that gets one JSON line per tool call (the server's own record of what it returned).
    only = {t.strip() for t in os.environ.get("PRECEDENT_MCP_TOOLS", "").split(",") if t.strip()}
    log = os.environ.get("PRECEDENT_MCP_LOG")

    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            continue
        mid, method = req.get("id"), req.get("method")
        if mid is None:
            continue  # a notification
        result: Any
        try:
            if method == "initialize":
                result = {"protocolVersion": (req.get("params") or {}).get("protocolVersion",
                                                                          "2025-03-26"),
                          "capabilities": {"tools": {}},
                          "serverInfo": {"name": "precedent", "version": __version__}}
            elif method == "tools/list":
                result = {"tools": [t for t in TOOLS if not only or t["name"] in only]}
            elif method == "tools/call":
                params = req.get("params") or {}
                name = params.get("name", "")
                try:
                    if only and name not in only:
                        raise ValueError(f"tool {name} is not offered by this server")
                    text = handle_tool(p, name, params.get("arguments") or {})
                    result = {"content": [{"type": "text", "text": text}]}
                    log_line(log, {"event": "tool", "tool": name, "agent": p.agent_id,
                                   "args_head": json.dumps(params.get("arguments") or {})[:200],
                                   **describe(f"{NOTICE_HEADING}\n\n{text}" if name ==
                                              "precedent_recall_notice" and text !=
                                              "no recall applies" else text),
                                   "supersession_paths": list(getattr(p, "last_resolution", []))
                                   if name == "precedent_brief" else []})
                except Exception as e:  # tool errors go back to the model, not the transport
                    result = {"content": [{"type": "text", "text": f"precedent error: {e}"}],
                              "isError": True}
                    log_line(log, {"event": "error", "tool": name, "agent": p.agent_id,
                                   "error": str(e)[:300]})
            elif method == "ping":
                result = {}
            else:
                send({"jsonrpc": "2.0", "id": mid,
                      "error": {"code": -32601, "message": f"method not found: {method}"}})
                continue
            send({"jsonrpc": "2.0", "id": mid, "result": result})
        except Exception as e:  # pragma: no cover - defensive
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Precedent MCP server (stdio)")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--agent")
    args = ap.parse_args(argv)
    from .cli import build

    serve(build(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
