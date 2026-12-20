---
name: next-task
description: Start a work session — read the last handoff, load the next task's context and carry the task out. Use when the user says "next", "continue", "what's next" or starts a work block.
---

1. Read the latest entry in `docs/SESSIONS.md`, then `docs/PLAN.md`. The next task is the first unchecked box; in a new repo that is B0 (bootstrap).
2. Load the task's context: the files in its **Read** line, and others only when the work needs them. Check its **Needs**: if something the owner must provide or approve is missing, list it with the exact commands and stop.
3. State in three lines: the task and why it matters, its acceptance criteria, how you will check them.
4. Work on a branch from `develop` (`feature/<task>` or `fix/<task>`), in small steps, and run the test command from `CLAUDE.md` after each step. Use plan mode first if the task touches more than three files or needs a design choice.
5. Stop at about 1 h 45 of work even if the task is not done, and close with `/end-session`.

One task per session. Never start a task from a later block while an earlier one is unchecked, unless the user asks.
