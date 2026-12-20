---
name: end-session
description: Close a work session — tick the plan, propose the commit and PR, write the handoff in docs/SESSIONS.md with the hours, and say what to prepare for the next session. Use at the end of every 2-hour block, or when the user says "chiudiamo", "stop" or "end of session".
---

1. See what changed in this session (`git status`, `git diff --stat`) and run the test command from `CLAUDE.md`.
2. If the task's acceptance criteria hold, tick it in `docs/PLAN.md`. If not, leave it unticked and say in one line what is missing.
3. Add an entry at the top of `docs/SESSIONS.md`, in the format written there: date, block and task, hours (ask the user if unsure), Done, State, Next, Watch out. Under 8 lines.
4. Propose the commit (Conventional Commits, `docs/SESSIONS.md` included) and, if the task is done, the PR into `develop` with `gh pr create --base develop --fill`. Commit and push only if the user agrees.
5. Tell the user, in two lines: what to prepare before the next session (from the next task's **Needs**), and suggest `/clear` before starting it.
