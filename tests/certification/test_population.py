from __future__ import annotations

import math
from fractions import Fraction

import pytest

from agent_contracts.certification import (
    CertificationConfig,
    IngestionError,
    IngestionIssue,
    IngestionResult,
    Verdict,
    certify_runs,
)
from agent_contracts.certification.population import population, rank, select_attempts, task_scores
from tests.certification.conftest import make_grant, make_record


def cfg(**kw: object) -> CertificationConfig:
    base: dict[str, object] = {"attempt": "last", "missing": "as_failure"}
    base.update(kw)
    return CertificationConfig(**base)  # type: ignore[arg-type]


def ing(
    *records: object, issues: tuple[IngestionIssue, ...] = (), rec_tol: float = 0.0
) -> IngestionResult:
    return IngestionResult(
        records=records,  # type: ignore[arg-type]
        issues=issues,
        source_counts={"s": len(records)},
        adapters={"test": "1"},
        recommended_time_tolerance_s=rec_tol,
    )


def rec(arm: str, task: str, repeat: str, score: float | None, attempt: int = 1):  # type: ignore[no-untyped-def]
    return make_record(arm=arm, task_id=task, repeat=repeat, score=score, attempt=attempt)


@pytest.mark.parametrize(
    "kw",
    [
        {"attempt": "latest"},
        {"missing": "drop"},
        {"solved_threshold": 1.5},
        {"time_tolerance_s": -1},
        {"time_tolerance_s": math.inf},
    ],
)
def test_config_validated(kw: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        cfg(**kw)


def test_duplicate_identity_fatal() -> None:
    with pytest.raises(IngestionError):
        certify_runs(ing(rec("a", "t", "0", 1.0), rec("a", "t", "0", 0.0)), cfg())


def test_issue_for_unknown_key_fatal() -> None:
    r = rec("a", "t", "0", 1.0)
    other = rec("a", "u", "0", 1.0)
    issue = IngestionIssue(source="s", message="m", key=other.key, dimensions=frozenset({"tokens"}))
    with pytest.raises(IngestionError):
        certify_runs(ing(r, issues=(issue,)), cfg())


def test_issue_routed() -> None:
    a, b = rec("a", "t", "0", 1.0), rec("a", "t", "1", 1.0)
    issue = IngestionIssue(source="s", message="m", key=a.key, dimensions=frozenset({"tokens"}))
    report = certify_runs(ing(a, b, issues=(issue,)), cfg())
    verdicts = {c.record.key: c.verdict for c in report.certificates}
    assert verdicts[a.key] is Verdict.UNVERIFIABLE
    assert verdicts[b.key] is Verdict.CERTIFIED


def test_unattributable_marks_coverage() -> None:
    r = rec("a", "t", "0", 1.0)
    issue = IngestionIssue(source="bad.jsonl:3", message="corrupt")
    report = certify_runs(ing(r, issues=(issue,)), cfg(manifest=frozenset({("a", "t", "0")})))
    assert report.coverage_complete is False
    assert report.unattributable == (issue,)
    assert certify_runs(ing(r), cfg()).coverage_complete is True


def test_retry_selection() -> None:
    r1, r2 = rec("a", "t", "0", 0.0, 1), rec("a", "t", "0", 1.0, 2)
    assert [r.attempt for r in select_attempts([r1, r2], "last")[0]] == [2]
    sel, dropped = select_attempts([r1, r2], "first")
    assert [r.attempt for r in sel] == [1] and dropped == 1
    report = certify_runs(ing(r1, r2), cfg(attempt="last"))
    assert len(report.certificates) == 2
    assert report.selected == frozenset({r2.key})
    pop = report.population["cmp"]["a"]
    assert (pop.raw, pop.selected, pop.discarded_attempts) == (2, 1, 1)


MANIFEST = frozenset({(a, "t", r) for a in "AB" for r in "012"})


def _scoring_records() -> list:  # type: ignore[type-arg]
    return [
        rec("A", "t", "0", 1.0),
        rec("A", "t", "1", None),
        *[rec("B", "t", r, 1.0) for r in "012"],
    ]


def test_scoring_table() -> None:
    recs = _scoring_records()
    out = {
        m: task_scores(recs, cfg(missing=m, manifest=MANIFEST), ["A", "B"])
        for m in ("as_failure", "exclude", "complete_case")
    }
    assert out["as_failure"]["A"]["t"] == Fraction(1, 3)
    assert out["exclude"]["A"]["t"] == 1
    assert out["complete_case"]["A"]["t"] == 1
    assert all(out[m]["B"]["t"] == 1 for m in out)


def test_task_weighted() -> None:
    recs = [rec("A", "t1", "0", 1.0), *[rec("A", "t2", r, 0.0) for r in "012"]]
    scores = task_scores(recs, cfg(), ["A"])["A"]
    assert sum(scores.values()) / len(scores) == Fraction(1, 2)


def test_complete_case_drops_for_every_arm() -> None:
    recs = [
        rec("A", "t", "0", None),
        rec("B", "t", "0", 1.0),
        rec("A", "u", "0", 1.0),
        rec("B", "u", "0", 0.0),
    ]
    out = task_scores(recs, cfg(missing="complete_case"), ["A", "B"])
    assert set(out["A"]) == set(out["B"]) == {"u"}
    ex = task_scores(recs, cfg(missing="exclude"), ["A", "B"])
    assert set(ex["A"]) == {"u"} and set(ex["B"]) == {"t", "u"}


def test_manifest_only_arm() -> None:
    recs = [rec("B", "t", r, 1.0) for r in "012"]
    c = cfg(missing="complete_case", manifest=MANIFEST)
    assert task_scores(recs, c, ["A", "B"]) == {"A": {}, "B": {}}
    pop = population(recs, c, ["A", "B"])
    assert pop["A"].absent == 3 and pop["A"].expected == 3 and pop["A"].selected == 0
    assert pop["B"].absent == 0
    report = certify_runs(ing(*recs), c)
    assert report.population["cmp"]["A"].absent == 3


def test_no_manifest_disclosed() -> None:
    report = certify_runs(ing(rec("A", "t", "0", 1.0)), cfg())
    assert report.population["cmp"]["A"].expected is None
    assert any("absent cells cannot be counted" in n for n in report.notes)


def test_unscored_violation_certified() -> None:
    bad = make_record(
        arm="A",
        score=None,
        grant=make_grant(tokens=100),
    )
    for m in ("as_failure", "exclude", "complete_case"):
        report = certify_runs(ing(bad), cfg(missing=m))
        assert report.certificates[0].verdict is Verdict.VIOLATED


def test_tie_ranks() -> None:
    assert rank({"a": Fraction(1, 2), "b": Fraction(1, 2), "c": Fraction(1, 5)}) == {
        "a": 1,
        "b": 1,
        "c": 3,
    }


def test_tolerance_note() -> None:
    report = certify_runs(ing(rec("A", "t", "0", 1.0), rec_tol=60.0), cfg())
    assert report.effective_time_tolerance_s == 0.0
    assert any("60" in n and "0.0" in n for n in report.notes)


def _cmp(comparison: str, arm: str, task: str, repeat: str, score: float | None):  # type: ignore[no-untyped-def]
    return make_record(comparison=comparison, arm=arm, task_id=task, repeat=repeat, score=score)


def test_task_scores_rejects_several_comparisons() -> None:
    recs = [
        _cmp("m1", "A", "t", "0", 1.0),
        _cmp("m2", "A", "t", "0", 0.0),
        _cmp("m1", "B", "t", "0", 0.0),
        _cmp("m2", "B", "t", "0", 1.0),
    ]
    for order in (recs, recs[::-1]):
        with pytest.raises(ValueError):
            task_scores(order, cfg(), ["A", "B"])
        with pytest.raises(ValueError):
            population(order, cfg(), ["A", "B"])


def test_task_scores_rejects_repeated_cell() -> None:
    with pytest.raises(ValueError):
        task_scores([rec("A", "t", "0", 1.0, 1), rec("A", "t", "0", 0.0, 2)], cfg(), ["A"])


def test_population_per_comparison() -> None:
    recs = [_cmp("m1", "A", "t", "0", 1.0), _cmp("m2", "A", "t", "1", 1.0)]
    report = certify_runs(ing(*recs), cfg())
    assert set(report.population) == {"m1", "m2"}
    assert report.population["m1"]["A"].selected == 1
    manifest = frozenset({("A", "t", "0"), ("A", "t", "1")})
    assert population([recs[1]], cfg(manifest=manifest), ["A"])["A"].absent == 1
    with pytest.raises(ValueError):
        certify_runs(ing(*recs), cfg(manifest=manifest))


def test_unexpected_cells_counted() -> None:
    recs = [rec("A", "t", "0", 1.0), rec("A", "t", "9", 1.0)]
    c = cfg(manifest=frozenset({("A", "t", "0")}))
    report = certify_runs(ing(*recs), c)
    assert report.population["cmp"]["A"].unexpected == 1
    assert any("outside the manifest" in n for n in report.notes)
    assert task_scores(recs, c, ["A"])["A"]["t"] == 1
