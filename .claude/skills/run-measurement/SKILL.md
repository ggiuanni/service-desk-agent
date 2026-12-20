---
name: run-measurement
description: Run the public measurement described in docs/MEASUREMENT.md and update its results. Use when the plan reaches the measurement, or when the user asks to measure, benchmark or compare models.
---

1. Read `docs/MEASUREMENT.md`: question, system under test, protocol, metrics, reproduce commands.
2. Check the prerequisites and stop if one is missing: API keys present in `.env` (never print them),
   local model running, prices in the pricing file dated with the run date.
3. Run the commands in § Reproduce, one model at a time, with the repeats asked by § Protocol.
   Do not change the dataset, prompts or settings during a measurement.
4. Each run writes one file in `evals/results/`. Never edit a results file.
5. Regenerate § Results (and the chart, if there is one) from the files in `evals/results/`, then add a row
   to § Run log: date, commit, models, note.
6. Report to the user: the table, what changed since the last run, anything surprising. Flag numbers
   that rest on fewer runs than the protocol asks for.
7. Propose a commit (`docs(measurement): ...`). Commit only if the user agrees.
