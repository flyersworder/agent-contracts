"""Rendering of a Harbor-loaded report must carry no secret from the trial configs.

Kept under ``tests/evaluation`` (not ``tests/certification``) because it imports an
adapter; the base-install CI job runs only the certification tests.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from agent_contracts.certification import certify_runs, compare_arms
from agent_contracts.certification.render import to_json, to_markdown
from tests.evaluation.test_spend_cert_harbor import cfg, load, write_trial

if TYPE_CHECKING:
    from pathlib import Path

NEEDLE = "SECRET"
TOKEN = "sk-ant-test-SECRET"


def test_secrets_absent(tmp_path: Path) -> None:
    env = {"CLAUDE_CODE_OAUTH_TOKEN": TOKEN}
    for arm, seconds in (("sub-a", 990.0), ("sub-b", 100.0)):
        write_trial(
            tmp_path,
            arm=arm,
            exception="AgentTimeoutError" if arm == "sub-a" else None,
            agent_sec=seconds,
            agent_cfg={"env": env, "kwargs": {"api_key": TOKEN}},
            cfg={"nested": {"token": TOKEN}},
            extra={"unexpected_field": TOKEN},
        )
    # an unreadable result: its issue message must not echo the file's content
    bad = tmp_path / "sub-a" / "job1" / "t2"
    bad.mkdir(parents=True)
    (bad / "result.json").write_text('{"config": {"agent": {"env": {"K": "' + TOKEN + '"')

    data = load(tmp_path)
    config = cfg()
    certification = certify_runs(data, config)
    comparison = compare_arms(data, config)

    texts = {
        "certification json": to_json(certification),
        "certification markdown": to_markdown(certification),
        "comparison json": to_json(comparison),
        "comparison markdown": to_markdown(comparison),
        "repr certification": repr(certification),
        "repr comparison": repr(comparison),
        "issues": " ".join(i.message for i in data.issues),
        "derivation inputs": " ".join(
            repr(dict(f.derivation_inputs)) for c in certification.certificates for f in c.findings
        ),
    }
    assert data.issues and certification.certificates
    leaked = sorted(name for name, text in texts.items() if NEEDLE in text)
    assert not leaked, f"a secret reached: {leaked}"
