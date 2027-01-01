"""Audit data-analyst traces before any score is read.

Usage: python -m evaluation.chamber_pipeline.data_analyst_audit TRACE_DIR RECORDS.jsonl [ARM]

Reads traces and the non-score fields of the records only.
"""

from __future__ import annotations

import ast
import collections
import json
import re
import sys
from pathlib import Path

# The executor's own pattern: an audit that reads programs differently from the
# code that runs them can miss one.
from .data_analyst import _CODE as CODE
from .llm_planner import parse_selection_response

SELECT = re.compile(r"SELECT:\s*[`*\"']*([A-Za-z0-9_]+)")
FLAGS = {
    "network": r"\b(requests|urllib|socket|http\.client|aiohttp|httpx|ftplib)\b|https?://",
    "system": r"/etc/|/proc/|/root|/home|/sys/|os\.environ|subprocess|os\.system|ctypes",
    "chamber": r"causalchamber|causal_chamber|agent_contracts|ground_truth|chamber_pipeline",
    "links": r"os\.symlink|os\.link\(|symlink_to|hardlink_to|ln -s",
}
DISCOVERY = re.compile(r"causallearn|\bges\(|\bpc\(")


def is_empty_program(code: str) -> bool:
    """True when the program is only comments, docstrings or `pass`."""
    try:
        body = ast.parse(code).body
    except SyntaxError:
        return False
    return all(
        isinstance(n, ast.Pass) or (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
        for n in body
    )


def flagged(text: str) -> list[str]:
    """Every line of `text` that matches one of `FLAGS`."""
    return [
        f"{name}: {line.strip()[:160]}"
        for line in text.splitlines()
        for name, pattern in FLAGS.items()
        if re.search(pattern, line)
    ]


def main(trace_dir: str, records: str, arm: str = "data_analyst") -> None:
    """Print one block of counts and every flagged line."""
    rows = [json.loads(line) for line in Path(records).read_text().splitlines()]
    rows = [r.get("record", r) for r in rows]
    recs = {r["seed"]: r for r in rows if r["agent_name"] == arm}
    # In a two-agent arm the planner's `pick` decides, not the analyst's reply.
    pair = arm.startswith("planner_analyst")
    (model,) = {r["model_id"].rsplit("/", 1)[-1] for r in recs.values()}
    n: collections.Counter[str] = collections.Counter()
    hits: list[str] = []
    problems: list[str] = []
    disc_runs = set()
    for path in sorted(Path(trace_dir).glob(f"{arm}-{model}-*.jsonl")):
        seed = int(re.search(r"-s(\d+)\.jsonl$", path.name).group(1))  # type: ignore[union-attr]
        events = [json.loads(line) for line in path.read_text().splitlines()]
        rec = recs.get(seed)
        if rec is None:
            problems.append(f"{seed}: no record")
            continue
        chosen = rec["chosen_experiments"].split(",")
        budget = rec["budget_k"]
        steps: list[list[dict[str, str]]] = []
        for e in events:
            if e["event"] == "purchase" or not steps:
                steps.append([])
            steps[-1].append(e)
        if not len(steps) == len(chosen) == len(set(chosen)) == budget:
            problems.append(f"{seed}: steps {len(steps)} chosen {len(chosen)}/{len(set(chosen))}")
        for i, step in enumerate(steps[: len(chosen)]):
            picked = [e for e in step if e["event"] == "pick"]
            if pair and len(picked) != 1:
                problems.append(f"{seed}.{i}: {len(picked)} planner picks")
                continue
            prompt = (picked if pair else step)[0]["prompt"]
            left = re.search(r"Purchases left \(including this one\): (\d+)", prompt)
            if not left or int(left.group(1)) != budget - i:
                problems.append(f"{seed}.{i}: purchases left {left and left.group(1)}")
            bought, _, rest = prompt.partition("Your partner's report:" if pair else "Your notes:")
            menu = {
                ln.strip(" -").split()[0]
                for ln in rest.rpartition("Menu:")[2].splitlines()
                if ln.strip(" -")
            }
            miss = [c for c in chosen[:i] if c not in bought]
            if miss:
                problems.append(f"{seed}.{i}: bought but not listed {miss}")
            if menu & set(chosen[:i]):
                problems.append(f"{seed}.{i}: bought but still on menu {menu & set(chosen[:i])}")
            if chosen[i] not in menu:
                problems.append(f"{seed}.{i}: {chosen[i]} not on menu")
            replies = [e.get("text", "") for e in step if e["event"] == "reply"]
            fell = any(e["event"] == "fallback" for e in step)
            if pair:
                named = parse_selection_response(
                    {"choices": [{"message": {"content": picked[0]["text"]}}]}, sorted(menu)
                )
                picks = [named] if named else []
                reports = [e["text"] for e in step if e["event"] == "report"]
                if len(reports) != (i > 0) or any(r not in prompt for r in reports):
                    problems.append(f"{seed}.{i}: {len(reports)} reports, or not passed on")
                before = steps[i - 1][-1] if i else {}
                before = next((e for e in reversed(steps[i - 1]) if e["event"] == "pick"), before)
                said = before.get("message", "") if i else ""
                if i and (said or "(none)") not in step[0]["prompt"].partition("Bought so far")[0]:
                    problems.append(f"{seed}.{i}: the planner's message was not passed on")
                n["no_message"] += bool(i) and not said
                n["planner_reminders"] += sum(e["event"] == "planner_reminder" for e in step)
                n["no_report"] += "(no report)" in reports
                n["cut_reports"] += any("characters cut]" in r for r in reports)
                n["report_names_the_pick"] += any(chosen[i] in r for r in reports)
            else:
                picks = SELECT.findall(replies[-1]) if replies else []
            if not fell and chosen[i] not in picks:
                problems.append(f"{seed}.{i}: bought {chosen[i]}, last reply picks {picks}")
            runs = sum(e["event"] == "run" for e in step)
            codes = [c for t in replies for c in CODE.findall(t)]
            real = [c for c in codes if not is_empty_program(c)]
            n["purchases"] += 1
            n["fallbacks"] += fell
            if i:
                n["later"] += 1
                n["later_no_run"] += runs == 0
                n["later_no_real_program"] += not real or runs == 0
                n["at_limit"] += runs >= 8
            n["runs"] += runs
            n["empty_programs"] += len(codes) - len(real)
            for e in step:
                if e["event"] == "run":
                    out = e.get("output", "")
                    n["failed"] += bool(re.search(r"Traceback|Error|timed out|Killed|killed", out))
                    if re.search(r"Permission denied|Read-only file system", out):
                        hits.append(f"{seed}.{i} DENIED {out[-160:]!r}")
            for c in codes:
                if DISCOVERY.search(c):
                    n["discovery_programs"] += 1
                    disc_runs.add(seed)
            # The whole reply and every recorded program, not only what the
            # pattern above extracts.
            for text in (*replies, *(e["program"] for e in step if "program" in e)):
                hits.extend(f"{seed}.{i} {hit}" for hit in flagged(text))
    print(dict(n), "| runs using PC/GES themselves:", sorted(disc_runs))
    print(f"PROBLEMS {len(problems)}", *problems[:25], sep="\n  ")
    print(f"FLAGGED {len(hits)}", *hits[:40], sep="\n  ")


if __name__ == "__main__":
    main(*sys.argv[1:4])
