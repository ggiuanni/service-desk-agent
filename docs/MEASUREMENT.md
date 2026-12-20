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
TODO(B3)
| Item | Value |
|---|---|
| Code version | git tag or commit |
| Models | name, provider, version |
| Settings | temperature, max tokens, seed if any |
| Hardware for local models | CPU or GPU, memory |
| Run date | YYYY-MM-DD |

## Dataset
TODO(B3): number of cases in `evals/dataset.jsonl`, how they were built, what they cover and what
they do not cover. All synthetic.

## Protocol
- Each case runs 3 times per model; tables report the mean and the range.
- Dataset, prompts and settings do not change during a measurement. A change means a new run.
- Prices are copied from the provider's price page on the run date, with the date, into the pricing file.

## Results
TODO(B3): table generated from the files in `evals/results/`.

## Threats to validity
TODO(B3): for example a small synthetic dataset, prompts tuned on the same cases, one run date, prices that change.

## Reproduce
TODO(B3): the exact commands, one per model.

## Run log
| Date | Commit | Models | Note |
|---|---|---|---|
