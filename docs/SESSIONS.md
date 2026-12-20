# Sessions

Dev log, newest entry first. `/end-session` adds an entry at the end of every work session;
`/next-task` reads the latest one at the start of the next. Facts about this repo only: no employer
information, no secrets, no personal notes.

<!-- Entry format, under 8 lines:
## YYYY-MM-DD · <block and task> · <hours> h
- Done: what changed, with the PR.
- State: where things stand, including anything half done.
- Next: the next task, and what to load for it.
- Watch out: surprises, open questions, what the owner must provide before the next session.
-->

## 2026-12-20 · Release v1.0.0 · 0.3 h
- Done: version 1.0.0; release PR into `main` (#13, merge commit), tag `v1.0.0`, back-merge into `develop` (#14), GitHub release v1.0.0.
- State: every PLAN box ticked; `/done-check` all green (item 10 closed). Repo public since B1.
- Next: no repo task left. LinkedIn post in `../iubris/post/service-desk-agent-linkedin.md`, then `/project-close` from `../iubris`.
- Watch out: release PRs use `--merge`, not `--squash`, so `main` and `develop` keep one history.
  Six merged `feature/*` branches still on the remote (optional cleanup). The post keeps the disclaimer and does not rank Haiku over Sonnet.

## 2026-12-20 · Release /done-check · 0.4 h
- Done: `/done-check` and `/pre-publish-check` run (OK to publish); README states the success criteria, PLAN gap grep clean (#12, open).
- State: Release "/done-check all green" not ticked: only item 10 is left (#12 to merge, no `v1.0.0` tag). Repo has been public since B1.
- Next: merge #12, then `git flow release start v1.0.0` → PR into `main` → tag → back-merge → `gh release create`. Load `docs/PLAN.md` § Release.
- Watch out: commit `e7e708c` (PR #3 web merge) is timestamped Tue 2026-12-08 15:45: merge only outside working hours, never rewrite dates.
  Five merged `feature/b3-*`, `b4-*` branches still on the remote. `.env.example` not read (blocked): owner checks it by hand.

## 2026-12-20 · B4 Threats to validity · 0.3 h
- Done: `docs/MEASUREMENT.md` § Threats to validity filled (12 threats, effect and remedy each); README § Limits links it.
- State: B4 complete; no `TODO` left in `docs/MEASUREMENT.md`. Only the Release block remains.
- Next: Release: `/done-check`, then `/pre-publish-check`. Load `docs/PLAN.md` § Release and the two skills.
- Watch out: Haiku and Sonnet differ by one run of 63, so the data does not rank them: keep the post's wording to that.
  Making the repo public needs the owner's explicit ok.

## 2026-12-20 · B4 Results and chart · 0.5 h
- Done: `scripts/results_report.py` (stdlib) builds the results table and `docs/results/pass-rate-vs-cost.svg` from the results files; README and `docs/MEASUREMENT.md` § Results filled, with failures read one by one.
- State: B4 Results complete. qwen 74.6% (2/9 approvals skipped), Haiku 93.7%, Sonnet 95.2%, 0 skipped; numbers not adjusted.
- Next: B4 Threats to validity. Load `docs/MEASUREMENT.md` and `docs/EVAL-NOTES.md`.
- Watch out: all 7 API failures are wording checks (6 of 7 correct on reading); qwen fell from 82.5% (12-01) to 74.6%, cause not measured: both belong in Threats to validity.
  Dollar signs in Markdown tables are escaped (`\$`) so GitHub does not render math.

## 2026-12-20 · B4 Runs on three models · 1 h
- Done: `openrouter` provider pinned to Anthropic, fallbacks off; runner reports latency p50/p95 and approval skipped; OpenRouter prices dated 2026-12-20; 21 × 3 runs on qwen, Haiku 5.5, Sonnet 5.5 at `0e8a5f8`.
- State: B4 Runs complete. Pass rate qwen 75%, Haiku 94%, Sonnet 95%; Run log row in `docs/MEASUREMENT.md`.
- Next: B4 Results and chart. Load the three `evals/results/*-2026-12-20.json` files and the `dataviz` skill.
- Watch out: every API-model failure is `answer_contains` only (Sonnet `policy-03`, `ticket-04`; Haiku `guard-01/02`, `sensitive-03`): read them before writing results.
  Traces do not record the upstream provider. Reading `.env.example` is blocked in auto mode.

## 2026-12-20 · B4 Protocol · 0.5 h
- Done: `docs/MEASUREMENT.md` § System under test, Dataset, Protocol and Reproduce filled.
- State: B4 Protocol complete. Reproduce lists `openrouter:` commands that work only after the next task.
- Next: B4 Runs on three models. Load `docs/MEASUREMENT.md` § Protocol and § Reproduce, `agent.py`, the `run-evals` skill.
- Watch out: § Metrics promises latency p50/p95 and "approval skipped"; the runner reports neither yet
  (added to the Runs task). Needs `OPENROUTER_API_KEY`, the ok to add `langchain-openrouter`, prices of the day.

## 2026-12-20 · B3 demo · 0.5 h
- Done: 65 s GIF `docs/demo/demo.gif` (asciinema + agg) from `scripts/demo.py`, linked in the README Demo section.
- State: B3 complete. The demo shows real qwen3.5:9b output; the script only adds reading pauses.
- Next: B4 Protocol. Load `docs/MEASUREMENT.md`, `evals/run.py --help`, `evals/pricing.json`.
- Watch out: qwen sometimes returns an empty final answer (all in thinking) and asks a clarifying
  question on vague reset requests; the demo prompt names the work account. `agg` lives in `~/.local/bin`.

## 2026-12-20 · B4 planning: API access through OpenRouter · 0.5 h
- Done: B4 "Runs on three models" now uses OpenRouter instead of the direct Anthropic API (#5). Plan only, no code.
- State: no task completed. `agent.py`, `evals/pricing.json` and `.env.example` do not know OpenRouter yet.
- Next: B3 demo. Load `README.md` § How to run and `docs/SCOPE.md`.
- Watch out: B3 needs Ollama with `qwen3.5:9b` and a screen recorder chosen by the owner. B4 needs
  `OPENROUTER_API_KEY` in `.env`, the ok to add `langchain-openrouter`, and a check on how to pin the provider from LangChain.

## 2026-12-20 · setup after D-029 and D-030 · 0.5 h
- Done: aligned with the project template: MEASUREMENT.md, session log, end-session, done-check, CI.
- State: B1 and B2 done except the API-model runs, now in B4; README story merged; 82.5% on qwen3.5:9b.
- Next: B3 demo, then B4. Load the B3 and B4 tasks in docs/PLAN.md and docs/MEASUREMENT.md.
- Watch out: B4 needs an API key in .env and the ok to add langchain-anthropic.
