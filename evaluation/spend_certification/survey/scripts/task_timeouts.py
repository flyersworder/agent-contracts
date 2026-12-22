# ruff: noqa: SIM115
# Kept as it ran when the survey's data was read; only reformatted.
import collections
import glob
import sys
import tomllib

for d in sys.argv[1:]:
    C = collections.Counter()
    n = 0
    for f in glob.glob(d + "/**/task.toml", recursive=True):
        n += 1
        t = tomllib.load(open(f, "rb"))
        C[(t.get("agent") or {}).get("timeout_sec")] += 1
    print(d, "task files", n, "agent timeout_sec", dict(C))
