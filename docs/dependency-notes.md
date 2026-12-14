# Dependency Notes

Dated write-ups on dependency moves, moved verbatim from `claude.md` on 2026-12-14; the rules distilled from them are in the Dependency rules section of `claude.md`.

## google-adk 1.x → 2.x silent major bump (Jun 20, 2026)
While merging 8 Dependabot PRs (#59–#66: pyjwt, python-multipart, langchain
1.2→1.3, cryptography 46→48, starlette, aiohttp, langsmith, pydantic-settings)
and running `uv sync --all-extras`, the lockfile shrank by ~1,240 lines and the
resolved dependency set dropped from **202 → 151 packages (51 removed, 0 added)**.

- **Root cause**: `google-adk` resolved from **1.28.1 → 2.2.0**. This rode in
  *transitively* — `pyproject.toml` pins `google-adk>=1.18.0` (a floor, no
  ceiling), so the full graph re-resolution forced by the langchain/cryptography
  bumps grabbed the newest satisfying release. **Dependabot opened no PR for it**
  because the requirement string never changed, only the resolved lock did.
- **Why 51 packages vanished**: ADK 2.x demoted its Google Cloud / Vertex AI
  stack from hard deps to optional extras — removed: the entire
  `google-cloud-*` set (aiplatform, bigquery, spanner, pubsub, logging,
  monitoring, …), `google-api-python-client`, the `opentelemetry-*-gcp`
  exporters, `sqlalchemy`/`alembic`/`mako`, `grpcio`, `proto-plus`, `protobuf`.
  None were on tested code paths — coverage held at 90%.
- **Verification**: `integrations/google_adk.py` still imports cleanly and the
  full suite passes **1073 / 1 skipped / 90% cov** under ADK 2.x.
- **Latent follow-up (not yet failing)**: ADK 2.x emits
  `BaseAgentConfig is deprecated and will be removed in future versions`. A
  future ADK major may remove the config API `google_adk.py` touches — watch
  for it on the next ADK bump.
- **VPS note**: `173.212.217.40` will re-resolve to ADK 2.x on its next
  `uv sync`. Chamber sweeps use the `chambers` extra + DeepSeek-via-LiteLLM
  (not ADK), so sweeps are unaffected — but the install footprint will shift.

## The httpx2 / MCP 2.0 split (Aug 21, 2026, PR #86)

A full `uv lock --upgrade` (151 → 153 packages). The HTTP client ecosystem
has **forked into two coexisting distributions**, and this repo now resolves
both at once.

- **`httpx2` is a separate PyPI package, not httpx version 2.0.** Classic
  `httpx` is still at 0.28.1 (its own next major sits unreleased in `1.0.dev*`
  prereleases). `httpx2` renames *both* the distribution and the import
  namespace — the wheel installs top-level `httpx2/`, so `import httpx` and
  `import httpx2` are different modules and the two **cannot collide**. That
  rename is what let each consumer migrate on its own schedule.
- **Who moved**: `openai` 3.x (`httpx2<3,>=2.7.0`), `anthropic` 1.x
  (`httpx2<3,>=2.0.0`), `mcp` 2.x (`httpx2>=2.5.0`). **Who did not**:
  `litellm` 1.97 still requires `httpx<1.0` **and** caps `openai<3.0.0`.
- **Net effect here**: litellm pins us to `openai` 2.54.0 (classic httpx;
  it offers httpx2 only via an opt-in `[httpx2]` extra — the bridge release),
  while `mcp` 2.0 pulls `httpx2` in through `claude-agent-sdk`. Both stacks
  are installed: **httpx 0.28.1 + httpx2 2.12.0**. Not a bug; expect the
  duplicated HTTP footprint until litellm crosses over.
- **MCP 2.0 reaches us transitively only — we never `import mcp`.**
  `Capabilities.mcp_servers` emits the *provider-side* remote-MCP tool schema
  for LiteLLM (`type: "mcp"`, `server_url`, `require_approval`), which is a
  wire format independent of the Python SDK; `claude_agent_sdk.py` passes
  servers through to the CLI. Every v2 breaking change (`FastMCP` →
  `MCPServer`, the consolidated `Client`) is in surface we do not touch.
  **mcp 1.x is now security-fixes-only**, so 2.0 is the maintained path, not
  an optional bump. Latent: **v2 enables OpenTelemetry tracing by default** —
  dormant here since we never instantiate a server or client.
- **Package churn**: added `httpx2`, `httpcore2`, `httpx2-jsfetch`,
  `mcp-types` (v2 splits every protocol type into its own lock-step package),
  `narwhals`, `ast-serialize`, `joserfc`, `python-discovery`, `truststore`.
  Removed `httpx-sse`, `pyopenssl`, and the `typer`/`rich`/`shellingham` CLI
  stack that mcp 1.x pulled in.
- **Verification**: 1235 passed / 1 skipped / 91% cov; `mypy 2.3.1 --strict`
  clean. Crucially, **passing tests are not sufficient evidence here** — every
  integration wraps its SDK import in `try/except ImportError` that stubs the
  symbols to `Any`, so the suite stays green with an SDK completely broken.
  All six `*_AVAILABLE` flags were confirmed `True` at runtime, **but that
  proved less than recorded**: the package-level `LANGGRAPH_AVAILABLE` /
  `LANGCHAIN_AVAILABLE` are `True` whenever the *wrapper* imports, not when the
  SDK does. The defining-module flags plus the exact symbols each `try:` block
  imports (see the Dec 13 refresh below) are what actually validate an SDK.

## Dependency floors raised to tested versions (Aug 21, 2026, PR #86)

Follow-through on the google-adk lesson above. The declared floors had drifted
far below what CI exercises — `langchain>=0.3.0` while testing 1.3.16,
`langgraph>=0.2.0` while testing 1.2.11, `google-adk>=1.18.0` while testing
2.7.1, `pandas>=2.0` while testing 3.0.5 — which made the published support
claim unverifiable. Floors now sit at the tested `major.minor`.

**Re-locking after the change produced a byte-identical resolution**, so this
corrected published metadata without moving a single installed version. No
ceilings were added (deliberate call — keeps users free to adopt new majors);
the pre-existing `numpy <2.6` bound is retained. Note this means a silent
major jump like google-adk's is still *possible*; the floor raise makes the
claim honest, it does not prevent recurrence.

## pre-commit / CI linter skew (Aug 21, 2026, PR #86)

`ruff-pre-commit` was pinned at v0.15.7 while the dev group had moved to ruff
0.16.4 — **hooks and CI were running different linter versions**, which is why
ruff 0.16's newly-promoted `UP042` had never surfaced. `pre-commit autoupdate`
realigned them (ruff v0.16.4, uv-pre-commit 0.12.5, markdownlint v0.49.1).
Worth re-checking whenever the ruff dev pin moves.

UP042 flagged two `class X(str, Enum)` definitions in `benchmarks/governance/`
(CI lints only `src/` and `tests/`, so these were reachable only via
pre-commit's all-files scan). Migrated to `enum.StrEnum`. **This is not a
cosmetic swap** — a `str`+`Enum` mixin renders as `"X.A"` under `str()` and
f-strings, while `StrEnum` renders the *value*, `"a"`. It was safe here only
because every stringification in those modules goes through an explicit
`.value`. Check that before applying UP042 anywhere else.

## claude-agent-sdk 0.2.144 dropped its Windows wheel (Aug 22, 2026, v0.5.0)

**Superseded as of 2026-12-13:** 0.2.193 ships `win_amd64` again (it was already back at 0.2.144 in the later lock), so the pin advice below no longer applies. Kept as history.

0.2.143 shipped five wheels (macOS arm64/x86_64, manylinux aarch64/x86_64,
**win_amd64**); 0.2.144 ships four — the Windows one is gone, and 0.2.144 is
the latest release, so nothing upstream has restored it yet. Windows installs
fall back to the 345 KB sdist, which **installs cleanly** (pure Python) but
without the ~100 MB bundled Claude Code CLI the platform wheels carry, so
`query()` then needs `claude` on `PATH`. Verified by installing the sdist with
`--no-binary :all:`: import succeeds, 1.0 MB on disk, no bundled binary.

Nothing here breaks: `CLAUDE_AGENT_SDK_AVAILABLE` only tests importability, the
suite stubs the SDK, and CI is ubuntu-only. Recorded because it is the mirror
image of the google-adk lesson above — there a *transitive* major rode in
unnoticed; here a *platform wheel silently disappeared* at the same version
floor. Neither shows up as a requirement-string change, so only inspecting the
resolved artifacts catches them. Re-check on the next SDK bump; pin
`claude-agent-sdk==0.2.143` if a Windows contributor needs the bundled CLI.

## Dependency + pre-commit refresh (Dec 13, 2026)

A full `uv lock --upgrade` (189 → 198 packages in the lock) plus
`pre-commit autoupdate`. 1866 passed / 6 skipped / 91% cov; `mypy 2.4.1
--strict` clean. All five defining-module flags `True`, every symbol each
wrapper imports resolves, and every wrapper constructs offline.

- **Headline moves**: `litellm` 1.100 → 1.113, `langchain` 1.3 → 1.6,
  `langchain-core` 1.6 → 1.9, `langgraph` 1.2 → 1.3, `google-adk` 2.14 → 2.16,
  `claude-agent-sdk` 0.2.144 → 0.2.193, `mcp` 2.2 → 2.3, `pandas` 3.0 → 3.1,
  `ruff` 0.16.4 → 0.17.7, `mypy` 2.3 → 2.4.
- **Major bumps**: `openai` 2 → 3 (litellm now permits it, so the
  httpx/httpx2 duplication from PR #86 narrows on that side), `causalchamber`
  0.2.8 → **1.0.0**, `cryptography` 50 → 51, `google-genai` 2 → 3,
  `huggingface-hub` 1 → 2, `multidict` 6 → 7, `pyarrow` 25 → 26, `watchdog`
  6 → 7, `python-utils` 4 → 5. Only `causalchamber` is on a tested code path
  (`integrations/causalchamber.py`); its Dataset / `ground_truth.graph` imports
  and the chamber tests are unchanged.
- **Added**: `cloudpickle`, `formulaic`, `h2`, `hpack`, `hyperframe`,
  `interface-meta`, `markdown-it-py`, `mdurl`, `meteorjson`, `rich`, `wrapt`.
  **Removed**: `orjson`, `termcolor`.
- **No platform wheel was lost.** The mirror-image check of the Aug 22 entry:
  `claude-agent-sdk` carries `win_amd64` again (it was already back at 0.2.144
  in the previous lock, so the "dropped" note above is historical). The other
  "lost tag" lines in a naive diff (jiter, pydantic-core, ruff, uuid-utils,
  ormsgpack, zstandard, statsmodels, charset-normalizer) are the same wheels
  re-tagged with the compound platform tag in a different order, not removals.
- **ruff 0.17 formats fenced code in Markdown.** `ruff-format` reflowed 8 docs
  (whitepaper 250 lines, testing-strategy 205, ...) under `--all-files`.
  Declined: the hook is now `types_or: [python, pyi]`. Python output is
  unchanged (`ruff check` clean, zero new diagnostics against the baseline).
- **`causalchamber.datasets` makes an HTTP request at import time**
  (`requests.get(directory.yaml)` plus a `print`), in 0.2.8 as in 1.0.0. Because
  `import agent_contracts` pulls in `integrations/causalchamber.py`, and a
  `requests` failure is not an `ImportError`, **`import agent_contracts` fails
  with no network whenever the `chambers` extra is installed.** Pre-existing,
  not caused by this refresh; to verify offline construction, import first,
  then block sockets.
- **pytest-asyncio 1.5 warns when `asyncio_default_fixture_loop_scope` is
  unset**; set to `"function"` in `pyproject.toml`.
- **`igsp` tests skip** on a Mac without libomp (xgboost dlopen fails): the 6
  skips. The ADK `BaseAgentConfig` deprecation did not surface in this run, at
  import, construction or in the suite.
- **Floors raised to the tested `major.minor`** (litellm, langchain,
  langchain-core, langchain-google-genai, langgraph, google-adk, causalchamber,
  pandas, ruff, mypy, pytest, pytest-asyncio, pre-commit). Still no ceilings.
- Hooks: uv-pre-commit 0.12.5 → 0.13.15, ruff-pre-commit v0.17.7 (matches the
  resolved ruff), markdownlint v0.49.1 → v0.50.1.
