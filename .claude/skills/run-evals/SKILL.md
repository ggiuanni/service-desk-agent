---
name: run-evals
description: Run the evaluation suite for one or more models and summarize the results. Use when asked to evaluate, benchmark or compare models.
---

1. If `evals/run.py` does not exist yet, say so and point to the B2 task in `docs/PLAN.md`.
2. Check the model is reachable (`ollama list` for local models; the API key env var for API models, without printing it).
3. Run `uv run python evals/run.py --model <model>` for each requested model.
4. Summarize as a table: model, pass rate, failures by case type, avg tokens, avg cost per run, avg latency.
5. For each failing case, give a one-line diagnosis (wrong tool, missing approval, wrong answer) and whether it is a prompt, tool or eval-definition problem.
6. Do not change eval cases to make them pass. Propose changes and ask.
