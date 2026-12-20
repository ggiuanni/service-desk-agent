---
name: done-check
description: Check whether the portfolio project is done against its checklist. Use before announcing, publishing or closing the project.
---

Check each item by looking at the repo, not by assumption. Report a table: item, status
(done / missing / partial), evidence (file or command).

1. License (`LICENSE`) and a clean history: no `.env`, no secrets (`git log --stat`, grep for keys).
2. README in English: problem, architecture diagram, results, choices and rejected alternatives, limits, how to run.
3. Production signals, if a model is involved: evaluations (scored test set and results), tracing, cost per run.
4. Public measurement: `docs/MEASUREMENT.md` complete (question, protocol, results, threats to
   validity, reproduce), and every number in the README traces to a file in `evals/results/`.
5. Upstream contribution, if the project builds on an open-source project: link in the README.
6. Demo (GIF or video, 1–2 minutes) linked in the README.
7. Data is synthetic or public only: run the `pre-publish-check` skill.
8. Success criteria in `docs/SCOPE.md` met, with the numbers in the README.
9. No gaps left: `grep -rn "TODO(" README.md docs/` and `grep -rnF '{''{' README.md docs/` print nothing.
10. CI green on `develop`; release tagged.

The LinkedIn post is part of "done" but does not live in this repo.
Finish with the missing items, in the order they should be done.
