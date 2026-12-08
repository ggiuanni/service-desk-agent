---
name: case-checklist
description: Check whether the portfolio project is done against its checklist. Use before announcing or publishing the project.
---

Check each item by looking at the repo, not by assumption. Report a table: item, status (done / missing / partial), evidence (file or command).

1. License (`LICENSE`) and clean history (no `.env`, no secrets: run `git log --stat` and grep for keys).
2. README in English with: problem, architecture diagram, choices and rejected alternatives, results, how to run.
3. If the project uses a model: evaluations (a scored test set and a results file), tracing (one trace per run), cost per run in the README.
4. Demo (GIF or video link, 1–2 minutes) in the README.
5. Data is synthetic or public only: run the `pre-publish-check` skill.
6. Success criteria in `docs/SCOPE.md` met, with the numbers in the README.

The LinkedIn post is part of "done" but does not live in this repo.
Finish with the list of missing items in the order they should be done.
