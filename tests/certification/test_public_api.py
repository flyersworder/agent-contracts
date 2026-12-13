"""The public surface of ``agent_contracts.certification`` is pinned."""

from __future__ import annotations

import importlib

import agent_contracts.certification as cert

REQUIRED = {
    "Bound",
    "Consumption",
    "Coverage",
    "Derivation",
    "DerivedEvidence",
    "Grant",
    "GraphSpec",
    "IngestionError",
    "IngestionIssue",
    "IngestionResult",
    "Limit",
    "RecordKey",
    "RunRecord",
    "Stop",
    "StopStatus",
    "Verdict",
    "CertificationConfig",
    "CertificationReport",
    "ComparisonReport",
    "certify_runs",
    "compare_arms",
    "records_digest",
    "write_records",
    "load_records",
    "record_from_dict",
    "to_json",
    "to_markdown",
    # fix wave item 18
    "ANY_TOOL",
    "is_dimension",
    "PHASES",
    "inputs_digest",
}


def test_public_api() -> None:
    assert set(cert.__all__) >= REQUIRED
    assert len(cert.__all__) == len(set(cert.__all__))
    for name in cert.__all__:
        ns: dict[str, object] = {}
        exec(f"from agent_contracts.certification import {name}", ns)
        assert ns[name] is getattr(cert, name)
    module = importlib.import_module("agent_contracts.certification")
    assert all(hasattr(module, n) for n in cert.__all__)
