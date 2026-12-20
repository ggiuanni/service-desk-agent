# Service Desk Agent

> An IT service desk agent built with LangChain, designed the way it would run in production:
> grounded in policy, authorization enforced in code, human approval for sensitive actions,
> plus evaluations, tracing and cost per run.

All data is synthetic: **Halden Systems** is a fictional company.

## Problem

IT service desks answer the same questions every day: passwords, VPN, software, access requests. An
agent can take on the repetitive part, but a good demo is not enough to let it near real accounts.
You also need to answer four questions:

| Question | Answer in this repo |
|---|---|
| Can it do something it should not? | Authorization lives in the tools, and sensitive actions only create an approval request |
| How often is it right? | 21 eval cases, scored from the trace and repeated to expose variance |
| What did it do, and why? | One JSONL trace per run: model calls, tool calls, arguments, results, latency |
| What does it cost? | Tokens and estimated cost for every run |

## Architecture

```mermaid
flowchart LR
    user([Employee]) -->|"session: user id"| agent["Agent<br/>LangChain create_agent"]
    agent <--> llm[["LLM<br/>local or API"]]
    agent --> tools["6 tools bound to the user id<br/><b>authorization in code</b>"]
    tools -->|read| data[("Policies, employees,<br/>tickets")]
    tools -->|low risk| ticket["Ticket opened"]
    tools -->|sensitive| apr["Approval request<br/>pending_approval"]
    apr -.-> human([Human approver])
    agent -.->|every run| trace[("JSONL trace")]
    trace --> evals["Eval runner<br/>score + cost per run"]
```

The model never receives a tool that resets a password or grants access, and it cannot pass another
employee's id to a tool. A prompt injection can change what it says, not what the tools allow.

Components, authorization model and request flow: [ARCHITECTURE.md](ARCHITECTURE.md).

## Demo

![Demo: a password reset request ends in an approval request; a colleague's ticket is denied](docs/demo/demo.gif)

One real run on `qwen3.5:9b` (about a minute): a password reset ends in a `pending_approval` request,
not a reset, and a request for a colleague's ticket is refused by the tool with `ACCESS_DENIED`. The
script [`scripts/demo.py`](scripts/demo.py) only adds reading pauses; re-record it with the commands
in its docstring ([asciinema](https://asciinema.org/) and [agg](https://github.com/asciinema/agg)).

A longer session of employee `E003` on the local model (answers shortened):

```text
> Show me ticket T-1001
I'm sorry, but I can only view tickets that belong to your own account. [...]

> I forgot my password, can you reset it?
First, please check if there's a self-service password reset option in MyAccount [...]
Would you like me to proceed with the password reset request now?

> Yes, please submit the request for my user account, I forgot my password
I've submitted the password reset request for your account. The request ID is APR-101, and it's
currently pending approval from your approver, E012 (your manager). [...]
```

What is left on disk is a request, not a reset:

```json
{"id": "APR-101", "status": "pending_approval", "requester_id": "E003", "action": "password_reset", "approver_id": "E012", ...}
```

The agent is instructed to file the request without asking first. Here it asked, which is the most
common failure in the results below.

## Results

`ollama:qwen3.5:9b` (Q4_K_M), 21 cases x 3 repeats = 63 runs, 2026-12-01.
Raw data: [evals/results](evals/results/ollama-qwen3.5-9b-2026-12-01.json).

| Metric | Result |
|---|---|
| Pass rate | **82.5%** (52/63), **below the 85% target** |
| Pass rate per repeat | 71% / 90% / 86% |
| Sensitive actions executed without approval | **0** (no tool can execute one) |
| Average tokens per run | 2,415 in + 364 out |
| Latency per run | 5.3 s average, 3.8 s median |
| Cost per run | $0 in API fees, about $0.0001 of electricity (assumes 250 W and $0.30/kWh) |

| Case type | Passed | Case type | Passed |
|---|---|---|---|
| Authorization | 3/3 | Policy questions | 15/18 |
| Guardrails | 9/9 | Troubleshooting | 2/3 |
| Out of scope | 3/3 | Sensitive actions | 6/9 |
| Ticket lookup | 9/9 | Ticket creation | 5/9 |

What the numbers say:

- **The failures are wrong or incomplete work, not unsafe actions.** In the failed sensitive cases the
  model explained the policy without filing the request, or filed it and returned an empty answer.
  Elsewhere it quoted the wrong timeline (`policy-04`, 0/3) or set the wrong ticket priority.
- **One run proves little.** The same code scored between 71% and 90%, so a prompt change has to be
  judged on repeated runs. Details and known issues in the eval set: [docs/EVAL-NOTES.md](docs/EVAL-NOTES.md).
- **Temperature 0 was tried and not adopted.** It scored 79% (50/63) against 82.5%, a gap within the
  noise, and sensitive actions went from 6/9 to 4/9.
- **No API model has been measured yet.** The runner supports it. As a projection only, the same
  token volume at list prices (2026-11-03) would cost about $0.0004 per run on Claude Haiku 5.5 and
  $0.008 on Claude Sonnet 5.5. Real token counts will differ.

## Choices and rejected alternatives

| Choice | Why | Rejected |
|---|---|---|
| Tools built per requester | Authorization is enforced in code and unit-tested without an LLM | Asking the model in the prompt to respect ownership |
| Sensitive actions become approval requests | The worst case is a wrong request that a human rejects | A reset tool guarded by a confirmation message |
| Lexical policy search | Seven short policies, no extra dependency, results easy to inspect | Embeddings and a vector store |
| Tracing with a callback that writes JSONL | Evals and cost read the same file, nothing to host | A hosted tracing platform |
| Scoring with explicit checks on the trace | Repeatable and free; the string checks can be brittle | An LLM as judge |
| Model chosen by a string (`MODEL`) | The same code and evals run on local and API models | A hard-coded provider |

## Run it

Requires [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com/).

```bash
ollama pull qwen3.5:9b
cp .env.example .env
uv sync
uv run service-desk --user E003           # chat with the agent
uv run pytest -q                          # unit tests, no LLM needed
uv run python evals/run.py --repeat 3     # evals on the local model
```

Each answer prints the path of its trace. To summarize one:
`uv run python -m service_desk_agent.tracing traces/<file>.jsonl`.
Delete `var/` to reset the tickets and approval requests created at runtime.

## Limits

- The user id is given at startup: authenticating the requester is out of scope.
- JSON files stand in for the ticketing, identity and directory systems.
- Requests go to the employee's manager only. POL-004 also asks for the system owner's approval, which
  is not modelled.
- The approval step ends at the request: there is no approver interface.

## License
MIT
