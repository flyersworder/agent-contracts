"""Markdown and JSON rendering of certification and comparison reports.

The JSON is built with :func:`canonical` (floats as ``repr`` strings, mappings
with non-string keys as key-sorted ``{"key": ..., "value": ...}`` entry lists,
decoded by :func:`decode_keyed`), except each record, which uses
:func:`record_to_dict` so ``derivation.inputs`` keep their JSON-native types.
Every certificate carries its record and issues, so a report can be rebuilt
with ``record_from_dict`` / ``issue_from_dict`` and re-verified by
``certify_runs`` from the JSON alone.

The Markdown prints what the records show, never a cause: "exceeds the grant as
derived", with an unranked checklist of candidate causes when a run has an
excess and no recorded stop.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from agent_contracts.certification.canonical import canonical
from agent_contracts.certification.checks import Finding, Label, RunCertificate, fmt
from agent_contracts.certification.model import (
    NOTHING_DIMENSION,
    NOTHING_TO_CERTIFY,
    Consumption,
    Grant,
    IngestionIssue,
)
from agent_contracts.certification.records_io import issue_to_dict, record_to_dict
from agent_contracts.core.resource_vector import _COST_EPSILON

if TYPE_CHECKING:
    from agent_contracts.certification.compare import ComparisonReport
    from agent_contracts.certification.population import CertificationReport

SCHEMA_VERSION = "1"
_CAUSES = ("grant mis-derived", "stop failed or late", "record wrong")


# ---------------------------------------------------------------- JSON


def _certificate(cert: RunCertificate, selected: bool) -> dict[str, object]:
    return {
        "record": record_to_dict(cert.record),
        "issues": [issue_to_dict(i) for i in cert.issues],
        "verdict": canonical(cert.verdict),
        "label": canonical(cert.label),
        "findings": canonical(cert.findings),
        "checked": canonical(cert.checked),
        "unverifiable": canonical(cert.unverifiable),
        "selected": selected,
    }


def _manifest_totals(report: CertificationReport) -> tuple[int | None, int | None]:
    """(expected, absent) cells over every comparison; None without a manifest."""
    if report.config.manifest is None:
        return None, None
    pops = [p for by in report.population.values() for p in by.values()]
    return sum(p.expected or 0 for p in pops), sum(p.absent or 0 for p in pops)


def _certification_payload(report: CertificationReport) -> dict[str, object]:
    from agent_contracts import __version__

    expected, absent = _manifest_totals(report)
    return {
        "schema_version": SCHEMA_VERSION,
        "library_version": __version__,
        "kind": "certification",
        "adapters": canonical(report.adapters),
        "config": canonical(report.config),
        "effective_time_tolerance_s": canonical(report.effective_time_tolerance_s),
        "ingestion": {
            "source_counts": canonical(report.source_counts),
            "unattributable": [issue_to_dict(i) for i in report.unattributable],
            "coverage_complete": report.coverage_complete,
            "manifest_supplied": report.config.manifest is not None,
            "expected": expected,
            "absent": absent,
            "recommended_time_tolerance_s": canonical(report.recommended_time_tolerance_s),
            "notes": list(report.notes),
        },
        "digest": report.digest,
        "notes": list(report.notes),
        "population": canonical(report.population),
        "certificates": [
            _certificate(c, c.record.key in report.selected) for c in report.certificates
        ],
    }


def _payload(report: CertificationReport | ComparisonReport) -> dict[str, object]:
    from agent_contracts.certification.compare import ComparisonReport

    if not isinstance(report, ComparisonReport):
        return _certification_payload(report)
    out = _certification_payload(report.certification)
    out["kind"] = "comparison"
    out["comparison"] = {
        "notes": list(report.notes),
        "name": report.comparison,
        "arms": list(report.arms),
        "population": canonical(report.population),
        "c1": canonical(report.c1),
        "c2": canonical(report.c2),
        "stops_by_phase": canonical(report.stops_by_phase),
        "c3": canonical(report.c3),
        "c4": canonical(report.c4),
        "c5": canonical(report.c5),
        "c6": canonical(report.c6),
        "c7": canonical(report.c7),
        "late_stops": canonical(report.late_stops),
    }
    return out


def to_json(report: CertificationReport | ComparisonReport) -> str:
    return json.dumps(_payload(report), sort_keys=True, indent=2, allow_nan=False)


# ---------------------------------------------------------------- Markdown helpers


# ASCII punctuation Markdown treats as syntax. CommonMark allows a backslash
# before any ASCII punctuation, so escaping each one renders it literally: no
# link, image, emphasis, heading, list, table cell break or code span survives.
_MARKDOWN_PUNCTUATION = frozenset("\\`*_{}[]()#+-.!|~<>")


def cell(value: object) -> str:
    """Literal text, safe in a table cell or a bullet: no Markdown, no newline.

    ``&``, ``<`` and ``>`` become entities (so no HTML survives), every other
    Markdown punctuation character is backslash-escaped, and newlines become
    ``<br>``.
    """
    text = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = "".join(f"\\{ch}" if ch in _MARKDOWN_PUNCTUATION else ch for ch in text)
    return text.replace("\r\n", "<br>").replace("\n", "<br>").replace("\r", "<br>")


def code(value: object, *, in_table: bool = False) -> str:
    """An inline code span that no content can break out of; newlines become spaces.

    ``|`` is escaped only with ``in_table``: in a bullet the value renders exactly.
    """
    text = str(value).replace("|", "\\|") if in_table else str(value)
    text = text.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    longest = run = 0
    for ch in text:
        run = run + 1 if ch == "`" else 0
        longest = max(longest, run)
    if not longest:
        return f"`{text}`"
    fence = "`" * (longest + 1)
    return f"{fence} {text} {fence}"


def table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> list[str]:
    out = [
        "| " + " | ".join(cell(h) for h in headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    out += ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows]
    return [*out, ""]


def _limits(grant: Grant) -> str:
    parts = []
    for dim in sorted(grant.limits):
        lim = grant.limits[dim]
        parts.append(f"{dim} {fmt(lim.value) if lim.value is not None else lim.bound.value}")
    return ", ".join(parts)


def _consumption(cons: Consumption) -> str:
    parts = []
    for dim in ("tokens", "cost_usd", "tool_invocations", "iterations"):
        value = getattr(cons, dim)
        if value is not None:
            floor = " (lower bound)" if dim in cons.lower_bound else ""
            parts.append(f"{dim} {fmt(value)}{floor}")
    if cons.elapsed_s is not None:
        floor = " (lower bound)" if "time_s" in cons.lower_bound else ""
        parts.append(f"time_s {fmt(cons.elapsed_s)}{floor}")
    for tool in sorted(cons.per_tool):
        parts.append(f"tool:{tool} {fmt(cons.per_tool[tool])}")
    return ", ".join(parts) or "none recorded"


def _input_value(value: object) -> str:
    return json.dumps(_plain(value), sort_keys=True)


def _plain(value: object) -> object:
    """A JSON-ready copy of a frozen input value (floats stay JSON numbers)."""
    if isinstance(value, Mapping):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_plain(v) for v in value]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def _r7_status(cert: RunCertificate, finding: Finding) -> str:
    if cert.record.standard_grant is None:
        return "not assessable (no standard grant)"
    if finding.r7_fired:
        return "fired (non-standard grant)"
    return "did not fire (the applied grant equals the standard grant)"


def _finding_lines(cert: RunCertificate, finding: Finding) -> list[str]:
    head = f"- {cell(cert.record.run_id)} [{finding.check}, {finding.severity}]"
    if finding.label is not None:
        head += f" {finding.label.value}"
    lines = [f"{head}: {cell(finding.evidence)}"]
    if finding.excess is not None:
        ex = finding.excess
        node = f"node {cell(ex.node)}: " if cert.record.graph is not None else ""
        if ex.scope == "run":
            node = "run total: "
        flow = f", out-flow {fmt(ex.out_flow)}" if ex.out_flow else ""
        limit = "undeclared" if ex.limit is None else fmt(ex.limit)
        lines.append(
            f"  - {node}used {fmt(ex.used)}{flow}, limit {limit}, raw excess {fmt(ex.excess)}, "
            f"tolerance {fmt(ex.tolerance)}, beyond tolerance {fmt(ex.beyond_tolerance)}"
            + ("; proven from a lower bound" if ex.floor else "")
        )
    if finding.label is Label.NO_STOP:
        lines.append(f"  - R7: {_r7_status(cert, finding)}")
        if finding.derivation_inputs:
            inputs = ", ".join(
                code(f"{k} = {_input_value(v)}")
                for k, v in sorted(finding.derivation_inputs.items())
            )
            lines.append(f"  - derivation inputs: {inputs}")
        else:
            lines.append("  - derivation inputs: none recorded")
    if finding.source_event:
        lines.append(f"  - source event: {code(finding.source_event)}")
    return lines


def _unverifiable_line(node: str, dimension: str, reason: str) -> str:
    if dimension == NOTHING_DIMENSION:
        return NOTHING_TO_CERTIFY
    return f"{cell(node)} / {cell(dimension)}: {cell(reason)}"


def _issue_line(issue: IngestionIssue) -> str:
    where = f" ({cell(issue.key.arm)} / {cell(issue.key.task_id)})" if issue.key else ""
    return f"- {code(issue.source)}{where}: {cell(issue.message)}"


def _tolerance_line(report: CertificationReport) -> str:
    eff = report.effective_time_tolerance_s
    rec = report.recommended_time_tolerance_s
    line = f"- time tolerance: {fmt(eff)} s; adapter recommends {fmt(rec)} s"
    if eff != rec:
        line += " (the tolerance used differs from the recommendation)"
    return line


def _rules(report: CertificationReport) -> list[str]:
    cfg = report.config
    which = "latest" if cfg.attempt == "last" else "first"
    policy = {
        "complete_case": "a task counts only when every arm has a scored cell for it",
        "as_failure": "a missing or unscored cell counts as unsolved",
        "exclude": "a missing or unscored cell is left out of the task's score",
    }[cfg.missing]
    lines = [
        f"Comparison rules: the {which} attempt of each (arm, task, repeat) cell is used; "
        f"a cell is solved when its score is at least {fmt(cfg.solved_threshold)}; "
        f"missing-cell policy `{cfg.missing}`: {policy}.",
        "",
        "Checks: counts are compared exactly; cost with an epsilon of "
        f"{fmt(_COST_EPSILON)}; time against the limit plus the tolerance above.",
        "",
    ]
    for cmp, by_arm in sorted(report.population.items()):
        lines.append(f"Population, comparison {code(cmp)}:")
        lines.append("")
        rows = [
            [
                arm,
                p.raw,
                p.selected,
                p.discarded_attempts,
                "n/a" if p.expected is None else p.expected,
                "n/a" if p.absent is None else p.absent,
                p.scored,
                p.unscored,
                p.unexpected,
            ]
            for arm, p in sorted(by_arm.items())
        ]
        lines += table(
            [
                "arm",
                "raw",
                "selected",
                "discarded attempts",
                "expected",
                "absent",
                "scored",
                "unscored",
                "outside manifest",
            ],
            rows,
        )
    return lines


def _certification_markdown(report: CertificationReport) -> list[str]:
    from agent_contracts import __version__

    cfg = report.config
    lines = [
        "# Spend certification report",
        "",
        f"- library version: {code(__version__)}, schema version {code(SCHEMA_VERSION)}",
        "- adapters: "
        + (", ".join(code(f"{k}@{v}") for k, v in sorted(report.adapters.items())) or "none"),
        f"- input digest (SHA-256): {code(report.digest)}",
        _tolerance_line(report),
        f"- attempt {code(cfg.attempt)}, missing {code(cfg.missing)}, "
        f"solved threshold {fmt(cfg.solved_threshold)}, "
        f"reference {code(cfg.reference) if cfg.reference else 'none'}",
        "",
        "## Ingestion",
        "",
        "- source counts: "
        + (", ".join(f"{cell(k)} {v}" for k, v in sorted(report.source_counts.items())) or "none"),
    ]
    if not report.coverage_complete:
        lines.append(
            f"- `coverage_complete` = false: {len(report.unattributable)} issue(s) "
            "cannot be attributed to a run, so some runs may be missing or misread"
        )
    elif cfg.manifest is None:
        lines.append(
            "- no unattributable issues; coverage is not established "
            "(no manifest: absent cells cannot be counted)"
        )
    else:
        expected, absent = _manifest_totals(report)
        if absent:
            lines.append(
                f"- no unattributable issues; {absent} of {expected} expected cells absent"
            )
        else:
            lines.append("- Coverage complete: yes (no unattributable issues; manifest supplied)")
    lines.append("")
    if report.unattributable:
        lines += ["Unattributable issues:", ""]
        lines += [_issue_line(i) for i in report.unattributable]
        lines.append("")
    lines += ["## Rules and population", ""]
    lines += _rules(report)

    lines += ["## Verdicts by arm (every attempt, selected or not)", ""]
    counts: dict[str, dict[str, int]] = {}
    for c in report.certificates:
        row = counts.setdefault(c.record.arm, {"certified": 0, "unverifiable": 0, "violated": 0})
        row[c.verdict.value] += 1
    lines += table(
        ["arm", "certified", "unverifiable", "violated"],
        [[a, r["certified"], r["unverifiable"], r["violated"]] for a, r in sorted(counts.items())],
    )

    lines += ["## Runs", ""]
    lines += table(
        [
            "run",
            "arm",
            "task",
            "repeat",
            "attempt",
            "selected",
            "adapter",
            "harness version",
            "verdict",
            "label",
            "grant",
            "consumption",
        ],
        [
            [
                c.record.run_id,
                c.record.arm,
                c.record.task_id,
                c.record.repeat,
                c.record.attempt,
                "yes" if c.record.key in report.selected else "no",
                c.record.grant.derivation.adapter,
                c.record.grant.derivation.harness_version or "n/a",
                c.verdict.value,
                c.label.value if c.label else "",
                _limits(c.record.grant),
                _consumption(c.record.consumption),
            ]
            for c in report.certificates
        ],
    )

    findings = [(c, f) for c in report.certificates for f in c.findings]
    violations = [(c, f) for c, f in findings if f.severity == "violation"]
    if violations:
        lines += ["## Violations", ""]
        for c, f in violations:
            lines += _finding_lines(c, f)
        lines.append("")
        if any(f.label is Label.NO_STOP for _, f in violations):
            lines += [
                "Candidate causes of a recorded excess with no recorded stop "
                "(unranked; none is confirmed by this report): " + "; ".join(_CAUSES) + ".",
                "",
            ]
    others = [(c, f) for c, f in findings if f.severity != "violation"]
    if others:
        lines += ["## Unverifiable and informational findings", ""]
        for c, f in others:
            lines += _finding_lines(c, f)
        lines.append("")
    unverifiable = [
        (c, node, dim, reason)
        for c in report.certificates
        for (node, dim), reason in sorted(c.unverifiable.items())
    ]
    if unverifiable:
        lines += ["## Unverifiable dimensions", ""]
        for c, node, dim, reason in unverifiable:
            lines.append(f"- {cell(c.record.run_id)}: {_unverifiable_line(node, dim, reason)}")
        lines.append("")
    issues = [(c, i) for c in report.certificates for i in c.issues]
    if issues:
        lines += ["## Issues attributed to runs", ""]
        lines += [f"- {cell(c.record.run_id)}: {_issue_line(i)[2:]}" for c, i in issues]
        lines.append("")
    if report.notes:
        lines += ["## Notes", ""] + [f"- {cell(n)}" for n in report.notes] + [""]
    return lines


def _comparison_markdown(report: ComparisonReport) -> list[str]:
    lines = ["## Comparison " + code(report.comparison), ""]
    lines += ["### C1 verdicts and labels", ""]
    keys = sorted({k for row in report.c1.values() for k in row})
    lines += table(
        ["arm", *keys], [[a, *(report.c1[a].get(k, 0) for k in keys)] for a in report.arms]
    )
    lines += ["### C2 stop rate", ""]
    lines += table(
        [
            "arm",
            "selected",
            "observed",
            "not reported",
            "agent stopped",
            "rate",
            "accuracy on stopped",
        ],
        [
            [
                a,
                s.n_selected,
                s.n_observed,
                s.n_not_reported,
                s.n_agent_stopped,
                "n/a" if s.rate is None else fmt(s.rate),
                "n/a" if s.accuracy_on_stopped is None else fmt(s.accuracy_on_stopped),
            ]
            for a, s in sorted(report.c2.items())
        ],
    )
    phases = sorted({p for row in report.stops_by_phase.values() for p in row})
    lines += ["Stops by phase:", ""]
    lines += table(
        ["arm", *phases],
        [[a, *(row.get(p, 0) for p in phases)] for a, row in sorted(report.stops_by_phase.items())],
    )
    lines += ["### C3 bound on the score gap if every agent-stopped unsolved run were solved", ""]
    lines += table(
        ["higher", "lower", "gap", "bound gap", "reversal", "unknown stop share"],
        [
            [p.higher, p.lower, fmt(p.gap), fmt(p.bound_gap), p.reversal, fmt(p.unknown_stop_share)]
            for p in report.c3
        ],
    )
    if report.c4 is not None:
        lines += ["### C4 concentration of the lead on stopped tasks", ""]
        lines += table(
            [
                "reference",
                "other",
                "shared",
                "stopped",
                "net on stopped",
                "net total",
                "ratio",
                "note",
            ],
            [
                [
                    c.reference,
                    c.other,
                    c.shared_tasks,
                    c.stopped_tasks,
                    str(c.net_on_stopped),
                    str(c.net_total),
                    "n/a" if c.ratio is None else str(c.ratio),
                    c.note or "",
                ]
                for c in report.c4
            ],
        )
    lines += ["### C5 re-scoring against the applied and the standard grant", ""]
    lines += ["A re-scoring of recorded outcomes, not a prediction of performance if re-run.", ""]
    rows = []
    for variant, rs in report.c5.items():
        for arm in sorted(rs.scores):
            rows.append(
                [
                    variant,
                    arm,
                    fmt(rs.scores[arm]),
                    rs.ranks.get(arm, ""),
                    rs.n_rescored.get(arm, 0),
                    rs.n_unknown_standard.get(arm, 0),
                    rs.n_missing_measurement.get(arm, 0),
                ]
            )
    lines += table(
        ["variant", "arm", "score", "rank", "re-scored", "unknown standard", "missing measurement"],
        rows,
    )
    for variant, rs in report.c5.items():
        if rs.ties:
            lines.append(
                f"- {cell(variant)} ties: "
                + "; ".join(f"{cell(a)} / {cell(b)}" for a, b in rs.ties)
            )
        if rs.reversals:
            lines.append(
                f"- {cell(variant)} reversals: "
                + "; ".join(f"{cell(a)} / {cell(b)}" for a, b in rs.reversals)
            )
    lines.append("")
    for fld, prov in sorted(report.c6.items()):
        lines += [f"### C6 provenance {code(fld)}", ""]
        lines += ["Identical marginals do not establish comparability.", ""]
        values = sorted({v for row in prov.marginal.values() for v in row})
        lines += table(
            ["arm", *values],
            [[a, *(row.get(v, 0) for v in values)] for a, row in sorted(prov.marginal.items())],
        )
        lines += table(
            ["arm pair", "tasks with a mismatch"],
            [
                [f"{a} / {b}", "n/a" if s is None else fmt(s)]
                for (a, b), s in sorted(prov.paired_mismatch_share.items())
            ],
        )
    lines += ["### C7 spend", ""]
    lines += table(
        [
            "arm",
            "dimension",
            "recorded",
            "median",
            "floor",
            "eligible",
            "used",
            "median utilisation",
        ],
        [
            [
                a,
                dim,
                s.n_recorded,
                "n/a" if s.median is None else fmt(s.median),
                s.n_floor,
                s.n_eligible,
                s.n_used,
                "n/a" if s.median_utilisation is None else fmt(s.median_utilisation),
            ]
            for a, per in sorted(report.c7.items())
            for dim, s in sorted(per.items())
        ],
    )
    if report.late_stops:
        lines += ["### Stopped late, by harness configuration and dimension", ""]
        lines += table(
            ["configuration", "dimension", "count", "floor", "median excess", "max excess"],
            [
                [
                    key,
                    dim,
                    s.count,
                    s.n_floor,
                    "n/a" if s.median_excess is None else fmt(s.median_excess),
                    "n/a" if s.max_excess is None else fmt(s.max_excess),
                ]
                for key, per in sorted(report.late_stops.items())
                for dim, s in sorted(per.items())
            ],
        )
    if report.notes:
        lines += ["### Comparison notes", ""] + [f"- {cell(n)}" for n in report.notes] + [""]
    return lines


def to_markdown(report: CertificationReport | ComparisonReport) -> str:
    from agent_contracts.certification.compare import ComparisonReport

    if isinstance(report, ComparisonReport):
        lines = _certification_markdown(report.certification) + _comparison_markdown(report)
    else:
        lines = _certification_markdown(report)
    return "\n".join(lines).rstrip("\n") + "\n"
