# Spend certificates from Pydantic AI Harness runs

`CertifySpend` is a Pydantic AI capability that writes one spend-certification
record per run: the limits the run was given, what it used, and whether a limit
stopped it. It also records runs that fail. The records go straight into
`agent_contracts.certification`, so no adapter is needed.

It is a prototype, tried on simulated models only, with pydantic-ai-harness
1.0.0, pydantic-ai-slim 2.84.0 and Python 3.12. Pydantic AI is not a dependency of
this repository.

```python
certify = CertifySpend(arm="my-agent", task="task-1")
agent = Agent(model, capabilities=[certify, ...])
...
write_records("runs.jsonl", certify.records, adapter=ADAPTER, adapter_version=ADAPTER_VERSION)
```

## Run it

```bash
H="--with pydantic-ai-harness==1.0.0 --with pydantic-ai-slim==2.84.0"
uv run $H python -m evaluation.spend_certification.pydantic_harness.demo
uv run $H pytest tests/evaluation/test_spend_cert_pydantic_harness.py
```

The demo makes eight simulated runs under 2,000 tokens. All four runs that
delegate to one sub-agent are certified. Of the four that delegate to eight
parallel sub-agents, one is certified and three are violated, all stopped late.

## What the usage leaves out

When a limit stops a run, requests still in flight are cancelled and never enter
the run's usage, and nothing marks the total as partial
([pydantic/pydantic-ai#20271](https://github.com/pydantic/pydantic-ai/issues/20271)).
Over 20 repeats of the demo, the stopped runs' records miss up to 29% of the
tokens used; the share varies with timing. `CertifySpend` therefore records the
usage of any run that did not finish as a lower bound.

Such requests can still be billed. `billing.py` sends four sub-agent requests to
DeepSeek V4.1 Flash, three of which the limit cancels. Tried once on each of two
providers on 24 December 2026:

| Provider | Billed for the reply that was counted | Billed for the three cancelled |
|---|---|---|
| Doubleword | $0.00049 | $0.00100 |
| StepFun | $0.00046 | $0 |

## Known gaps

- A run that finishes normally after a sub-agent's requests were cancelled is
  recorded as complete, although its usage is not.
- The record has one token limit. A run with a separate limit on input or output
  tokens is unverifiable on tokens.
- The time a run took is recorded, but no time limit.
- Streaming is untested.
