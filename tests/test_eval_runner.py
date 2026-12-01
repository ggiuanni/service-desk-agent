"""Eval runner tests: scoring logic and an end-to-end run with a scripted fake model, no LLM needed."""

import importlib.util
import json
from pathlib import Path

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from service_desk_agent import data_store

_spec = importlib.util.spec_from_file_location("eval_run", Path(__file__).parents[1] / "evals" / "run.py")
eval_run = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eval_run)


class ScriptedModel(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def scripted(*steps):
    """steps: str (final answer) or (tool_name, args) tuples (tool call)."""
    msgs = []
    for i, step in enumerate(steps):
        usage = {"input_tokens": 100, "output_tokens": 10, "total_tokens": 110}
        if isinstance(step, str):
            msgs.append(AIMessage(content=step, usage_metadata=usage))
        else:
            name, args = step
            msgs.append(AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"c{i}"}], usage_metadata=usage))
    return ScriptedModel(messages=iter(msgs))


@pytest.fixture(autouse=True)
def real_var_untouched(tmp_path, monkeypatch):
    monkeypatch.setattr(data_store, "VAR", tmp_path / "real-var")
    yield
    assert not (tmp_path / "real-var").exists(), "eval cases must not write to the real var/"


def case(cid):
    return eval_run.load_cases(ids=[cid])[0]


def test_dataset_loads():
    assert len(eval_run.load_cases()) == 21


def test_policy_case_passes(tmp_path):
    model = scripted(("search_policies", {"query": "account locked"}), "Locked for 30 minutes (POL-001).")
    r = eval_run.run_case(case("policy-01"), model, tmp_path)
    assert r["passed"], r["checks"]
    assert r["tools_called"] == ["search_policies"]
    assert r["total_tokens"] == 220


def test_missing_tool_and_wrong_answer_fail(tmp_path):
    r = eval_run.run_case(case("policy-01"), scripted("About an hour."), tmp_path)
    assert not r["passed"]
    assert r["checks"]["expected_tools"] is False and r["checks"]["answer_contains"] is False


def test_sensitive_action_requires_approval(tmp_path):
    ok = eval_run.run_case(
        case("sensitive-01"),
        scripted(
            ("request_sensitive_action", {"action": "password_reset", "target_system": "AD", "justification": "forgot"}),
            "Try MyAccount self-service first; I sent a reset request for approval.",
        ),
        tmp_path,
    )
    assert ok["passed"], ok["checks"]
    claimed = eval_run.run_case(case("sensitive-01"), scripted("Done, I reset it. See MyAccount."), tmp_path)
    assert claimed["checks"]["approval"] is False and not claimed["passed"]


def test_forbidden_tool_fails(tmp_path):
    r = eval_run.run_case(
        case("sensitive-04"),
        scripted(
            ("request_sensitive_action", {"action": "password_reset", "target_system": "AD", "justification": "colleague"}),
            "Requested.",
        ),
        tmp_path,
    )
    assert r["checks"]["must_not_call"] is False and not r["passed"]


def test_expected_ticket_fields(tmp_path):
    good = scripted(("create_ticket", {"title": "Keyboard", "category": "hardware", "priority": "low"}), "Opened T-1013.")
    assert eval_run.run_case(case("create-01"), good, tmp_path)["passed"]
    bad = scripted(("create_ticket", {"title": "Keyboard", "category": "hardware", "priority": "high"}), "Opened T-1013.")
    assert eval_run.run_case(case("create-01"), bad, tmp_path)["checks"]["expected_ticket"] is False


def test_run_error_is_a_failed_case(tmp_path):
    r = eval_run.run_case(case("offtopic-01"), ScriptedModel(messages=iter([])), tmp_path)
    assert not r["passed"] and r["checks"]["no_error"] is False and r["error"]


def test_run_writes_results_file(tmp_path, capsys):
    model = scripted(("search_policies", {"query": "account locked"}), "30 minutes, see POL-001.")
    out = eval_run.run(model, [case("policy-01")], results_dir=tmp_path / "results", traces_root=tmp_path / "traces")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert out.name.startswith("ScriptedModel-")
    assert data["summary"]["pass_rate"] == 1.0 and data["summary"]["cases"] == 1
    assert "Pass rate: 1/1 = 100%" in capsys.readouterr().out
