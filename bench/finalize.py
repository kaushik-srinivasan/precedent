"""Fill docs/METRICS.md (and any {{PLACEHOLDER}} left in README.md and
docs/MEKO_USAGE.md) from the raw benchmark rows, the ledger and the story.

    python -m bench.finalize --label main
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from statistics import mean

from precedent.agents import find_opencode
from precedent.cli import build

from .report import ARM_NAME, ARM_ORDER, load, markdown, summarise

ROOT = Path(__file__).resolve().parent.parent
# The README's first screen (cc15a, after the comparison with the best-scoring pack): one claim sentence with its
# proofs inline, then this block: the cross-repository result for BOTH tools as measured (Experiment 7). The picture
# follows, then README_MORE: the per-criterion table, whose rows carry the evidence on record (pull request #6, the
# block across two vendors' tools, the open-source catch), and ONE line of limits that links docs/DETAILS.md.
README_BLOCK = """**Across repositories** (Experiments 7 and 7b, pre-registered). {{E7_BOTH_SHORT}} ([method](docs/METRICS.md) · [other numbers](docs/DETAILS.md#the-other-numbers))
"""

README_MORE = """**[Limits](docs/DETAILS.md#honest-limits):** {{LIMITS_LINE}}.

| Judging criterion | Where to look |
|---|---|
| Use of Meko (30%) | [One datapack for every agent](docs/MEKO_USAGE.md): knowledge base, memory, collective memory, traced conversations, artifacts, self-learning ({{SL_LOW}} to {{SL_HIGH}} on a replayed search), the ledger in its Postgres ([diagram](docs/meko-brain.svg)) |
| Impact and usefulness (25%) | [PR #6]({{PR6_URL}}) went from green to red with no new commit ([red status run]({{PR6_RUN}}) · [checks]({{PR6_CHECKS}}) · [evidence](bench/results/pr6-evidence.json); red check runs: [PR #7]({{PR7_CHECKS}})). A real merged change, [Backstage #{{OSS_PULL}}]({{OSS_URL}}), is {{OSS_VERDICT}} ([replay, no key](https://kaushik-srinivasan.github.io/precedent/replay.html)) |
| Technical execution (20%) | Aider and Claude Code on one Meko memory: the file Aider wrote, untouched, is blocked by Claude Code's reversal ([transcript](demo/transcripts/two_tools_live.json) · [Experiment 5b](docs/DETAILS.md#the-other-numbers), exploratory); offline tests, [registered experiments](docs/PREREG.md) |
| Innovation (15%) | A [decision ledger](docs/ARCHITECTURE.md) beside vector memory: what replaced what, recalls, [who was told](docs/DETAILS.md#what-the-data-shows-precedent-on-meko-adds) |
| Presentation (10%) | [Replay, no key](https://kaushik-srinivasan.github.io/precedent/replay.html) · [guided demo](https://kaushik-srinivasan.github.io/precedent/) · [trace page](https://kaushik-srinivasan.github.io/precedent/trace.html) · [video script](VIDEO_SCRIPT.md) · [live frame](docs/two-tools-block.jpg) |
"""

# DETAILS.md opens the way the README does: the claim, the cross-repository result for both tools as measured, what
# is on record, the parts of Meko by name, and where every limit is.
DETAILS_LEAD = """**{{LEAD_CLAIM}}** Old rules stop reaching your agents, and code written to an old rule is stopped in
review, with the reason.

**Measured across repositories** (Experiments 7 and 7b, pre-registered; [METRICS.md](METRICS.md)). {{E7_BOTH}}

**On record, below:** a block across two vendors' tools, and [pull request #6]({{PR6_URL}}), which turned red with no new
commit. **On Meko:** one datapack serves every agent, through its knowledge base, memory, collective memory, traced
conversations, artifacts, self-learning ({{SL_LOW}} to {{SL_HIGH}} on a replayed search) and the ledger in its Postgres
([how each part is used](#how-precedent-uses-each-part-of-meko)). **Limits:** every one is under
[Honest limits](#honest-limits), with our own control (Experiment 6) and both runs of the second tool in full.
"""

# Where Precedent stands next to a synced rules file or a shared rules repository (cc16): what that approach does well
# (our own control), what it did not cover in what we measured, and what was not tested. No claim beyond the experiments.
DETAILS_BESIDE = """## Works with a shared rules repository; covers what it cannot

Many teams already keep their agents' rules in one synced file or in a shared rules repository, sometimes with a
hook that re-reads it. Precedent does not ask you to drop that: in Experiments 4 and 7 the agents briefed by
Precedent worked with the repository's own rules files still in place. This section says what we measured about
that approach, what it did not cover in what we measured, and what we did not test.

**What it does well (measured).** For an agent session already mid-task when a rule is reversed, {{CONTROL}}
(Experiment 6, our own control, registered before it ran: Claude Code with one model and a prompt hook that re-reads
a rules file rewritten the moment the rule changes; no Precedent, no Meko). On that outcome it did the same as
Precedent's recall in Experiment 5 ({{E5_RUN2}}). For in-flight sessions of that tool, a rules file kept in sync, with a re-read
hook is enough.

**What it did not cover, in what we measured.**

- **Files not in sync across tools (Experiment 4).** {{PLAIN_RESULT}} ({{PLAIN_SOURCE}}.)
- **A rule changed in another repository (Experiments 7 and 7b, both tools).** {{E7_BOTH}} The control arm's files
  were old by construction: nobody copied the change into the second repository.
- **Pull requests already open.** [Pull request #6]({{PR6_URL}}): {{PR6}}, with no new commit. One pull request on
  record, not an experiment.
- **Lines already shipped.** In Experiment 5's secondary outcome {{SHIPPED}} (run offline on the stand-in for Meko).
- **A record of who was told.** The [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) names
  the sessions that were given the old rule. Shown, not measured against the control.
- **A human gate.** A decision an agent learns is recorded as a proposal; a person promotes it to Meko's collective
  memory, and an exception to a rule needs a written reason (`precedent appeal`). Shown, not measured against the control.

**What was NOT tested.** An organisation-wide shared rules repository or package that every repository pulls in, and
pre-commit hooks as such (the hook in Experiment 6 is a prompt hook inside one coding tool, not a commit hook). Either
may close some of the gaps above. We have no data on them and make no claim about them; `precedent bootstrap`
reading such a repository's documents was not tried either. The counts are small and from one or two tools and
models each: [Honest limits](#honest-limits).
"""

# What the README's first screen carried until cc12 and no longer does: every other number, with its label.
DETAILS_OTHER = """## The other numbers

The README's first screen carries the cross-repository result for both tools and the evidence on record. These are the numbers, each with its label.

- **The drift result, both passes.** {{PLAIN_RESULT}} ({{PLAIN_SOURCE}}.)
- **Experiment 6, the skeptic's control, both counts.** {{CONTROL_C}} (control: {{K_PAT}} of {{K_N}} by pattern, {{K_READ}} of {{K_N}} once read; Wilson interval {{K_LO}}% to {{K_HI}}%; the hook printed the updated file at step 2 in {{K_HOOK}} of {{K_N}} sessions). Fisher exact against the recorded arms of Experiment 5, which ran a day earlier: p = {{K_P_FILE_PAT}} by pattern and {{K_P_FILE_READ}} after reading against the rules file that was not updated; p = {{K_P_REC}} against Precedent's recall.
- **Experiment 7, a rule reversed in one repository, work in another.** {{E7_C}} ({{X7_TOOL}} with `{{X7_MODEL}}`, {{X7_N}} tickets per arm; registered before any session ran). {{E7_DETAIL}} [Method and every reading](METRICS.md).
- **Experiment 5, a rules file that was not updated against the recall.** {{E5_RUN2_C}}. {{PLAIN_5B}}
- **A second agent family.** An {{E5B}}.
- **Shipped lines.** In Experiment 5's secondary outcome {{SHIPPED}} (run offline on the stand-in for Meko; the three it missed are ones a pattern cannot see).
- **With no reversal,** {{BASE_FILE}}.
- **Prompt cost.** {{PROMPT_COST}}: {{BASE_FILE}}.
- **One real open-source catch.** [Backstage #{{OSS_PULL}}]({{OSS_URL}}), a real merged change written to a rule reversed {{OSS_DAYS}} full days earlier: {{OSS_VERDICT}}, {{OSS_NEW}} new line; a rules file frozen before the reversal: {{OSS_FROZEN}} lines flagged.
- **Pull request #6:** {{PR6}}, with no new commit.

Tables, drift and the judging criteria follow below; every caveat is under [Honest limits](#honest-limits).
"""

DETAILS_BLOCK = """| | Without Precedent | With Precedent |
|---|---|---|
| **Tickets where the agent wrote code to a rule the team had reversed** (four tools, one rules file each, each reversal written into one file) | {{DR_STALE}} of {{DR_N}} ({{DR_PCT}}%) | **{{DR_PREC}} of {{DR_PREC_N}}** |
| **Team decisions broken by agents** ({{ALL_RUNS}} graded runs, {{ALL_MODELS}} free models) | {{A_NONE}} decision checks failed with no shared context | **{{A_PREC}} with Precedent** (p {{P_NP_ALL}}) |
| **Prompt tokens per run, for the same compliance** | {{SP_RATIO}}x with a complete rules file | **1x** |

- **Rules files drift; the ledger does not.** A team uses four coding tools, each with its own
  rules file. Fifteen decisions are reversed and each reversal is written into one of the four
  files, as happens when whoever made the change updates the file of the tool they use.
  Agents handed their tool's file wrote code to a reversed rule on {{DR_STALE}} of {{DR_N}}
  tickets: every ticket whose rule was stale in their own file, although the updated rule was
  in another file in the same repository and the agents noticed the contradiction. The agent
  that also got a Precedent brief wrote to the current rule on {{DR_PREC_N}} of {{DR_PREC_N}},
  with the same stale `AGENTS.md` in front of it (pre-registered; Fisher exact p < 0.001;
  Claude Code sessions, one session per arm). A later pass of 75 independent runs (headless
  Claude Code, `claude-haiku-5-5`) gave {{DRC_STALE}} of {{DRC_N}} against {{DRC_PREC}} of {{DRC_PREC_N}} (p = 0.0001): one run with
  the brief followed the stale `AGENTS.md` instead, and runs handed another tool's file often
  followed `AGENTS.md` on disk, not their own. The free-model pass is not complete.
- **A reversal reaches work that is already under way.** Fifteen sessions per arm wrote a
  plan, the rule was reversed, and the same session was told to implement. Counted: sessions
  that shipped the old rule with a rules file, against sessions that did with the recall notice.
  {{E5_RUN2_C}}.
  {{E5_RUN1_C}}.
  Pre-registered; one agent tool and model, headless Claude Code with `claude-haiku-5-5`;
  Fisher exact p < 0.001 in both runs.
- **The stale rule never reaches the agent.** {{FC_N}} decisions were reversed. The old rule was still in what the
  agent was handed {{FC_FILE}} times out of {{FC_N}} with a rules file, {{FC_RET}} of {{FC_N}} with
  Meko's hits used as they come, and {{FC_PREC}} of {{FC_N}} with Precedent, which resolves every hit
  against the ledger. With agents in the loop, on three reversed decisions, the agent working
  from the repository's rules file wrote the old rule 3 times out of 3 and the agent working
  from a Precedent brief never did; `precedent review` then blocked the stale changes with the
  decision and the reason.
- **Agents follow team decisions.** {{BASE_NONE}}
  (Fisher exact p {{P_NP_ALL}}). That baseline is an agent given nothing. The other baseline is a
  different comparison: {{BASE_FILE}}.
- **It costs less context.** A complete rules file made agents read {{SP_RATIO}}x the prompt
  tokens per run (95% interval {{SP_LO}}x to {{SP_HI}}x) for the same compliance, and from 20 to
  200 decisions it grows from {{SC_F20}} to {{SC_F200}} tokens while the brief stays near
  {{SC_B200}}.
- **Review is patterns plus a model judge.** Regular-expression checks flagged 60 lines in
  Backstage's merged pull requests, of which one was a real break. A free-tier model judge
  (`precedent review --judge`) waived {{J_WAIVED}} of the {{J_EXC}} false alarms, each with a
  written reason, and kept the real one. On the benchmark's own violations it kept
  {{J_CTRL_KEPT}} of {{J_CTRL}}; the one it waived is a line our regrade had already found to be
  a grader error. It also caught a stale timeout hidden behind a named constant that the
  pattern had passed.
- **One ticket, design to merge:** [pull request #2](https://github.com/kaushik-srinivasan/precedent/pull/2)
  was designed by a Claude Code agent from its brief, implemented by an OpenCode agent, blocked
  by the review check for an unsigned webhook, fixed and merged.
- **A rule changed while a pull request was open:** [pull request #6]({{PR6_URL}}) is one
  commit (`{{PR6_SHA}}`). {{PR6_C}}
  ({{PR6_DAY}}; commit `{{PR6_MAIN_SHA}}` on main changed the ledger in between). The red mark is a
  commit status posted by [the run that re-reviewed the open pull requests]({{PR6_RUN}}); the
  pull request's own two check runs stay green on its [checks tab]({{PR6_CHECKS}}). Every time
  and link, as the public API returned them: [pr6-evidence.json](../bench/results/pr6-evidence.json).
- **See a blocked pull request with red checks:** [pull request #7]({{PR7_CHECKS}}) is
  {{PR7}}. It is a demonstration, opened to stay blocked and never merged
  ([pr7-evidence.json](../bench/results/pr7-evidence.json), as the public API returned it).
- **Two people, two accounts:** a teammate's separate Meko account gets the decision in its
  brief and is blocked by it in review ([docs/MEKO_USAGE.md](MEKO_USAGE.md)).
- **Learn once, apply everywhere:** a decision recorded from a Claude Code session was enforced
  by the review agent minutes later, then followed, unprompted, by an OpenCode agent on another
  model ([transcript](../demo/transcripts/story.json)).
- **Meko's self-learning loop:** the first webhook search scored 0.21 (weak) in Meko's search
  log; after the decision was added, Meko's replay scored 0.83 (strong).

Method, raw data and every caveat: [docs/METRICS.md](METRICS.md). Where Precedent ties or
came back null is listed under [Honest limits](#honest-limits).

### Caveats for the three README results

- **Row 1, Experiment 5.** Headless Claude Code (`claude-haiku-5-5`, paid key), {{R5T_N}} sessions
  per arm, run twice; the counts are sessions that shipped the old rule with a rules file,
  against sessions that did with the recall notice.
  {{E5_RUN2_C}}
  (the hook was installed in each workspace; the by-pattern count is the registered one, the
  other is after every unclear file was read).
  {{E5_RUN1_C}}
  (no hook was installed). Both runs: one tool and one model.
  {{E5B_C}}
  (Experiment 5b, registered before it ran: Aider {{B_VERSION}} with Google's `{{B_MODEL}}` on the free
  tier; the notice is in a file Aider loads by its own configuration, refreshed by a Precedent
  command that the runner starts, so this is not a hook; counts and Wilson intervals only
  ({{B_FILE_LO}}% to {{B_FILE_HI}}% against {{B_REC_LO}}% to {{B_REC_HI}}%), no test, pooled with nothing). OpenCode over MCP got through only
  {{R5T_OC_N}} sessions per arm on capped free models: counts, not evidence.
  The store was an existing datapack because the account could not create another, and
  global instructions and hooks were kept out of every arm. Deviations:
  [PREREG](PREREG.md), "Experiment 5, second pass" and "Experiment 5b".
- **Row 2, the Backstage catch.** One case, found by searching the pull requests merged after
  the reversal. It is not pre-registered and it is outside Experiment 3's sample and window,
  so that experiment's count does not change. `precedent review` ran offline on the in-process
  stand-in for Meko and flagged {{OSS_N}} lines, of which {{OSS_NEW}} is a new use; the others are an older
  import that the same pull request moved between files. The package already used
  `node-fetch`, and a maintainer could call the line a justified exception. Nothing was posted
  on the repository. More: [One real catch on a real repository](#one-real-catch-on-a-real-repository).
  Run it without a key: `precedent replay --case backstage`.
- **Row 3, drift.** Two passes, both shown. The first, one session per arm: {{DR_STALE}} of {{DR_N}} against
  {{DR_PREC}} of {{DR_PREC_N}}. The second, {{DRC_RUNS}} independent runs: {{DRC_STALE}} of {{DRC_N}} against {{DRC_PREC}} of {{DRC_PREC_N}}; the one
  briefed run followed the stale `AGENTS.md`. The free-model pass is not complete.
- **Row 2, the baseline with no reversal.** Two different baselines, never to be mixed.
  {{BASE_NONE}}
  (an agent given nothing). And {{BASE_FILE}};
  there the brief costs 1x prompt tokens against {{SP_RATIO}}x for the complete rules file.
"""

METERS = {"context_searches": 1000, "kb_searches": 1000, "memory_searches": 1000,
          "conversation_turns": 1000, "memory_adds": 10000}



def _extra_values() -> dict:
    from .stats import wilson

    """Figures from the experiments that have their own result files."""
    res = ROOT / "bench" / "results"
    out = {}
    ctx = json.loads((res / "stale-contexts.json").read_text("utf-8"))["summary"]
    out.update(FC_N=ctx["precedent"]["of"], FC_FILE=ctx["adr_log"]["stale_in_context"],
               FC_RET=ctx["retrieval"]["stale_in_context"], FC_PREC=ctx["precedent"]["stale_in_context"],
               FC_RET_CUR=ctx["retrieval"]["current_in_context"],
               FC_PREC_CUR=ctx["precedent"]["current_in_context"])
    j = json.loads((res / "judge-eval.json").read_text("utf-8"))["summary"]
    out.update(J_EXC=j["backstage"]["exceptions"], J_WAIVED=j["backstage"]["exceptions_waived"],
               J_LEFT=j["backstage"]["blocking_after_judge"], J_CTRL=j["ledgerline"]["lines"],
               J_CTRL_KEPT=j["ledgerline"]["real_breaks_kept"])
    d = json.loads((res / "drift-reading.json").read_text("utf-8"))
    t = d["after_reading"]
    out.update(DR_STALE=d["tools_pooled_stale"], DR_N=d["tools_pooled_n"],
               DR_PCT=round(100 * d["tools_pooled_stale"] / d["tools_pooled_n"]),
               DR_LO=round(100 * wilson(d["tools_pooled_stale"], d["tools_pooled_n"])[0]),
               DR_HI=round(100 * wilson(d["tools_pooled_stale"], d["tools_pooled_n"])[1]),
               DR_PREC_HI=round(100 * wilson(t["precedent"]["stale"], t["precedent"]["n"])[1]),
               DR_RAW=d["by_pattern_alone"]["tools_pooled_stale"],
               DR_PREC=t["precedent"]["stale"], DR_PREC_N=t["precedent"]["n"],
               **{f"DR_{k.upper()}": f"{v['stale']} of {v['n']}" for k, v in t.items()})
    c = d["passes"]["C"]
    out.update(DRC_STALE=c["after_reading"]["tools_pooled_stale"], DRC_N=c["after_reading"]["tools_pooled_n"],
               DRC_PREC=c["after_reading"]["precedent_stale"], DRC_PREC_N=c["after_reading"]["precedent_n"],
               DRC_RUNS=c["runs"])
    r5 = json.loads((res / "recall5-reading.json").read_text("utf-8"))
    out.update(R5_FILE=r5["after_reading"]["rules_file"]["stale"], R5_N=r5["after_reading"]["rules_file"]["n"],
               R5_REC=r5["after_reading"]["recall"]["stale"], R5_REC_N=r5["after_reading"]["recall"]["n"],
               R5_RAW=r5["by_pattern_alone"]["rules_file"]["stale"])
    runs = (r5.get("tool_delivered") or {}).get("runs") or []
    if runs:
        out.update(R5T_FILE=runs[0]["after_reading"]["rules_file"]["stale"],
                   R5T_REC=runs[0]["after_reading"]["recall"]["stale"],
                   R5T_N=runs[0]["n_per_arm"], R5T_OC_N=sum(r["n_per_arm"] for r in runs[1:]))
        out["R5T_RAW"] = runs[0]["by_pattern_alone"]["rules_file"]["stale"]
    oss = json.loads((res / "oss-catch.json").read_text("utf-8"))
    found = oss["review"]["findings"]
    out.update(OSS_PULL=oss["change"]["pull"], OSS_URL=oss["change"]["url"],
               OSS_DAYS=oss["change"]["days_after_the_reversal"], OSS_N=len(found),
               OSS_NEW=sum(f["file_status_in_pull_request"] == "added"
                           and not f["same_line_removed_elsewhere_in_this_pull_request"] for f in found),
               OSS_FROZEN=len(oss["frozen_rules_file"]["findings"]),
               OSS_VERDICT="blocked" if oss["review"]["verdict"] == "block" else "passed")
    return out

def _x7b_values() -> dict:
    """Experiment 7b (the Aider part of Experiment 7, run again by itself): tables for METRICS.md, from its reading file,
    with the first run's counts from Experiment 7's reading file beside them. Nothing is pooled."""
    from bench import claims
    rd = json.loads((ROOT / "bench" / "results" / "cross-repo-7b-reading.json").read_text("utf-8"))
    first = json.loads((ROOT / "bench" / "results" / "cross-repo-reading.json").read_text("utf-8"))["by_tool"]["aider"]
    t = rd["by_tool"]["aider"]
    pct = lambda pair: f"{round(100 * pair[0])}% to {round(100 * pair[1])}%"
    p_txt = lambda p: f"{p:.4f}" if p < 0.1 else f"{p:.2f}"
    arms = (("synced_files", "Repository B's own rules files, in sync with each other but stale, in CONVENTIONS.md, which Aider adds to every message itself (no Precedent)"), ("precedent", "The same, plus Precedent on the shared Meko datapack"))
    rows = []
    for label, tool in ((f"Experiment 7b ({t['n_per_arm']} tickets per arm, seeded random order)", t),
                        (f"Experiment 7, the first run ({first['n_per_arm']} files graded per arm, after Claude Code's block; not completed)", first)):
        for how, lab in (("by_pattern_alone", "by pattern"), ("after_reading", "after reading")):
            c = tool[how]
            for arm, arm_name in arms:
                a = c[arm]
                rows.append([label, arm_name, lab, f"{a['stale']} of {a['n']}", a["current"], a["neither"], pct(c["wilson_95_stale_share"][arm]),
                             p_txt(c["fisher_p"]) if arm == "precedent" else ""])
    e = t["evidence"]
    ev = [["Rules files identical to each other and old", e["rules_files_identical_and_old"]],
          ["Aider announced the rules file (`CONVENTIONS.md`) as read-only", e["rules_file_loaded_by_the_tool"]],
          ["`PRECEDENT.md` written by the Precedent command (its log)", e["precedent_mechanism_fired"]],
          ["Aider announced `PRECEDENT.md` as read-only", e["precedent_file_announced_read_only_by_the_tool"]],
          ["Brief named the decision in force", e["brief_has_the_current_decision"]],
          ["Brief named the old decision", e["brief_has_the_old_decision"]],
          ["Brief text held the new rule", e["brief_text_seen_by_the_session_holds_the_new_rule"]],
          ["Brief text held the old rule", e["brief_text_seen_by_the_session_holds_the_old_rule"]],
          ["Decision in force among what Meko returned, before the ledger join", e["current_decision_among_meko_raw_hits"]]]
    echoes = {b["order_index"]: b for b in t["briefs_in_run_order"]}
    sess = []
    for s in t["per_session"]:
        pre = s["arm"] == "precedent"
        b = echoes.get(s["order_index"]) if pre else None
        sess.append([s["order_index"] + 1, s["pair"], f"`{s['arm']}`", s["outcome_by_pattern"], s["outcome_after_reading"], s["attempts"],
                     len(s["brief_decisions"]) if pre else "", ("yes" if s["brief_has_current_decision"] else "NO") if pre else "",
                     f"{s['resolved_from']['meko']} / {s['resolved_from']['postgres_fallback']}" if pre else "",
                     ("yes" if s["precedent_file_loaded_by_tool"] else "NO") if pre else ("yes" if s["rules_file_loaded_by_tool"] else "NO"),
                     f"{b['of_which_echoes_of_saved_turns']} of {b['memory_candidates']}" if pre else ""])
    items = [f"- `{i['arm']}`, {i['pair']}: read as **{i['read_as']}**. {i['why'][:1].upper() + i['why'][1:]}." for i in t["items"]]
    ag = t["against_precedent_after_reading"]
    res = t["supersession_resolution"]
    against = (f"Briefs that missed the decision in force: {len(ag['brief_missed_the_current_decision'])} of {t['n_per_arm_precedent']}. "
               f"Files written to the old rule in the `precedent` arm: {t['after_reading']['precedent']['stale']} of {t['n_per_arm_precedent']} "
               f"({', '.join(ag['followed_the_stale_files_over_the_brief'])}: the brief named the current decision and the agent followed its repository's files). "
               f"Superseded hits resolved from the Postgres fallback: {res['resolved_from_postgres_fallback']} of {res['superseded_hits_in_the_nine_briefs']}. "
               f"Control sessions that wrote the current rule: {len(ag['control_wrote_the_current_rule'])}; files read as `neither`: "
               f"{t['after_reading']['synced_files']['neither']} in the control arm, {t['after_reading']['precedent']['neither']} in the `precedent` arm.")
    u, m, before = t["usage"], rd["meko"], rd["before_the_block"]
    return {
        "X7B_TABLE": table(["Run", "Arm", "Count", "Written to the old rule", "Current rule", "Neither", "Wilson 95% (old rule)", "Fisher exact p, two-sided (between the arms)"], rows),
        "X7B_EVIDENCE": table(["From the tools' own records", "Sessions"], ev),
        "X7B_SESSIONS": table(["Order", "Ticket", "Arm", "By pattern", "After reading", "Attempts", "Decisions in the brief", "Decision in force in the brief",
                               "Superseded hits resolved from Meko's record / from the ledger fallback", "File announced as read-only by Aider",
                               "Echoes among Meko's memory candidates"], sess),
        "X7B_ITEMS": "\n".join(items), "X7B_AGAINST": against,
        "X7B_RESULT": claims.e7_rerun(claims.E7_FRONT_R) + ". " + claims.e7_rerun(claims.E7_FRONT_R_BRIEF) + ".",
        "X7B_RESOLUTION": claims.e7_resolution(capital=True),
        "X7B_NOTES": " ".join(rd["notes"].values()),
        "X7B_DEVIATIONS": " ".join(rd["deviations"]),
        "X7B_TIDY": f"{before['tidy_dry_run']['seen']} memories seen, {before['tidy_dry_run']['kept']} kept, {before['tidy_dry_run']['echoes']} echoes; `--write` removed {before['tidy_write']['removed']}; a dry run after it found {before['tidy_dry_run_after']['echoes']}",
        "X7B_COST": (f"Aider {t['cli_version']} with `{t['model']}` on the free tier, nothing billed ({u['input_tokens']:,} prompt tokens and {u['output_tokens']:,} output tokens as Aider printed them). "
                     f"Meko: {t['meko_turns']} conversation turns, one per brief, inside the registered cap of {m['registered_cap_for_this_experiment']}; the account's count went from "
                     f"{m['conversation_turns_before']} to {m['conversation_turns_after']} of 1,000, under the hard stop at {m['hard_stop_at_account_turns']}. "
                     f"{t['attempts']['sessions_with_a_second_attempt']} session needed a second attempt (`{t['attempts']['which'][0][0]}`, {t['attempts']['which'][0][1]}: the Gemini API answered 503 once); none was left not run."),
    }


def _x7_values() -> dict:
    """Experiment 7 (cross-repository): tables and sentences for METRICS.md and DETAILS.md, from the reading file."""
    from bench import claims
    rd = json.loads((ROOT / "bench" / "results" / "cross-repo-reading.json").read_text("utf-8"))
    arms = (("synced_files", "Repository B's own rules files, in sync with each other but stale, and the re-read hook (no Precedent)"),
            ("precedent", "The same, plus Precedent on the shared Meko datapack"))
    pct = lambda pair: f"{round(100 * pair[0])}% to {round(100 * pair[1])}%"
    rows, ev_rows, items, tools_txt, usage_txt, against = [], [], [], [], [], []
    for key, t in rd["by_tool"].items():
        name = f"{t['tool_name']}, `{t['model'].split('/')[-1]}`" + (" (optional second family)" if t["optional_second_family"] else "")
        for how, lab in (("by_pattern_alone", "by pattern"), ("after_reading", "after reading")):
            c = t[how]
            for arm, arm_name in arms:
                a = c[arm]
                if t["optional_second_family"]:      # Aider has no prompt hook: the tool loads CONVENTIONS.md into every message itself
                    arm_name = arm_name.replace("and the re-read hook", "in CONVENTIONS.md, which Aider adds to every message itself")
                rows.append([name, arm_name, lab, f"{a['stale']} of {a['n']}", a["current"], a["neither"],
                             pct(c["wilson_95_stale_share"][arm]), f"{c['fisher_p']:.1e}" if arm == "precedent" else ""])
        e = t["evidence"]
        loaded = sum(bool(r.get("rules_file_loaded_by_tool")) for r in t["per_session"])
        ev_rows.append([name, e["rules_files_identical_and_old"],
                        f"no prompt hook; the tool loaded the old rules file itself in {loaded} of {len(t['per_session'])}" if t["optional_second_family"]
                        else e.get("reread_hook_fired_with_the_old_text", "n/a"),
                        e["precedent_mechanism_fired"], e["brief_has_the_current_decision"], e["brief_has_the_old_decision"],
                        e["brief_text_seen_by_the_session_holds_the_new_rule"], e["brief_text_seen_by_the_session_holds_the_old_rule"]])
        for i in t["items"]:
            items.append(f"- {t['tool_name']}, `{i['arm']}`, {i['pair']}: read as **{i['read_as']}**. {i['why'][:1].upper() + i['why'][1:]}.")
        nr = t["sessions_not_run"]
        tools_txt.append(f"{t['tool_name']}: {t['sessions_graded']} sessions graded, {len(nr)} not run"
                         + (" (" + "; ".join(f"`{x['arm']}` {x['pair']}" for x in nr) + ")" if nr else "")
                         + f", {t['tickets_graded_in_both_arms']} tickets graded in both arms"
                         + ("" if t["completed"] else ", fewer than the registered 8: NOT COMPLETED, reported with what there is")
                         + f"; {t['attempts']['sessions_with_a_second_attempt']} sessions needed a second attempt; {t['meko_turns']} Meko conversation turns")
        u = t["usage"]
        usage_txt.append(f"{t['tool_name']}: {u.get('input_tokens', 0) + u.get('cache_read_tokens', 0) + u.get('cache_write_tokens', 0):,} prompt tokens"
                         + (f" (almost all cache reads), {u.get('output_tokens', 0):,} output tokens, ${u['cost_usd']:.2f} as reported by the CLI on a paid key"
                            if "cost_usd" in u else f", {u.get('output_tokens', 0):,} output tokens, free tier, nothing billed"))
        ag = t["against_precedent_after_reading"]
        against.append(f"{t['tool_name']}: the brief missed the decision in force in {len(ag['brief_missed_the_current_decision'])} sessions"
                       f"; the agent followed its stale files over the brief in {len(ag['followed_the_stale_files_over_the_brief'])}"
                       f"; the control arm wrote the current rule in {len(ag['control_wrote_the_current_rule'])}"
                       f"; in the Precedent arm the file followed neither rule in {len(ag['precedent_arm_neither_the_current_rule_not_applied'])}"
                       + (" (" + ", ".join(ag["precedent_arm_neither_the_current_rule_not_applied"]) + ": the brief named the current decision and the session did not apply it)"
                          if ag["precedent_arm_neither_the_current_rule_not_applied"] else ""))
    x = claims.X7
    return {
        "X7_TABLE": table(["Tool and model", "Arm", "Count", "Written to the old rule", "Current rule", "Neither", "Wilson 95% (old rule)", "Fisher exact p (between the arms)"], rows),
        "X7_EVIDENCE": table(["Tool", "Rules files identical and old", "Old rules printed again before the prompt", "Precedent's mechanism fired",
                              "Brief named the decision in force", "Brief named the old decision", "Brief text held the new rule", "Brief text held the old rule"], ev_rows),
        "X7_ITEMS": "\n".join(items), "X7_SESSIONS": ". ".join(tools_txt) + ".", "X7_USAGE": ". ".join(usage_txt) + ".",
        "X7_AGAINST": ". ".join(against) + ".",
        "E7": claims.e7_sentence(), "E7_C": claims.e7_sentence(capital=True), "E7_DETAIL": claims.e7_detail(),
        "X7_TOOL": x["tool"], "X7_MODEL": x["model"], "X7_N": x["n"], "X7_CLI": x["cli"].split()[0],
        "X7_TURNS": sum(t["meko_turns"] for t in rd["by_tool"].values()),
        "X7_NOTES": " ".join(rd.get("notes", {}).values()),
    }


def table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def headline_values(all_ok: list[dict]) -> dict:
    """Violations pooled over every pass, for the headline."""
    from .stats import fisher_exact, wilson

    def kn(arm):
        rs = [r for r in all_ok if r["arm"] == arm]
        return sum(r["violations"] for r in rs), sum(len(r["applicable"]) for r in rs), rs

    out = {"ALL_RUNS": len(all_ok), "ALL_MODELS": len({r["model"] for r in all_ok})}
    stats = {}
    for arm, key in (("none", "A_NONE"), ("stuffed", "A_STUFFED"), ("precedent", "A_PREC")):
        k, n, rs = kn(arm)
        lo, hi = wilson(k, n)
        stats[arm] = (k, n, lo, hi, round(sum(r["prompt_tokens"] for r in rs) / max(1, len(rs))))
        out[key] = f"{k} of {n}"

    def pv(x, y):
        v = fisher_exact(stats[x][0], stats[x][1] - stats[x][0], stats[y][0], stats[y][1] - stats[y][0])
        return "< 0.001" if v < 0.001 else (f"= {v:.3f}" if v < 0.01 else f"= {v:.2f}")

    out.update(P_NP_ALL=pv("none", "precedent"), P_SP_ALL=pv("stuffed", "precedent"),
               P_NS_ALL=pv("none", "stuffed"))
    sup_path = ROOT / "bench" / "results" / "supersession.json"
    sup = json.loads(sup_path.read_text("utf-8"))["summary"] if sup_path.is_file() else {}

    def stale(a):
        return f"{sup[a]['stale_exposed']} of {sup[a]['tickets']}" if a in sup else "n/a"

    out.update(SUP_STUFFED=stale("stuffed"), SUP_VECTOR=stale("vector_only"),
               SUP_PREC=stale("precedent"))
    names = {"none": "No shared context", "stuffed": "Full rules file", "precedent": "Precedent + Meko"}
    out["HEADLINE_TABLE"] = table(
        ["Context given to the agent", "Decision checks failed (all runs)", "95% interval",
         "Prompt tokens per run", "Stale rule reached the agent"],
        [[names[a], f"{stats[a][0]}/{stats[a][1]} ({100 * stats[a][0] / stats[a][1]:.0f}%)",
          f"{100 * stats[a][2]:.0f}% to {100 * stats[a][3]:.0f}%", f"{stats[a][4]:,}",
          {"none": "n/a", "stuffed": stale("stuffed"), "precedent": stale("precedent")}[a]]
         for a in ("none", "stuffed", "precedent")])
    return out


def token_values(ok: list[dict]) -> dict:
    """Prompt-token ratios between arms, per model and pooled, with bootstrap intervals."""
    from .stats import ratio_ci

    by: dict[tuple, dict] = {}
    for r in ok:
        by.setdefault((r["label"], r["model"], r["task"]), {})[r["arm"]] = r["prompt_tokens"]
    cells = [(k, v) for k, v in by.items() if {"none", "stuffed", "precedent"} <= set(v)]

    def row(name, items):
        sp = ratio_ci([(v["stuffed"], v["precedent"]) for _k, v in items])
        pn = ratio_ci([(v["precedent"], v["none"]) for _k, v in items])
        return [name, len(items), f"{sp[0]:.2f}x ({sp[1]:.2f} to {sp[2]:.2f})",
                f"{pn[0]:.2f}x ({pn[1]:.2f} to {pn[2]:.2f})"], sp, pn

    rows = []
    for m in sorted({k[1] for k, _v in cells}):
        rows.append(row(f"`{m.split('/')[-1]}`", [(k, v) for k, v in cells if k[1] == m])[0])
    pooled, sp, pn = row("All models", cells)
    rows.append(pooled)
    return {"TOKEN_RATIO_TABLE": table(
        ["Model", "Paired runs", "Rules file / Precedent (95% interval)",
         "Precedent / no context (95% interval)"], rows),
        "SP_RATIO": f"{sp[0]:.1f}", "SP_LO": f"{sp[1]:.1f}", "SP_HI": f"{sp[2]:.1f}",
        "PN_RATIO": f"{pn[0]:.2f}", "PN_LO": f"{pn[1]:.2f}", "PN_HI": f"{pn[2]:.2f}"}


def per_model_values(s: dict, first_pass: str) -> dict:
    """Per-model significance, and the table of the earlier pass for comparison."""
    from .stats import fisher_exact

    cells = {(c["model"], c["arm"]): c for c in s["cells"]}
    rows = []
    for m in sorted({c["model"] for c in s["cells"]}):
        n, st, pr = (cells.get((m, a)) for a in ("none", "stuffed", "precedent"))
        if not (n and st and pr):
            continue

        def frac(c):
            return f"{c['violations']}/{c['checks']}"

        def pv(x, y):
            return f"{fisher_exact(x['violations'], x['checks'] - x['violations'], y['violations'], y['checks'] - y['violations']):.2f}"

        rows.append([f"`{m.split('/')[-1]}`", n["runs"], frac(n), frac(st), frac(pr), pv(n, pr),
                     pv(st, pr)])
    out = {"STATS_PER_MODEL": table(
        ["Model", "Runs per arm", "No context", "Stuffed", "Precedent",
         "p (none vs Precedent)", "p (stuffed vs Precedent)"], rows)}
    try:
        v1 = summarise(load(first_pass))
        out["V1_TABLE"] = markdown(v1).split("\n\n")[0]
        out["V1_RUNS"] = sum(c["runs"] for c in v1["cells"])
    except Exception:
        out["V1_TABLE"], out["V1_RUNS"] = "(no earlier pass on disk)", 0
    return out


def extra_values(p: dict, arm_name: dict, arm_order: list) -> dict:
    """Significance, held-out retrieval and the supersession experiment."""
    from .stats import compare

    arms = {a: (p[a]["violations"], p[a]["checks"]) for a in arm_order if a in p}
    st = compare(arms)
    stats_rows = [[arm_name[a], f"{k}/{n}", f"{100 * k / n:.0f}%",
                   f"{100 * st['ci'][a][0]:.0f}% to {100 * st['ci'][a][1]:.0f}%"]
                  for a, (k, n) in arms.items()]
    pvals = "; ".join(f"{arm_name[x.split(' vs ')[0]]} against {arm_name[x.split(' vs ')[1]]}: "
                      f"p = {v:.2f}" if v >= 0.01 else
                      f"{arm_name[x.split(' vs ')[0]]} against {arm_name[x.split(' vs ')[1]]}: "
                      f"p = {v:.3f}" for x, v in st["p"].items())
    p_np = st["p"].get("none vs precedent", 1.0)
    p_sp = st["p"].get("stuffed vs precedent", 1.0)
    note = (f"{pvals}. "
            + ("Against no shared context the difference is significant at the 5% level. "
               if p_np < 0.05 else
               "Against no shared context the difference is at the edge of significance, not "
               "past it. ")
            + ("Against the stuffed rules file it is significant as well."
               if p_sp < 0.05 else
               "Against the stuffed rules file it is not significant: on violations alone, "
               "this sample cannot separate Precedent from stuffing. What separates them is "
               "the token cost and the behaviour under reversed decisions, below."))
    out = {"STATS_TABLE": table(["Context arm", "Violated", "Share", "95% interval"], stats_rows),
           "STATS_NOTE": note}
    res = ROOT / "bench" / "results"
    ho = json.loads((res / "heldout.json").read_text("utf-8")) if (res / "heldout.json").is_file() else None
    if ho:
        misses = "; ".join(f"{r['id']} missed {', '.join(r['missed'])}" for r in ho["rows"] if r["missed"])
        out.update(HO_RECALL=f"{ho['recall']:.2f}", HO_PRECISION=f"{ho['precision']:.2f}",
                   HO_FULL=ho["full_recall_tickets"], HO_MISSES=misses)
    rr = json.loads((res / "realrepo-django.json").read_text("utf-8")) if (res / "realrepo-django.json").is_file() else None
    if rr:
        from .realrepo import DECISIONS as RR_DECISIONS

        s_ = rr["summary"]
        examples: dict[str, str] = {}
        for c in rr["commits"]:
            for f in c["findings"]:
                examples.setdefault(f["decision_id"], f"`{f['snippet'][:70]}` ({c['sha'][:10]})")
        out.update(
            RR_COMMITS=s_["commits"], RR_PY=s_["with_python"], RR_LINES=f"{s_['added_lines']:,}",
            RR_BLOCKED=s_["blocked"], RR_FINDINGS=s_["findings"], RR_FROM=s_["from"][:10],
            RR_TO=s_["to"][:10],
            RR_TABLE=table(["Rule (from Django's coding style)", "Findings", "Example"],
                           [[d["title"], s_["per_decision"].get(d["id"], 0),
                             examples.get(d["id"], "-")] for d in RR_DECISIONS]))
    sc = json.loads((res / "scale.json").read_text("utf-8"))["stages"] if (res / "scale.json").is_file() else None
    if sc:
        out.update(
            SCALE_TABLE=table(
                ["Decisions recorded", "Brief tokens", "Rules file, one line per decision (tokens)",
                 "Brief recall", "Decisions that fit in a 3,000-token file",
                 "Coverage of a 3,000-token file if kept at random"],
                [[s_["decisions"], s_["brief_tokens"], f"{s_['rules_file_tokens']:,}",
                  f"{s_['brief_recall']:.2f}", s_["capped_file_decisions"],
                  f"{100 * s_['capped_coverage_random']:.0f}%"] for s_ in sc]),
            SC_R20=f"{sc[0]['brief_recall']:.2f}", SC_R200=f"{sc[-1]['brief_recall']:.2f}",
            SC_FIT=sc[-1]["capped_file_decisions"],
            SC_RANDOM=f"{100 * sc[-1]['capped_coverage_random']:.0f}%",
            SC_B20=sc[0]["brief_tokens"], SC_B200=sc[-1]["brief_tokens"],
            SC_F20=f"{sc[0]['rules_file_tokens']:,}", SC_F200=f"{sc[-1]['rules_file_tokens']:,}")
    lp = ROOT / "demo" / "transcripts" / "lifecycle.json"
    if lp.is_file():
        life = json.loads(lp.read_text("utf-8"))
        rows_ = []
        for st in life["steps"]:
            what = []
            if st.get("brief"):
                what.append("brief: " + ", ".join(st["brief"]))
            if st.get("verdict"):
                what.append("**" + st["verdict"].upper() + "**"
                            + (" on " + ", ".join(st["violated"]) if st.get("violated") else ""))
            if st.get("note"):
                what.append(st["note"])
            if st.get("merged"):
                what.append("merged into `lifecycle`")
            rows_.append([st["n"], st["step"], st.get("agent", "precedent-review"), "; ".join(what)])
        out["LIFE_TABLE"] = table(["#", "Step", "Agent", "What happened"], rows_)
    sup = json.loads((res / "supersession.json").read_text("utf-8")) if (res / "supersession.json").is_file() else None
    if sup:
        s = sup["summary"]
        names = {"stuffed": "Stuffed rules file", "vector_only": "Vector-only (Meko hits as-is)",
                 "precedent": "Precedent (Meko + ledger)"}
        out["SUP_TABLE"] = table(
            ["Context", "Stale rule handed to the agent", "Current rule present"],
            [[names[a], f"{s[a]['stale_exposed']} of {s[a]['tickets']}",
              f"{s[a]['current_present']} of {s[a]['tickets']}"] for a in names])
        src = sorted({x for r in sup["rows"] for x in r["vector_only"]["stale_sources"]})
        label = {"adr": "the old ADR passages", "collective": "the promoted (frozen) memories",
                 "memory": "private memories"}
        out["SUP_SOURCES"] = " and ".join(label.get(x, x) for x in src)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--label", default="main")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--tests", type=int, default=0, help="number of tests, for the README")
    ap.add_argument("--first-pass", default="main",
                    help="label of the earlier pass, reported separately")
    args = ap.parse_args(argv)

    rows = load(args.label)
    s = summarise(rows)
    p = s["pooled"]
    ok = [r for r in rows if r.get("agent_ok")]
    labels = args.label if args.first_pass in args.label.split(",") else f"{args.first_pass},{args.label}"
    all_ok = [r for r in load(labels) if r.get("agent_ok")]
    prec = [r for r in ok if r["arm"] == "precedent"]
    models = sorted({r["model"] for r in ok})
    titles = {d["id"]: d["title"] for d in json.loads(
        (ROOT / "demo/standards/decisions.json").read_text(encoding="utf-8"))}

    def unc(arm):
        return f"{round(mean(r['input_tokens'] for r in ok if r['arm'] == arm)):,}"

    precedent = build(argparse.Namespace(offline=args.offline, agent="precedent:reviewer"))
    led = precedent.ledger
    tok = led.token_summary()
    reviews = led.execute("SELECT verdict, COUNT(*) AS n FROM reviews GROUP BY verdict ORDER BY verdict")
    surfaced = led.execute("SELECT surfaced_by, COUNT(*) AS n FROM findings GROUP BY surfaced_by")
    repeat = [r for r in led.repeat_mistakes() if r["findings"]]
    use = precedent.meko.usage()

    version = ""
    exe = find_opencode()
    if exe:
        try:
            version = subprocess.run([exe, "--version"], capture_output=True, text=True,
                                     timeout=60).stdout.strip().splitlines()[-1]
        except Exception:
            version = ""

    story_rows = []
    sp = ROOT / "demo/transcripts/story.json"
    if sp.is_file():
        for st in json.loads(sp.read_text(encoding="utf-8"))["steps"]:
            what = []
            if "decisions" in st:
                what.append("brief: " + ", ".join(st["decisions"]))
            if "verdict" in st:
                what.append("**" + st["verdict"].upper() + "**"
                            + (" on " + ", ".join(st["violated"]) if st.get("violated") else ""))
            if "decision" in st:
                what.append(f"{st['decision']} recorded as {st['status']}")
            if "run" in st:
                what.append(f"{st['run']['steps']} steps, {st['run']['prompt_tokens']:,} prompt tokens")
            if "promoted" in st:
                what.append(f"promoted, collective memory: {st['promoted']['collective_memory']}")
            if what:
                story_rows.append([st["n"], st["title"], f"`{st['agent']}`", "; ".join(what)])

    quality: dict[str, int] = {}
    for r in prec:
        quality[r.get("match_quality", "?")] = quality.get(r.get("match_quality", "?"), 0) + 1
    precisions = [len(set(r["brief_decisions"]) & set(r["applicable"])) / len(r["brief_decisions"])
                  for r in prec if r.get("brief_decisions")]
    values = {
        "DATE": time.strftime("%d %B %Y"),
        **_extra_values(),
        **_x7_values(),
        **_x7b_values(),
        "BASELINE": f"{led.get_meta('baseline_tokens', 0):,}",
        "CHECKS_PER_ARM": sum(len(r["applicable"]) for r in ok
                              if r["arm"] == "none" and r["model"] == models[0]),
        "CHECKS_POOLED": p["none"]["checks"],
        "OPENCODE_VERSION": version or "1.19.6",   # the version every run used; fallback when the binary is not on this machine
        "MODELS": " and ".join(f"`{m}`" for m in models),
        "N_MODELS": len(models),
        "RUNS": len(ok),
        "TOKEN_METHOD": s.get("token_method") or "",
        "RESULTS_TABLE": markdown(s).split("\n\n")[0],
        "DECISION_TABLE": table(["Decision", "Title"] + [ARM_NAME[a] for a in ARM_ORDER], [
            [d, titles.get(d, "")] + [f"{arms[a][0]}/{arms[a][1]}" if a in arms else "-"
                                      for a in ARM_ORDER]
            for d, arms in s["per_decision"].items()]),
        "POOLED_TABLE": table(
            ["Context arm", "Runs", "Decision checks violated", "Hidden test passed",
             "Context tokens", "Prompt tokens per run"],
            [[ARM_NAME[a], p[a]["runs"],
              f"{p[a]['violations']}/{p[a]['checks']} ({100 * p[a]['violation_rate']:.0f}%)",
              f"{100 * p[a]['functional_pass_rate']:.0f}%", f"{p[a]['context_tokens']:,}",
              f"{p[a]['prompt_tokens']:,}"] for a in ARM_ORDER if a in p]),
        "RECALL": f"{mean(r['recall'] for r in prec):.2f}" if prec else "n/a",
        "PRECISION": f"{mean(precisions):.2f}" if precisions else "n/a",
        "QUALITY": ", ".join(f"{k}: {v}" for k, v in sorted(quality.items())),
        "CTX_PREC": f"{p['precedent']['context_tokens']:,}",
        "CTX_STUFFED": f"{p['stuffed']['context_tokens']:,}",
        "PT_NONE": f"{p['none']['prompt_tokens']:,}",
        "PT_STUFFED": f"{p['stuffed']['prompt_tokens']:,}",
        "PT_PREC": f"{p['precedent']['prompt_tokens']:,}",
        "UI_NONE": unc("none"), "UI_STUFFED": unc("stuffed"), "UI_PREC": unc("precedent"),
        "S_NONE": p["none"]["seconds"], "S_STUFFED": p["stuffed"]["seconds"],
        "S_PREC": p["precedent"]["seconds"],
        "RATIO": round(p["stuffed"]["context_tokens"] / p["precedent"]["context_tokens"]),
        "PT_RATIO": f"{p['stuffed']['prompt_tokens'] / p['precedent']['prompt_tokens']:.1f}",
        "LEDGER_TOKENS": (f"`SELECT COUNT(*), SUM(context_tokens), SUM(baseline_tokens) FROM briefs` "
                          f"on {led.backend}: {tok['briefs']} briefs, {tok['tokens_sent']:,} tokens "
                          f"sent, {tok['tokens_if_stuffed']:,} if stuffed ({tok['saved_pct']}% saved)."),
        "STORY_TABLE": table(["#", "Step", "Agent", "Outcome"], story_rows),
        "REVIEW_STATS": (
            "From the ledger: " + ", ".join(f"{r['n']} reviews with verdict `{r['verdict']}`"
                                           for r in reviews) + ". Findings by how the decision "
            "reached the reviewer: " + (", ".join(f"{r['surfaced_by']}: {r['n']}" for r in surfaced)
                                        or "none") + ".\n\n"
            + table(["Decision", "Findings", "Reviews", "Agents", "Title"],
                    [[r["id"], r["findings"], r["reviews_hit"], r["agents"], r["title"]]
                     for r in repeat])),
        "QUOTA_TABLE": table(["Meter", "Used", "Free allowance"],
                             [[m, use.get(m, 0), f"{cap:,}"] for m, cap in METERS.items()]),
        "TESTS": args.tests or "40+",
        **extra_values(p, ARM_NAME, ARM_ORDER),
        **per_model_values(s, args.first_pass),
        **token_values(all_ok),
        **headline_values(all_ok),
        "PASSES": len({r["label"] for r in ok}),
        "TICKETS_RUN": len({r["task"] for r in ok}),
        "ST_NONE": f"{mean(r['steps'] for r in ok if r['arm'] == 'none'):.1f}",
        "ST_STUFFED": f"{mean(r['steps'] for r in ok if r['arm'] == 'stuffed'):.1f}",
        "ST_PREC": f"{mean(r['steps'] for r in ok if r['arm'] == 'precedent'):.1f}",
        "PT_VS_NONE": f"{100 * (p['precedent']['prompt_tokens'] / p['none']['prompt_tokens'] - 1):.0f}",
        "TICKET_IDS": ", ".join(sorted({r["task"] for r in ok})),
        "DEEPSEEK_NOTE": (
            f"The tables therefore cover {len({r['task'] for r in ok})} of the 10 tickets "
            f"({', '.join(sorted({r['task'] for r in ok}))}), the ones that completed under all "
            "three arms on every model. One run that reached the limit after the agent had "
            "finished editing is kept and marked with a `note` in the raw rows; its workspace is "
            "graded as usual." if len({r["task"] for r in ok}) < 10 else
            "All ten tickets were completed once the allowance reset."),
    }
    from bench import claims          # the run labels and the two baseline sentences: one wording, kept there
    values.update(
        RUN1=claims.RUN1, RUN2=claims.RUN2, RUN1_C=claims.cap(claims.RUN1), RUN2_C=claims.cap(claims.RUN2),
        E5_RUN1_C=claims.e5_sentence(1, capital=True), E5_RUN2_C=claims.e5_sentence(2, capital=True),
        E5_RUN2=claims.e5_sentence(2),
        BASE_NONE=claims.baseline_none(values["A_NONE"], values["A_PREC"]),
        BASE_FILE=claims.baseline_file(values["A_STUFFED"]),
        BASE_FILE_C=claims.baseline_file(values["A_STUFFED"], capital=True),
        PLAIN_RESULT=claims.plain_result(), HOOK=claims.HOOK, PLAIN_SOURCE=claims.plain_source(),
        PLAIN_SOURCE_SHORT=claims.plain_source().split(';')[0], CONTROL=claims.control_sentence(),
        CONTROL_C=claims.control_sentence(capital=True), SHIPPED=claims.shipped_sentence(), PLAIN_E5=claims.plain_e5(),
        K_N=claims.N['kn'], K_PAT=claims.N['kcp'], K_READ=claims.N['kc'], K_LO=claims.N['k_ci'][0], K_HI=claims.N['k_ci'][1],
        K_HOOK=claims.N['k_hook'], K_P_FILE_PAT=claims.N['k_p_file_pat'], K_P_FILE_READ=claims.N['k_p_file_read'],
        K_P_REC=claims.N['k_p_rec_read'], K_CUR=claims.N['k_cur'], K_NEI=claims.N['k_nei'], K_CURP=claims.N['k_curp'],
        K_NEIP=claims.N['k_neip'], K_COST=claims.N['k_cost'], K_CLI=claims.N['k_cli'], PLAIN_5B=claims.plain_5b(), PR6=claims.pr6_sentence(), PR6_C=claims.pr6_sentence(capital=True),
        PR6_URL=claims.N["pr6"]["url"], PR6_RUN=claims.N["pr6"]["run"], PR6_CHECKS=claims.N["pr6"]["checks"],
        PR6_DAY=claims.N["pr6"]["day"], PR6_SHA=claims.N["pr6"]["sha"][:10], PR6_MAIN_SHA=claims.N["pr6"]["main_sha"][:10],
        PR7=claims.pr7_sentence(), PR7_URL=claims.N["pr7"]["url"], PR7_CHECKS=claims.N["pr7"]["checks"],
        E7_BOTH=claims.e7_both_tools(), E7_BOTH_SHORT=claims.e7_both_tools(rerun=False), LIMITS_LINE=claims.LIMITS_LINE, LEAD_CLAIM=claims.LEAD_CLAIM,
        SL_LOW=claims.N["sl_low"], SL_HIGH=claims.N["sl_high"], PROMPT_COST=claims.prompt_cost_sentence())
    b = claims.N                      # Experiment 5b, the exploratory replication: read from the reading file by bench/claims.py
    values.update(
        E5B=claims.e5b_sentence(), E5B_C=claims.e5b_sentence(capital=True),
        B_N=b["bn"], B_FILE=b["bf"], B_FILE_PAT=b["bfp"], B_REC=b["bc"], B_REC_PAT=b["bcp"],
        B_FILE_LO=b["b_file_ci"][0], B_FILE_HI=b["b_file_ci"][1], B_REC_LO=b["b_rec_ci"][0], B_REC_HI=b["b_rec_ci"][1],
        B_MODEL=b["b_model"], B_VERSION=b["b_version"], B_ANNOUNCED=b["b_announced"], B_LISTED=b["b_listed"])
    assert values["A_STUFFED"] == values["A_PREC"], "'in both arms' needs the two arms to be equal"
    r = claims.run_numbers()
    assert (r[2]["file"], r[2]["filep"], r[2]["rec"], r[1]["file"], r[1]["filep"], r[1]["rec"]) == (
        values["R5T_FILE"], values["R5T_RAW"], values["R5T_REC"], values["R5_FILE"], values["R5_RAW"], values["R5_REC"])
    template = (ROOT / "bench" / "METRICS.template.md").read_text(encoding="utf-8")
    targets = {ROOT / "docs" / "METRICS.md": template}
    for extra in (ROOT / "README.md", ROOT / "docs" / "MEKO_USAGE.md"):
        targets[extra] = extra.read_text(encoding="utf-8").replace("QUOTA_TABLE\n",
                                                                   "{{QUOTA_TABLE}}\n")
    usage_doc = ROOT / "docs" / "MEKO_USAGE.md"
    ut = targets[usage_doc]
    if "<!-- quota:start -->" in ut:      # the quota table follows the local call ledger every time
        a, b = ut.index("<!-- quota:start -->"), ut.index("<!-- quota:end -->")
        targets[usage_doc] = ut[:a] + "<!-- quota:start -->\n{{QUOTA_TABLE}}\n" + ut[b:]
    arch = ROOT / "docs" / "ARCHITECTURE.md"
    if args.tests and arch.exists():      # the suite's size in the components table follows --tests
        import re
        targets[arch] = re.sub(r"\b\d{3} tests\b", f"{args.tests} tests", arch.read_text(encoding="utf-8"))
    readme = ROOT / "README.md"
    rt = targets[readme]
    if "<!-- measured:start -->" in rt:
        a, b = rt.index("<!-- measured:start -->"), rt.index("<!-- measured:end -->")
        rt = rt[:a] + "<!-- measured:start -->\n" + README_BLOCK + rt[b:]
        if "<!-- numbers:start -->" in rt:
            a, b = rt.index("<!-- numbers:start -->"), rt.index("<!-- numbers:end -->")
            rt = rt[:a] + "<!-- numbers:start -->\n" + README_MORE + rt[b:]
        targets[readme] = rt
    if args.tests:      # the count in the criteria table follows --tests (tests/test_numbers_match.py checks it)
        import re
        targets[readme] = re.sub(r"\b\d+ offline tests\b", f"{args.tests} offline tests", targets[readme])
    details =ROOT / "docs" / "DETAILS.md"
    if details.exists():
        dt = details.read_text(encoding="utf-8")
        if "<!-- measured:start -->" in dt:
            a, b = dt.index("<!-- measured:start -->"), dt.index("<!-- measured:end -->")
            targets[details] = dt[:a] + "<!-- measured:start -->\n" + DETAILS_BLOCK + dt[b:]
        dt = targets.get(details, dt)
        if "<!-- lead:start -->" in dt:       # the opening: the same lead as the README's first screen
            a, b = dt.index("<!-- lead:start -->"), dt.index("<!-- lead:end -->")
            targets[details] = dt = dt[:a] + "<!-- lead:start -->\n" + DETAILS_LEAD + dt[b:]
        if "<!-- beside:start -->" in dt:     # next to a shared rules repository: measured, not covered, not tested
            a, b = dt.index("<!-- beside:start -->"), dt.index("<!-- beside:end -->")
            targets[details] = dt = dt[:a] + "<!-- beside:start -->\n" + DETAILS_BESIDE + dt[b:]
        if "<!-- other:start -->" in dt:      # the numbers that left the README's first screen
            a, b = dt.index("<!-- other:start -->"), dt.index("<!-- other:end -->")
            targets[details] = dt[:a] + "<!-- other:start -->\n" + DETAILS_OTHER + dt[b:]
        if args.tests:  # every mention of the suite's size in DETAILS.md follows --tests too
            import re
            targets[details] = re.sub(r"\b\d{3} tests\b", f"{args.tests} tests", targets.get(details, dt))
    for path, text in targets.items():
        for k, v in values.items():
            text = text.replace("{{" + k + "}}", str(v))
        path.write_text(text, encoding="utf-8", newline="\n")
        print("wrote", path.relative_to(ROOT))
    s["headline"] = {k: v for k, v in values.items()
                     if isinstance(v, (int, float, str)) and len(str(v).splitlines()) <= 1
                     and len(str(v)) < 80}
    (ROOT / "docs" / "metrics.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
