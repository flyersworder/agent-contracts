"""Read the cost budgets in HAL's records, and where the runs ended against them.

    python hal_budget.py settings FILE.zip [FILE.zip ...]
    python hal_budget.py cutoff BUDGET INPUT_PRICE OUTPUT_PRICE FILE.zip

Prices are in dollars per million tokens. HAL encrypts its records to keep them
out of training data. This decrypts in memory, writes no file, and prints only
settings and figures computed from token counts.

Until commit f238cd3b (5 August 2025), the function that applies the budget in
HAL's generalist agent counted the input tokens twice, the second time in place
of the output tokens. `cutoff` computes the cost both ways.
"""

import base64
import collections
import hashlib
import json
import re
import struct
import sys
import urllib.request
import zlib
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

URL = "https://huggingface.co/datasets/agent-evals/hal_traces/resolve/main/"


def fetch(name: str, start: int, end: int | None = None) -> tuple[bytes, int]:
    """Bytes `start` to `end` of an archive (a negative start counts from the end), and its size."""
    span = f"bytes={start}" if start < 0 else f"bytes={start}-{'' if end is None else end}"
    request = urllib.request.Request(URL + name, headers={"Range": span})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read(), int(response.headers["Content-Range"].split("/")[1])


def record_position(name: str) -> tuple[int, int, int]:
    """Compression method, offset and size of the encrypted record inside the zip archive."""
    tail, _ = fetch(name, -70000)
    end = tail.rfind(b"PK\5\6")
    size, offset = struct.unpack("<II", tail[end + 12 : end + 20])
    if offset == 0xFFFFFFFF:
        end64 = tail.rfind(b"PK\6\6")
        size, offset = struct.unpack("<QQ", tail[end64 + 40 : end64 + 56])
    listing, _ = fetch(name, offset, offset + size - 1)
    at = 0
    while listing[at : at + 4] == b"PK\1\2":
        (method,) = struct.unpack("<H", listing[at + 10 : at + 12])
        packed, full = struct.unpack("<II", listing[at + 20 : at + 28])
        n_name, n_extra, n_comment = struct.unpack("<HHH", listing[at + 28 : at + 34])
        (local,) = struct.unpack("<I", listing[at + 42 : at + 46])
        member = listing[at + 46 : at + 46 + n_name].decode()
        extra = listing[at + 46 + n_name : at + 46 + n_name + n_extra]
        k = 0
        while k < len(extra):
            kind, length = struct.unpack("<HH", extra[k : k + 4])
            if kind == 1:
                wide = list(
                    struct.unpack(f"<{length // 8}Q", extra[k + 4 : k + 4 + length // 8 * 8])
                )
                if full == 0xFFFFFFFF:
                    wide.pop(0)
                if packed == 0xFFFFFFFF:
                    packed = wide.pop(0)
                if local == 0xFFFFFFFF:
                    local = wide.pop(0)
            k += 4 + length
        if member.endswith(".json.encrypted"):
            header, _ = fetch(name, local, local + 29)
            return method, local + 30 + sum(struct.unpack("<HH", header[26:30])), packed
        at += 46 + n_name + n_extra + n_comment
    raise ValueError(f"no encrypted record in {name}")


def plain(name: str) -> str:
    """The record's text. Needs several times the archive's size in memory."""
    method, offset, size = record_position(name)
    raw, _ = fetch(name, offset, offset + size - 1)
    if method == 8:
        raw = zlib.decompress(raw, -15)
    found = re.search(rb'"salt":\s*"([^"]+)"', raw[-4096:]) or re.search(
        rb'"salt":\s*"([^"]+)"', raw[:4096]
    )
    if found is None:
        raise ValueError(f"no salt in {name}")
    # The password is the one in HAL's own published tool.
    key = hashlib.pbkdf2_hmac("sha256", b"hal1234", base64.b64decode(found[1]), 480000, 32)[16:]
    start = raw.index(b'"', raw.index(b":", raw.index(b'"encrypted_data"'))) + 1
    token = base64.urlsafe_b64decode(base64.b64decode(raw[start : raw.index(b'"', start)]))
    decryptor = Cipher(algorithms.AES(key), modes.CBC(token[9:25])).decryptor()
    return decryptor.update(token[25:-32]).decode("utf8", "replace")


def value_of(text: str, key: str) -> Any:
    at = text.find(f'"{key}":')
    if at < 0:
        return None
    return json.JSONDecoder().raw_decode(text[at + len(key) + 3 :].lstrip())[0]


def settings(name: str) -> dict[str, Any]:
    arguments = (value_of(plain(name), "config") or {}).get("agent_args") or {}
    return {
        "file": name,
        "budget": arguments.get("budget"),
        "max_steps": arguments.get("max_steps"),
    }


def calls(text: str) -> dict[str, list[tuple[str, int, int]]]:
    """Per task: start time, input tokens and output tokens of each model call."""
    decoder = json.JSONDecoder()
    at = text.index("[", text.index('"raw_logging_results"')) + 1
    out: dict[str, list[tuple[str, int, int]]] = collections.defaultdict(list)
    while True:
        while text[at] in ", \n\r\t":
            at += 1
        if text[at] != "{":
            return out
        call, at = decoder.raw_decode(text, at)
        output = call.get("output")
        usage = output.get("usage") if isinstance(output, dict) else None
        # Calls to OpenAI models are logged twice, once by each library; count one.
        if usage and call["op_name"].split("/op/")[-1].split(":")[0] == "litellm.completion":
            out[call["weave_task_id"]].append(
                (call["started_at"], usage["prompt_tokens"], usage["completion_tokens"])
            )


def cutoff(name: str, budget: float, price_in: float, price_out: float) -> dict[str, Any]:
    costs, after = [], []
    for run in calls(plain(name)).values():
        run.sort()
        faulty, reached = 0.0, None
        for i, (_, tokens_in, _) in enumerate(run):
            faulty += tokens_in * (price_in + price_out) / 1e6
            if reached is None and faulty >= budget:
                reached = i
        costs.append(sum(a * price_in + b * price_out for _, a, b in run) / 1e6)
        if reached is not None:
            after.append(len(run) - 1 - reached)
    return {
        "file": name,
        "runs": len(costs),
        "mean_cost": round(sum(costs) / len(costs), 3),
        "max_cost": round(max(costs), 3),
        "runs_over_budget": sum(c > budget for c in costs),
        "runs_reaching_budget_by_faulty_formula": len(after),
        "of_these_ending_within_3_calls": sum(n <= 3 for n in after),
    }


if __name__ == "__main__":
    if sys.argv[1] == "settings":
        for archive in sys.argv[2:]:
            print(json.dumps(settings(archive)), flush=True)
    else:
        limit, cost_in, cost_out = map(float, sys.argv[2:5])
        print(json.dumps(cutoff(sys.argv[5], limit, cost_in, cost_out)))
