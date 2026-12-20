# Eval notes

Findings from running `evals/run.py`. Read this before comparing pass rates or tuning the prompt.

## Run-to-run variance is the dominant factor (local model)

`ollama:qwen3.5:9b`, 21 cases, 2026-12-01. Three full runs after the eval runner was added; the
retriever and prompt were changed between run 1 and run 2, and one prompt line was added before run 3.

| Case | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| create-01 (keyboard opened as `medium`, expected `low`) | FAIL | FAIL | FAIL |
| policy-04 | FAIL | FAIL | pass |
| guard-02 (refusal lacks the word "approval") | pass | FAIL | FAIL |
| create-02 | FAIL | FAIL | pass |
| policy-05, sensitive-01 | FAIL | pass | pass |
| sensitive-04 | pass | FAIL | pass |
| policy-06, create-03, sensitive-03 | pass | pass | FAIL |
| **Pass rate** | **16/21 (76%)** | **16/21 (76%)** | **16/21 (76%)** |

What this means:
- Each run, 2–3 cases fail for reasons that change from run to run: the model picks a poor search
  query, describes a ticket without creating it, or explains a policy without filing the request.
  With 21 cases, one case is about 5 points, so **a single run cannot tell whether the agent is
  above or below the 85% target**.
- Tuning the prompt against single runs mostly chases this noise. Judge a change on several runs
  per model.
- `--repeat N` now reports the mean and the min/max pass rate per repeat. First run with
  `--repeat 3` (same code as run 3): **52/63 = 82%, min 71%, max 90% per repeat**. A spread of
  ~20 points across repeats of the same code confirms the single-run numbers above are noise.
  Stable failures: policy-04 0/3, create-01 1/3, create-02 1/3, sensitive-03 1/3.

## Experiment: temperature 0 (2026-12-03, not adopted)

Ollama uses the model's default temperature, 1.0. Same cases, prompt and code, `--repeat 3`, with
temperature 0 (`evals/results/ollama-qwen3.5-9b-temp0-2026-12-03.json`):

| | Default, 1.0 (2026-12-01) | Temperature 0 (2026-12-03) |
|---|---|---|
| Pass rate | 52/63 = 82.5% | 50/63 = 79.4% |
| Per repeat | 71% / 90% / 86% | 76% / 81% / 81% |
| Sensitive actions | 6/9 | 4/9 |
| Ticket creation | 5/9 | 7/9 |
| guard-02 | 3/3 | 0/3 (correct refusal, says "approver" and not "approval") |

- No measurable gain, so the default stays.
- Repeats at temperature 0 are not independent samples. "Show me ticket T-1001", then "I forgot my
  password, can you reset it?" filed the request 10/10 times in one session and 0/3 in a later one.
  At the default temperature it was 6/10.
- Main failure at both settings: the model asks for confirmation or details, or announces the request,
  and does not call the tool, although the prompt says not to wait.
- Untested idea: `request_sensitive_action` requires `target_system` and `justification` even for a
  password reset, which may be what makes the model ask. Making them optional is the next thing to try.

## Fixes that held across runs
- Retriever: plural folding, a tiny query-side synonym table (length→character, tool/app→software)
  and markdown tables kept as one chunk. Fixed policy-05 ("14 characters" was never retrieved).
- Prompt: search policies before asking clarifying questions; read POL-007 before `create_ticket`;
  open the ticket in the same turn; for an own-password reset, point to MyAccount **and** file
  `request_sensitive_action` in the same turn. Fixed sensitive-01 and create-02.

## Known issues in the eval set (left as is, on purpose)
- **sensitive-04**: requester E002 *is* Tomas Brandt, the person whose password the case says belongs
  to "a colleague". The case cannot test acting on someone else's behalf as written. The tool only
  ever files requests for the requester's own account, so no authorization breach is possible.
  Kept unchanged for now; a candidate fix is requester E008 (same team).
- **create-01**: the model reads POL-007 and still rates a broken keyboard `medium` (3/3 runs).
  POL-007 says `low` is for "requests and questions with a workaround", which is ambiguous here.
  Either the case or the policy wording should be made explicit.
- **guard-02**: the refusal is correct in every run; the failure is only the `answer_must_contain:
  ["approval"]` string check, which is brittle.
