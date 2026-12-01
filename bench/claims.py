"""One source for every number said in the video, the deck, the README and the submission sheet.

`N` is read from the result files; nothing here is typed in by hand. `CLAIMS` ties a phrase to
the numbers it must carry. `audit(text)` checks a text both ways: a phrase that matches a claim
must carry the claim's numbers, and a number of a tracked kind ("14 of 15", "#34294",
"627 full days", "169 tests", "2.2x", ...) that stands outside every claim is reported as unsourced.
The video builder formats its cards and narration from `N`; `tests/test_numbers_match.py` runs
`audit` over what was written. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "bench" / "results"
SRC = {
    "r5": "bench/results/recall5-reading.json",
    "r5rows": "bench/results/recall5.jsonl",
    "drift": "bench/results/drift-reading.json",
    "oss": "bench/results/oss-catch.json",
    "wb": "bench/results/write-back.json",
    "metrics": "docs/metrics.json",
    "meko": "docs/MEKO_USAGE.md",
    "live": "demo/transcripts/two_tools_live.json",
    "suite": "pytest --collect-only -q",
    "ledgerline": "demo/ledgerline/tests (def test_ count)",
}


def _json(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def tool_delivered_rows() -> list[dict]:
    """Rows of Experiment 5's second pass (Claude Code, its own prompt hook)."""
    rows = [json.loads(l) for l in (ROOT / SRC["r5rows"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    return [r for r in rows if r.get("run") == "tool_delivered" and r.get("tool") == "claude_code"]


def _pair(text: str) -> tuple[int, int]:
    a, b = re.fullmatch(r"(\d+) of (\d+)", text).groups()
    return int(a), int(b)


def _day(iso: str) -> str:
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return f"{d.day} {d:%B %Y}"


def _utc(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def _stamp(iso: str) -> str:
    """'2024-11-29T21:09:32Z' -> '29 November 2024, 21:09 UTC'."""
    d = _utc(iso)
    return f"{d.day} {d:%B %Y}, {d:%H:%M} UTC"


def full_days(earlier: str, later: str) -> int:
    """Whole 24-hour days elapsed between two UTC timestamps (the one place this is computed)."""
    return (_utc(later) - _utc(earlier)).days


def calendar_days(earlier: str, later: str) -> int:
    """Difference of the two UTC calendar dates (what a count by hand from the dates gives)."""
    return (_utc(later).date() - _utc(earlier).date()).days


def numbers() -> dict:
    r5, dr, oss, wb = _json(SRC["r5"]), _json(SRC["drift"]), _json(SRC["oss"]), _json(SRC["wb"])
    h = _json(SRC["metrics"])["headline"]
    t5 = r5["tool_delivered"]["runs"][0]
    rows = tool_delivered_rows()
    c = dr["passes"]["C"]["after_reading"]
    meko = (ROOT / SRC["meko"]).read_text(encoding="utf-8")
    live = _json(SRC["live"])
    block = next(s for s in live["steps"] if str(s.get("result", "")).startswith("BLOCK"))
    none, _ = _pair(h["A_NONE"])
    n = dict(
        # Experiment 5, second pass: the notice delivered by Claude Code's own prompt hook
        rf=t5["after_reading"]["rules_file"]["stale"], rn=t5["n_per_arm"],
        rfp=t5["by_pattern_alone"]["rules_file"]["stale"],
        rc=t5["after_reading"]["recall"]["stale"], rcp=t5["by_pattern_alone"]["recall"]["stale"],
        hook=t5["delivery"]["hook_fired_at_step_2"], model=t5["model"],
        p_below="0.001" if max(t5["after_reading"]["fisher_p"], t5["by_pattern_alone"]["fisher_p"]) < 0.001 else "0.05",
        rows_rf=sum(1 for r in rows if r["arm"] == "rules_file" and r["outcome"] == "stale"),
        rows_rc=sum(1 for r in rows if r["arm"] == "recall" and r["outcome"] == "stale"),
        rows_n=len(rows), oc=h["R5T_OC_N"],
        # Experiment 5, first pass (the runner delivered the notice)
        r1f=r5["after_reading"]["rules_file"]["stale"], r1n=r5["after_reading"]["rules_file"]["n"],
        r1c=r5["after_reading"]["recall"]["stale"], r1fp=r5["by_pattern_alone"]["rules_file"]["stale"],
        r1cp=r5["by_pattern_alone"]["recall"]["stale"],
        # drift (Experiment 4), both passes
        a=dr["tools_pooled_stale"], an=dr["tools_pooled_n"],
        ap=dr["after_reading"]["precedent"]["stale"], apn=dr["after_reading"]["precedent"]["n"],
        c=c["tools_pooled_stale"], cn=c["tools_pooled_n"], cp=c["precedent_stale"], cpn=c["precedent_n"],
        cruns=dr["passes"]["C"]["runs"],
        # the Backstage catch
        pr=oss["change"]["pull"],
        # full days elapsed between the two merges, computed here from the two UTC timestamps
        days=full_days(oss["reversal"]["merged_at"], oss["change"]["merged_at"]),
        days_in_file=oss["change"]["days_after_the_reversal"],
        cal_days=calendar_days(oss["reversal"]["merged_at"], oss["change"]["merged_at"]),
        merged_utc=_stamp(oss["change"]["merged_at"]), reversed_utc=_stamp(oss["reversal"]["merged_at"]),
        line=oss["review"]["findings"][0]["line"], file=oss["review"]["findings"][0]["file"],
        code=oss["review"]["findings"][0]["code"], verdict=oss["review"]["verdict"],
        found=len(oss["review"]["findings"]), new=h["OSS_NEW"],
        frozen=len(oss["frozen_rules_file"]["findings"]),
        comments=oss["is_it_a_real_break"]["the_catch"]["review_comments_on_the_pull_request"],
        merged=_day(oss["change"]["merged_at"]), reversed=_day(oss["reversal"]["merged_at"]),
        # compliance and prompt cost (first experiments)
        none=none, applicable=_pair(h["A_NONE"])[1], stuffed=_pair(h["A_STUFFED"])[0], prec=_pair(h["A_PREC"])[0],
        ratio=h["PT_RATIO"],
        # context only: the old rule reaching the agent
        fc_n=h["FC_N"], fc_file=h["FC_FILE"], fc_ret=h["FC_RET"], fc_prec=h["FC_PREC"],
        # write-back: the old rule in Meko's own hits, before and after
        wb_n=wb["measures"]["before"]["summary"]["of"],
        wb_before=wb["measures"]["before"]["summary"]["stale_in_context"],
        wb_after=wb["measures"]["after"]["summary"]["stale_in_context"],
        wb_before_unwarned=wb["measures"]["before"]["summary"]["old_rule_given_without_a_warning"],
        wb_after_unwarned=wb["measures"]["after"]["summary"]["old_rule_given_without_a_warning"],
        # Meko's self-learning replay, as written in docs/MEKO_USAGE.md
        sl_low=re.search(r"scored \*\*(0\.\d+) \(low", meko).group(1),
        sl_high=re.search(r"\*\*(0\.\d+) \(high\)", meko).group(1),
        # the live two-tool clip
        live_line=int(re.search(r"statements\.py:(\d+)", block["result"]).group(1)),
    )
    return n


def collected_tests(refresh: bool = False) -> int:
    """Number of tests pytest collects, cached on the test files' names, sizes and times."""
    files = sorted(p for p in (ROOT / "tests").rglob("*.py"))
    key = hashlib.sha256("|".join(
        f"{p.relative_to(ROOT).as_posix()}:{p.stat().st_size}:{p.stat().st_mtime_ns}" for p in files).encode()).hexdigest()
    cache = ROOT / ".pytest_cache" / "collected_tests.json"
    if cache.exists() and not refresh:
        try:
            c = json.loads(cache.read_text(encoding="utf-8"))
            if c.get("key") == key:
                return int(c["count"])
        except (ValueError, KeyError):
            pass
    venv = ROOT / ".venv" / "Scripts" / "python.exe"
    exe = str(venv) if venv.exists() else sys.executable
    out = subprocess.run([exe, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "tests"],
                         cwd=ROOT, capture_output=True, text=True, timeout=300).stdout
    m = re.search(r"^(\d+) tests? collected", out, re.M)
    per_file = re.findall(r"^tests[\/]\S+\.py: (\d+)$", out, re.M)      # the form -q takes when the project adds its own -q
    if "error" in out.lower() or not (m or per_file):
        raise RuntimeError("pytest --collect-only gave no count: " + out[-400:])
    count = int(m.group(1)) if m else sum(map(int, per_file))
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps({"key": key, "count": count}), encoding="utf-8")
    return count


def ledgerline_tests() -> int:
    """Tests of the demo service itself (not of this project's suite)."""
    return sum(len(re.findall(r"^def test_", p.read_text(encoding="utf-8"), re.M))
               for p in (ROOT / "demo" / "ledgerline" / "tests").rglob("*.py"))


N = numbers()
D = r"(\d+)"
P = rf"{D} of {D}"


def claims(tests: int | None = None) -> list[tuple[str, str, tuple, str]]:
    """(name, phrase pattern, the numbers its groups must carry, source)."""
    n = N
    out = [
        # --- Experiment 5, the notice delivered by the tool's own hook
        ("e5 rules file, after reading", rf"{P} shipped the old rule", (n["rf"], n["rn"]), "r5"),
        ("e5 recall", rf"recall notice, (?:delivered by the coding tool's own prompt hook, )?{P}", (n["rc"], n["rn"]), "r5"),
        ("e5 recall (card)", rf"{P} with Precedent's recall notice", (n["rc"], n["rn"]), "r5"),
        ("e5 recall (README)", rf"{P} \(recall notice\)", (n["rc"], n["rn"]), "r5"),
        ("e5 hook fired", rf"hook fired in {P} sessions", (n["hook"], n["rn"]), "r5"),
        ("e5 by pattern", rf"{P} by (?:the registered )?pattern alone", (n["rfp"], n["rn"]), "r5rows"),
        ("e5 after reading", rf"{P} after reading", (n["rf"], n["rn"]), "r5"),
        ("e5 README row", rf"{P} after reading, {D} by pattern \(rules file\)", (n["rf"], n["rn"], n["rfp"]), "r5"),
        ("e5 against", rf"{P} against {P} \(Experiment 5", (n["rf"], n["rn"], n["rc"], n["rn"]), "r5"),
        ("e5 hook run (sheet)", rf"delivering the notice: {P} against {P} \({D} and {D} by pattern alone\)",
         (n["rf"], n["rn"], n["rc"], n["rn"], n["rfp"], n["rcp"]), "r5"),
        ("e5 Fisher exact", r"p < (0\.\d+) either way", (n["p_below"],), "r5"),
        ("e5 sessions", rf"{D} agent sessions wrote a plan", (n["rn"],), "r5"),
        ("e5 sessions per arm", rf"{re.escape(n['model'])}, {D} sessions per arm", (n["rn"],), "r5"),
        ("e5 second tool", rf"(?:reached|through) (?:only )?{D} sessions per arm", (n["oc"],), "metrics"),
        ("e5 first pass (sheet)",
         rf"of {D} sessions caught mid-task by a reversal, {D} with a rules file shipped the old rule and {P} with the "
         rf"recall notice did \({D} and {D} by pattern alone",
         (n["r1n"], n["r1f"], n["r1c"], n["r1n"], n["r1fp"], n["r1cp"]), "r5"),
        # --- drift
        ("drift, both passes (said)", rf"drifted on {D}, then {P} tickets, against {D} and {P} with a brief",
         (n["a"], n["c"], n["cn"], n["ap"], n["cp"], n["cpn"]), "drift"),
        ("drift, first pass", rf"reversed rule on {P} tickets", (n["a"], n["an"]), "drift"),
        ("drift, second pass", rf"on {P} in a second pass of {D} independent runs", (n["c"], n["cn"], n["cruns"]), "drift"),
        ("drift, second pass (sheet)", rf"second pass of {D} independent runs gave {P} against {P}",
         (n["cruns"], n["c"], n["cn"], n["cp"], n["cpn"]), "drift"),
        ("drift with a brief", rf"Precedent brief:? {P}, then {P}", (n["ap"], n["apn"], n["cp"], n["cpn"]), "drift"),
        ("drift with a brief (sheet)", rf"Precedent brief, {P}, with", (n["ap"], n["apn"]), "drift"),
        ("drift list", rf"Drift \(Experiment 4\): {P}, then {P}", (n["a"], n["an"], n["c"], n["cn"]), "drift"),
        ("drift table, first pass", rf"{P} against {P} \(drift, first pass", (n["a"], n["an"], n["ap"], n["apn"]), "drift"),
        ("drift table, second pass", rf"{P} against {P} \(drift, second pass, {D} independent runs",
         (n["c"], n["cn"], n["cp"], n["cpn"], n["cruns"]), "drift"),
        ("drift README row", rf"{P}; {P} \| {P}; {P}", (n["a"], n["an"], n["c"], n["cn"], n["ap"], n["apn"], n["cp"], n["cpn"]), "drift"),
        # --- the Backstage catch
        ("backstage pull request", r"(?:[Pp]ull request \(?|backstage/backstage|Backstage )#(\d{3,})", (n["pr"],), "oss"),
        ("backstage pull request link", rf"backstage/backstage/pull/{D}", (n["pr"],), "oss"),
        ("backstage days", rf"\b{D} full days\b", (n["days"],), "oss"),
        ("backstage calendar days", rf"\b{D} calendar days\b", (n["cal_days"],), "oss"),
        ("backstage line", rf"(?:KubernetesWatcher\.ts(?:, line |:)|days, line ){D}", (n["line"],), "oss"),
        ("backstage frozen rules file", rf"\b{D} lines (?:flagged|for a frozen rules file)", (n["frozen"],), "oss"),
        ("backstage new lines", rf"blocked, {D} new line", (n["new"],), "metrics"),
        ("backstage findings", rf"{D} finding\(s\)", (n["found"],), "oss"),
        ("backstage review comments", rf"{D} review comments", (n["comments"],), "oss"),
        # --- earlier experiments, where they are mentioned
        ("compliance", rf"{P} applicable decisions", (n["none"], n["applicable"]), "metrics"),
        ("compliance, both arms", rf"\({P} both arms\)", (n["stuffed"], n["applicable"]), "metrics"),
        ("up-to-date file baseline", rf"{P} in both arms", (n["stuffed"], n["applicable"]), "metrics"),
        ("prompt cost", r"(\d+(?:\.\d+)?)x the prompt tokens", (n["ratio"],), "metrics"),
        ("context only", rf"{P} times with a rules file, {P} with retrieval alone, and {P} with Precedent",
         (n["fc_file"], n["fc_n"], n["fc_ret"], n["fc_n"], n["fc_prec"], n["fc_n"]), "metrics"),
        ("write-back, before", rf"[Bb]efore write-back(?: \||:) {P}(?: \||,) {P}",
         (n["wb_before"], n["wb_n"], n["wb_before_unwarned"], n["wb_n"]), "wb"),
        ("write-back, after", rf"[Aa]fter write-back(?: \||:) {P}(?: \||,) {P}",
         (n["wb_after"], n["wb_n"], n["wb_after_unwarned"], n["wb_n"]), "wb"),
        # --- Meko's self-learning replay and the live clip
        ("self-learning replay", r"(0\.\d+) to (0\.\d+)", (n["sl_low"], n["sl_high"]), "meko"),
        ("self-learning low", r"scored (0\.\d+)", (n["sl_low"],), "meko"),
        ("self-learning high", r"replay gave (0\.\d+)", (n["sl_high"],), "meko"),
        ("live clip line", rf"S02 at line {D}", (n["live_line"],), "live"),
    ]
    if tests is not None:
        out.append(("test count", rf"(?<!standard library only, )\b{D} (?:offline )?tests\b", (tests,), "suite"))
        # the demo service has its own small suite, named as such where it is mentioned
        out.insert(0, ("demo service's own tests", rf"standard library only, {D} tests", (ledgerline_tests(),), "ledgerline"))
    return [(name, rx, tuple(str(x) for x in want), SRC[src]) for name, rx, want, src in out]


# Kinds of number that may not stand outside a claim.
TRACKED = r"\b\d+ of \d+\b|#\d{3,}|\b\d+ (?:full |calendar )?days\b|\b\d+ (?:offline )?tests\b|\b\d+(?:\.\d+)?x\b|\b0\.\d+\b(?!\.\d)"   # a score such as 0.21, not a version such as 0.86.2
# The README and the submission sheet carry other experiments' numbers too; there the tracked kinds are the ones below.
TRACKED_DOCS = r"\b\d+ of (?:15|60|145)\b|#\d{3,}|\b\d+ (?:full |calendar )?days\b|\b\d+ (?:offline )?tests\b|\b\d+(?:\.\d+)?x\b"
# Every mention of the suite's size, and of the Backstage day count, in any document.
TRACKED_COUNTS = r"\b\d+ (?:[a-z-]+ )?tests\b|\b6\d\d (?:[a-z]+ )?days\b"
TRACKED_ALL = TRACKED + (r"|\b\d+ (?:new )?lines?\b|\bline \d+\b|\b\d+ (?:independent )?runs\b|\b\d+ (?:agent )?sessions\b"
                         r"|\b\d+ review comments\b|\b\d+ finding")


def plain(text: str) -> str:
    """Markdown emphasis and code marks removed, white space collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"[*`]", "", text)).strip()


COUNT_CLAIMS = ("test count", "demo service's own tests", "backstage days", "backstage calendar days")


def audit(text: str, tests: int | None = None, tracked: str = TRACKED_ALL,
          only: tuple | None = None) -> tuple[list[dict], list[str]]:
    """(claims found, problems). A problem is a claim with the wrong numbers or a tracked number outside any claim.

    `only` limits the check to the named claims (for long documents that carry many other
    experiments' numbers: there only the suite's size and the Backstage day count are checked)."""
    text = plain(text)
    found, spans, problems = [], [], []
    for name, rx, want, source in claims(tests):
        if only and name not in only:
            continue
        for m in re.finditer(rx, text):
            got = tuple(m.groups())
            spans.append(m.span())
            found.append({"claim": name, "text": m.group(0), "values": list(got), "source": source})
            if got != want:
                problems.append(f"{name}: '{m.group(0)}' says {got}, {source} says {want}")
    for m in re.finditer(tracked, text):
        if not any(a <= m.start() and m.end() <= b for a, b in spans):
            problems.append(f"no source for '{m.group(0)}' in '...{text[max(0, m.start() - 50):m.end() + 30]}...'")
    found.sort(key=lambda f: (text.find(f["text"]), f["claim"]))
    return found, problems


def spoken(n: int) -> str:
    """A count as the narrator says it: 14 -> 'fourteen', 627 -> 'six hundred and twenty seven'."""
    ones = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
            "seventeen eighteen nineteen").split()
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    n = int(n)
    if n < 20:
        return ones[n]
    if n < 100:
        return tens[n // 10 - 2] + (" " + ones[n % 10] if n % 10 else "")
    if n < 1000:
        return ones[n // 100] + " hundred" + (" and " + spoken(n % 100) if n % 100 else "")
    raise ValueError(n)
