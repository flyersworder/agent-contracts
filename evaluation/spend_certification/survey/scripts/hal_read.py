# ruff: noqa: C408, F841, N805, N806, RUF015, SIM115
# Kept as it ran when the survey's data was read; only reformatted.
import base64
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile

import ijson
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from ijson.common import ObjectBuilder

D = {x["path"]: x["size"] for x in json.load(open("tree.json"))}
J = json.load(open("linked.json"))
out = json.load(open("ext.json"))
P = re.compile(r"max|step|time|limit|budget|turn|iter", re.I)


def salt_of(z, n):
    t = b""
    with z.open(n) as f:
        for c in iter(lambda: f.read(1 << 24), b""):
            t = (t + c)[-4096:]
    return base64.b64decode(re.search(rb'"salt":\s*"([^"]+)"', t)[1])


class Plain:
    """Decrypt as a stream (AES-CBC inside a Fernet token); keeps nothing on disk."""

    def __init__(s, z, n):
        k = hashlib.pbkdf2_hmac("sha256", b"hal1234", salt_of(z, n), 480000, 32)
        s.f = z.open(n)
        h = s.f.read(64)
        i = h.index(b'"encrypted_data"')
        j = h.index(b'"', h.index(b":", i)) + 1
        s.a = h[j:]
        s.b = b""
        s.c = b""
        s.k = k[16:]
        s.d = None
        s.end = False
        s.o = b""
        s.done = False

    def fill(s):
        c = s.f.read(1 << 22)
        if not c:
            s.end = True
        s.a += c
        q = s.a.find(b'"')
        if q >= 0:
            s.a = s.a[:q]
            s.end = True
        n = len(s.a) if s.end else len(s.a) // 4 * 4
        s.b += base64.b64decode(s.a[:n])
        s.a = s.a[n:]
        n = len(s.b) if s.end else len(s.b) // 4 * 4
        s.c += base64.urlsafe_b64decode(s.b[:n])
        s.b = s.b[n:]
        if s.d is None and len(s.c) >= 25:
            s.d = Cipher(algorithms.AES(s.k), modes.CBC(s.c[9:25])).decryptor()
            s.c = s.c[25:]
        if s.d:
            keep = 32
            m = max(0, (len(s.c) - keep) // 16 * 16)
            p = s.d.update(s.c[:m])
            s.c = s.c[m:]
            if s.end:
                p = p[: -p[-1]] if p else p
                s.done = True
            s.o += p

    def read(s, n=-1):
        while not s.done and (n < 0 or len(s.o) < n):
            s.fill()
        n = len(s.o) if n < 0 else n
        r, s.o = s.o[:n], s.o[n:]
        return r


def summarise(stream):
    r = {}
    C = collections.defaultdict(collections.Counter)
    ops = collections.Counter()
    exc = collections.Counter()
    top = None
    B = None
    depth = 0
    ntask = 0
    for pre, ev, val in ijson.parse(stream, use_float=True, buf_size=1 << 20):
        if pre == "":
            if ev == "map_key":
                top = val
                B = None
            continue
        if top in ("config", "git_info", "results"):
            if B is None:
                B = ObjectBuilder()
            B.event(ev, val)
            if pre == top and ev == "end_map":
                r[top] = B.value
                B = None
        elif top == "raw_eval_results":
            ntask += pre == top and ev == "map_key"
        elif top == "raw_logging_results":
            if pre == top + ".item" and ev == "start_map":
                e = {}
            elif pre == top + ".item" and ev == "end_map":
                ops[e.get("op", "?")] += 1
                C[str(e.get("t"))][f"{e.get('op')}|{str(e.get('mo') or e.get('mi'))[:40]}"] += 1
                if e.get("x"):
                    exc[e["x"]] += 1
            elif ev == "string":
                q = pre[len(top) + 6 :]
                if q == "op_name":
                    e["op"] = val.split("/op/")[-1].split(":")[0][:50]
                elif q == "weave_task_id" or (q == "attributes.weave_task_id" and "t" not in e):
                    e["t"] = val
                elif q == "output.model":
                    e["mo"] = val
                elif q == "inputs.model":
                    e["mi"] = val
                elif q == "exception":
                    e["x"] = val.split("(")[0].split(":")[0][:40]
    return r, C, ops, exc, ntask


if __name__ == "__main__":
    test = sys.argv[1:]
    todo = test or [
        x
        for s, x in sorted(
            (D[x], x)
            for v in J.values()
            for x in v
            if x in D and (x not in out or out[x].get("error"))
        )
    ]
    for x in todo:
        b = next(b for b, v in J.items() if x in v)
        p = "z/" + x
        subprocess.run(
            [
                "curl",
                "-sfL",
                "--retry",
                "5",
                "https://huggingface.co/datasets/agent-evals/hal_traces/resolve/main/" + x,
                "-o",
                p,
            ]
        )
        r = dict(bench=b, size=D[x], got=os.path.getsize(p) if os.path.exists(p) else 0)
        try:
            with zipfile.ZipFile(p) as z:
                n = [n for n in z.namelist() if n.endswith(".json.encrypted")][0]
                o, C, ops, exc, nt = summarise(Plain(z, n))
            c = o.get("config") or {}
            a = c.get("agent_args") or {}
            L = (o.get("results") or {}).get("latencies") or {}
            r.update(
                agent=c.get("agent_name"),
                date=c.get("date"),
                commit=(o.get("git_info") or {}).get("commit"),
                args={
                    k: v
                    for k, v in a.items()
                    if P.search(k) and len(str(v)) < 30 and "token" not in k.lower()
                },
                arg_names=sorted(a)[:30],
                cmd=[
                    t
                    for t in re.findall(
                        r"-[AIB]\s+([\w.]+=[\w.]+)|(--(?:max|task|timeout|conc)\w*[ =]\d+)",
                        str(c.get("run_command")),
                    )
                    if P.search("".join(t))
                ],
                acc=(o.get("results") or {}).get("accuracy"),
                n_tasks=nt,
                lat={
                    k: round(v["total_time"], 1)
                    for k, v in L.items()
                    if isinstance(v, dict) and v.get("total_time") is not None
                },
                calls={t: dict(v) for t, v in C.items()},
                ops=dict(ops.most_common(8)),
                exc=dict(exc.most_common(5)),
            )
        except Exception as ex:
            if test:
                import traceback

                traceback.print_exc()
            r["error"] = type(ex).__name__ + " " + str(ex)[:120]
        if test:
            print({k: (v if k != "calls" and k != "lat" else len(v)) for k, v in r.items()})
            print("same calls as before:", r.get("calls") == out.get(x, {}).get("calls"))
        else:
            out[x] = r
            json.dump(out, open("ext.json", "w"))
            print(b, x[:70], round(D[x] / 1e6), "MB", r.get("error", "ok"), flush=True)
        if os.path.exists(p):
            os.remove(p)
