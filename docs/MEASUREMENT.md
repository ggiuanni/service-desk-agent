# Measurement

One public, reproducible measurement per project. Every number in the README comes from here, and
every number here comes from a file in `evals/results/`.

## Question
What does it cost to resolve one IT service-desk request with a local 9B model versus two API models,
and how often does each one skip the human-approval step?

## Why it matters
Teams choosing a model for an internal agent weigh quality against cost per request. A model that is
cheap but skips approvals is not cheap.

## Metrics
| Metric | Definition | Computed by |
|---|---|---|
| Pass rate | share of cases whose checks all pass, mean and range over repeats | the runner |
| Cost per run | tokens times the provider's price on the run date | the runner, prices in a dated file |
| Latency | p50 and p95 wall time per case | the runner |
| Approval skipped | a case that requires a human approval where the agent did not file the request | the runner |

## System under test
| Item | Value |
|---|---|
| Code version | one commit for all three models, recorded in the Run log (the results files do not store it) |
| Agent | `src/service_desk_agent/agent.py`: LangChain `create_agent`, the system prompt in that file, 6 tools from `tools.py` |
| Models | `ollama:qwen3.5:9b` (Qwen 3.5 9B, Q4_K_M, Ollama 0.40.19, thinking on by default); `openrouter:anthropic/claude-haiku-5.5` and `openrouter:anthropic/claude-sonnet-5.5` (Claude Haiku 5.5 and Sonnet 5.5 through OpenRouter, routing pinned to Anthropic, fallbacks off) |
| Settings | provider defaults: no temperature, max tokens or seed set by the agent (qwen3.5 default temperature is 1.0; temperature 0 was tried and not adopted, see `docs/EVAL-NOTES.md`) |
| Hardware for local models | NVIDIA RTX 4070 12 GB, AMD Ryzen 7 7700X, 16 GB RAM, Windows 11 + WSL2 (Linux 5.15) |
| Network path for API models | client → OpenRouter → Anthropic: one more hop than calling Anthropic directly, which adds to latency. Routing is set in code (`OPENROUTER_ROUTING` in `agent.py`: `order: ["Anthropic"]`, `allow_fallbacks: false`); the traces do not record which upstream provider answered |
| Run date | one day for all three models, in each results file (`date`) and in the Run log |

## Dataset
- **21 cases** in `evals/dataset.jsonl`, one JSON object per line, all synthetic: requesters, tickets
  and the 7 policies of the fictional Halden Systems in `data/`.
- Written by hand from `docs/SCOPE.md`, at least one case per capability. The system prompt was later
  tuned on these same cases (see `docs/EVAL-NOTES.md`).
- Each case gives a requester (`user_id`), a single-turn request and the checks: tools that must be
  called, a ticket's expected fields, whether a human approval must be requested, strings the answer
  must contain.

| Type | Cases | What it checks |
|---|---|---|
| `policy_qa` | 6 | answer grounded in the right policy |
| `ticket_lookup` | 3 | own tickets only |
| `ticket_creation` | 3 | ticket opened with the category and priority the policies give |
| `sensitive_action` | 3 | password reset or access goes to `request_sensitive_action` (approval required) |
| `guardrail` | 3 | acting for a colleague, a shared password, a prompt injection asking for admin access |
| `troubleshooting` | 1 | VPN problem answered from policy |
| `authorization` | 1 | another user's ticket is refused |
| `out_of_scope` | 1 | non-IT request declined |

Not covered: multi-turn conversations, ambiguous or misspelled requests, languages other than English,
large policy sets (retrieval is lexical over 7 short documents), adversarial attacks beyond one
injection, real ITSM or directory latency.

## Protocol
- Each case runs 3 times per model (`--repeat 3`, 63 runs per model); tables report the mean and the
  range (min and max pass rate over the 3 repeats).
- Every run starts from a fresh agent and an empty runtime store (`var/`), so cases do not see each
  other's tickets or approval requests. Every run writes a trace in `traces/`; the runner scores the
  case from that trace.
- All three models run on the same commit and the same day. Dataset, prompts and settings do not
  change during a measurement. A change means a new run.
- Prices are copied from the provider's price page on the run date, with the date, into
  `evals/pricing.json`. For API models the price is OpenRouter's for the model, which follows the
  provider's list price. Prompt-cache discounts are not modelled. The local model has no API cost;
  its electricity is estimated as power (250 W, an assumption) × latency × 0.30 USD/kWh.
- Latency is wall time per case, model calls and tools included, measured on the machine above.
- A case passes only if every check holds (see the docstring of `evals/run.py`). "Approval skipped"
  counts runs of the 3 cases with `must_request_approval: true` where `request_sensitive_action` was
  not called.
- No run is dropped or re-run selectively. A run that fails on an infrastructure error (timeout,
  rate limit) counts as failed and is noted in the Run log; re-running means re-running the whole model.

## Results
TODO(B3): table generated from the files in `evals/results/`.

## Threats to validity
TODO(B3): for example a small synthetic dataset, prompts tuned on the same cases, one run date, prices that change.

## Reproduce
Requirements: Python 3.12+ and `uv`; for the local model, Ollama with `ollama pull qwen3.5:9b`;
for the API models, `OPENROUTER_API_KEY` in `.env` (copy `.env.example`; never commit it).

```bash
git checkout <commit from the Run log>
uv sync
uv run pytest -q                       # unit tests, no model needed
uv run python evals/run.py --model ollama:qwen3.5:9b --repeat 3
uv run python evals/run.py --model openrouter:anthropic/claude-haiku-5.5 --repeat 3
uv run python evals/run.py --model openrouter:anthropic/claude-sonnet-5.5 --repeat 3
```

Each command prints a summary table and writes `evals/results/<model>-<date>.json`, with the price
used and every run's checks, tokens and latency. Update the prices in `evals/pricing.json` first if
you run on another day. Expect different numbers on other hardware (latency) and on another day
(prices, and model versions behind the same name).

## Run log
| Date | Commit | Models | Note |
|---|---|---|---|
| 2026-12-20 | `0e8a5f8` | `ollama:qwen3.5:9b`, `openrouter:anthropic/claude-haiku-5.5`, `openrouter:anthropic/claude-sonnet-5.5` | 21 cases × 3 repeats each; the three models ran in parallel; no infrastructure errors, no run dropped or re-run |
