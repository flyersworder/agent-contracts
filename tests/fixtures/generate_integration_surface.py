"""Regenerate ``integration_surface.json``: the public integration surface.

Run ONCE against the eager initialisers (before the lazy-loading refactor):

    uv run python tests/fixtures/generate_integration_surface.py

For each scenario (``none`` = every extra present, plus one per blocked SDK,
blocked with ``sys.modules[mod] = None``) a fresh subprocess imports
``agent_contracts`` and ``agent_contracts.integrations`` and records, for every
public integration name keyed ``"<initialiser module>:<name>"``::

    {"is_none": bool, "value": <bool for flags, else null>,
     "type": type(v).__name__, "qualname": "<module.qualname>" or null}

plus ``"aliases"``: groups of keys bound to the same (non-None, non-bool)
object. Output maps scenario -> {"names": {key: record}, "aliases": [[key]]}.
``tests/test_import_isolation.py`` replays the same child code on the lazy
initialisers and demands identical records.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

SCENARIOS: dict[str, str | None] = {
    "none": None,
    "litellm": "litellm",
    "langchain_core": "langchain_core",
    "langgraph": "langgraph",
    "google.adk": "google.adk",
    "claude_agent_sdk": "claude_agent_sdk",
    "causalchamber": "causalchamber",
}

TOP_NAMES = [
    "ContractedLLM",
    "LITELLM_AVAILABLE",
    "LANGCHAIN_AVAILABLE",
    "ContractedChain",
    "create_contracted_chain",
]
INTEGRATION_NAMES = [
    "CAUSAL_CHAMBER_AVAILABLE",
    "CLAUDE_AGENT_SDK_AVAILABLE",
    "GOOGLE_ADK_AVAILABLE",
    "LANGCHAIN_AVAILABLE",
    "LANGGRAPH_AVAILABLE",
    "LITELLM_AVAILABLE",
    "ContractViolationError",
    "ContractedAdkAgent",
    "ContractedAdkMultiAgent",
    "ContractedChain",
    "ContractedChainLLM",
    "ContractedChamberAgent",
    "ContractedClaudeAgent",
    "ContractedGraph",
    "ContractedLLM",
    "DelegatingAdkAgent",
    "LangChainContractedLLM",
    "create_contracted_adk_agent",
    "create_contracted_chain",
    "create_contracted_chamber_agent",
    "create_contracted_graph",
]

# Child program: argv[1] = blocked module or "" ; prints one JSON object.
CHILD = f"""
import importlib, json, sys
blocked = sys.argv[1]
if blocked:
    sys.modules[blocked] = None
SPEC = {{
    "agent_contracts": {TOP_NAMES!r},
    "agent_contracts.integrations": {INTEGRATION_NAMES!r},
}}
names, by_id = {{}}, {{}}
for modname, attrs in SPEC.items():
    mod = importlib.import_module(modname)
    for attr in attrs:
        v = getattr(mod, attr)
        key = modname + ":" + attr
        q = None
        if isinstance(v, type) or callable(v):
            q = getattr(v, "__module__", "?") + "." + getattr(v, "__qualname__", "?")
        names[key] = {{
            "is_none": v is None,
            "value": v if isinstance(v, bool) else None,
            "type": type(v).__name__,
            "qualname": q,
        }}
        if v is not None and not isinstance(v, bool):
            by_id.setdefault(id(v), []).append(key)
aliases = sorted(sorted(g) for g in by_id.values() if len(g) > 1)
print(json.dumps({{"names": names, "aliases": aliases}}))
"""


def main() -> None:
    out: dict[str, object] = {}
    for scenario, blocked in SCENARIOS.items():
        proc = subprocess.run(
            [sys.executable, "-c", CHILD, blocked or ""],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise SystemExit(f"{scenario}: {proc.stderr}")
        out[scenario] = json.loads(proc.stdout.strip().splitlines()[-1])
    path = Path(__file__).with_name("integration_surface.json")
    path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
