# Service Desk Agent

IT service desk agent for **Halden Systems**, a fictional company. Portfolio project whose point is to
show an AI agent built the way it runs in production: grounded answers, authorization in code,
human approval for sensitive actions, evaluations, tracing and cost per run.

## Source of truth
- What the agent does and does not do: `docs/SCOPE.md`
- What to do next, with acceptance criteria: `docs/PLAN.md` (first unchecked task = next task)
- Run `/next-task` to pick up work, `/case-checklist` before calling the case done.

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

## Rules
- **All data is synthetic.** Never add real people, companies, tickets or policies.
- **Sensitive actions are never executed** by the agent: they go through `request_sensitive_action`.
  Do not add a tool that resets a password or grants access directly.
- Authorization checks stay in `tools.py`. A new tool that reads data must filter by requester.
- Keep dependencies minimal; prefer the standard library. Ask before adding a dependency.
- Code, comments, commit messages and docs in English.
- After a change: `uv run pytest -q` must pass. Update `docs/PLAN.md` checkboxes when a task is done.
- Never commit `.env`, `var/` or `CLAUDE.local.md`. Never push without asking.
