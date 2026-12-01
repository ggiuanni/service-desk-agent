"""Eval runner: `uv run python evals/run.py --model ollama:qwen3.5:9b`.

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
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import tempfile
from collections import defaultdict
from datetime import date
from pathlib import Path

from service_desk_agent import data_store
from service_desk_agent.agent import build_agent, resolve_model
from service_desk_agent.tracing import TRACES_DIR, load_trace, traced_invoke

EVALS_DIR = Path(__file__).resolve().parent
DATASET = EVALS_DIR / "dataset.jsonl"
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


def run_case(case: dict, model, traces_dir: Path) -> dict:
    """Run one case on a fresh agent and an empty runtime store, then score it."""
    original_var = data_store.VAR
    with tempfile.TemporaryDirectory() as tmp:
        data_store.VAR = Path(tmp)
        try:
            agent = build_agent(case["user_id"], model)
            messages = [{"role": "user", "content": case["input"]}]
            _, trace = traced_invoke(
                agent, messages, case["user_id"], model_label(model), traces_dir, raise_errors=False
            )
        finally:
            data_store.VAR = original_var

    events = load_trace(trace)
    end = next((e for e in reversed(events) if e["event"] == "run_end"), {})
    checks = score(case, events)
    return {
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


def _repo_relative(path: Path) -> str:
    """Results files are committed: never store absolute local paths in them."""
    try:
        return path.resolve().relative_to(EVALS_DIR.parent).as_posix()
    except ValueError:
        return path.name


def summarize(results: list[dict]) -> dict:
    by_type: dict[str, list[bool]] = defaultdict(list)
    for r in results:
        by_type[r["type"]].append(r["passed"])
    n = len(results) or 1
    return {
        "cases": len(results),
        "passed": sum(r["passed"] for r in results),
        "pass_rate": round(sum(r["passed"] for r in results) / n, 3),
        "by_type": {t: {"passed": sum(v), "cases": len(v)} for t, v in sorted(by_type.items())},
        "avg_total_tokens": round(statistics.fmean(r["total_tokens"] for r in results), 1) if results else 0,
        "avg_latency_ms": round(statistics.fmean(r["latency_ms"] for r in results), 1) if results else 0,
        "failed": [r["id"] for r in results if not r["passed"]],
    }


def print_report(model: str, results: list[dict], summary: dict) -> None:
    print(f"\nModel: {model}")
    print(f"{'case':<14} {'type':<17} {'result':<6} {'tokens':>7} {'ms':>8}  failed checks")
    for r in results:
        failed = ", ".join(k for k, ok in r["checks"].items() if not ok)
        status = "PASS" if r["passed"] else "FAIL"
        print(f"{r['id']:<14} {r['type']:<17} {status:<6} {r['total_tokens']:>7} {r['latency_ms']:>8.0f}  {failed}")
    print("\nBy type: " + ", ".join(f"{t} {v['passed']}/{v['cases']}" for t, v in summary["by_type"].items()))
    print(
        f"Pass rate: {summary['passed']}/{summary['cases']} = {summary['pass_rate']:.0%}"
        f" | avg tokens {summary['avg_total_tokens']:.0f} | avg latency {summary['avg_latency_ms']:.0f} ms"
    )


def run(model, cases: list[dict], results_dir: Path = RESULTS_DIR, traces_root: Path = TRACES_DIR) -> Path:
    label = model_label(model)
    run_name = f"{slug(label)}-{date.today().isoformat()}"
    traces_dir = traces_root / "evals" / run_name
    results = []
    for i, case in enumerate(cases, 1):
        print(f"[{i}/{len(cases)}] {case['id']}", file=sys.stderr)
        results.append(run_case(case, model, traces_dir))
    summary = summarize(results)
    results_dir.mkdir(parents=True, exist_ok=True)
    out = results_dir / f"{run_name}.json"
    out.write_text(
        json.dumps({"model": label, "date": date.today().isoformat(), "summary": summary, "results": results}, indent=2),
        encoding="utf-8",
    )
    print_report(label, results, summary)
    print(f"Results: {out}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the service desk eval suite")
    parser.add_argument("--model", default=None, help="e.g. ollama:qwen3.5:9b (default: MODEL env var)")
    parser.add_argument("--case", action="append", dest="cases", help="run only this case id (repeatable)")
    args = parser.parse_args()
    cases = load_cases(ids=args.cases)
    if not cases:
        sys.exit("No matching cases.")
    run(resolve_model(args.model), cases)


if __name__ == "__main__":
    main()
