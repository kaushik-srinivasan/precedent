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
# The README's first screen (cc24): three plain sentences (bench/claims.py front(): the problem, what Precedent does,
# and the one number, Experiment 7b with its first run, with Experiment 6b's file updated at once in the same sentence
# and the same weight), then the one picture. Then README_MORE: the judges' box (one link and one number per criterion),
# how to try it with no key (and why a live re-run needs your own Meko key), and ONE line of limits that links the small
# samples, every limit and the deviations from the registration (all in DETAILS.md and CAVEATS.md).
README_BLOCK = """{{FRONT}}
"""

README_MORE = """{{JUDGES_BOX}}

**Try it, no key:** `pip install -e .`, then `precedent replay --case backstage` (no Meko call), or open the
[replay page](https://kaushik-srinivasan.github.io/precedent/replay.html). {{QUOTA_NOTE}}

{{README_LIMITS}}
"""
# The README's one line of limits (cc24): links only; the deviation paragraph is in DETAILS.md, under its own title.
README_LIMITS = ("**Limits:** [small samples, said plainly](docs/CAVEATS.md#small-samples-plainly) · [every limit]"
                 "(docs/DETAILS.md#honest-limits) · [deviations from the registration](docs/DETAILS.md#deviations-from-the-registration) "
                 "(Experiment 6 withdrawn, re-run as Experiment 6b)")

# DETAILS.md opens the way the README does: the claim, the cross-repository result as measured, what is on record, the
# parts of Meko by name, and where every limit is.
DETAILS_LEAD = """{{LEAD_BOX}}

**{{LEAD_CLAIM}}** Old rules stop reaching your agents, and code written to an old rule is stopped in
review, with the reason.

**On record, below:** [pull request #6]({{PR6_URL}}), which turned red with no new commit, and a real merged change in
Backstage that the review blocks. **On Meko:** one datapack serves every agent, through its knowledge base, memory,
collective memory, traced conversations, artifacts, self-learning ({{SL_LOW}} to {{SL_HIGH}} on a replayed search) and the
ledger in its Postgres ([how each part is used](#how-precedent-uses-each-part-of-meko)). **Limits:** every one is under
[Honest limits](#honest-limits), with the known limit Experiment 6b measured and both runs of Aider in full; the small
samples, said plainly, and the registration's caveats are in [CAVEATS.md](CAVEATS.md), and every deviation from the
registration is [below](#deviations-from-the-registration).
"""

# DETAILS.md's section on the deviations from the registration (cc24: moved off the README's first screen, linked from
# its limits line): the full note of 6 December 2026, word for word, then where everything else is.
DETAILS_DEVIATION = """## Deviations from the registration

{{DEVIATION}}

{{LEAD_REASON}} Every deviation, experiment by experiment, and every caveat: [CAVEATS.md](CAVEATS.md). The registration
itself is [PREREG.md](PREREG.md) and [the addendum of 6 December 2026](PREREG_ADDENDUM_2026-12-06.md); both are pinned and
are not edited.
"""

# Where Precedent stands next to a synced rules file or a shared rules repository: what that approach may do (the
# known limit), what it did not cover in what we measured, and what was not tested. No claim beyond the experiments.
DETAILS_BESIDE = """## Works with a shared rules repository; covers what it cannot

Many teams already keep their agents' rules in one synced file or in a shared rules repository, sometimes with a
hook that re-reads it. Precedent does not ask you to drop that: in Experiments 4 and 7b the agents briefed by
Precedent worked with the repository's own rules files still in place. This section says what we know about
that approach, what it did not cover in what we measured, and what we did not test.

**What it may do as well.** {{KNOWN_LIMIT}} {{EDGE}}

{{SYNCED_FILES_MEANING}} {{E8_PLAINLY}}

{{E8_SIDE}}

**What it did not cover, in what we measured.**

- **Files not in sync across tools (Experiment 4).** {{PLAIN_RESULT}} ({{PLAIN_SOURCE}}.)
- **A rule changed in another repository (Experiments 7b and 8A, with Experiment 7's own Aider run).** {{E7_BOTH}}
  {{E8A_SENTENCE}} The control arm's files were old by construction: nobody copied the change into the second
  repository.
- **Pull requests already open.** [Pull request #6]({{PR6_URL}}): {{PR6}}, with no new commit. One pull request on
  record, not an experiment.
- **A record of who was told.** The [recall receipt](https://kaushik-srinivasan.github.io/precedent/recall.html) names
  the sessions that were given the old rule (none in the recorded case). Shown, not measured.
- **A human gate.** A decision an agent learns is recorded as a proposal; a person promotes it to Meko's collective
  memory, and an exception to a rule needs a written reason (`precedent appeal`). Shown, not measured.

**What was NOT tested.** An organisation-wide shared rules repository or package that every repository pulls in, and
pre-commit hooks as such. Either may close some of the gaps above. We have no data on them and make no claim about
them; `precedent bootstrap` reading such a repository's documents was not tried either. The counts are small and from
one tool and model each: [Honest limits](#honest-limits).
"""

# Every number that is not on the README's first screen, with its label.
DETAILS_OTHER = """## The other numbers

The README's first screen carries the cross-repository result and the evidence on record. These are the numbers, each with its label.

- **Experiment 7b and Experiment 7's own Aider run.** {{X7B_DETAIL}} [Method and every reading](METRICS.md).
- **Experiment 8A, with 7b and 7's first run beside it.** {{E8A_RESULT}} {{E8B_STATUS}}
- **The drift result.** {{PLAIN_RESULT}} ({{PLAIN_SOURCE}}.)
- **Experiment 5b, a rules file that was not updated against the recall.** An {{E5B}}.
- **With no reversal,** {{BASE_FILE}}.
- **Prompt cost.** {{PROMPT_COST}}: {{BASE_FILE}}.
- **One real open-source catch.** [Backstage #{{OSS_PULL}}]({{OSS_URL}}), a real merged change written to a rule reversed {{OSS_DAYS}} full days earlier: {{OSS_VERDICT}}, {{OSS_NEW}} new line; a rules file frozen before the reversal: {{OSS_FROZEN}} lines flagged.
- **Pull request #6:** {{PR6}}, with no new commit.

Tables, drift and the judging criteria follow below; every caveat is under [Honest limits](#honest-limits).
"""

DETAILS_BLOCK = """| | Without Precedent | With Precedent |
|---|---|---|
| **Tickets where the agent wrote code to a rule the team had reversed** (four rules files, each reversal written into one file; pass B, by pattern) | {{DRB_STALE}} of {{DRB_N}} ({{DRB_PCT}}%) | **{{DRB_PREC}} of {{DRB_PREC_N}}** |
| **Team decisions broken by agents** ({{ALL_RUNS}} graded runs, {{ALL_MODELS}} free models) | {{A_NONE}} decision checks failed with no shared context | **{{A_PREC}} with Precedent** (p {{P_NP_ALL}}) |
| **Prompt tokens per run, for the same compliance** | {{SP_RATIO}}x with a complete rules file | **1x** |

- **Rules files drift; the ledger does not.** A team keeps four rules files: `AGENTS.md`, a per-repo agent rules file,
  `.cursorrules` and the Copilot instructions. Fifteen decisions are reversed and each reversal is written into one of
  the four files, as happens when whoever made the change updates the file of the tool they use. In the pass on
  record (OpenCode headless on free models, one independent run per arm and ticket, not complete), agents handed one
  of those files wrote code to a reversed rule on {{DRB_STALE}} of {{DRB_N}} graded tickets, against {{DRB_PREC}} of {{DRB_PREC_N}} for the
  agent that also got a Precedent brief with the same stale `AGENTS.md` in front of it (pre-registered; counted by
  the registered patterns, Fisher exact p = {{DRB_P}}; the changes graded "neither" have not been read yet).
- **A reversal reaches work that is already under way.** {{E5B_C}} (Experiment 5b, exploratory, Aider on a free
  Gemini model). The registered runs of Experiment 5 were withdrawn with the tool integration they ran on.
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
  was designed by one coding agent from its brief, implemented by an OpenCode agent, blocked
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
- **Learn once, apply everywhere:** a decision recorded from one coding-agent session was enforced
  by the review agent minutes later, then followed, unprompted, by an OpenCode agent on another
  model ([transcript](../demo/transcripts/story.json)).
- **Meko's self-learning loop:** the first webhook search scored 0.21 (weak) in Meko's search
  log; after the decision was added, Meko's replay scored 0.83 (strong).

Method, raw data and every caveat: [docs/METRICS.md](METRICS.md). Where Precedent ties or
came back null is listed under [Honest limits](#honest-limits).

### Caveats for the README's results and other headline numbers

- **Experiment 7b, the lead.** Aider {{X7R_CLI}} with Google's `{{X7R_MODEL}}` on the free tier, nine tickets per arm, run
  in a seeded random order after one tidy of the datapack and with the supersession records in Meko. Its first run
  (Experiment 7's own Aider part) was not completed and is always quoted beside it; the rerun changed three things
  at once, so we cannot say which of them made the difference. Experiment 7's primary arm was withdrawn with the tool
  integration it ran on. Deviations: [PREREG](PREREG.md), "Deviations".
- **Experiment 6b, the limit.** Aider with Google's `{{X7R_MODEL}}`, the same tool and model as 7b, on sessions
  already under way in one repository, eight per arm: a rules file updated at once did as well as the recall
  ([the counts](#experiment-6b-a-rules-file-synced-at-once-against-the-recall-on-the-same-day-6-december-2026-utc)). It was registered before it ran, as the re-run of the withdrawn Experiment 6
  ([PREREG_ADDENDUM_2026-12-06.md](PREREG_ADDENDUM_2026-12-06.md)); it measures sessions in flight in one repository
  with one tool and one model.
- **The Backstage catch (judges' table, Technical execution).** One case, found by searching the pull requests merged after
  the reversal. It is not pre-registered and it is outside Experiment 3's sample and window,
  so that experiment's count does not change. `precedent review` ran offline on the in-process
  stand-in for Meko and flagged {{OSS_N}} lines, of which {{OSS_NEW}} is a new use; the others are an older
  import that the same pull request moved between files. The package already used
  `node-fetch`, and a maintainer could call the line a justified exception. Nothing was posted
  on the repository. More: [One real catch on a real repository](#one-real-catch-on-a-real-repository).
  Run it without a key: `precedent replay --case backstage`.
- **Drift, Experiment 4.** One pass on record, pass B: OpenCode headless on free models, not complete, {{DRB_STALE}} of {{DRB_N}}
  against {{DRB_PREC}} of {{DRB_PREC_N}} by the registered patterns, with no "neither" read yet. Passes A and C were withdrawn.
- **The baseline with no reversal.** Two different baselines, never to be mixed.
  {{BASE_NONE}}
  (an agent given nothing). And {{BASE_FILE}};
  there the brief costs 1x prompt tokens against {{SP_RATIO}}x for the complete rules file.
"""

def quota_from_ledger(path: Path) -> tuple[dict[str, int], str]:
    """Metered calls per meter in the local call ledger (.precedent/usage.jsonl), and the time of its last entry (UTC)."""
    import datetime
    use: dict[str, int] = {}
    last = 0.0
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            last = max(last, float(rec.get("ts") or 0))
            if rec.get("meter"):
                use[rec["meter"]] = use.get(rec["meter"], 0) + 1
    asof = datetime.datetime.fromtimestamp(last, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if last else "n/a"
    return use, asof


def measured_range(results: Path = ROOT / "bench" / "results") -> tuple[str, str]:
    """The first and last row timestamps (UTC) across the result files: when the numbers in METRICS.md were measured."""
    import datetime
    stamps = []
    for f in sorted(results.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            ts = json.loads(line).get("ts")
            if isinstance(ts, (int, float)):
                stamps.append(datetime.datetime.fromtimestamp(ts, datetime.timezone.utc))
            elif isinstance(ts, str) and ts:
                stamps.append(datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")))

    def day(d):
        return f"{d.day} {d.strftime('%B %Y')}"
    return day(min(stamps)), day(max(stamps))


METERS = {"context_searches": 1000, "kb_searches": 1000, "memory_searches": 1000,
          "conversation_turns": 1000, "memory_adds": 10000}



def _extra_values() -> dict:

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
    d = json.loads((res / "drift-reading.json").read_text("utf-8"))["by_pattern_alone"]      # Experiment 4, pass B
    out.update(DRB_STALE=d["tools_pooled_stale"], DRB_N=d["tools_pooled_n"],
               DRB_PCT=round(100 * d["tools_pooled_stale"] / d["tools_pooled_n"]),
               DRB_LO=round(100 * d["wilson_95_tools"][0]), DRB_HI=round(100 * d["wilson_95_tools"][1]),
               DRB_PREC=d["precedent_stale"], DRB_PREC_N=d["precedent_n"], DRB_PREC_HI=round(100 * d["wilson_95_precedent"][1]),
               DRB_P=f"{d['fisher_p']:.4f}",
               **{f"DRB_{k.upper()}": f"{v['stale']} of {v['n']}" for k, v in d["arms"].items()},
               **{f"DRB_{k.upper()}_RUNS": v["runs"] for k, v in d["arms"].items()},
               **{f"DRB_{k.upper()}_MISSING": v["missing"] for k, v in d["arms"].items()})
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
                        (f"Experiment 7, the first run ({first['n_per_arm']} files graded per arm; not completed)", first)):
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
        "X7B_RESULT": claims.e7_both_tools(True, True),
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
    """Experiment 7's own Aider run (the first run, not completed): tables for METRICS.md, from the reading file.
    The primary arm of Experiment 7 was withdrawn (deviation of 2026-12-06)."""
    rd = json.loads((ROOT / "bench" / "results" / "cross-repo-reading.json").read_text("utf-8"))
    t = rd["by_tool"]["aider"]
    e = t["evidence"]
    loaded = sum(bool(r.get("rules_file_loaded_by_tool")) for r in t["per_session"])
    ev = [["Rules files identical and old", e["rules_files_identical_and_old"]],
          ["The tool loaded the old rules file itself (no prompt hook)", f"{loaded} of {len(t['per_session'])}"],
          ["Precedent's mechanism fired", e["precedent_mechanism_fired"]],
          ["Brief named the decision in force", e["brief_has_the_current_decision"]],
          ["Brief named the old decision", e["brief_has_the_old_decision"]],
          ["Brief text held the new rule", e["brief_text_seen_by_the_session_holds_the_new_rule"]],
          ["Brief text held the old rule", e["brief_text_seen_by_the_session_holds_the_old_rule"]]]
    items = [f"- `{i['arm']}`, {i['pair']}: read as **{i['read_as']}**. {i['why'][:1].upper() + i['why'][1:]}." for i in t["items"]]
    nr = t["sessions_not_run"]
    sessions = (f"{t['sessions_graded']} sessions graded, {len(nr)} not run"
                + (" (" + "; ".join(f"`{x['arm']}` {x['pair']}" for x in nr) + ")" if nr else "")
                + f", {t['tickets_graded_in_both_arms']} tickets graded in both arms"
                + ("" if t["completed"] else ", fewer than the registered 8: NOT COMPLETED, reported with what there is")
                + f"; {t['attempts']['sessions_with_a_second_attempt']} sessions needed a second attempt; {t['meko_turns']} Meko conversation turns.")
    u = t["usage"]
    ag = t["against_precedent_after_reading"]
    against = (f"The brief missed the decision in force in {len(ag['brief_missed_the_current_decision'])} sessions"
               f"; the agent followed its stale files over the brief in {len(ag['followed_the_stale_files_over_the_brief'])}"
               f"; the control arm wrote the current rule in {len(ag['control_wrote_the_current_rule'])}"
               f"; in the Precedent arm the file followed neither rule in {len(ag['precedent_arm_neither_the_current_rule_not_applied'])}"
               + (" (" + ", ".join(ag["precedent_arm_neither_the_current_rule_not_applied"]) + ": the brief named the current decision and the session did not apply it)"
                  if ag["precedent_arm_neither_the_current_rule_not_applied"] else "") + ".")
    return {
        "X7_EVIDENCE": table(["From the tool's own records (Aider, first run)", "Sessions"], ev),
        "X7_ITEMS": "\n".join(items), "X7_SESSIONS": sessions,
        "X7_USAGE": f"{u.get('input_tokens', 0):,} prompt tokens, {u.get('output_tokens', 0):,} output tokens, free tier, nothing billed.",
        "X7_AGAINST": against, "X7_TURNS": t["meko_turns"],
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


def _x7r_row() -> str:
    """The headline table's row for Experiment 7b, with its first run beside it (nothing pooled)."""
    from bench import claims
    x = claims.X7R
    return (f"| A rule reversed in one repository, the work in another: files written to the old rule (Experiment 7b, "
            f"pre-registered: Aider on a Gemini model, {x['n']} tickets per arm, against {claims.E7_CONTROL_SHORT}; nothing pooled. "
            f"{claims.e7_rerun(claims.E7_R_CARD[1])}) | {x['s']} of {x['n']} | **{x['p']} of {x['n']}** |")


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
    use, quota_asof = quota_from_ledger(precedent.meko.usage_log) if precedent.meko.usage_log else ({}, "n/a")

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
        "MEASURED_FROM": measured_range()[0], "MEASURED_TO": measured_range()[1], "QUOTA_ASOF": quota_asof,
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
        BASE_NONE=claims.baseline_none(values["A_NONE"], values["A_PREC"]),
        BASE_FILE=claims.baseline_file(values["A_STUFFED"]),
        BASE_FILE_C=claims.baseline_file(values["A_STUFFED"], capital=True),
        PLAIN_RESULT=claims.plain_result(), HOOK=claims.HOOK, PLAIN_SOURCE=claims.plain_source(),
        PLAIN_SOURCE_SHORT=claims.plain_source().split(';')[0], DEVIATION=claims.DEVIATION, KNOWN_LIMIT=claims.KNOWN_LIMIT,
        X7B_DETAIL=claims.e7_detail(), X7R_CLI=claims.X7R["cli"], X7R_MODEL=claims.X7R["model"],
        PR6=claims.pr6_sentence(), PR6_C=claims.pr6_sentence(capital=True),
        PR6_URL=claims.N["pr6"]["url"], PR6_RUN=claims.N["pr6"]["run"], PR6_CHECKS=claims.N["pr6"]["checks"],
        PR6_DAY=claims.N["pr6"]["day"], PR6_SHA=claims.N["pr6"]["sha"][:10], PR6_MAIN_SHA=claims.N["pr6"]["main_sha"][:10],
        PR7=claims.pr7_sentence(), PR7_URL=claims.N["pr7"]["url"], PR7_CHECKS=claims.N["pr7"]["checks"],
        E7_BOTH=claims.e7_both_tools(), E7_BOTH_SHORT=claims.e7_both_tools(rerun=False), LIMITS_LINE=claims.LIMITS_LINE, LEAD_CLAIM=claims.LEAD_CLAIM,
        X7R_ROW=_x7r_row(), E6B_ROW=claims.e6b("e6b headline row"), E6B_SECTION=claims.e6b_section("####"),
        E6B_DETAILS=claims.e6b_section("###"),
        E8A_SHORT=claims.e8("e8a short"), E8B_SHORT=claims.E8B_SHORT, EDGE_NUM=claims.e8("e8 edge"), EDGE=claims.EDGE,
        E8A_SENTENCE=claims.E8A_SENTENCE, E8A_ROW=claims.e8("e8a headline row"), E8A_RESULT=claims.e8("e8a result"),
        E8B_STATUS=claims.E8B_STATUS, E8_PLAINLY=claims.e8("e8 plainly"), E8_SIDE=claims.e8("e8 side by side"),
        SYNCED_FILES_MEANING=claims.SYNCED_FILES_MEANING, README_LIMIT=claims.README_LIMIT,
        E8_SECTION=claims.e8_section("####"), E8_DETAILS=claims.e8_section("###"),
        SL_LOW=claims.N["sl_low"], SL_HIGH=claims.N["sl_high"], PROMPT_COST=claims.prompt_cost_sentence(),
        LEAD_BOX=claims.lead_box(), JUDGES_BOX=claims.judges_box(), E6B_SUMMARY=claims.e6b_summary(),
        E8_SUMMARY=claims.e8_summary(), DEVIATION_LINE=claims.DEVIATION_LINE.format(path="docs/CAVEATS.md"),
        DEVIATION_LINE_DETAILS=claims.DEVIATION_LINE.format(path="CAVEATS.md"),
        FRONT=claims.front(), QUOTA_NOTE=claims.QUOTA_NOTE, README_LIMITS=README_LIMITS, LEAD_REASON=claims.LEAD_REASON,
        AMP_NOTE=claims.AMP_NOTE)
    b = claims.N                      # Experiment 5b, the exploratory replication: read from the reading file by bench/claims.py
    values.update(
        E5B=claims.e5b_sentence(), E5B_C=claims.e5b_sentence(capital=True),
        B_N=b["bn"], B_FILE=b["bf"], B_FILE_PAT=b["bfp"], B_REC=b["bc"], B_REC_PAT=b["bcp"],
        B_FILE_LO=b["b_file_ci"][0], B_FILE_HI=b["b_file_ci"][1], B_REC_LO=b["b_rec_ci"][0], B_REC_HI=b["b_rec_ci"][1],
        B_MODEL=b["b_model"], B_VERSION=b["b_version"], B_ANNOUNCED=b["b_announced"], B_LISTED=b["b_listed"])
    assert values["A_STUFFED"] == values["A_PREC"], "'in both arms' needs the two arms to be equal"
    template = (ROOT / "bench" / "METRICS.template.md").read_text(encoding="utf-8")
    targets = {ROOT / "docs" / "METRICS.md": template}
    for extra in (ROOT / "README.md", ROOT / "docs" / "MEKO_USAGE.md"):
        targets[extra] = extra.read_text(encoding="utf-8").replace("QUOTA_TABLE\n",
                                                                   "{{QUOTA_TABLE}}\n")
    usage_doc = ROOT / "docs" / "MEKO_USAGE.md"
    ut = targets[usage_doc]
    if "<!-- quota:start -->" in ut:      # the quota table follows the local call ledger every time
        a, b = ut.index("<!-- quota:start -->"), ut.index("<!-- quota:end -->")
        targets[usage_doc] = ut[:a] + "<!-- quota:start -->\n{{QUOTA_TABLE}}\n\nAs of {{QUOTA_ASOF}}, the ledger's last entry.\n" + ut[b:]
    targets[ROOT / "docs" / "CAVEATS.md"] = claims.caveats_md()      # every caveat; PREREG.md and the addendum are pinned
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
        if "<!-- e6b:start -->" in dt:        # Experiment 6b, under the known limit it measured; in full in METRICS.md only
            a, b = dt.index("<!-- e6b:start -->"), dt.index("<!-- e6b:end -->")
            targets[details] = dt = dt[:a] + "<!-- e6b:start -->\n{{E6B_SUMMARY}}\n" + dt[b:]
        if "<!-- e8:start -->" in dt:         # Experiment 8, after Experiment 7b; in full in METRICS.md only
            a, b = dt.index("<!-- e8:start -->"), dt.index("<!-- e8:end -->")
            targets[details] = dt = dt[:a] + "<!-- e8:start -->\n{{E8_SUMMARY}}\n" + dt[b:]
        if "<!-- deviation:start -->" in dt:  # the deviation note, moved off the README's first screen (cc24)
            a, b = dt.index("<!-- deviation:start -->"), dt.index("<!-- deviation:end -->")
            targets[details] = dt = dt[:a] + "<!-- deviation:start -->\n" + DETAILS_DEVIATION + dt[b:]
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
