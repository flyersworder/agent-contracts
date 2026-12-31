"""The two arms that complete the shared-record axis.

`one_shot` removes the running record entirely; `critique` adds a second agent
that holds no budget. Between them they bracket the ladder: every other
multi-agent rung DIVIDES the loop's record, and until these existed nothing
established what an undivided record was worth or what a non-dividing second
agent costs.
"""

from __future__ import annotations

from evaluation.chamber_pipeline.agents import _resolve_batch_selection
from evaluation.chamber_pipeline.orchestrator import get_spec, run_cell
from tests.evaluation.conftest import requires_causalchamber

MENU = [f"e{i}" for i in range(20)]


class TestBatchResolution:
    """A batch answer is unconstrained where a one-at-a-time answer is not."""

    def test_over_long_is_cut_to_budget_and_counted(self) -> None:
        chosen, over, short = _resolve_batch_selection(MENU[:15], MENU, 5, 0, "x")
        assert len(chosen) == 5
        assert (over, short) == (10, 0)

    def test_short_is_topped_up_and_counted(self) -> None:
        """A silent top-up would let a model that answered with one name score
        as a full-budget arm."""
        chosen, over, short = _resolve_batch_selection(["e1"], MENU, 5, 0, "x")
        assert len(chosen) == 5
        assert (over, short) == (0, 4)
        assert "e1" in chosen

    def test_off_menu_names_are_discarded_before_counting(self) -> None:
        chosen, _over, short = _resolve_batch_selection(["nope", "e1"], MENU, 2, 0, "x")
        assert set(chosen) <= set(MENU)
        assert len(chosen) == 2
        assert short == 1, "the hallucinated name left the answer one short"

    def test_the_cut_is_not_menu_order(self) -> None:
        """Same reason as the team arm's claim cap: the menu is grouped by
        variable family, so a slice keeps the head families in every seed."""
        tails = [
            sum(1 for n in _resolve_batch_selection(MENU, MENU, 5, s, "x")[0] if int(n[1:]) >= 10)
            for s in range(30)
        ]
        assert sum(tails) / len(tails) > 1.0, f"mean tail kept = {sum(tails) / len(tails)}"


@requires_causalchamber
class TestBatchArmsRun:
    @staticmethod
    def _llm(calls: dict[str, int]):
        def fake(**kw):
            calls["n"] = calls.get("n", 0) + 1
            text = kw["messages"][-1]["content"]
            if "Critique this set" in text:
                body = "Over-weighted on one family; swap one for an untouched target."
            else:
                menu = [
                    line for line in text.split("Menu:\n")[-1].split("\n\n")[0].split("\n") if line
                ]
                body = "\n".join(menu[:8])

            class M:
                content = body

            class C:
                message = M()

            resp = type("R", (), {})()
            resp.choices = [C()]
            resp.usage = type("U", (), {"prompt_tokens": 10, "completion_tokens": 10})()
            return resp

        return fake

    def test_one_shot_spends_one_call_and_the_whole_budget(self) -> None:
        calls: dict[str, int] = {}
        record = run_cell(
            get_spec("one_shot"), "lt", "standard", budget_k=5, seed=0, llm=self._llm(calls)
        )
        assert record.status == "ok"
        assert calls["n"] == 1, "one call for the whole budget is the point of the arm"
        assert len((record.chosen_experiments or "").split(",")) == 5

    def test_critique_spends_three_calls_regardless_of_budget(self) -> None:
        """Propose, review, revise. Flat in k, which is what makes it the
        cheapest multi-agent arm and worth reporting on the cost axis."""
        for budget in (3, 9):
            calls: dict[str, int] = {}
            record = run_cell(
                get_spec("critique"),
                "lt",
                "standard",
                budget_k=budget,
                seed=0,
                llm=self._llm(calls),
            )
            assert record.status == "ok"
            assert calls["n"] == 3
            assert len((record.chosen_experiments or "").split(",")) == budget

    def test_an_unreadable_critique_leaves_the_proposal_standing(self) -> None:
        """A review nobody could parse did not change the plan -- it must not
        empty the basket."""

        def fake(**kw):
            text = kw["messages"][-1]["content"]
            if "Critique this set" in text or "A reviewer responded" in text:
                body = ""
            else:
                menu = [
                    line for line in text.split("Menu:\n")[-1].split("\n\n")[0].split("\n") if line
                ]
                body = "\n".join(menu[:4])

            class M:
                content = body

            class C:
                message = M()

            resp = type("R", (), {})()
            resp.choices = [C()]
            resp.usage = type("U", (), {"prompt_tokens": 1, "completion_tokens": 1})()
            return resp

        record = run_cell(get_spec("critique"), "lt", "standard", budget_k=4, seed=0, llm=fake)
        assert record.status == "ok"
        assert len((record.chosen_experiments or "").split(",")) == 4


def test_both_arms_are_registered_and_need_no_scout_calibration() -> None:
    """`scout_roles` must stay None: neither is a two-scout arm, and handing
    either one the fan-in calibration would budget it for roles it has not."""
    for name in ("one_shot", "critique"):
        spec = get_spec(name)
        assert spec.accepts_llm
        assert spec.scout_roles is None
        assert spec.extra_kwargs == ()


class TestOneShotShuffle:
    """`one_shot` re-picks the same design across seeds because a fixed prompt
    at a nondeterministic-but-narrow endpoint keeps landing on the same answer
    (register §24: 6 distinct designs in 30 LT k=30 cells). `one_shot_shuffle`
    is the same arm with the menu order in the prompt permuted per seed, so
    that the seed actually moves the prompt. Nothing else may differ."""

    @staticmethod
    def _capture(seen: dict[int, list[str]], key: int):
        def fake(**kw):
            text = kw["messages"][-1]["content"]
            menu = [line for line in text.split("Menu:\n")[-1].split("\n\n")[0].split("\n") if line]
            seen[key] = menu

            class M:
                content = "\n".join(menu[:5])

            class C:
                message = M()

            resp = type("R", (), {})()
            resp.choices = [C()]
            resp.usage = type("U", (), {"prompt_tokens": 1, "completion_tokens": 1})()
            return resp

        return fake

    def test_shuffle_permutes_the_prompt_menu_per_seed(self) -> None:
        seen: dict[int, list[str]] = {}
        for seed in (0, 1):
            record = run_cell(
                get_spec("one_shot_shuffle"),
                "lt",
                "standard",
                budget_k=5,
                seed=seed,
                llm=self._capture(seen, seed),
            )
            assert record.status == "ok"
            assert len((record.chosen_experiments or "").split(",")) == 5
        assert sorted(seen[0]) == sorted(seen[1]), "a permutation, never a different menu"
        assert seen[0] != seen[1], "the seed must move the prompt"

    def test_shuffle_is_deterministic_in_the_seed(self) -> None:
        seen: dict[int, list[str]] = {}
        for key in (0, 1):
            run_cell(
                get_spec("one_shot_shuffle"),
                "lt",
                "standard",
                budget_k=5,
                seed=7,
                llm=self._capture(seen, key),
            )
        assert seen[0] == seen[1]

    def test_plain_one_shot_keeps_the_menu_order(self) -> None:
        """The control must not have changed: `one_shot` renders the adapter's
        own order, which is what every existing `one_shot` row was prompted with."""
        seen: dict[int, list[str]] = {}
        for seed in (0, 1):
            run_cell(
                get_spec("one_shot"),
                "lt",
                "standard",
                budget_k=5,
                seed=seed,
                llm=self._capture(seen, seed),
            )
        assert seen[0] == seen[1]

    def test_shuffle_spec_differs_from_one_shot_only_by_the_flag(self) -> None:
        a, b = get_spec("one_shot"), get_spec("one_shot_shuffle")
        assert b.run is a.run
        assert b.chambers == a.chambers and b.kind == a.kind and b.accepts_llm
        assert dict(a.static_kwargs) == {}
        assert dict(b.static_kwargs) == {"shuffle_menu": True}


class TestOneShotGoalAndReminders:
    """`one_shot_goal` is `one_shot` plus the told loop's paragraph, and a reply
    that misses the budget is asked again only when reminders are on."""

    @staticmethod
    def _run(arm: str, replies: list[int], monkeypatch, reminders: str | None):
        """Each reply names that many menu entries; the last one repeats."""
        from evaluation.chamber_pipeline.agents import SELECTION_REMINDERS_ENV

        if reminders is None:
            monkeypatch.delenv(SELECTION_REMINDERS_ENV, raising=False)
        else:
            monkeypatch.setenv(SELECTION_REMINDERS_ENV, reminders)
        seen: list[list[dict[str, str]]] = []

        def fake(**kw):
            seen.append(kw["messages"])
            text = kw["messages"][1]["content"]
            menu = [ln for ln in text.split("Menu:\n")[1].split("\n\n")[0].split("\n") if ln]
            count = replies[min(len(seen), len(replies)) - 1]
            resp = type("R", (), {})()
            message = type("M", (), {"content": "\n".join(menu[:count])})()
            resp.choices = [type("C", (), {"message": message})()]
            resp.usage = type("U", (), {"prompt_tokens": 1, "completion_tokens": 1})()
            return resp

        record = run_cell(get_spec(arm), "lt", "standard", budget_k=5, seed=3, llm=fake)
        assert record.status == "ok"
        assert len(set((record.chosen_experiments or "").split(","))) == 5
        return record, seen

    def test_the_goal_is_the_only_difference(self, monkeypatch) -> None:
        from evaluation.chamber_pipeline.llm_planner import SCORING_GOAL

        _, plain = self._run("one_shot", [5], monkeypatch, None)
        _, told = self._run("one_shot_goal", [5], monkeypatch, None)
        assert len(plain) == len(told) == 1
        assert told[0][0]["content"] == f"{plain[0][0]['content']}\n\n{SCORING_GOAL}"
        assert told[0][1:] == plain[0][1:]

    def test_without_reminders_a_short_reply_is_topped_up_and_counted(self, monkeypatch) -> None:
        record, seen = self._run("one_shot", [3], monkeypatch, None)
        assert len(seen) == 1
        assert (record.n_selection_fallbacks, record.n_selection_reminders) == (2, 0)

    def test_a_wrong_count_is_asked_again(self, monkeypatch) -> None:
        record, seen = self._run("one_shot_goal", [7, 5], monkeypatch, "2")
        assert [m["role"] for m in seen[1]] == ["system", "user", "assistant", "user"]
        assert "names 7 different" in seen[1][-1]["content"]
        assert (record.n_selection_fallbacks, record.n_selection_reminders) == (0, 1)

    def test_the_reply_closest_to_the_budget_is_kept(self, monkeypatch) -> None:
        record, seen = self._run("one_shot", [4, 0, 1], monkeypatch, "2")
        assert len(seen) == 3
        assert (record.n_selection_fallbacks, record.n_selection_reminders) == (1, 2)

    def test_it_stops_asking_after_the_limit(self, monkeypatch) -> None:
        record, seen = self._run("one_shot", [0], monkeypatch, "2")
        assert len(seen) == 3
        assert (record.n_selection_fallbacks, record.n_selection_reminders) == (5, 2)
