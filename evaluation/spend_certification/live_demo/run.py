"""Run the two arms of the live demo on SWE-bench Verified tasks.

Usage (from the repository root, with ``OPENROUTER_API_KEY`` set and Docker running)::

    python -m evaluation.spend_certification.live_demo.run OUT \\
        --tasks 50 --seed 0 --cost-limit 0.03 \\
        --model z-ai/glm-5.3-flash --provider z-ai/fp8 \\
        --input-price 1.5e-7 --output-price 5e-7

Arms: ``stock`` is mini-SWE-agent's ``DefaultAgent`` unchanged; ``bounded`` is
``BoundedAgent``. Both get the same tasks, prompts (mini's ``swebench.yaml``),
model, pinned provider, reasoning effort, cost limit and step limit, and both
send the full history. mini's own batch runner builds a fixed agent class, so
it cannot run ``BoundedAgent``; this runner reuses its environment and model
factories instead.

The two arms of a task run back to back, and which arm goes first alternates
from task to task, so neither arm sits in its own block of time. A cell that
has a trajectory is not run again. Each cell writes
``OUT/<arm>/<instance>/<instance>.traj.json``, which ``records.py`` and
``check_bounds.py`` read; a cell that could not start writes ``error.txt``.
"""

from __future__ import annotations

import argparse
import copy
import json
import queue
import random
import subprocess
import threading
import time
import traceback
from pathlib import Path
from typing import TYPE_CHECKING, Any

from minisweagent.agents.default import DefaultAgent

from evaluation.spend_certification.live_demo.bounded_agent import BoundedAgent

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

ARMS: dict[str, type[DefaultAgent]] = {"stock": DefaultAgent, "bounded": BoundedAgent}
DATASET = "princeton-nlp/SWE-Bench_Verified"


def choose_tasks(instance_ids: Sequence[str], n: int, *, seed: int) -> list[str]:
    """``n`` tasks drawn with a fixed seed from the sorted ids."""
    return random.Random(seed).sample(sorted(instance_ids), n)


def cell_order(tasks: Sequence[str], arms: Sequence[str]) -> list[tuple[str, str]]:
    """Both arms of a task together; the arm that goes first alternates by task."""
    cells: list[tuple[str, str]] = []
    for i, task in enumerate(tasks):
        ordered = list(arms) if i % 2 == 0 else list(reversed(arms))
        cells += [(task, arm) for arm in ordered]
    return cells


def build_config(
    base: Mapping[str, Any],
    *,
    arm: str,
    model: str,
    provider: str,
    effort: str,
    cost_limit: float,
    step_limit: int,
    input_price: float,
    output_price: float,
    min_output_tokens: int,
    max_output_tokens: int,
    pull_timeout: int,
) -> dict[str, Any]:
    """mini's config for one arm: ``base`` (its ``swebench.yaml``) plus the demo's settings."""
    if arm not in ARMS:
        raise ValueError(f"unknown arm {arm!r}; expected one of {sorted(ARMS)}")
    config = copy.deepcopy(dict(base))
    config["model"] = {
        **config.get("model", {}),
        "model_name": model,
        "model_class": "openrouter",
        "model_kwargs": {
            "provider": {"only": [provider], "allow_fallbacks": False},
            "reasoning": {"effort": effort},
        },
    }
    config["agent"] = {
        **config.get("agent", {}),
        "cost_limit": cost_limit,
        "step_limit": step_limit,
        "context": {"context_class": "full"},
    }
    # A SWE-bench image is about 4 GB; mini allows the pull two minutes.
    config["environment"] = {**config.get("environment", {}), "pull_timeout": pull_timeout}
    if arm == "bounded":
        config["agent"] |= {
            "input_price": input_price,
            "output_price": output_price,
            "min_output_tokens": min_output_tokens,
            "max_output_tokens": max_output_tokens,
        }
    return config


def run_cell(
    instance: Mapping[str, Any],
    arm: str,
    config: Mapping[str, Any],
    out: Path,
    *,
    make_model: Callable[[dict], Any],
    make_env: Callable[[dict, dict], Any],
) -> str:
    """Run one (task, arm) cell and save its trajectory. Returns the exit status."""
    instance_id = instance["instance_id"]
    cell = out / arm / instance_id
    path = cell / f"{instance_id}.traj.json"
    if path.exists():
        return "skipped"
    cell.mkdir(parents=True, exist_ok=True)
    agent = env = None
    extra: dict[str, Any] = {}
    started = time.time()
    try:
        model = make_model(dict(config.get("model", {})))
        env = make_env(dict(config), dict(instance))
        agent = ARMS[arm](model, env, **config.get("agent", {}))
        status = str(agent.run(instance["problem_statement"]).get("exit_status", ""))
    except Exception as e:  # a cell must not end the sweep
        status = type(e).__name__
        extra = {"traceback": traceback.format_exc(), "exception_str": str(e)}
    finally:
        if env is not None and hasattr(env, "cleanup"):
            env.cleanup()
    if agent is None:
        (cell / "error.txt").write_text(
            f"{status}: {extra.get('exception_str', '')}\n{extra.get('traceback', '')}"
        )
        return status
    elapsed = time.time() - started
    agent.save(
        path,
        {
            "info": {"exit_status": status, "elapsed_s": elapsed, **extra},
            "instance_id": instance_id,
        },
    )
    return status


def _docker(args: Sequence[str]) -> str:
    done = subprocess.run(
        ["docker", *args], capture_output=True, text=True, check=False, timeout=300
    )
    return done.stdout


def remove_image(
    image: str,
    *,
    docker: Callable[[Sequence[str]], str] = _docker,
    sleep: Callable[[float], None] = time.sleep,
    wait_seconds: float = 120,
    poll_seconds: float = 5,
) -> bool:
    """Remove a task's image once no container uses it; report whether it was removed.

    mini stops a container in the background. ``docker rmi -f`` on an image whose
    container still exists only drops the tag: the layers stay as an untagged image
    and no disk is freed. So wait for the containers to go, and never force.
    """
    waited = 0.0
    while docker(["ps", "-a", "-q", "--filter", f"ancestor={image}"]).strip():
        if waited >= wait_seconds:
            return False
        sleep(poll_seconds)
        waited += poll_seconds
    docker(["rmi", image])
    return True


def _run_with_timeout(seconds: float, fn: Callable[[], str]) -> str:
    """Run ``fn`` in a daemon thread; on timeout leave it behind (never a blocking executor)."""
    result: list[str] = []
    thread = threading.Thread(target=lambda: result.append(fn()), daemon=True)
    thread.start()
    thread.join(seconds)
    return result[0] if result else "CellTimeout"


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("out", type=Path)
    p.add_argument("--tasks", type=int, required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--cost-limit", type=float, required=True)
    p.add_argument("--step-limit", type=int, default=250)
    p.add_argument("--model", required=True)
    p.add_argument("--provider", required=True)
    p.add_argument("--effort", default="low")
    p.add_argument("--input-price", type=float, required=True, help="USD per input token")
    p.add_argument("--output-price", type=float, required=True, help="USD per output token")
    p.add_argument("--min-output-tokens", type=int, default=512)
    p.add_argument("--max-output-tokens", type=int, default=32768)
    p.add_argument("--arms", default="stock,bounded")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--cell-timeout-seconds", type=float, default=3600.0)
    p.add_argument("--pull-timeout-seconds", type=int, default=1800)
    p.add_argument(
        "--remove-images", action="store_true", help="remove a task's image after its arms"
    )
    args = p.parse_args(argv)

    from datasets import load_dataset
    from minisweagent.config import get_config_from_spec
    from minisweagent.models import get_model
    from minisweagent.run.benchmarks.swebench import (
        get_sb_environment,
        get_swebench_docker_image_name,
    )

    arms = args.arms.split(",")
    instances = {row["instance_id"]: dict(row) for row in load_dataset(DATASET, split="test")}
    tasks = choose_tasks(list(instances), args.tasks, seed=args.seed)
    base = get_config_from_spec("swebench.yaml")
    settings = {
        "model": args.model,
        "provider": args.provider,
        "effort": args.effort,
        "cost_limit": args.cost_limit,
        "step_limit": args.step_limit,
        "input_price": args.input_price,
        "output_price": args.output_price,
        "min_output_tokens": args.min_output_tokens,
        "max_output_tokens": args.max_output_tokens,
        "pull_timeout": args.pull_timeout_seconds,
    }
    configs = {arm: build_config(base, arm=arm, **settings) for arm in arms}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "settings.json").write_text(
        json.dumps(
            {**settings, "seed": args.seed, "arms": arms, "dataset": DATASET, "tasks": tasks},
            indent=1,
        )
    )

    by_task: dict[str, list[str]] = {}
    for task, arm in cell_order(tasks, arms):
        by_task.setdefault(task, []).append(arm)
    work: queue.Queue[str] = queue.Queue()
    for task in tasks:
        work.put(task)
    lock = threading.Lock()

    def worker() -> None:
        while True:
            try:
                task = work.get_nowait()
            except queue.Empty:
                return
            for arm in by_task[task]:

                def cell(arm: str = arm, task: str = task) -> str:
                    return run_cell(
                        instances[task],
                        arm,
                        configs[arm],
                        args.out,
                        make_model=lambda c: get_model(config=c),
                        make_env=get_sb_environment,
                    )

                status = _run_with_timeout(args.cell_timeout_seconds, cell)
                with lock:
                    print(f"{time.strftime('%H:%M:%S')} {task} {arm} {status}", flush=True)
            if args.remove_images:
                remove_image(get_swebench_docker_image_name(instances[task]))

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(max(1, args.workers))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
