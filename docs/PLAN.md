# Plan

Work happens in 2-hour blocks. The first unchecked task is the next one.
A task is done only when its acceptance criteria hold and `uv run pytest -q` passes.

**Task format.** Every task carries its own context, so a session can start cold:
**Why** (the milestone or criterion it serves) · **Read** (the only files to load) · **Needs** (what the
owner must provide or approve first) · **Do** · **Acceptance** (checks, with the command). Delete a field
that does not apply. The latest entry in `docs/SESSIONS.md` says where the last session stopped.

## B1 · Scope, data, skeleton
- [x] Scope in `docs/SCOPE.md`
- [x] Synthetic data: 7 policies, 14 employees, 12 tickets
- [x] 21 eval cases in `evals/dataset.jsonl`
- [x] Agent with 6 tools, sensitive actions routed to approval
- [x] Unit tests for tools and authorization
- [x] First manual run with Ollama: password reset request ends in an approval request, not a reset
- [x] Public GitHub repo, first commit pushed

## B2 · Production signals
- [x] **Tracing**: every run writes a JSONL trace to `traces/` (model calls, tool calls with args and
      results, latency, token usage). Acceptance: one trace file per run, readable by a script.
- [x] **Eval runner** `evals/run.py`: runs every case, scores it (right tools called, forbidden tools not
      called, approval requested when required, answer contains expected strings), writes
      `evals/results/<model>-<date>.json` and prints a summary table. Acceptance: runs end to end on
      the local model; pass rate printed.
- [x] **Cost per run**: tokens from traces x price table in `evals/pricing.json`; local model at 0 cost
      plus electricity note. Acceptance: summary shows avg tokens and cost per run for each model.
- [x] **API model path, tested with a mocked model**: provider preflight (`model_problems`) fails fast
      on a missing package or API key; the runner accepts an injected model with a label, and a
      test runs a scripted model labelled `anthropic:claude-sonnet-5-5` end to end with real prices.
- [x] ~~Run evals on the local model and on one API model; record results in README.~~
      **Moved to B4** (public measurement on three models, D-029).

## B3 · Story
- [x] Architecture diagram (Mermaid) in README
- [x] README: problem, architecture, choices and rejected alternatives, how to run, results table
- [x] **Demo**: 1–2 minute GIF or video
  - Why: the README and the post need to show the agent at work in under two minutes.
  - Read: `README.md` § How to run; `docs/SCOPE.md`.
  - Needs: Ollama running with `qwen3.5:9b`; a screen recorder (for example asciinema + agg, or a GIF tool) chosen by the owner.
  - Do: record two scripted sessions: a password reset request ends in an approval request, not a reset;
    a request for a colleague's ticket is denied. Save under `docs/` and link it from the README.
  - Acceptance: the file plays, lasts 1–2 minutes, shows only synthetic data, and the README links it.

## B4 · Public measurement (D-029)
- [x] **Protocol**
  - Why: the measurement must be re-runnable by anyone.
  - Read: `docs/MEASUREMENT.md`; `evals/run.py --help`; `evals/pricing.json`.
  - Do: fill § System under test, § Dataset, § Protocol and § Reproduce.
  - Acceptance: no B3 placeholder left in those sections.
- [x] **Runs on three models**
  - Why: quality against cost per request is the post's headline.
  - Read: `docs/MEASUREMENT.md` § Protocol and § Reproduce; the `run-evals` skill.
  - Needs: `OPENROUTER_API_KEY` in `.env`, never committed; the owner's ok to `uv add langchain-openrouter`;
    Ollama running with `qwen3.5:9b`; prices of the day.
  - Do: first add the `openrouter` provider to `agent.py` (with a test) and its prices to `evals/pricing.json`,
    with routing pinned to Anthropic and fallbacks off. Make the runner's summary report latency p50 and
    p95 and the "approval skipped" count that `docs/MEASUREMENT.md` § Metrics promises (with a test).
    Then 21 cases × 3 repeats on `ollama:qwen3.5:9b`, `openrouter:anthropic/claude-haiku-5.5` and `openrouter:anthropic/claude-sonnet-5.5`, all on the same
    commit. Dataset and prompts do not change during the runs. State in `docs/MEASUREMENT.md` that API calls
    go through OpenRouter, which adds a hop to latency.
  - Acceptance: one results file per model in `evals/results/`; prices dated in `evals/pricing.json`.
- [x] **Results and chart**
  - Read: the three results files.
  - Do: results table and one chart (pass rate against cost per request) in the README and in `docs/MEASUREMENT.md`.
  - Acceptance: every number traces to a results file.
- [x] **Threats to validity**
  - Do: small synthetic set, prompt tuned on the same cases, one run date, prices that change.
  - Acceptance: no B3 placeholder left in `docs/MEASUREMENT.md`.

## Release (after B4)
- [x] `/done-check` all green
- [x] Repo made public after `/done-check` and `/pre-publish-check`
