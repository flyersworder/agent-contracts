"""The shared loop can ask again before it buys a random experiment.

Off by default, so earlier sweeps stay reproducible; on for sweeps that compare
the loop with the data analyst, which always asks again.
"""

from __future__ import annotations

from typing import Any

import pytest

from agent_contracts.integrations import CAUSAL_CHAMBER_AVAILABLE
from evaluation.chamber_pipeline import agents, data_analyst
from evaluation.chamber_pipeline.agents import SELECTION_REMINDERS_ENV, _llm_select_loop
from evaluation.chamber_pipeline.orchestrator import _CountingLLM
from evaluation.chamber_pipeline.run_experiment import build_arg_parser

requires_causalchamber = pytest.mark.skipif(
    not CAUSAL_CHAMBER_AVAILABLE, reason="causalchamber not installed"
)


def run(replies: list[str], budget: int = 1, **kwargs: Any) -> tuple[list[str], _CountingLLM, Any]:
    from agent_contracts.integrations.causalchamber import create_contracted_chamber_agent

    seen: list[list[dict[str, str]]] = []

    def fake(**call: Any) -> dict[str, Any]:
        seen.append(call["messages"])
        return {"choices": [{"message": {"content": replies[len(seen) - 1]}}]}

    llm = _CountingLLM(fake)
    adapter = create_contracted_chamber_agent(chamber="lt", intervention_budget=budget)
    model = "openrouter/z-ai/glm-5.3-flash"
    chosen, _ = _llm_select_loop(adapter, llm, model, 0, **kwargs)
    return chosen, llm, seen


@requires_causalchamber
class TestReminders:
    def test_off_by_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv(SELECTION_REMINDERS_ENV, raising=False)
        chosen, llm, seen = run([""])
        assert len(chosen) == len(seen) == 1
        assert (llm.selection_fallbacks, llm.selection_reminders) == (1, 0)

    def test_a_bad_reply_is_asked_again(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(SELECTION_REMINDERS_ENV, "2")
        chosen, llm, seen = run(["", "no idea", "uniform_reference"])
        assert chosen == ["uniform_reference"]
        assert (llm.selection_fallbacks, llm.selection_reminders) == (0, 2)
        assert [m["role"] for m in seen[2][-4:]] == ["assistant", "user"] * 2
        assert seen[2][-4]["content"] == "(empty)"
        assert seen[2][: len(seen[0])] == seen[0]

    def test_random_only_after_the_last_reminder(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(SELECTION_REMINDERS_ENV, "2")
        chosen, llm, seen = run(["", "", ""])
        assert len(chosen) == 1
        assert len(seen) == 3
        assert (llm.selection_fallbacks, llm.selection_reminders) == (1, 2)

    def test_the_next_purchase_starts_fresh(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(SELECTION_REMINDERS_ENV, "2")
        chosen, _, seen = run(["", "uniform_reference", "", "", "uniform_red_mid"], budget=2)
        assert chosen == ["uniform_reference", "uniform_red_mid"]
        assert len(seen[2]) == len(seen[0])

    def test_a_stop_is_not_asked_again(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv(SELECTION_REMINDERS_ENV, "2")
        chosen, llm, seen = run(["DONE"], budget=2, stop_token="DONE")
        assert chosen == []
        assert len(seen) == 1
        assert llm.selection_reminders == 0

    def test_an_arm_that_asks_itself_is_not_asked_twice(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv(SELECTION_REMINDERS_ENV, "2")
        from agent_contracts.integrations.causalchamber import create_contracted_chamber_agent

        class Own:
            asks_again, calls = True, 0

            def __call__(self, **_: Any) -> dict[str, Any]:
                self.calls += 1
                return {"choices": [{"message": {"content": ""}}]}

        own = Own()
        adapter = create_contracted_chamber_agent(chamber="lt", intervention_budget=1)
        _llm_select_loop(adapter, own, "m", 0)
        assert own.calls == 1


def test_the_data_analysts_ask_themselves() -> None:
    for cls in (
        data_analyst._AnalysingLLM,
        data_analyst._ReportingLLM,
        data_analyst._MessagingPlanner,
    ):
        assert cls.asks_again


def test_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(SELECTION_REMINDERS_ENV, "-1")
    with pytest.raises(ValueError, match="whole number"):
        agents.selection_reminders()
    assert build_arg_parser().parse_args(["--out", "x.parquet"]).selection_reminders == 0
