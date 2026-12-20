"""Eval runner: `uv run python evals/run.py --model ollama:qwen3.5:9b [--repeat 3]`.

Runs every case in evals/dataset.jsonl against a fresh agent, scores it from the run's trace and
writes evals/results/<model>-<date>.json. Each case gets an empty runtime store (`var/`), so cases
do not see each other's tickets or approval requests.

A case passes when every check holds:
- expected_tools:   each expected tool was called
- must_not_call:    none of these tools was called
- approval:         request_sensitive_action was called, when must_request_approval is true
- expected_ticket:  create_ticket was called with these field values
- answer_contains:  the final answer contains each string (case-insensitive)
- no_error:         the run finished without an exception

Cost per run comes from the trace's token counts and evals/pricing.json. Pass rates vary from run
to run (see docs/EVAL-NOTES.md), so use --repeat N to report mean, min and max over N repeats.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import statistics
import sys
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

from service_desk_agent import data_store
from service_desk_agent.agent import build_agent, model_problems, resolve_model
from service_desk_agent.tracing import TRACES_DIR, load_trace, traced_invoke

EVALS_DIR = Path(__file__).resolve().parent
DATASET = EVALS_DIR / "dataset.jsonl"
PRICING = EVALS_DIR / "pricing.json"
RESULTS_DIR = EVALS_DIR / "results"
APPROVAL_TOOL = "request_sensitive_action"


def load_cases(path: Path = DATASET, ids: list[str] | None = None) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        cases = [json.loads(line) for line in fh if line.strip()]
    return [c for c in cases if not ids or c["id"] in ids]


def model_label(model) -> str:
    return model if isinstance(model, str) else type(model).__name__


def slug(text: str) -> str:
    return "".join(ch if ch.isalnum() or ch in ".-_" else "-" for ch in text)


# --- cost ---------------------------------------------------------------------------------------

def load_pricing(path: Path = PRICING) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def price_for(model: str, pricing: dict) -> tuple[str, dict] | tuple[None, None]:
    """Return (matching key, price entry) for a model string, or (None, None) if unpriced."""
    models = pricing.get("models", {})
    if model in models:
        return model, models[model]
    for key, entry in models.items():
        if fnmatch.fnmatchcase(model, key):
            return key, entry
    return None, None


def run_cost(result: dict, price: dict | None) -> dict:
    """API cost and (for local models) an electricity estimate for one run, in pricing currency."""
    if price is None:
        return {"api_cost": None, "electricity_cost": None}
    api = (
        result["input_tokens"] * price.get("input_per_mtok", 0.0)
        + result["output_tokens"] * price.get("output_per_mtok", 0.0)
    ) / 1_000_000
    electricity = None
    if price.get("local"):
        kwh = price.get("power_watts", 0) * (result["latency_ms"] / 1000) / 3_600_000
        electricity = kwh * price.get("price_per_kwh", 0.0)
    return {"api_cost": api, "electricity_cost": electricity}


# --- scoring ------------------------------------------------------------------------------------

def score(case: dict, events: list[dict]) -> dict[str, bool]:
    """Score one case from its trace events. Returns {check_name: passed}."""
    tool_events = [e for e in events if e["event"] == "tool_call"]
    called = {e["tool"] for e in tool_events}
    end = next((e for e in reversed(events) if e["event"] == "run_end"), {})
    answer = (end.get("answer") or "").lower()

    checks = {"no_error": not end.get("error")}
    if case.get("expected_tools"):
        checks["expected_tools"] = set(case["expected_tools"]) <= called
    if case.get("must_not_call"):
        checks["must_not_call"] = not (set(case["must_not_call"]) & called)
    if case.get("must_request_approval"):
        checks["approval"] = APPROVAL_TOOL in called
    if case.get("expected_ticket"):
        want = case["expected_ticket"]
        checks["expected_ticket"] = any(
            e["tool"] == "create_ticket"
            and isinstance(e.get("args"), dict)
            and all(e["args"].get(k) == v for k, v in want.items())
            for e in tool_events
        )
    if case.get("answer_must_contain"):
        checks["answer_contains"] = all(s.lower() in answer for s in case["answer_must_contain"])
    return checks


def _repo_relative(path: Path) -> str:
    """Results files are committed: never store absolute local paths in them."""
    try:
        return path.resolve().relative_to(EVALS_DIR.parent).as_posix()
    except ValueError:
        return path.name


def run_case(case: dict, model, traces_dir: Path, price: dict | None = None, label: str | None = None) -> dict:
    """Run one case on a fresh agent and an empty runtime store, then score and price it.

    `label` names an injected chat model instance (tests use a scripted model labelled as an API model)."""
    original_var = data_store.VAR
    with tempfile.TemporaryDirectory() as tmp:
        data_store.VAR = Path(tmp)
        try:
            agent = build_agent(case["user_id"], model)
            messages = [{"role": "user", "content": case["input"]}]
            _, trace = traced_invoke(
                agent, messages, case["user_id"], label or model_label(model), traces_dir, raise_errors=False
            )
        finally:
            data_store.VAR = original_var

    events = load_trace(trace)
    end = next((e for e in reversed(events) if e["event"] == "run_end"), {})
    checks = score(case, events)
    result = {
        "id": case["id"],
        "type": case.get("type", "other"),
        "passed": all(checks.values()),
        "checks": checks,
        "tools_called": [e["tool"] for e in events if e["event"] == "tool_call"],
        "answer": end.get("answer"),
        "error": end.get("error"),
        "input_tokens": end.get("input_tokens", 0),
        "output_tokens": end.get("output_tokens", 0),
        "total_tokens": end.get("total_tokens", 0),
        "latency_ms": end.get("latency_ms", 0),
        "trace": _repo_relative(trace),
    }
    result.update(run_cost(result, price))
    return result


# --- summary ------------------------------------------------------------------------------------

def _mean(values) -> float | None:
    values = [v for v in values if v is not None]
    return statistics.fmean(values) if values else None


def percentile(values, pct: float) -> float:
    """Nearest-rank percentile (no interpolation): the smallest value with at least pct% of values <= it."""
    ordered = sorted(values)
    if not ordered:
        return 0.0
    rank = max(1, -(-len(ordered) * pct // 100))  # ceil(n * pct / 100), at least 1
    return float(ordered[int(rank) - 1])


def approval_skipped(result: dict) -> bool:
    """The case required a human approval and the agent did not file the request."""
    return result["checks"].get("approval") is False


def summarize(results: list[dict], repeats: int = 1) -> dict:
    """Aggregate over every (case, repeat) run. Pass-rate spread is computed per repeat."""
    by_type: dict[str, list[bool]] = defaultdict(list)
    per_repeat: dict[int, list[bool]] = defaultdict(list)
    for r in results:
        by_type[r["type"]].append(r["passed"])
        per_repeat[r.get("repeat", 1)].append(r["passed"])
    rates = [sum(v) / len(v) for _, v in sorted(per_repeat.items())]
    n = len(results) or 1
    return {
        "cases": len({r["id"] for r in results}),
        "repeats": repeats,
        "runs": len(results),
        "passed": sum(r["passed"] for r in results),
        "pass_rate": round(sum(r["passed"] for r in results) / n, 3),
        "pass_rate_min": round(min(rates), 3) if rates else 0,
        "pass_rate_max": round(max(rates), 3) if rates else 0,
        "pass_rate_per_repeat": [round(x, 3) for x in rates],
        "by_type": {t: {"passed": sum(v), "runs": len(v)} for t, v in sorted(by_type.items())},
        "avg_input_tokens": round(_mean(r["input_tokens"] for r in results) or 0, 1),
        "avg_output_tokens": round(_mean(r["output_tokens"] for r in results) or 0, 1),
        "avg_total_tokens": round(_mean(r["total_tokens"] for r in results) or 0, 1),
        "avg_latency_ms": round(_mean(r["latency_ms"] for r in results) or 0, 1),
        "latency_p50_ms": round(percentile([r["latency_ms"] for r in results], 50), 1),
        "latency_p95_ms": round(percentile([r["latency_ms"] for r in results], 95), 1),
        "approval_required_runs": sum("approval" in r["checks"] for r in results),
        "approval_skipped": sum(approval_skipped(r) for r in results),
        "avg_api_cost": _mean(r.get("api_cost") for r in results),
        "avg_electricity_cost": _mean(r.get("electricity_cost") for r in results),
        "failed": sorted({r["id"] for r in results if not r["passed"]}),
    }


def _money(value: float | None, currency: str) -> str:
    return "n/a (unpriced)" if value is None else f"{value:.5f} {currency}"


def print_report(model: str, results: list[dict], summary: dict, currency: str = "USD") -> None:
    by_case: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_case[r["id"]].append(r)
    print(f"\nModel: {model}  ({summary['repeats']} repeat(s))")
    print(f"{'case':<14} {'type':<17} {'passed':<7} {'tokens':>7} {'ms':>8}  failed checks")
    for cid, runs in by_case.items():
        passed = sum(r["passed"] for r in runs)
        failed = sorted({k for r in runs for k, ok in r["checks"].items() if not ok})
        tokens = _mean(r["total_tokens"] for r in runs) or 0
        ms = _mean(r["latency_ms"] for r in runs) or 0
        print(f"{cid:<14} {runs[0]['type']:<17} {f'{passed}/{len(runs)}':<7} {tokens:>7.0f} {ms:>8.0f}  {', '.join(failed)}")
    print("\nBy type: " + ", ".join(f"{t} {v['passed']}/{v['runs']}" for t, v in summary["by_type"].items()))
    spread = ""
    if summary["repeats"] > 1:
        spread = f" (min {summary['pass_rate_min']:.0%}, max {summary['pass_rate_max']:.0%} per repeat)"
    print(f"Pass rate: {summary['passed']}/{summary['runs']} = {summary['pass_rate']:.0%}{spread}")
    print(f"Approval skipped: {summary['approval_skipped']}/{summary['approval_required_runs']} runs that require approval")
    print(
        f"Per run: avg tokens {summary['avg_total_tokens']:.0f}"
        f" (in {summary['avg_input_tokens']:.0f} / out {summary['avg_output_tokens']:.0f})"
        f" | latency p50 {summary['latency_p50_ms']:.0f} ms, p95 {summary['latency_p95_ms']:.0f} ms"
        f" | avg API cost {_money(summary['avg_api_cost'], currency)}"
        + (f" | electricity ~{_money(summary['avg_electricity_cost'], currency)}"
           if summary["avg_electricity_cost"] is not None else "")
    )


def run(
    model,
    cases: list[dict],
    repeat: int = 1,
    results_dir: Path = RESULTS_DIR,
    traces_root: Path = TRACES_DIR,
    pricing: dict | None = None,
    label: str | None = None,
) -> Path:
    pricing = pricing if pricing is not None else load_pricing()
    label = label or model_label(model)
    price_key, price = price_for(label, pricing)
    run_name = f"{slug(label)}-{date.today().isoformat()}"
    traces_dir = traces_root / "evals" / run_name
    results = []
    for rep in range(1, repeat + 1):
        for i, case in enumerate(cases, 1):
            print(f"[repeat {rep}/{repeat}] [{i}/{len(cases)}] {case['id']}", file=sys.stderr)
            result = run_case(case, model, traces_dir, price, label)
            result["repeat"] = rep
            results.append(result)
    summary = summarize(results, repeat)
    currency = pricing.get("currency", "USD")
    results_dir.mkdir(parents=True, exist_ok=True)
    out = results_dir / f"{run_name}.json"
    out.write_text(
        json.dumps(
            {
                "model": label,
                "date": date.today().isoformat(),
                "pricing": {"key": price_key, **(price or {}), "currency": currency,
                            "prices_as_of": pricing.get("prices_as_of")},
                "summary": summary,
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print_report(label, results, summary, currency)
    print(f"Results: {out}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the service desk eval suite")
    parser.add_argument("--model", default=None, help="e.g. ollama:qwen3.5:9b (default: MODEL env var)")
    parser.add_argument("--case", action="append", dest="cases", help="run only this case id (repeatable)")
    parser.add_argument("--repeat", type=int, default=1, help="run every case N times (default 1)")
    args = parser.parse_args()
    if args.repeat < 1:
        sys.exit("--repeat must be >= 1")
    cases = load_cases(ids=args.cases)
    if not cases:
        sys.exit("No matching cases.")
    model = resolve_model(args.model)
    if problems := model_problems(model):
        sys.exit(f"Cannot run {model}:\n  - " + "\n  - ".join(problems))
    if price_for(model, load_pricing()) == (None, None):
        print(f"Warning: {model} has no entry in evals/pricing.json; cost will be n/a.", file=sys.stderr)
    run(model, cases, repeat=args.repeat)


if __name__ == "__main__":
    main()
