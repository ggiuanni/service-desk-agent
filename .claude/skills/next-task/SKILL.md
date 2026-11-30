---
name: next-task
description: Pick up the next task of the plan and carry it out. Use when the user says "next", "continue", "what's next" or starts a work block.
---

1. Read `docs/PLAN.md`. The next task is the first unchecked box.
2. Read `docs/SCOPE.md` and the files the task touches.
3. State in two lines: the task, its acceptance criteria, and how you will check them.
4. If the task needs the user (running Ollama, GitHub, recording a demo), give exact commands and stop.
5. Otherwise implement it in small steps. Run `uv run pytest -q` after each step.
6. When the acceptance criteria hold: tick the box in `docs/PLAN.md`, then propose a commit message
   (conventional style, English). Commit only if the user agrees.
7. End with: what changed, what is next, and an estimate of whether it fits the rest of the 2-hour block.

Never start a task from a later block while an earlier one is unchecked, unless the user asks.
