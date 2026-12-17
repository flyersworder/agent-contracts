"""Regenerate every spend-certification figure cited in the paper.

The spend-certification paper cites figures from four case studies. This
script prints each of them straight from the library
(``certify_runs``, ``compare_arms``, ``certify_run``) and the adapters, so a
figure in the paper is never copied from an old report. Each section runs only
when its input is given:

    PYTHONPATH=. uv run python -m evaluation.spend_certification.paper_figures \\
        --tbench-data <leaderboard checkout>/submissions/terminal-bench/2.0 \\
        --tbench-timeouts runs/spend-cert/tbench-tasks/timeouts.json \\
        --dabstep-results <agentic-data-contracts>/experiments/dabstep-contract-eval/results \\
        --chamber-wt runs/m6-wt-ladder-final.parquet \\
        --chamber-lt <light-tunnel all-low archive>.parquet \\
        --swebench-records <records written by swebench_records.py>.jsonl

Terminal-Bench job and trial configs can hold credentials, so this script reads
only the named multiplier and timeout keys from them and prints nothing else
from those files. How to obtain each input: ``paper_analysis/README.md``.
"""

from __future__ import annotations

import argparse
import json
import random
from collections import Counter
from pathlib import Path
from statistics import median
from typing import TYPE_CHECKING, Any

from agent_contracts.certification import (
    CertificationConfig,
    IngestionResult,
    certify_run,
    certify_runs,
    compare_arms,
    load_records,
)
from agent_contracts.certification.population import select_attempts
from evaluation.spend_certification.adapters import chamber, dabstep, harbor

if TYPE_CHECKING:
    from collections.abc import Sequence

TBENCH_MODEL = "claude-opus-4.6"
# The ranking set: the submissions whose only model is Claude Opus 4.6.
TBENCH_RANKED = (
    "Capy__Claude-Opus-4.6",
    "Crux__Claude-Opus-4.6",
    "Droid__Claude-Opus-4.6",
    "Forge__Opus-4.6",
    "Judy__Claude-Opus-4.6",
    "MAYA__Claude-4.6-opus",
    "Meta-Harness__Claude-Opus-4.6",
    "Mux__Claude-Opus-4.6",
    "Terminus-KIRA__Claude-Opus-4.6",
    "Terminus2__Claude-Opus-4.6",
    "WozCode__Claude-Opus-4.6",
    "copilot-cli__claude-opus-4.6",
    "logos__claude-opus-4.6",
    "pilot-real__claude-opus-4-6",
)
MULTIPLIER_KEYS = (
    "timeout_multiplier",
    "agent_timeout_multiplier",
    "agent_setup_timeout_multiplier",
    "verifier_timeout_multiplier",
    "environment_build_timeout_multiplier",
)
TIMEOUT_KEYS = (
    ("agent", "override_timeout_sec"),
    ("agent", "max_timeout_sec"),
    ("verifier", "override_timeout_sec"),
    ("verifier", "max_timeout_sec"),
)
SWEBENCH_VERIFIED_TASKS = 500  # instances in SWE-bench Verified
DABSTEP_CONTRAST = ("deepseek-v4-flash", "contract", "manual_prompt")
# The constant the cells ran under (adapters/chamber.py docstring) and today's WT
# figure; the WT section checks that the verdicts agree under both.
C95_NEGOTIATE_RAN = 4138
C95_NEGOTIATE_WT_TODAY = 6102
LT_BUDGET_K = 30
BOOTSTRAP_DRAWS = 2000


def _score(rescore: Any, arm: str) -> str:
    """``score (rank)``, or ``-`` for an arm with no scored task (C5 omits it)."""
    if arm not in rescore.scores:
        return "-"
    return f"{rescore.scores[arm]:.4f} ({rescore.ranks[arm]})"


def _verdicts(certs: Sequence[Any]) -> Counter[str]:
    return Counter(c.verdict.value for c in certs)


def load_tbench(data_dir: Path, timeouts: Path) -> IngestionResult:
    """The ranking set's trials; ``data_dir`` may hold every submission."""
    return harbor.load(
        data_dir,
        json.loads(timeouts.read_text()),
        model=TBENCH_MODEL,
        submissions=TBENCH_RANKED,
    )


def tbench_config(data: IngestionResult, **fields: Any) -> CertificationConfig:
    """Harbor's scoring: a trial that ran but has no score counts as a failure."""
    cells = frozenset((r.arm, r.task_id, r.repeat) for r in data.records)
    return harbor.config(attempt="last", missing="as_failure", manifest=cells, **fields)


def limit_settings(data_dir: Path, submissions: Sequence[str]) -> Counter[tuple[str, str, Any]]:
    """Settings that change a time limit, over every job and trial config."""
    settings: Counter[tuple[str, str, Any]] = Counter()
    for arm in submissions:
        for cfg in sorted((data_dir / arm).rglob("config.json")):
            raw = json.loads(cfg.read_text())
            for key in MULTIPLIER_KEYS:
                if raw.get(key) is not None and raw[key] != 1.0:
                    settings[(arm, key, raw[key])] += 1
            for section, key in TIMEOUT_KEYS:
                part = raw.get(section)
                if isinstance(part, dict) and part.get(key) is not None:
                    settings[(arm, f"{section}.{key}", part[key])] += 1
    return settings


def tbench(data_dir: Path, timeouts: Path) -> None:
    print("## Terminal-Bench 2.0, ranking set (Claude Opus 4.6)\n")
    data = load_tbench(data_dir, timeouts)
    config = tbench_config(data)
    report = certify_runs(data, config)
    c5 = compare_arms(data, config).c5
    legacy = harbor.legacy(data)
    by_arm: dict[str, list[Any]] = {}
    for cert in report.certificates:
        by_arm.setdefault(cert.record.arm, []).append(cert)
    unscored = sum(r.score is None for r in data.records)
    print(f"records {len(data.records)}, arms {len(by_arm)}, unscored {unscored} (as failures)\n")
    print(
        "| arm | n | certified | violated | unverifiable | R7 | original (rank) "
        "| standard (rank) | re-scored | beyond standard | solved |"
    )
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    orig, std = c5["original"], c5["standard"]
    for arm in sorted(by_arm, key=lambda a: orig.ranks.get(a, len(by_arm) + 1)):
        certs = by_arm[arm]
        v = _verdicts(certs)
        r7 = sum(any(f.check == "R7" for f in c.findings) for c in certs)
        lg = legacy.get(arm, {})
        print(
            f"| {arm} | {len(certs)} | {v['certified']} | {v['violated']} "
            f"| {v['unverifiable']} | {r7} | {_score(orig, arm)} "
            f"| {_score(std, arm)} | {std.n_rescored.get(arm, 0)} "
            f"| {lg.get('beyond_standard')} | {lg.get('solved')}/{lg.get('trials')} |"
        )
    print("\nArms with no certified run, and why:")
    for arm, certs in sorted(by_arm.items()):
        if _verdicts(certs)["certified"] == 0:
            reasons = Counter(
                f"{dim}: {why}"
                for c in certs
                for (_, dim), why in c.unverifiable.items()
                if dim != "*"
            )
            print(f"- {arm}: {dict(reasons)}")
    # R7 above is the authoritative per-trial check: it compares each trial's applied
    # grant with the standard one. This scan is the human-readable cause, over every
    # job and trial config, including the timeout override and cap keys.
    print("\nConfig settings that change a time limit, counted over all job and trial configs")
    print("(only these keys are read):")
    settings = limit_settings(data_dir, TBENCH_RANKED)
    for (arm, key, value), n in sorted(settings.items(), key=str):
        print(f"- {arm}: {key} = {value} in {n} configs")
    if not settings:
        print("- none")
    print()


def _subset(data: IngestionResult, comparison: str) -> IngestionResult:
    """One model's records, with its issues (compare_arms takes one comparison)."""
    keep = {r.key for r in data.records if r.comparison == comparison}
    sources = {r.source.rsplit(":", 1)[0] for r in data.records if r.key in keep}
    return IngestionResult(
        records=tuple(r for r in data.records if r.key in keep),
        issues=tuple(
            i
            for i in data.issues
            if i.key in keep or (i.key is None and i.source.rsplit(":", 1)[0] in sources)
        ),
        source_counts=data.source_counts,
        adapters=data.adapters,
        recommended_time_tolerance_s=data.recommended_time_tolerance_s,
        notes=data.notes,
    )


def complete_cases(data: IngestionResult) -> tuple[list[str], dict[str, dict[str, Any]]]:
    """The tasks every arm has a score for, and each arm's scored run per task."""
    by_arm: dict[str, dict[str, Any]] = {}
    for r in select_attempts(data.records, "last")[0]:
        runs = by_arm.setdefault(r.arm, {})
        if r.score is not None:
            runs[r.task_id] = r
    return sorted(set.intersection(*(set(runs) for runs in by_arm.values()))), by_arm


def usual_rate_gap(data: IngestionResult, reference: str, other: str) -> tuple[float, float]:
    """(reference - other, rate) if other's stopped failures were solved at its usual rate.

    The usual rate is ``other``'s mean score on the tasks where it was not
    stopped. Only tasks that every arm has a score for are counted, as in the
    complete-case comparison.
    """
    shared, by_arm = complete_cases(data)
    ref, low = by_arm[reference], by_arm[other]
    free = [low[t].score for t in shared if not low[t].stops]
    if not free:
        raise ValueError(f"{other} was stopped on every shared task: no usual rate")
    rate = sum(free) / len(free)
    credited = [max(low[t].score, rate) if low[t].stops else low[t].score for t in shared]
    return sum(ref[t].score for t in shared) / len(shared) - sum(credited) / len(shared), rate


def gap_interval(data: IngestionResult, reference: str, other: str) -> tuple[float, float]:
    """95% interval of reference - other, resampling the complete-case tasks (seed 0)."""
    shared, by_arm = complete_cases(data)
    diffs = [by_arm[reference][t].score - by_arm[other][t].score for t in shared]
    rng = random.Random(0)
    draws = sorted(
        sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(BOOTSTRAP_DRAWS)
    )
    return draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws)) - 1]


def stop_summary(data: IngestionResult, arm: str) -> str:
    """The arm's stopped runs on the complete-case tasks: how many, why, how many failed."""
    shared, by_arm = complete_cases(data)
    stopped = [r for t in shared if (r := by_arm[arm][t]).stops]
    if not stopped:
        return f"{arm}: 0 of {len(shared)} stopped"
    kinds = Counter(s.dimension for r in stopped for s in r.stops)
    shares = [
        r.consumption.tokens / r.grant.limits["tokens"].value
        for r in stopped
        if r.consumption.tokens is not None
    ]
    most = f"{max(shares):.0%}" if shares else "not recorded"
    return (
        f"{arm}: {len(stopped)} of {len(shared)} stopped {dict(kinds)}, "
        f"{sum(r.score == 0 for r in stopped)} failed, largest token use {most} of the grant"
    )


def dabstep_row(data: IngestionResult, reference: str, other: str) -> str:
    """The pair's leader and its gap: recorded, worst case, and at the usual rate."""
    config = CertificationConfig(attempt="last", missing="complete_case", reference=reference)
    pair = next(
        p for p in compare_arms(data, config).c3 if {p.higher, p.lower} == {reference, other}
    )
    usual, rate = usual_rate_gap(data, pair.higher, pair.lower)
    return f"{pair.higher} | {pair.gap:.4f} | {pair.bound_gap:.4f} | {usual:.4f} (rate {rate:.4f})"


def dollars_over(certs: Sequence[Any]) -> list[float]:
    """Sorted dollars over the limit, for the runs that were over on cost."""
    return sorted(e.excess for c in certs for e in c.excesses if e.dimension == "cost_usd")


def print_run_totals(certs: Sequence[Any]) -> None:
    """Would a check of the run total alone have seen the graph violations?"""
    violated = [c for c in certs if c.verdict.value == "violated"]
    if not violated:
        return
    nodes = Counter(e.node for c in violated for e in c.excesses)
    shares = [
        c.record.consumption.tokens / c.record.grant.limits["tokens"].value
        for c in violated
        if c.record.consumption.tokens is not None
    ]
    totals = [f"run total over the run's grant: {sum(s > 1 for s in shares)}"]
    if shares:
        totals.append(f"largest total {max(shares):.0%} of the grant")
    if unrecorded := len(violated) - len(shares):
        totals.append(f"{unrecorded} without a recorded total")
    print(f"  violated {len(violated)}, excess at {dict(nodes)}; {', '.join(totals)}")


def print_token_overspend(certs: Sequence[Any]) -> None:
    """Size of the token excesses, as a share of what the agent was allocated."""
    over = [
        e.excess / e.limit for c in certs for e in c.excesses if e.dimension == "tokens" and e.limit
    ]
    if over:
        print(
            f"- tokens over the allocation: {len(over)}, median {median(over):.0%}, "
            f"range {min(over):.0%} to {max(over):.0%}"
        )


def dabstep_figures(results: Path) -> None:
    print("## DABStep\n")
    data = dabstep.load(results)
    report = certify_runs(data, CertificationConfig(attempt="last", missing="exclude"))
    print(f"records {len(data.records)}, verdicts {dict(_verdicts(report.certificates))}")
    reasons = Counter(
        tuple(sorted(set(c.unverifiable.values())))
        for c in report.certificates
        if c.verdict.value == "unverifiable"
    )
    print(f"unverifiable reasons {dict(reasons)}")
    for model in sorted({r.comparison for r in data.records}):
        certs = [c for c in report.certificates if c.record.comparison == model]
        print(f"- {model}: {dict(_verdicts(certs))}")
    model, reference, other = DABSTEP_CONTRAST
    config = CertificationConfig(attempt="last", missing="complete_case", reference=reference)
    print(f"\n{reference} vs {other}, every model:")
    print("| model | leader | gap | worst case | stopped runs at the usual rate |")
    print("|---|---|---|---|---|")
    for name in sorted({r.comparison for r in data.records}):
        print(f"| {name} | {dabstep_row(_subset(data, name), reference, other)} |")
    cmp_ = compare_arms(_subset(data, model), config)
    c3 = next(p for p in cmp_.c3 if p.higher == reference and p.lower == other)
    c4 = next(c for c in cmp_.c4 or () if c.other == other)
    print(f"\n{model}, {reference} vs {other}:")
    low, high = gap_interval(_subset(data, model), reference, other)
    print(f"- C3 gap {c3.gap:.4f}, worst-case bound_gap {c3.bound_gap:.4f}")
    print(f"- 95% interval of the gap [{low:.3f}, {high:.3f}] ({BOOTSTRAP_DRAWS} draws over tasks)")
    for arm in (reference, other):
        print(f"- {stop_summary(_subset(data, model), arm)}")
    print(
        f"- C4 shared tasks {c4.shared_tasks}, stopped {c4.stopped_tasks}, "
        f"net on stopped {c4.net_on_stopped} of net {c4.net_total} = {c4.ratio}"
    )
    print()


def chamber_wt(archive: Path) -> list[Any]:
    """Print the wind-tunnel verdicts; returns the certificates under the constant that ran."""
    import pandas as pd

    print("## Chamber, wind tunnel\n")
    frame = pd.read_parquet(archive)
    frame = frame.loc[:, ~frame.columns.duplicated()]
    cells = frame[frame.conservation_certified.notna()]
    results = {}
    ran: list[Any] = []
    for c95 in (C95_NEGOTIATE_RAN, C95_NEGOTIATE_WT_TODAY):
        data = chamber.load(cells, chamber="wt", c95_negotiate=c95, calibration_source="paper")
        certs = [certify_run(r) for r in data.records]
        results[c95] = _verdicts(certs)
        if c95 == C95_NEGOTIATE_RAN:
            ran = certs
        legacy = int(chamber.legacy(cells, chamber="wt", c95_negotiate=c95).sum())
        print(
            f"- c95_negotiate {c95}: {len(cells)} cells, {dict(results[c95])}, legacy certified {legacy}"
        )
        print_run_totals(certs)
    agree = results[C95_NEGOTIATE_RAN] == results[C95_NEGOTIATE_WT_TODAY]
    print(f"- verdicts identical under both constants: {agree}\n")
    return ran


def chamber_lt(archives: Sequence[Path]) -> list[Any]:
    """Print the light-tunnel verdicts; returns the certificates at the audited budget."""
    import pandas as pd

    print(f"## Chamber, light tunnel (k={LT_BUDGET_K}, cells with a delegation graph)\n")
    audited: list[Any] = []
    for archive in archives:
        frame = pd.read_parquet(archive)
        frame = frame.loc[:, ~frame.columns.duplicated()]
        cells = frame[
            (frame.status == "ok") & (frame.chamber == "lt") & frame.conservation_certified.notna()
        ]
        for (k, arm), group in cells.groupby(["budget_k", "agent_name"]):
            data = chamber.load(
                group, chamber="lt", c95_negotiate=C95_NEGOTIATE_RAN, calibration_source="paper"
            )
            certs = [certify_run(r) for r in data.records]
            verdicts = _verdicts(certs)
            recorded = int(group.conservation_certified.astype(bool).sum())
            if k == LT_BUDGET_K:
                audited += certs
            print(
                f"- {archive.stem} {arm}{'' if k == LT_BUDGET_K else f' (k={k}, not audited)'}: n={len(group)}, run-time certified {recorded}, {dict(verdicts)}"
            )
            print_run_totals(certs)
    print()
    return audited


def swebench(path: Path) -> None:
    print("## SWE-bench Verified bash-only (generic JSONL, no adapter)\n")
    data = load_records(path)
    # The leaderboard scores an instance with no published run as unresolved (one
    # entry publishes 441 of 500 runs), so every arm is scored over the full task
    # list, and a task it did not publish counts as a failure.
    tasks = {r.task_id for r in data.records}
    if len(tasks) != SWEBENCH_VERIFIED_TASKS:
        raise SystemExit(f"expected {SWEBENCH_VERIFIED_TASKS} distinct tasks, found {len(tasks)}")
    arms = {r.arm for r in data.records}
    repeats = {r.repeat for r in data.records}  # cells are (arm, task, repeat)
    manifest = frozenset((a, t, rep) for a in arms for t in tasks for rep in repeats)
    config = CertificationConfig(attempt="last", missing="as_failure", manifest=manifest)
    report = certify_runs(data, config)
    c5 = compare_arms(data, config).c5
    orig, appl = c5["original"], c5["applied"]
    by_arm: dict[str, list[Any]] = {}
    for cert in report.certificates:
        by_arm.setdefault(cert.record.arm, []).append(cert)

    def recorded(certs: Sequence[Any]) -> bool:
        # the converter's own classification, not a bound (a 0 limit is "unbounded")
        return any(c.record.grant.derivation.inputs.get("grant") == "recorded" for c in certs)

    print(f"records {len(data.records)}, issues {len(data.issues)}, entries {len(by_arm)}\n")
    for label, want in (("recorded grant", True), ("unrecorded grant", False)):
        group = [c for certs in by_arm.values() if recorded(certs) == want for c in certs]
        arms = sum(recorded(certs) == want for certs in by_arm.values())
        print(f"- {label}: {arms} entries, {len(group)} runs, {dict(_verdicts(group))}")
    limits = Counter(
        (
            c.record.grant.derivation.inputs["step_limit"],
            c.record.grant.derivation.inputs["cost_limit"],
        )
        for c in report.certificates
        if c.record.grant.derivation.inputs.get("grant") == "recorded"
    )
    print(f"- limits read from each run's own trajectory (calls, $): {dict(limits)}")
    violated = [c for c in report.certificates if c.verdict.value == "violated"]
    over = dollars_over(violated)
    if over:
        print(
            f"- dollars over the limit: median {over[len(over) // 2]:.3f}, max {over[-1]:.2f}; "
            f"{sum(x <= 0.05 for x in over)} within 5 cents, {sum(x <= 0.30 for x in over)} within 30"
        )
    labels = Counter(c.label.value if c.label is not None else "-" for c in violated)
    observed = Counter(c.record.stop_status.value for c in violated)
    solved = sum(c.record.score == 1.0 for c in violated)
    print(f"- violated runs by label: {dict(labels)}; stop status {dict(observed)}")
    print(f"- solved among them: {solved}")
    print(f"- re-scored as failures (C5 applied): {sum(appl.n_rescored.values())}")
    moved = [a for a in orig.ranks if orig.ranks[a] != appl.ranks.get(a)]
    print(f"- rank changes: {moved or 'none'}")
    print(f"- reversals {list(appl.reversals)}; new ties {list(appl.ties)}")
    published: dict[str, set[str]] = {}
    for r in data.records:
        published.setdefault(r.arm, set()).add(r.task_id)
    short = {a: len(t) for a, t in published.items() if len(t) < SWEBENCH_VERIFIED_TASKS}
    print(
        f"- entries publishing fewer than {SWEBENCH_VERIFIED_TASKS} tasks "
        f"(the rest scored as failures): {short}\n"
    )
    print("| entry | n | certified | violated | unverifiable | original (rank) | applied (rank) |")
    print("|---|---|---|---|---|---|---|")
    for arm in sorted(by_arm, key=lambda a: orig.ranks.get(a, len(by_arm) + 1)):
        v = _verdicts(by_arm[arm])
        print(
            f"| {arm} | {len(by_arm[arm])} | {v['certified']} | {v['violated']} "
            f"| {v['unverifiable']} | {_score(orig, arm)} | {_score(appl, arm)} |"
        )
    print()


def main(argv: Sequence[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Regenerate the paper's spend-certification figures.")
    p.add_argument("--tbench-data", type=Path)
    p.add_argument("--tbench-timeouts", type=Path)
    p.add_argument("--dabstep-results", type=Path)
    p.add_argument("--chamber-wt", type=Path)
    p.add_argument("--chamber-lt", type=Path, action="append", default=[])
    p.add_argument("--swebench-records", type=Path)
    args = p.parse_args(argv)
    if bool(args.tbench_data) != bool(args.tbench_timeouts):
        p.error("--tbench-data and --tbench-timeouts go together")
    if not (
        args.tbench_data
        or args.dabstep_results
        or args.chamber_wt
        or args.chamber_lt
        or args.swebench_records
    ):
        p.error("give at least one input")
    if args.tbench_data:
        tbench(args.tbench_data, args.tbench_timeouts)
    if args.dabstep_results:
        dabstep_figures(args.dabstep_results)
    chamber_certs: list[Any] = []
    if args.chamber_wt:
        chamber_certs += chamber_wt(args.chamber_wt)
    if args.chamber_lt:
        chamber_certs += chamber_lt(args.chamber_lt)
    if chamber_certs:
        print("## Chamber, the audited runs together\n")
        print(f"- {len(chamber_certs)} runs, {dict(_verdicts(chamber_certs))}")
        print_token_overspend(chamber_certs)
        print()
    if args.swebench_records:
        swebench(args.swebench_records)


if __name__ == "__main__":
    main()
