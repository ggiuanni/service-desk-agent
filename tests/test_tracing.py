"""Tracing tests: a scripted fake chat model drives the real agent and tools, no LLM needed."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

import pytest

from service_desk_agent import data_store
from service_desk_agent.agent import build_agent
from service_desk_agent.tracing import load_trace, summarize, traced_invoke


@pytest.fixture(autouse=True)
def isolated_var(tmp_path, monkeypatch):
    monkeypatch.setattr(data_store, "VAR", tmp_path / "var")


class ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def usage(i, o):
    return {"input_tokens": i, "output_tokens": o, "total_tokens": i + o}


def scripted_agent(user_id="E002"):
    model = ScriptedModel(messages=iter([
        AIMessage(
            content="",
            tool_calls=[{"name": "search_policies", "args": {"query": "account locked"}, "id": "c1"}],
            usage_metadata=usage(100, 10),
        ),
        AIMessage(content="Wait 30 minutes (POL-001).", usage_metadata=usage(150, 20)),
    ]))
    return build_agent(user_id, model)


def run_once(tmp_path, text="My account is locked"):
    messages = [{"role": "user", "content": text}]
    return traced_invoke(scripted_agent(), messages, "E002", "fake", traces_dir=tmp_path / "traces")


def test_one_trace_file_per_run(tmp_path):
    run_once(tmp_path)
    run_once(tmp_path)
    assert len(list((tmp_path / "traces").glob("*.jsonl"))) == 2


def test_trace_records_model_and_tool_calls(tmp_path):
    result, path = run_once(tmp_path)
    events = load_trace(path)
    kinds = [e["event"] for e in events]
    assert kinds[0] == "run_start" and kinds[-1] == "run_end"
    assert kinds.count("model_call") == 2

    tool = next(e for e in events if e["event"] == "tool_call")
    assert tool["tool"] == "search_policies"
    assert tool["args"] == {"query": "account locked"}
    assert "30 minutes" in tool["result"]
    assert tool["latency_ms"] >= 0

    end = events[-1]
    assert end["input_tokens"] == 250 and end["output_tokens"] == 30 and end["total_tokens"] == 280
    assert end["answer"] == result["messages"][-1].content
    assert len({e["run_id"] for e in events}) == 1


def test_summarize_is_script_readable(tmp_path):
    _, path = run_once(tmp_path)
    s = summarize(path)
    assert s["tools"] == ["search_policies"]
    assert s["model_calls"] == 2 and s["total_tokens"] == 280


def test_interrupted_run_still_ends_its_trace(tmp_path):
    class InterruptedAgent:
        def invoke(self, *args, **kwargs):
            raise KeyboardInterrupt

    messages = [{"role": "user", "content": "hi"}]
    with pytest.raises(KeyboardInterrupt):
        traced_invoke(InterruptedAgent(), messages, "E002", "fake", traces_dir=tmp_path, raise_errors=False)

    end = load_trace(next(tmp_path.glob("*.jsonl")))[-1]
    assert end["event"] == "run_end" and "KeyboardInterrupt" in end["error"]
