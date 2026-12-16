"""Download the public SWE-bench Verified bash-only records the paper certifies.

Usage (no agent runs, no login; a rerun resumes)::

    uv run python -m evaluation.spend_certification.swebench_fetch DATA

Writes the layout ``swebench_records.py`` reads:

- ``entries/<entry>/per_instance_details.json`` for every mini-SWE-agent entry
  in github.com/SWE-bench/experiments, at a pinned commit;
- ``trajs/<entry>.json``: one whole trajectory per entry, that of its most
  expensive run (ties broken by model calls, then instance id);
- ``limits.jsonl``: one line per run of every entry whose sampled trajectory
  records limits, with the limits and exit status in that run's own trajectory.

Trajectories are large, so only as much of each is downloaded as is needed to
reach those three fields. Downloaded files are untrusted data: they are only
parsed as JSON or searched for the three fields, and entry names and instance
ids are accepted only as plain names before they reach a path or a URL.
"""

from __future__ import annotations

import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from evaluation.spend_certification.swebench_records import _dict, _num, _safe, agent_limits

EXPERIMENTS = "40f164d5b8f1d249bf95a6df8b74b577fd8e519d"
S3 = "https://swe-bench-submissions.s3.amazonaws.com/bash-only"
# The one entry whose trajectories are in a GitHub repository, not the S3 bucket.
GITHUB_TRAJS = {"20260901_mini-v2.4.2_gemini-3-5-flash": "2f6637a2557da1f7b5f2b583ab7090a077bbeed2"}
HEADS = (16 * 1024, 128 * 1024, 1024 * 1024)  # then the whole file
WORKERS = 24
# A quote inside a JSON string is escaped, so text the model wrote cannot match.
LIMIT = r'"{}"\s*:\s*(-?\d+(?:\.\d+)?)\s*[,}}]'
EXIT = re.compile(r'"exit_status"\s*:\s*"([^"\\]*)"')


def trajectory_url(entry: str, iid: str) -> str:
    if entry in GITHUB_TRAJS:
        return (
            f"https://raw.githubusercontent.com/SWE-bench/{entry}/{GITHUB_TRAJS[entry]}"
            f"/trajs/{iid}.traj.json"
        )
    return f"{S3}/{entry}/trajs/{iid}/{iid}.traj.json"


def get(url: str, first: int | None = None) -> bytes | None:
    """The body (or its ``first`` bytes), or None if the file is not published."""
    request = urllib.request.Request(
        url, headers={"Range": f"bytes=0-{first - 1}"} if first else {}
    )
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read() if first is None else response.read(first)
        except urllib.error.HTTPError as exc:
            # the bucket answers 403 for a missing key; elsewhere 403 is a refusal
            if exc.code == 404 or (exc.code == 403 and url.startswith(S3)):
                return None
            error = f"HTTP {exc.code}"
        except (OSError, http.client.HTTPException) as exc:
            error = type(exc).__name__
        time.sleep(2**attempt)
    raise SystemExit(f"download failed: {url} ({error}); rerun to resume")


def save(path: Path, body: bytes) -> None:
    """Write whole or not at all: a rerun takes a file that exists as complete."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    part.write_bytes(body)
    part.replace(path)


def scan_head(text: str) -> dict[str, Any]:
    """The three fields, as far as the start of a trajectory shows them."""
    found: dict[str, Any] = {}
    for name in ("step_limit", "cost_limit"):
        if m := re.search(LIMIT.format(name), text):
            found[name] = json.loads(m.group(1))
    if m := EXIT.search(text):
        found["exit_status"] = m.group(1)
    return found


def read_run(entry: str, iid: str) -> dict[str, Any]:
    row: dict[str, Any] = {"entry": entry, "iid": iid}
    url = trajectory_url(entry, iid)
    for size in HEADS:
        body = get(url, size)
        if body is None:
            return row
        found = scan_head(body.decode("utf-8", "replace"))
        if len(found) == 3:
            return row | found
    try:
        whole = json.loads(get(url) or b"")
    except ValueError:
        return row
    limits = agent_limits(whole)
    if limits:
        row["step_limit"], row["cost_limit"] = limits
    status = _dict(_dict(whole).get("info")).get("exit_status")
    if isinstance(status, str):
        row["exit_status"] = status
    return row


def sample(details: dict[str, Any]) -> str:
    """The entry's most expensive run."""

    def rank(iid: str) -> tuple[float, float, str]:
        run = _dict(details[iid])
        cost, calls = run.get("cost"), run.get("api_calls")
        return (cost if _num(cost) else 0.0, calls if _num(calls) else 0.0, iid)

    return max((i for i in details if _safe(i)), key=rank)


def fetch_entries(data: Path) -> dict[str, dict[str, Any]]:
    api = "https://api.github.com/repos/SWE-bench/experiments/contents/evaluation/verified"
    listing = json.loads(get(f"{api}?ref={EXPERIMENTS}") or b"[]")
    names = [d["name"] for d in listing if d["type"] == "dir" and "mini-v" in d["name"]]
    if not names:
        raise SystemExit(f"no mini-SWE-agent entries listed at {api}")
    out: dict[str, dict[str, Any]] = {}
    for entry in sorted(n for n in names if _safe(n)):
        path = data / "entries" / entry / "per_instance_details.json"
        if not path.exists():
            body = get(
                f"https://raw.githubusercontent.com/SWE-bench/experiments/{EXPERIMENTS}"
                f"/evaluation/verified/{entry}/per_instance_details.json"
            )
            if body is None:
                print(f"no per-run details: {entry}")
                continue
            save(path, body)
        out[entry] = json.loads(path.read_text())
    print(f"{len(names)} entries, {len(out)} with per-run details")
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    data = Path(argv[1])
    entries = fetch_entries(data)
    jobs: list[tuple[str, str]] = []
    for entry, details in entries.items():
        path = data / "trajs" / f"{entry}.json"
        if not path.exists():
            body = get(trajectory_url(entry, sample(details)))
            if body is None:
                print(f"trajectory not online: {entry}")
                continue
            save(path, body)
        if agent_limits(json.loads(path.read_text())):
            jobs += [(entry, iid) for iid in details if _safe(iid)]
        else:
            print(f"no limits recorded: {entry}")
    out = data / "limits.jsonl"
    done = set()
    if out.exists():
        # an interrupted write can leave half a line at the end
        lines = [ln for ln in out.read_text().splitlines(keepends=True) if ln.endswith("\n")]
        save(out, "".join(lines).encode())
        done = {(r["entry"], r["iid"]) for r in map(json.loads, lines)}
    todo = [j for j in jobs if j not in done]
    print(f"reading limits from {len(todo)} trajectories ({len(done)} already read)", flush=True)
    with ThreadPoolExecutor(WORKERS) as pool, out.open("a") as fh:
        for row in pool.map(lambda j: read_run(*j), todo):
            fh.write(json.dumps(row) + "\n")
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    seen = Counter((r.get("step_limit"), r.get("cost_limit")) for r in rows)
    print(f"{len(rows)} trajectories; (step_limit, cost_limit): {dict(seen)}")
    print(f"exit status: {dict(Counter(r.get('exit_status') for r in rows))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
