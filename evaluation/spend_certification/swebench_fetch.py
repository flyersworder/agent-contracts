"""Download the public SWE-bench Verified bash-only records the paper certifies.

Usage (no agent runs, no login; a rerun resumes)::

    uv run python -m evaluation.spend_certification.swebench_fetch DATA

Writes the layout ``swebench_records.py`` reads:

- ``entries/<entry>/per_instance_details.json`` for every mini-SWE-agent entry
  in github.com/SWE-bench/experiments, at a pinned commit;
- ``limits.jsonl``: one line per run of every entry, with whether that run's own
  trajectory is online and, if so, the limits and exit status it records.

The trajectories were in an S3 bucket until 2026-12-29, when SWE-bench moved
them to one GitHub repository per entry and closed the bucket.

Trajectories are large, so only as much of each is downloaded as is needed to
reach its top-level ``info`` object. The limits are read at their own path in
that object (``info.config.agent``), never by searching the text for a name.
Two early entries ran in SWE-agent, whose ``.traj`` files keep the limits in
``replay_config``; those are read whole.
Downloaded files are untrusted data: they are only parsed as JSON, and entry
names and instance ids are accepted only as plain names before they reach a
path or a URL.
"""

from __future__ import annotations

import gzip
import http.client
import io
import json
import sys
import threading
import time
import urllib.error
import urllib.request
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from evaluation.spend_certification.swebench_records import _dict, _num, _safe, agent_limits

EXPERIMENTS = "40f164d5b8f1d249bf95a6df8b74b577fd8e519d"
# One repository per entry; SWE-bench reads each one's main branch, so no commit is pinned.
SUBMISSIONS = "https://raw.githubusercontent.com/SWE-bench-submissions"
# The one entry that was never in the bucket: its own repository, pinned.
GITHUB_TRAJS = {"20260901_mini-v2.4.2_gemini-3-5-flash": "2f6637a2557da1f7b5f2b583ab7090a077bbeed2"}
HEADS = (16 * 1024, 128 * 1024, 1024 * 1024)  # then the whole file
WORKERS = 12
MAX_UNPACKED = 512 * 1024**2  # files are packed above 95 MB
UNPACKING = threading.Lock()  # one whole file in memory at a time
SPACE = " \t\r\n"


def trajectory_url(entry: str, iid: str) -> str:
    if entry in GITHUB_TRAJS:
        return (
            f"https://raw.githubusercontent.com/SWE-bench/{entry}/{GITHUB_TRAJS[entry]}"
            f"/trajs/{iid}.traj.json"
        )
    return f"{submission_url(entry)}/{iid}/{iid}.traj.json"


def submission_url(entry: str) -> str:
    return f"{SUBMISSIONS}/verified_{entry}/main"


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
            if exc.code == 404:  # 403 is a refusal, not an absence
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


def leading_info(text: str) -> dict[str, Any] | None:
    """The top-level ``info`` object, if this start of a trajectory holds all of it.

    Walks the top-level members in order, so a key of the same name deeper in the
    file, or in text the model wrote, is never taken for it.
    """
    decoder = json.JSONDecoder()

    def skip(i: int) -> int:
        while i < len(text) and text[i] in SPACE:
            i += 1
        return i

    at = skip(0)
    if text[at : at + 1] != "{":
        return None
    while True:
        try:
            key, at = decoder.raw_decode(text, skip(at + 1))
            at = skip(at)
            if not isinstance(key, str) or text[at : at + 1] != ":":
                return None
            value, at = decoder.raw_decode(text, skip(at + 1))
        except ValueError:  # cut off by the range
            return None
        if key == "info":
            return _dict(value)
        at = skip(at)
        if text[at : at + 1] != ",":
            return None


def unpack(packed: bytes, size: int) -> bytes:
    """At most the first ``size`` unpacked bytes, or nothing if the file is broken."""
    try:
        with gzip.open(io.BytesIO(packed)) as fh:
            return fh.read(size)
    except (OSError, EOFError, zlib.error):
        return b""


def recorded(info: object) -> dict[str, Any]:
    """The limits and exit status in a trajectory's ``info``, each only if it is there."""
    info = _dict(info)
    status = info.get("exit_status")
    found = {"trajectory": "read"} | agent_limits({"info": info})
    return found | ({"exit_status": status} if isinstance(status, str) else {})


def read_packed(packed: bytes) -> dict[str, Any]:
    """The same from a compressed trajectory, unpacking no more of it than needed."""
    for size in HEADS:
        info = leading_info(unpack(packed, size).decode("utf-8", "ignore"))
        if info is not None:
            return recorded(info)
    with UNPACKING:
        body = unpack(packed, MAX_UNPACKED + 1)
        try:
            if len(body) > MAX_UNPACKED:
                return {"trajectory": "unreadable"}
            return recorded(_dict(json.loads(body)).get("info"))
        except ValueError:
            return {"trajectory": "unreadable"}


def read_swe_agent(entry: str, iid: str) -> dict[str, Any]:
    """The same fields from a SWE-agent trajectory, under the names used for the others."""
    body = get(f"{submission_url(entry)}/{iid}/{iid}.traj")
    if body is None:
        return {"trajectory": "not online"}
    try:
        whole = _dict(json.loads(body))
        config = whole.get("replay_config")
        config = _dict(json.loads(config) if isinstance(config, str) else config)
    except ValueError:
        return {"trajectory": "unreadable"}
    info = _dict(whole.get("info"))
    model = _dict(_dict(config.get("agent")).get("model"))
    names = {"step_limit": "per_instance_call_limit", "cost_limit": "per_instance_cost_limit"}
    row = {"trajectory": "read", "harness": f"swe-agent {info.get('swe_agent_version')}"}
    row |= {ours: model[theirs] for ours, theirs in names.items() if _num(model.get(theirs))}
    if isinstance(info.get("exit_status"), str):
        row["exit_status"] = info["exit_status"]
    return row


def read_run(entry: str, iid: str) -> dict[str, Any]:
    """What this run's own trajectory records; each field only if it is there."""
    row: dict[str, Any] = {"entry": entry, "iid": iid}
    url = trajectory_url(entry, iid)
    info: Any = None
    for size in HEADS:
        body = get(url, size)
        if body is None:  # files over 95 MB are stored compressed
            packed = get(f"{url}.gz")
            if packed is None:
                return row | read_swe_agent(entry, iid)
            return row | read_packed(packed)
        info = leading_info(body.decode("utf-8", "ignore"))
        if info is not None:
            break
    if info is None:
        try:
            info = _dict(json.loads(get(url) or b"")).get("info")
        except ValueError:
            return row | {"trajectory": "unreadable"}
    return row | recorded(info)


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
    jobs = [(entry, iid) for entry, details in entries.items() for iid in details if _safe(iid)]
    out = data / "limits.jsonl"
    done = set()
    if out.exists():
        # an interrupted write can leave half a line at the end
        lines = [ln for ln in out.read_text().splitlines(keepends=True) if ln.endswith("\n")]
        save(out, "".join(lines).encode())
        done = {(r["entry"], r["iid"]) for r in map(json.loads, lines)}
    todo = [j for j in jobs if j not in done]
    print(f"reading {len(todo)} trajectories ({len(done)} already read)", flush=True)
    with ThreadPoolExecutor(WORKERS) as pool, out.open("a") as fh:
        for row in pool.map(lambda j: read_run(*j), todo):
            fh.write(json.dumps(row) + "\n")
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    seen = Counter((r.get("step_limit"), r.get("cost_limit")) for r in rows)
    print(f"{len(rows)} runs: {dict(Counter(r['trajectory'] for r in rows))}")
    print(f"(step_limit, cost_limit): {dict(seen)}")
    print(f"exit status: {dict(Counter(r.get('exit_status') for r in rows))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
