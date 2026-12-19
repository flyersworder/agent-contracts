"""Read limit, spend, stop and score fields of every ProgramBench run.

Usage:  python3 -I programbench_read.py WORKDIR OUT.csv

Fetches the registry (github.com/ProgramBench/submissions) at REGISTRY_COMMIT,
then each entry's own repository at the commit its pointer.yaml pins. From a
trajectory only these fields are read: info.exit_status,
info.config.agent.{step_limit, cost_limit, wall_time_limit_seconds},
info.model_stats.{api_calls, instance_cost}, and the first and last message
timestamp, with the number of messages and whether the first and the last
message carry a timestamp (if not, first-to-last is only a floor on the run's
time). Scores come from the registry's _stats/score.json with its ignored-tests
map, as scripts/compile_leaderboard.py computes them. Nothing is checked out:
blobs are read from a bare repository and the repository is deleted after each
entry. Names from downloaded data are used only as strings.

OUT.csv has one row per trajectory, plus one row (error "no trajectory") per
scored task that has none. OUT.entries.csv has one row per registry entry with
its run count and the resolved count the registry's scores give. An entry that
cannot be read is listed there with the reason and the script exits non-zero.
"""

import csv
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REGISTRY = "https://github.com/ProgramBench/submissions"
REGISTRY_COMMIT = "0e2d155aed1ce72f55ec9ab357d9b3b17f29f19e"
SOURCE = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+")
COMMIT = re.compile(r"[0-9a-f]{40}")
SAFE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
FIELDS = [
    "entry", "task", "exit", "step_limit", "cost_limit", "wall_limit", "api_calls",
    "cost", "n_messages", "n_timestamps", "first_stamped", "last_stamped", "first_ts",
    "last_ts", "score", "error",
]  # fmt: skip
ENTRY_FIELDS = ["entry", "runs", "scored_tasks", "resolved", "scored_without_trajectory", "problem"]
RESOLVED = 1.0


def git(repo: Path, *args: str, text: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=text)


def fetch(work: Path, name: str, url: str, commit: str) -> Path | None:
    repo = work / name
    if repo.exists():
        shutil.rmtree(repo)
    subprocess.run(["git", "init", "-q", "--bare", str(repo)], check=True)
    if git(repo, "fetch", "-q", "--depth", "1", url, commit).returncode:
        shutil.rmtree(repo)
        return None
    return repo


def blobs(repo: Path) -> dict[str, str]:
    out = {}
    for line in git(repo, "ls-tree", "-r", "-z", "FETCH_HEAD").stdout.split("\0"):
        if line:
            meta, path = line.split("\t", 1)
            out[path] = meta.split()[2]
    return out


def read_json(repo: Path, sha: str) -> object:
    return json.loads(git(repo, "cat-file", "blob", sha, text=False).stdout)


def num(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def run_fields(traj: object) -> dict[str, object]:
    info = traj.get("info") if isinstance(traj, dict) else None
    info = info if isinstance(info, dict) else {}
    config = info.get("config") if isinstance(info.get("config"), dict) else {}
    agent = config.get("agent") if isinstance(config.get("agent"), dict) else {}
    stats = info.get("model_stats") if isinstance(info.get("model_stats"), dict) else {}
    messages = traj.get("messages") if isinstance(traj, dict) else None
    messages = messages if isinstance(messages, list) else []
    stamped = []
    for m in messages:
        extra = m.get("extra") if isinstance(m, dict) else None
        ts = extra.get("timestamp") if isinstance(extra, dict) else None
        stamped.append(ts if num(ts) else None)
    stamps = [ts for ts in stamped if ts is not None]
    exit_status = info.get("exit_status")
    if exit_status is None or exit_status == "":
        exit_text = ""  # the trajectory records none
    elif isinstance(exit_status, str) and SAFE.fullmatch(exit_status):
        exit_text = exit_status
    else:
        exit_text = "unsafe"  # present, but not a plain name: never copied
    return {
        "exit": exit_text,
        "step_limit": agent.get("step_limit") if num(agent.get("step_limit")) else "",
        "cost_limit": agent.get("cost_limit") if num(agent.get("cost_limit")) else "",
        "wall_limit": agent.get("wall_time_limit_seconds")
        if num(agent.get("wall_time_limit_seconds"))
        else "",
        "api_calls": stats.get("api_calls") if num(stats.get("api_calls")) else "",
        "cost": stats.get("instance_cost") if num(stats.get("instance_cost")) else "",
        "n_messages": len(messages),
        "n_timestamps": len(stamps),
        "first_stamped": int(bool(stamped) and stamped[0] is not None),
        "last_stamped": int(bool(stamped) and stamped[-1] is not None),
        "first_ts": min(stamps) if stamps else "",
        "last_ts": max(stamps) if stamps else "",
    }


def instance_score(value: object, ignore: set[str]) -> float | str:
    if isinstance(value, dict):
        kept = [bool(p) for name, p in value.items() if name not in ignore]
        return sum(kept) / len(kept) if kept else 0.0
    return value if num(value) else ""


def main(work: Path, out_path: Path) -> None:
    work.mkdir(parents=True, exist_ok=True)
    registry = fetch(work, "registry", REGISTRY, REGISTRY_COMMIT)
    if registry is None:
        sys.exit("could not fetch the registry")
    tree = blobs(registry)
    ignored = read_json(registry, tree["ignored_tests.json"])
    ignored = ignored if isinstance(ignored, dict) else {}
    entries = sorted(
        {p.split("/")[1] for p in tree if p.startswith("submissions/") and "/" in p[12:]}
    )
    problems = 0
    entries_path = out_path.with_suffix(".entries.csv")
    with out_path.open("w", newline="") as fh, entries_path.open("w", newline="") as eh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        ew = csv.DictWriter(eh, ENTRY_FIELDS)
        ew.writeheader()

        def skip(entry: str, why: str) -> None:
            nonlocal problems
            problems += 1
            ew.writerow({"entry": entry, "problem": why})
            print(entry, why, flush=True)

        for n_entry, entry in enumerate(entries):
            if not SAFE.fullmatch(entry):
                skip(f"entry-{n_entry}", "unsafe entry name")
                continue
            pointer_sha = tree.get(f"submissions/{entry}/pointer.yaml")
            pointer = git(registry, "cat-file", "blob", pointer_sha).stdout if pointer_sha else ""
            src = re.search(r"^source: (\S+)$", pointer, re.M)
            com = re.search(r"^commit: (\S+)$", pointer, re.M)
            if not (src and com and SOURCE.fullmatch(src[1]) and COMMIT.fullmatch(com[1])):
                skip(entry, "missing or malformed pointer.yaml")
                continue
            score_sha = tree.get(f"submissions/{entry}/_stats/score.json")
            scores = read_json(registry, score_sha) if score_sha else {}
            scores = scores if isinstance(scores, dict) else {}
            repo = fetch(work, "entry", src[1], com[1])
            if repo is None:
                skip(entry, "fetch failed")
                continue

            def score_of(task: str, scores: dict = scores) -> float | str:
                ign = ignored.get(task)
                return instance_score(scores[task], set(ign if isinstance(ign, list) else []))

            seen = set()
            unsafe_tasks = 0
            for path, sha in sorted(blobs(repo).items()):
                if not path.endswith(".traj.json"):
                    continue
                task = path.split("/")[0]
                if not SAFE.fullmatch(task):
                    unsafe_tasks += 1
                    continue
                seen.add(task)
                row = {"entry": entry, "task": task, "error": ""}
                try:
                    row.update(run_fields(read_json(repo, sha)))
                except (ValueError, UnicodeDecodeError) as exc:
                    row["error"] = type(exc).__name__
                row["score"] = score_of(task) if task in scores else ""
                w.writerow(row)
            # A scored task with no trajectory still counts on the leaderboard.
            orphans = sorted(t for t in scores if t not in seen and SAFE.fullmatch(t))
            for task in orphans:
                w.writerow(
                    {
                        "entry": entry,
                        "task": task,
                        "score": score_of(task),
                        "error": "no trajectory",
                    }
                )
            fh.flush()
            shutil.rmtree(repo)
            resolved = sum(1 for t in scores if num(score_of(t)) and score_of(t) >= RESOLVED)
            ew.writerow(
                {
                    "entry": entry,
                    "runs": len(seen),
                    "scored_tasks": len(scores),
                    "resolved": resolved,
                    "scored_without_trajectory": len(orphans),
                    "problem": f"{unsafe_tasks} trajectories with unsafe task names"
                    if unsafe_tasks
                    else "",
                }
            )
            problems += bool(unsafe_tasks)
            print(
                entry,
                len(seen),
                "runs;",
                len(scores),
                "scored;",
                len(orphans),
                "orphans",
                flush=True,
            )
    shutil.rmtree(registry)
    if problems:
        sys.exit(f"{problems} entries could not be read in full; see {entries_path.name}")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
