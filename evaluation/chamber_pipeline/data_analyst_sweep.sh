#!/usr/bin/env bash
# The registered data-analyst sweep (specs/2026-12-22-data-analyst-prereg.md):
# one tmux session per model, started together, and a watcher that stops both
# before the total cost can pass the limit. Run from the checkout on the VPS.
#
#   data_analyst_sweep.sh launch
#   data_analyst_sweep.sh launch-goal   (specs/2026-12-23-scoring-goal-prereg.md)
#   data_analyst_sweep.sh launch-topology   (specs/2026-12-24-goal-topology-prereg.md)
#   data_analyst_sweep.sh launch-wind   (specs/2026-12-28-goal-wind-tunnel-prereg.md)
#   data_analyst_sweep.sh pilot-glm | launch-glm   (specs/2026-12-29-goal-data-glm-prereg.md)
#   data_analyst_sweep.sh launch-glm-high   (specs/2026-12-30-glm-high-effort-prereg.md)
#   data_analyst_sweep.sh pilot-loop-goal | launch-loop-goal   (specs/2026-12-31-loop-goal-effort-prereg.md)
#   data_analyst_sweep.sh watch LIMIT IN_FLIGHT RECORDS_PREFIX SESSION...
set -euo pipefail

PY=${PY:-/root/agent-contracts/.venv/bin/python}

watch() {
  local limit=$1 in_flight=$2 prefix=$3 verdict alive session
  shift 3
  while :; do
    # A run's cost is known only when it ends, so the dearest run so far is
    # assumed for each one in flight. Unreadable records count as over.
    verdict=$(python3 - "$limit" "$in_flight" "$prefix" <<'PYTHON' || echo "STOP unreadable records"
import glob, json, sys

limit, in_flight = float(sys.argv[1]), int(sys.argv[2])
costs, unknown = [], 0
for path in glob.glob(sys.argv[3] + "*.jsonl"):
    for line in open(path):
        if line.endswith("\n") and line.strip():
            record = json.loads(line)
            record = record.get("record", record)
            costs.append(record.get("cost_usd") or 0.0)
            # A failed run without a cost is charged as the dearest one.
            unknown += record.get("status") != "ok" and not record.get("cost_usd")
done = sum(costs) + unknown * max(costs, default=0.0)
worst = done + in_flight * max(costs, default=0.0)
print("STOP" if worst > limit else "ok", f"runs={len(costs)} spent={done:.2f} worst={worst:.2f}")
PYTHON
)
    echo "$(date '+%F %T') $verdict"
    if [[ $verdict == STOP* ]]; then
      for session in "$@"; do tmux kill-session -t "=$session" 2>/dev/null || true; done
      return
    fi
    alive=0
    for session in "$@"; do tmux has-session -t "=$session" 2>/dev/null && alive=1; done
    if [[ $alive == 0 ]]; then
      echo "$(date '+%F %T') ended"
      return
    fi
    sleep "${INTERVAL:-60}"
  done
}

sweep() { # model variants [name seeds seed-start workers budget chamber]
  local name=${3:-data-analyst} chamber=${8:-lt} vendor=deepseek
  [[ $1 == glm-* ]] && vendor=z-ai
  export PYTHONPATH=src:. CHAMBER_TRACE_DIR=runs/traces-$name
  export CHAMBER_SANDBOX_PACKAGES=$PWD/sandbox-pkgs
  exec "$PY" -m evaluation.chamber_pipeline.run_experiment \
    --chambers "$chamber" --budgets "${7:-0.5}" --variants "$2" \
    --model "openrouter/$vendor/$1" --selection-effort "${EFFORT:-low}" --coordination-effort low \
    --selection-reminders "${REMINDERS:-0}" \
    --max-workers "${6:-3}" --cell-timeout-seconds 14400 --seeds "${4:-30}" --seed-start "${5:-300}" \
    --out "runs/$name-$chamber-$1.parquet"
}

loop_goal() { # low-workers high-workers: ten seeds at a time, both efforts side by side
  # Effort is set per process. In one long sweep each, `low` would end hours
  # before `high`, and a change at the provider would look like an effort effect.
  local v41=deepseek-v4.1-flash-1214 arms=one_shot,one_shot_goal,llm_pc,llm_pc_goal start e w
  export REMINDERS=2
  for start in 1900 1910 1920 1930 1940; do
    for e in low high; do
      w=$1; [[ $e == high ]] && w=$2
      EFFORT=$e bash "$0" sweep $v41 $arms "loop-goal-$e" 10 "$start" "$w" 0.5 lt \
        >> "runs/loop-goal-$e-lt-$v41.log" 2>&1 &
    done
    wait
    echo "$(date '+%F %T') batch $start ended"
  done
}

case ${1:-} in
  watch) shift; watch "$@" ;;
  sweep) shift; sweep "$@" ;;
  launch)
    v4=deepseek-v4-flash-0731 v41=deepseek-v4.1-flash-1214
    tmux new -d -s analyst-v4 "bash $0 sweep $v4 llm_pc,data_analyst > runs/data-analyst-lt-$v4.log 2>&1"
    tmux new -d -s analyst-v41 "bash $0 sweep $v41 llm_pc,adaptive_feedback,data_analyst > runs/data-analyst-lt-$v41.log 2>&1"
    tmux new -d -s analyst-watch "bash $0 watch 25 6 runs/data-analyst-lt- analyst-v4 analyst-v41 > runs/data-analyst-watch.log 2>&1"
    tmux ls
    ;;
  launch-goal)
    v41=deepseek-v4.1-flash-1214 arms=llm_pc,llm_pc_goal,data_analyst,data_analyst_goal
    tmux new -d -s goal-v41 "bash $0 sweep $v41 $arms scoring-goal 30 330 6 > runs/scoring-goal-lt-$v41.log 2>&1"
    tmux new -d -s goal-watch "bash $0 watch 15 6 runs/scoring-goal-lt- goal-v41 > runs/scoring-goal-watch.log 2>&1"
    tmux ls
    ;;
  launch-topology)
    v4=deepseek-v4-flash-0731 v41=deepseek-v4.1-flash-1214
    a41=llm_pc,llm_pc_neutral,llm_pc_goal,data_analyst_goal,team,team_goal,planner_analyst_goal
    tmux new -d -s topo-v41 "bash $0 sweep $v41 $a41 goal-topology 30 400 5 > runs/goal-topology-lt-$v41.log 2>&1"
    tmux new -d -s topo-v4 "bash $0 sweep $v4 llm_pc,llm_pc_goal,team,team_goal goal-topology 30 400 4 > runs/goal-topology-lt-$v4.log 2>&1"
    tmux new -d -s topo-watch "bash $0 watch 25 9 runs/goal-topology-lt- topo-v4 topo-v41 > runs/goal-topology-watch.log 2>&1"
    tmux ls
    ;;
  launch-wind)
    v41=deepseek-v4.1-flash-1214 arms=llm_pc,llm_pc_neutral,llm_pc_goal,data_analyst_goal,team_goal
    tmux new -d -s wind-v41 "bash $0 sweep $v41 $arms goal-wind 50 500 6 0.75 wt > runs/goal-wind-wt-$v41.log 2>&1"
    tmux new -d -s wind-watch "bash $0 watch 15 6 runs/goal-wind-wt- wind-v41 > runs/goal-wind-watch.log 2>&1"
    tmux ls
    ;;
  launch-glm-high)
    glm=glm-5.3-flash arms=llm_pc,llm_pc_goal,coverage_max_ms
    tmux new -d -s glm-high "EFFORT=high REMINDERS=2 bash $0 sweep $glm $arms glm-high 100 1000 8 0.5 lt > runs/glm-high-lt-$glm.log 2>&1"
    tmux new -d -s glm-high-watch "bash $0 watch 5 8 runs/glm-high-lt- glm-high > runs/glm-high-watch.log 2>&1"
    tmux ls
    ;;
  launch-glm)
    glm=glm-5.3-flash arms=llm_pc,llm_pc_neutral,llm_pc_goal,data_analyst_goal
    tmux new -d -s glm-lt "REMINDERS=2 bash $0 sweep $glm $arms goal-data 60 700 4 0.5 lt > runs/goal-data-lt-$glm.log 2>&1"
    tmux new -d -s glm-wt "REMINDERS=2 bash $0 sweep $glm $arms goal-data 80 700 4 0.75 wt > runs/goal-data-wt-$glm.log 2>&1"
    tmux new -d -s glm-watch "bash $0 watch 5 8 runs/goal-data- glm-lt glm-wt > runs/goal-data-watch.log 2>&1"
    tmux ls
    ;;
  loop-goal) shift; loop_goal "$@" ;;
  launch-loop-goal)
    tmux new -d -s loop-goal "bash $0 loop-goal 2 6 > runs/loop-goal-batches.log 2>&1"
    tmux new -d -s lg-watch "bash $0 watch ${LIMIT:?} 8 runs/loop-goal-[lh] loop-goal > runs/loop-goal-watch.log 2>&1"
    tmux ls
    ;;
  pilot-loop-goal)
    # Effort is set per process, so each effort is its own session and file.
    v41=deepseek-v4.1-flash-1214 arms=one_shot,one_shot_goal,llm_pc,llm_pc_goal
    for e in low high; do
      n=loop-goal-pilot-$e
      tmux new -d -s "lg-$e" "EFFORT=$e REMINDERS=2 bash $0 sweep $v41 $arms $n 3 1890 3 0.5 lt > runs/$n-lt-$v41.log 2>&1"
    done
    tmux new -d -s lg-watch "INTERVAL=20 bash $0 watch 1 6 runs/loop-goal-pilot- lg-low lg-high > runs/loop-goal-pilot-watch.log 2>&1"
    tmux ls
    ;;
  pilot-glm)
    # REMINDERS=2: the loop asks again as often as the analyst does.
    glm=glm-5.3-flash arms=llm_pc,llm_pc_neutral,llm_pc_goal,data_analyst_goal
    tmux new -d -s glm-lt "REMINDERS=2 bash $0 sweep $glm $arms glm-pilot 3 890 4 0.5 lt > runs/glm-pilot-lt-$glm.log 2>&1"
    tmux new -d -s glm-wt "REMINDERS=2 bash $0 sweep $glm $arms glm-pilot 3 890 4 0.75 wt > runs/glm-pilot-wt-$glm.log 2>&1"
    tmux new -d -s glm-watch "INTERVAL=20 bash $0 watch 5 8 runs/glm-pilot- glm-lt glm-wt > runs/glm-pilot-watch.log 2>&1"
    tmux ls
    ;;
  *) echo "usage: $0 launch | launch-goal | launch-topology | launch-wind | pilot-glm | launch-glm | launch-glm-high | pilot-loop-goal | launch-loop-goal | watch LIMIT IN_FLIGHT PREFIX SESSION..." >&2; exit 2 ;;
esac
