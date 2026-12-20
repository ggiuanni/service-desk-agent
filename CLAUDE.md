# Service Desk Agent

IT service desk agent for **Halden Systems**, a fictional company. Portfolio project whose point is to
show an AI agent built the way it runs in production: grounded answers, authorization in code,
human approval for sensitive actions, evaluations, tracing and cost per run.

## Source of truth
- What the agent does and does not do: `docs/SCOPE.md`
- What to do next, with acceptance criteria: `docs/PLAN.md` (first unchecked task = next task)
- The public measurement (question, protocol, results): `docs/MEASUREMENT.md`
- Where the last session stopped: latest entry in `docs/SESSIONS.md`

## How a session works
One session = one 2-hour block = one task = one PR.
1. **Start**: `/next-task` reads the latest entry in `docs/SESSIONS.md` and the next task with its
   context (Why, Read, Needs). Load only the files the task lists.
2. **Work**: a branch from `develop`, small steps, tests after each step. Stop at about 1 h 45.
3. **End**: `/end-session` ticks the plan, proposes the commit and PR, and writes the handoff in
   `docs/SESSIONS.md`. `/clear` before the next task.

## Skills
| Skill | When |
|---|---|
| `/next-task` | at the start of every session |
| `/end-session` | at the end of every session |
| `/run-evals` | to run the eval suite on one model |
| `/run-measurement` | when the plan reaches the measurement (B4), or to re-run it |
| `/done-check` | before calling the project done |
| `/pre-publish-check` | before every push that makes something public (repo, release, post) |

## Commands
```bash
uv sync                                   # install
uv run service-desk --user E003           # chat with the agent (needs Ollama + qwen3.5:9b)
uv run pytest -q                          # unit tests, no LLM needed
```

## Architecture
- `src/service_desk_agent/data_store.py`: JSON files in `data/` stand in for ITSM and directory APIs.
  Runtime writes go to `var/` (git-ignored). Policy search is a simple lexical retriever, on purpose.
- `src/service_desk_agent/tools.py`: tools are built per requester (`build_tools(user_id)`), so
  authorization lives in code, not in the prompt.
- `src/service_desk_agent/agent.py`: `create_agent` + system prompt. Model from `MODEL` env var.
- `evals/dataset.jsonl`: test cases (input, expected tools, approval required, answer must contain).

## Git workflow (git flow + gh)
- `main` = released code, `develop` = integration branch. Never commit directly to `main`.
- Work on a branch from `develop`: `git flow feature start <name>` (or `bugfix/`). Use Conventional
  Commits (`feat(scope): ...`, `fix(scope): ...`).
- Open a PR into `develop` with `gh pr create --base develop --fill`, not `git flow feature finish`,
  so every change goes through review. Merge with `gh pr merge --squash --delete-branch`.
- Releases: `git flow release start vX.Y.Z` → PR into `main` → tag `vX.Y.Z` → merge back to `develop`.
  Publish with `gh release create vX.Y.Z --generate-notes`.
- Hotfixes: `git flow hotfix start vX.Y.Z` from `main`, PR into `main`, then merge into `develop`.

## Rules
- **All data is synthetic.** Never add real people, companies, tickets or policies.
- **Sensitive actions are never executed** by the agent: they go through `request_sensitive_action`.
  Do not add a tool that resets a password or grants access directly.
- Authorization checks stay in `tools.py`. A new tool that reads data must filter by requester.
- Keep dependencies minimal; prefer the standard library. Ask before adding a dependency.
- Code, comments, commit messages and docs in English.
- After a change: `uv run pytest -q` must pass. Update `docs/PLAN.md` checkboxes when a task is done.
- Never commit `.env`, `var/` or `CLAUDE.local.md`. Never push without asking.
