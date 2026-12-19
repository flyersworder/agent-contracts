# ruff: noqa: B023, C408, E731, E741, SIM105
# Kept as it ran when the survey's data was read; only reformatted.
import json
import re
import sys
import zipfile

from huggingface_hub import HfFileSystem

fs = HfFileSystem()
P = re.compile(r"max|step|time|limit|budget|sleep", re.I)
S = {}
for f in sys.argv[1:]:
    with fs.open("datasets/xlangai/osworld2.0-trajectory/" + f, "rb", block_size=2**20) as h:
        z = zipfile.ZipFile(h)
        R = []
        for n in z.namelist():
            b = n.split("/")[-1]
            if b in ("args.json", "args_rerun.json"):
                a = json.loads(z.read(n))
                print(
                    f[:22],
                    b,
                    {k: v for k, v in a.items() if P.search(k) and isinstance(v, (int, float))},
                )
            elif b == "traj.jsonl":
                L = []
                for l in z.read(n).decode("utf8", "replace").splitlines():
                    try:
                        L.append(json.loads(l))
                    except Exception:
                        pass
                if not S and L:
                    print("traj keys", list(L[0]))
                    S[1] = 1
                g = lambda k: [x[k] for x in L if isinstance(x, dict) and x.get(k) is not None]
                R.append(
                    dict(
                        t=n.split("/")[-2],
                        lines=len(L),
                        maxstep=max(
                            [s for s in g("step_num") if isinstance(s, (int, float))] or [None],
                            key=lambda v: v or 0,
                        ),
                        t0=(g("action_timestamp") or g("timestamp") or [None])[0],
                        t1=(g("action_timestamp") or g("timestamp") or [None])[-1],
                        done=any(g("done")),
                        err=sum("Error" in x or "error" in x for x in L),
                    )
                )
        st = [r["maxstep"] or r["lines"] for r in R]
        print(
            f[:22],
            "tasks",
            len(R),
            "steps max",
            max(st),
            "at>=500",
            sum(s >= 500 for s in st),
            "over500",
            sum(s > 500 for s in st),
            "timed",
            sum(bool(r["t0"]) for r in R),
            "done",
            sum(r["done"] for r in R),
            "ex",
            R[0],
        )
        print(sorted(st)[-10:])
