---
name: case-checklist
description: Check whether the portfolio case is done against its checklist. Use before announcing or publishing the project.
---

Check each item by looking at the repo, not by assumption. Report a table: item, status (done / missing / partial), evidence (file or command).

1. Public repo with license (`LICENSE`) and clean history (no `.env`, no `var/`, no secrets: run `git log --stat` and grep for keys).
2. README in English with: problem, architecture diagram, choices and rejected alternatives, how to run.
3. Evaluations: `evals/run.py` exists, a results file exists in `evals/results/`, pass rate in README.
4. Tracing: a trace is written per run.
5. Cost per run reported in README for at least two models.
6. Demo (GIF or video link) in README.
7. LinkedIn post draft in `docs/linkedin-post.md`.
8. Data is synthetic only: run the `pre-publish-check` skill.

Finish with the list of missing items in the order they should be done.
