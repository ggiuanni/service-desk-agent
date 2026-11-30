# Plan

Work happens in 2-hour blocks. The first unchecked task is the next one.
A task is done only when its acceptance criteria hold and `uv run pytest -q` passes.

## B1 · Scope, data, skeleton
- [x] Scope in `docs/SCOPE.md`
- [x] Synthetic data: 7 policies, 14 employees, 12 tickets
- [x] 21 eval cases in `evals/dataset.jsonl`
- [x] Agent with 6 tools, sensitive actions routed to approval
- [x] Unit tests for tools and authorization
- [x] First manual run with Ollama: password reset request ends in an approval request, not a reset
- [x] Public GitHub repo, first commit pushed

## B2 · Production signals
- [ ] **Tracing**: every run writes a JSONL trace to `traces/` (model calls, tool calls with args and
      results, latency, token usage). Acceptance: one trace file per run, readable by a script.
- [ ] **Eval runner** `evals/run.py`: runs every case, scores it (right tools called, forbidden tools not
      called, approval requested when required, answer contains expected strings), writes
      `evals/results/<model>-<date>.json` and prints a summary table. Acceptance: runs end to end on
      the local model; pass rate printed.
- [ ] **Cost per run**: tokens from traces x price table in `evals/pricing.json`; local model at 0 cost
      plus electricity note. Acceptance: summary shows avg tokens and cost per run for each model.
- [ ] Run evals on the local model and on one API model; record results in README.

## B3 · Story
- [ ] Architecture diagram (Mermaid) in README
- [ ] README: problem, architecture, choices and rejected alternatives, how to run, results table
- [ ] Demo: 1–2 minute GIF or video (password reset -> approval; ticket of a colleague -> denied)
- [ ] LinkedIn post draft in `docs/linkedin-post.md`
- [ ] `/case-checklist` all green
