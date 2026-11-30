# Service Desk Agent

> An IT service desk agent built with LangChain, designed the way it would run in production:
> grounded in policy, authorization enforced in code, human approval for sensitive actions,
> plus evaluations, tracing and cost per run.

All data is synthetic: **Halden Systems** is a fictional company.

## Status
Work in progress. Scope: [docs/SCOPE.md](docs/SCOPE.md).

- [x] Scope, synthetic data (employees, tickets, 7 IT policies), 21 eval cases
- [x] Agent with 6 tools, sensitive actions routed to a human approver
- [ ] Evaluations with scoring
- [ ] Tracing
- [ ] Cost per run (local model vs API model)
- [ ] Architecture diagram and demo

## Run it
Requires [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/) with `qwen3.5:9b` pulled.

```bash
cp .env.example .env
uv sync
uv run service-desk --user E003
```

## License
MIT
