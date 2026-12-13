"""Importing the core library loads no optional integration and opens no socket."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
SURFACE = json.loads((FIXTURES / "integration_surface.json").read_text())

_spec = importlib.util.spec_from_file_location(
    "generate_integration_surface", FIXTURES / "generate_integration_surface.py"
)
assert _spec is not None and _spec.loader is not None
_gen = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_gen)

BLOCK = textwrap.dedent(
    """
    import socket

    ATTEMPTS = []

    def _no_net(*args, **kwargs):
        ATTEMPTS.append(args)
        raise RuntimeError("network")

    socket.socket.connect = _no_net
    socket.create_connection = _no_net
    """
)


def _run(code: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, "-c", code, *args], capture_output=True, text=True)


def test_core_import_loads_no_integration() -> None:
    proc = _run(
        BLOCK
        + textwrap.dedent(
            """
            import sys
            import agent_contracts.core.delegation_graph
            bad = [m for m in sys.modules if m.startswith("agent_contracts.integrations")]
            assert not bad, bad
            assert not ATTEMPTS, ATTEMPTS
            """
        )
    )
    assert proc.returncode == 0, proc.stderr


def test_top_level_import_opens_no_socket() -> None:
    proc = _run(
        BLOCK
        + textwrap.dedent(
            """
            import sys
            import agent_contracts
            bad = [m for m in sys.modules if m.startswith("agent_contracts.integrations")]
            assert not bad, bad
            assert not ATTEMPTS, ATTEMPTS
            """
        )
    )
    assert proc.returncode == 0, proc.stderr


def test_integrations_attribute_reachable_without_loading_wrappers() -> None:
    proc = _run(
        BLOCK
        + textwrap.dedent(
            """
            import sys
            import agent_contracts
            m = agent_contracts.integrations
            assert m.__name__ == "agent_contracts.integrations"
            wrappers = [
                k for k in sys.modules
                if k.startswith("agent_contracts.integrations.")
                and not k.split(".")[2].startswith("_")
            ]
            assert not wrappers, wrappers
            assert not ATTEMPTS, ATTEMPTS
            """
        )
    )
    assert proc.returncode == 0, proc.stderr


def test_single_integration_loads_only_itself() -> None:
    proc = _run(
        BLOCK
        + textwrap.dedent(
            """
            import sys
            import agent_contracts.integrations.langgraph
            wrappers = {
                m for m in sys.modules
                if m.startswith("agent_contracts.integrations.")
                and not m.split(".")[2].startswith("_")
                and m.count(".") == 2
            }
            assert wrappers == {"agent_contracts.integrations.langgraph"}, wrappers
            assert not ATTEMPTS, ATTEMPTS
            """
        )
    )
    assert proc.returncode == 0, proc.stderr


@pytest.mark.parametrize("scenario", sorted(SURFACE))
def test_surface_matches_main(scenario: str) -> None:
    proc = _run(_gen.CHILD, _gen.SCENARIOS[scenario] or "")
    assert proc.returncode == 0, proc.stderr
    got = json.loads(proc.stdout.strip().splitlines()[-1])
    assert got["names"] == SURFACE[scenario]["names"]
    assert got["aliases"] == SURFACE[scenario]["aliases"]


def test_certification_import_isolated() -> None:
    proc = _run(
        BLOCK
        + textwrap.dedent(
            """
            import sys
            import agent_contracts.certification
            bad = [m for m in sys.modules if m.startswith("agent_contracts.integrations.")
                   and not m.split(".")[2].startswith("_")]
            assert not bad, bad
            assert "pandas" not in sys.modules
            assert not ATTEMPTS, ATTEMPTS
            """
        )
    )
    assert proc.returncode == 0, proc.stderr
