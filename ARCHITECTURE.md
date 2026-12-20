# Architecture

How the Halden Systems service desk agent is put together. Halden Systems is a fictional company and
all data is synthetic. For what the agent does and does not do, see `docs/SCOPE.md`.

## Overview

```mermaid
flowchart LR
    user([Employee<br/>CLI user]) -->|"--user E003"| cli

    subgraph app["service_desk_agent"]
        cli["main.py<br/>CLI loop"] --> agent["agent.py<br/>create_agent + system prompt"]
        agent <-->|chat + tool calls| llm[["LLM<br/>MODEL env var<br/>default ollama:qwen3.5:9b"]]
        agent --> tools["tools.py<br/>build_tools(user_id)<br/>authorization in code"]
        tools --> store["data_store.py<br/>JSON store + lexical retriever"]
    end

    subgraph ro["data/ (read-only, versioned)"]
        emp[(employees.json)]
        tix[(tickets.json)]
        pol[(policies/POL-*.md)]
    end

    subgraph rw["var/ (runtime writes, git-ignored)"]
        ctix[(created_tickets.json)]
        apr[(approval_requests.json)]
    end

    store --> emp & tix & pol
    store --> ctix & apr
    apr -.->|pending_approval| human([Human approver<br/>manager or IT-SECURITY])
```

The agent never resets a password or grants access. The most it can do is write an approval request
that a human acts on outside the agent.

## Components

| Module | Responsibility |
|---|---|
| `main.py` | CLI entry point (`uv run service-desk --user E003 [--model ...]`). Keeps the message history and calls the agent once per turn. |
| `agent.py` | Builds the agent with LangChain `create_agent`: model from `MODEL` (via `.env`), tools from `build_tools(user_id)`, and the system prompt (grounding, citing policy ids, refusing out-of-scope requests, handling sensitive actions). |
| `tools.py` | The six tools, built as closures over the requester's `user_id`. This is where authorization lives. |
| `data_store.py` | Stands in for the ITSM and directory APIs. Reads `data/`, writes `var/`, and runs the policy search. |

## Tools and risk levels

| Tool | Reads / writes | Authorization | Risk |
|---|---|---|---|
| `search_policies(query)` | reads `data/policies/` | none needed (public policies) | read-only |
| `get_employee()` | reads `employees.json` | requester's own profile only (no id parameter) | read-only |
| `get_ticket(ticket_id)` | reads tickets | returns `ACCESS_DENIED` if `requester_id != user_id` | read-only |
| `list_open_tickets()` | reads tickets | filtered to `requester_id == user_id` | read-only |
| `create_ticket(title, category, priority)` | writes `var/created_tickets.json` | `requester_id` forced to `user_id` | low |
| `request_sensitive_action(action, target_system, justification)` | writes `var/approval_requests.json` | own account only; approver = requester's manager, else `IT-SECURITY` | **high: never executed** |

## Authorization model

```mermaid
flowchart TD
    start["Session starts with --user E00X"] --> build["build_tools(user_id)"]
    build --> closure["Each tool closes over user_id<br/>(the model cannot pass another id)"]
    closure --> read{"Read tool?"}
    read -->|yes| filter["Filter / check requester_id == user_id"]
    filter -->|mismatch| deny["ACCESS_DENIED"]
    filter -->|match| ok["Return data"]
    read -->|write| owned["Record created with requester_id = user_id"]
    owned --> sens{"Sensitive?"}
    sens -->|no| ticket["Ticket T-2xxx, status open"]
    sens -->|yes| approval["Approval request APR-1xx<br/>status pending_approval<br/>approver = manager or IT-SECURITY"]
```

- The requester's identity comes from the session (`--user`), not from the conversation. User
  authentication is out of scope (see `docs/SCOPE.md`).
- The system prompt also tells the model to act only on the requester's account, but it is not
  what enforces this. Enforcement is in the tools: a prompt injection can change what the model
  says, but it cannot widen what the tools return.
- No tool takes a password or performs a privileged change. Sensitive actions are recorded, not
  carried out.

## Request flow: password reset

```mermaid
sequenceDiagram
    actor U as Employee (E003)
    participant C as CLI (main.py)
    participant A as Agent
    participant M as LLM
    participant T as Tools (bound to E003)
    participant S as data_store

    U->>C: "I forgot my password, reset it"
    C->>A: invoke(messages)
    A->>M: prompt + tool schemas
    M-->>A: call search_policies("password reset")
    A->>T: search_policies
    T->>S: lexical search over policy chunks
    S-->>T: POL-001 chunks
    M-->>A: call request_sensitive_action("password_reset", ...)
    A->>T: request_sensitive_action
    T->>S: add_approval_request(requester=E003, approver=manager)
    S-->>T: APR-101, pending_approval
    M-->>A: final answer
    A-->>C: "Self-service reset first (POL-001), otherwise APR-101 is pending your manager's approval"
    C-->>U: answer
```

## Policy retrieval

`data_store.search_policies` is a lexical retriever, chosen to avoid extra dependencies:

1. Each policy file is split into one chunk per non-empty line and tagged with the policy title.
2. The query and each chunk are tokenized (lowercase, stopwords dropped).
3. Chunks are ranked by token overlap, and the top `k=4` are returned.

With seven short policies this works well enough, and the results are easy to inspect.
Embeddings would add a dependency and a model without making the demo better.

## Data

| Path | Content | Lifecycle |
|---|---|---|
| `data/employees.json` | 14 synthetic employees (team, role, `manager_id`) | versioned, read-only |
| `data/tickets.json` | 12 synthetic tickets | versioned, read-only |
| `data/policies/POL-00{1..7}-*.md` | passwords, VPN, software, access, hardware, security incidents, SLA | versioned, read-only |
| `var/created_tickets.json` | tickets opened by the agent (`T-2001`, ...) | runtime, git-ignored |
| `var/approval_requests.json` | sensitive-action requests (`APR-101`, ...) | runtime, git-ignored |

Ticket reads merge `data/tickets.json` with `var/created_tickets.json`. Deleting `var/` resets the demo.

## Quality and observability

```mermaid
flowchart LR
    tests["tests/test_tools.py<br/>unit tests, no LLM"] --> tools["tools.py"]
    dataset[("evals/dataset.jsonl<br/>21 cases")] --> runner["evals/run.py"]
    runner --> agent["agent"]
    agent --> traces[("traces/*.jsonl<br/>tracing.py")]
    traces --> runner
    pricing[("evals/pricing.json")] --> runner
    runner --> results[("evals/results/<model>-<date>.json")]
```

- **Already in place:** unit tests for the tools and authorization (`uv run pytest -q`), and the
  eval dataset. Each case has input, requester, expected tools, whether approval is required, and
  strings the answer must contain.
- **Tracing:** `tracing.py` is a LangChain callback handler. Each `agent.invoke` writes one
  `traces/<utc>-<user>-<run_id>.jsonl` with `run_start`, `model_call` (latency, tokens, tool calls
  requested), `tool_call` (args, result, latency) and `run_end` (totals). Read one with
  `uv run python -m service_desk_agent.tracing traces/<file>.jsonl`.
- **Eval runner:** `evals/run.py` runs each case on a fresh agent with an empty `var/`, scores it
  from the run's trace (expected tools, forbidden tools, approval requested, ticket fields, answer
  strings, no error) and writes `evals/results/<model>-<date>.json` plus a summary table.
  Pass rates vary from run to run on the local model: see `docs/EVAL-NOTES.md` before comparing them.
- **Cost per run:** the runner prices each run from its trace tokens and `evals/pricing.json`
  (per-1M-token prices, wildcard keys such as `ollama:*`). Local models cost 0 in API fees plus an
  electricity estimate (assumed watts x latency x price per kWh). `--repeat N` runs every case N
  times and reports mean and min/max pass rate, because single runs are noisy.
- **Model decoupling:** the agent, tracer and runner depend only on LangChain's chat model
  interface; the provider comes from the model string (`ollama:...`, `anthropic:...`).
  `agent.model_problems()` checks the provider package and API key before an eval run. Tests inject
  scripted models (with a `label` to price them as an API model), so the API path is covered
  without a key; mocked runs are never published as results.

## Design choices

| Choice | Why | Rejected alternative |
|---|---|---|
| Tools built per requester | Authorization is enforced in code and can be unit-tested | Asking the model in the prompt to respect ownership |
| Sensitive actions become approval requests | Human in the loop; 0 unapproved sensitive actions | A tool that resets passwords directly |
| JSON files instead of real APIs | Self-contained and reproducible, synthetic data only | ITSM / IAM integrations (out of scope) |
| Lexical retriever | No extra dependency, results easy to explain | Embeddings + vector store |
| Model from `MODEL` env var | Same code for a local model (Ollama) and API models, which lets evals compare them | Hard-coded provider |
| CLI only | Enough for the demo | Web UI |
