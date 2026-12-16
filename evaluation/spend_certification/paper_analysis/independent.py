"""Independent recomputation of the Terminal-Bench verdicts.

Run from the agent-contracts repo root:

    PYTHONPATH=. uv run python evaluation/spend_certification/paper_analysis/independent.py \
        TBENCH_DATA TBENCH_TIMEOUTS

`independent()` uses only the standard library: it reads each trial's raw
result.json (four timeout fields of the config, the agent_execution span; no
other config field is touched), applies Harbor's timeout formula as written in
Harbor's source, and calls a trial violated if its agent time exceeds the
grant by more than 60 s, unverifiable if a timestamp is missing or has no
timezone, certified otherwise. It is then compared with the library's verdicts.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

TAU = 60.0


def _ts(v):
    if not isinstance(v, str):
        return None
    try:
        t = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo is not None else None


def independent(root: Path, timeouts: dict) -> dict[str, str]:
    base = {
        k.removeprefix("terminal-bench/").replace(".", "-"): float(v["agent_timeout_sec"])
        for k, v in timeouts["tasks"].items()
    }
    out = {}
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
        if s is None or e is None:
            v = "unverifiable"
        else:
            v = "violated" if (e - s).total_seconds() > grant + TAU else "certified"
        out[str(path.relative_to(root)).removesuffix("/result.json")] = v
    return out


def main(tb: str, timeouts_path: str) -> None:
    timeouts = json.loads(Path(timeouts_path).read_text())
    mine = independent(Path(tb), timeouts)
    from agent_contracts.certification import certify_runs
    from evaluation.spend_certification.adapters import harbor
    from evaluation.spend_certification.paper_figures import TBENCH_MODEL

    data = harbor.load(Path(tb), timeouts, model=TBENCH_MODEL)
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
