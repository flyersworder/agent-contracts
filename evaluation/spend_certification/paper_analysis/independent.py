"""Independent recomputation of the Terminal-Bench verdicts.

Run from the agent-contracts repo root:

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/independent.py \
        TBENCH_DATA TBENCH_TIMEOUTS

`independent()` uses only the standard library: it reads each trial's raw
result.json (four timeout fields of the config, the agent_execution span; no
other config field is touched), applies Harbor's timeout formula as written in
Harbor's source, and calls a trial violated if its agent time exceeds the
grant by more than 60 s and certified otherwise. A trial is unverifiable if a
timestamp is missing, has no time of day, or is the only one of the two with a
timezone; if its agent times are shared with another trial of the submission or
lie outside its own trial; or if they have no timezone and fall within two hours
of a US or EU clock change. It covers every submission in TBENCH_DATA, and is then compared with the library's verdicts.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

TAU = 60.0


def _ts(v):
    if not isinstance(v, str) or ":" not in v:
        return None
    try:
        return datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None


def _changes(year: int) -> list[datetime]:
    """Local times at which US (02:00) and EU (01:00 to 04:00, by zone) clocks change."""
    sundays = [d for i in range(365) if (d := date(year, 1, 1) + timedelta(i)).weekday() == 6]
    march, october, november = ([d for d in sundays if d.month == m] for m in (3, 10, 11))
    us = [(d, 2) for d in (march[1], november[0])]
    eu = [(d, h) for d in (march[-1], october[-1]) for h in (1, 2, 3, 4)]
    return [datetime(d.year, d.month, d.day, h) for d, h in us + eu]


def _near_change(s: datetime, e: datetime) -> bool:
    margin = timedelta(hours=2)
    changes = _changes(s.year) + _changes(e.year)
    return any(s - margin <= c <= e + margin for c in changes)


def _bad(s: datetime | None, e: datetime | None, first: datetime | None, last: datetime | None):
    if s is None or e is None or (s.tzinfo is None) != (e.tzinfo is None) or e < s:
        return True
    if s.tzinfo is None and _near_change(s, e):
        return True
    same = first and last and (first.tzinfo is None) == (last.tzinfo is None) == (s.tzinfo is None)
    return bool(same) and (s < first or e > last)


def independent(root: Path, timeouts: dict) -> dict[str, str]:
    base = {
        k.removeprefix("terminal-bench/").replace(".", "-"): float(v["agent_timeout_sec"])
        for k, v in timeouts["tasks"].items()
    }
    out, times = {}, {}
    for path in sorted(root.glob("*/*/*/result.json")):
        r = json.loads(path.read_text())
        cfg = r.get("config") if isinstance(r.get("config"), dict) else {}
        agent = cfg.get("agent") if isinstance(cfg.get("agent"), dict) else {}
        task = str(r["task_name"]).removeprefix("terminal-bench/").replace(".", "-")
        if task not in base:  # not a Terminal-Bench 2.0 task (other datasets in the tree)
            continue
        lim = min(
            agent.get("override_timeout_sec") or base[task],
            agent.get("max_timeout_sec") or math.inf,
        )
        am = cfg.get("agent_timeout_multiplier")
        grant = lim * (am if am is not None else (cfg.get("timeout_multiplier") or 1.0))
        span = r.get("agent_execution") if isinstance(r.get("agent_execution"), dict) else {}
        s, e = _ts(span.get("started_at")), _ts(span.get("finished_at"))
        run = str(path.relative_to(root)).removesuffix("/result.json")
        times.setdefault((run.split("/")[0], s, e), []).append(run)
        if _bad(s, e, _ts(r.get("started_at")), _ts(r.get("finished_at"))):
            v = "unverifiable"
        else:
            v = "violated" if (e - s).total_seconds() > grant + TAU else "certified"
        out[run] = v
    for runs in times.values():
        if len(runs) > 1:
            out |= dict.fromkeys(runs, "unverifiable")
    return out


def main(tb: str, timeouts_path: str) -> None:
    timeouts = json.loads(Path(timeouts_path).read_text())
    mine = independent(Path(tb), timeouts)
    from agent_contracts.certification import certify_runs
    from evaluation.spend_certification.adapters import harbor

    data = harbor.load(Path(tb), timeouts, model="all")
    lib = {
        c.record.run_id: c.verdict.value
        for c in certify_runs(data, harbor.config(attempt="last", missing="exclude")).certificates
    }
    common = set(mine) & set(lib)
    agree = Counter((lib[k], mine[k]) for k in common)
    print(f"trials: independent {len(mine)}, library {len(lib)}, matched {len(common)}")
    print(f"agree: {sum(n for (a, b), n in agree.items() if a == b)} of {len(common)}")
    for (a, b), n in sorted(agree.items()):
        print(f"  library={a:13s} independent={b:13s} {n}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
