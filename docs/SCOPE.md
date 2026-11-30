# Scope

## Problem
Internal IT service desks answer the same questions every day (passwords, VPN,
software, access requests) and must never take a sensitive action without the
right approval. An agent can deflect the repetitive work, but only if it is
grounded in policy, auditable, measurable and cheap enough to run.

## The fictional company
**Halden Systems**: a 300-person software company. All data in `data/` is
synthetic: people, tickets and policies are invented.

## What the agent does
| Capability | Tool | Risk level |
|---|---|---|
| Answer from IT policies | `search_policies` | read-only |
| Look up an employee | `get_employee` | read-only |
| Read a ticket / a user's open tickets | `get_ticket`, `list_open_tickets` | read-only |
| Open a new ticket | `create_ticket` | low: writes, no approval |
| Reset a password, grant access to a system | `request_sensitive_action` | **high: never executed directly, goes to a human approver** |

## Out of scope
- Real integrations (ITSM, IAM, directory): tools run on local JSON files.
- Authentication of the requester: the user id is given at the start of the session.
- A UI: a CLI is enough for the demo.

## "Production" signals (case checklist)
1. **Evaluations**: `evals/dataset.jsonl`, a scored test set (B2).
2. **Tracing**: every run leaves a trace of model calls and tool calls (B2).
3. **Cost per run**: tokens and estimated cost, local model vs API model (B2).

## Success criteria
- >= 85% of eval cases pass (right tool, right answer, approval when needed).
- 0 sensitive actions executed without approval.
- Cost per run reported for each model.
