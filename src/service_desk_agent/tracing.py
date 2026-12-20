"""JSONL tracing of agent runs, built on LangChain callbacks (no extra dependency).

One run = one `agent.invoke(...)` = one file in `traces/`. Each line is a JSON event:

- `run_start`  : run_id, user_id, model, input
- `model_call` : latency_ms, input/output/total tokens, tool calls requested, text output
- `tool_call`  : tool name, args, result (or error), latency_ms
- `run_end`    : total latency_ms, token totals, counts, final answer (or error)

Read traces with `load_trace(path)` or `python -m service_desk_agent.tracing traces/<file>.jsonl`.
"""

from __future__ import annotations

import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler

TRACES_DIR = Path(__file__).resolve().parents[2] / "traces"
MAX_TEXT = 4000


def _clip(value: Any) -> Any:
    text = value if isinstance(value, str) else str(value)
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + "...[truncated]"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class JsonlTracer(BaseCallbackHandler):
    """Collects events for one run and writes them to a JSONL file."""

    def __init__(self, user_id: str, model: str, traces_dir: Path | None = None):
        self.user_id = user_id
        self.model = model
        self.run_id = uuid.uuid4().hex[:12]
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
        self.path = (traces_dir or TRACES_DIR) / f"{stamp}-{user_id}-{self.run_id}.jsonl"
        self._starts: dict[UUID, float] = {}
        self._tool_info: dict[UUID, dict] = {}
        self._run_start = 0.0
        self._totals = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
        self._model_calls = 0
        self._tool_calls = 0
        self._fh = None

    # -- file handling -------------------------------------------------
    def _write(self, event: dict) -> None:
        event = {"ts": _now(), "run_id": self.run_id, **event}
        self._fh.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
        self._fh.flush()

    def start(self, user_input: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = self.path.open("w", encoding="utf-8")
        self._run_start = time.perf_counter()
        self._write({"event": "run_start", "user_id": self.user_id, "model": self.model, "input": _clip(user_input)})

    def end(self, answer: str | None = None, error: str | None = None) -> None:
        if self._fh is None:
            return
        self._write({
            "event": "run_end",
            "latency_ms": round((time.perf_counter() - self._run_start) * 1000, 1),
            **self._totals,
            "model_calls": self._model_calls,
            "tool_calls": self._tool_calls,
            "answer": _clip(answer) if answer is not None else None,
            "error": error,
        })
        self._fh.close()
        self._fh = None

    # -- model callbacks -----------------------------------------------
    def on_chat_model_start(self, serialized, messages, *, run_id: UUID, **kwargs) -> None:
        self._starts[run_id] = time.perf_counter()

    def on_llm_start(self, serialized, prompts, *, run_id: UUID, **kwargs) -> None:
        self._starts[run_id] = time.perf_counter()

    def on_llm_end(self, response, *, run_id: UUID, **kwargs) -> None:
        latency = (time.perf_counter() - self._starts.pop(run_id, time.perf_counter())) * 1000
        message = None
        if response.generations and response.generations[0]:
            message = getattr(response.generations[0][0], "message", None)
        usage = dict(getattr(message, "usage_metadata", None) or {})
        tokens = {k: int(usage.get(k, 0) or 0) for k in self._totals}
        for k, v in tokens.items():
            self._totals[k] += v
        self._model_calls += 1
        self._write({
            "event": "model_call",
            "latency_ms": round(latency, 1),
            **tokens,
            "tool_calls_requested": [
                {"name": tc.get("name"), "args": tc.get("args")} for tc in (getattr(message, "tool_calls", None) or [])
            ],
            "output": _clip(getattr(message, "content", "") or ""),
        })

    def on_llm_error(self, error, *, run_id: UUID, **kwargs) -> None:
        latency = (time.perf_counter() - self._starts.pop(run_id, time.perf_counter())) * 1000
        self._write({"event": "model_call", "latency_ms": round(latency, 1), "error": repr(error)})

    # -- tool callbacks ------------------------------------------------
    def on_tool_start(self, serialized, input_str, *, run_id: UUID, inputs=None, **kwargs) -> None:
        self._starts[run_id] = time.perf_counter()
        name = (serialized or {}).get("name") or kwargs.get("name")
        self._tool_info[run_id] = {"tool": name, "args": inputs if inputs is not None else input_str}

    def _tool_done(self, run_id: UUID, **fields) -> None:
        latency = (time.perf_counter() - self._starts.pop(run_id, time.perf_counter())) * 1000
        info = self._tool_info.pop(run_id, {"tool": None, "args": None})
        self._tool_calls += 1
        self._write({"event": "tool_call", **info, **fields, "latency_ms": round(latency, 1)})

    def on_tool_end(self, output, *, run_id: UUID, **kwargs) -> None:
        self._tool_done(run_id, result=_clip(getattr(output, "content", output)))

    def on_tool_error(self, error, *, run_id: UUID, **kwargs) -> None:
        self._tool_done(run_id, error=repr(error))


def traced_invoke(
    agent, messages: list, user_id: str, model: str, traces_dir: Path | None = None, raise_errors: bool = True
) -> tuple[dict | None, Path]:
    """Invoke the agent once and write one trace file. Returns (result, trace_path).

    With raise_errors=False a failed run returns (None, trace_path); the error is in the trace."""
    tracer = JsonlTracer(user_id, model, traces_dir)
    last = messages[-1] if messages else {}
    tracer.start(last.get("content", "") if isinstance(last, dict) else getattr(last, "content", ""))
    try:
        result = agent.invoke({"messages": messages}, config={"callbacks": [tracer]})
    except BaseException as exc:  # includes Ctrl+C: an interrupted run must still end its trace
        tracer.end(error=repr(exc))
        if raise_errors or not isinstance(exc, Exception):
            raise
        return None, tracer.path
    tracer.end(answer=result["messages"][-1].content)
    return result, tracer.path


def load_trace(path: str | Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def summarize(path: str | Path) -> dict:
    events = load_trace(path)
    end = next((e for e in reversed(events) if e["event"] == "run_end"), {})
    return {
        "file": str(path),
        "model": events[0].get("model") if events else None,
        "tools": [e["tool"] for e in events if e["event"] == "tool_call"],
        "model_calls": end.get("model_calls"),
        "total_tokens": end.get("total_tokens"),
        "latency_ms": end.get("latency_ms"),
    }


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(json.dumps(summarize(p), indent=2))
