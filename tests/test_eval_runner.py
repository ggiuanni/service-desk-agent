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


# --- cost and repeats ---------------------------------------------------------------------------

def test_pricing_matches_exact_and_wildcard():
    pricing = eval_run.load_pricing()
    key, price = eval_run.price_for("ollama:qwen3.5:9b", pricing)
    assert key == "ollama:*" and price["local"]
    key, price = eval_run.price_for("anthropic:claude-sonnet-5-5", pricing)
    assert price["input_per_mtok"] == 2.0 and price["output_per_mtok"] == 10.0
    assert eval_run.price_for("someprovider:unknown", pricing) == (None, None)


def test_run_cost_api_and_electricity():
    r = {"input_tokens": 1_000_000, "output_tokens": 100_000, "latency_ms": 3_600_000}
    api = eval_run.run_cost(r, {"input_per_mtok": 2.0, "output_per_mtok": 10.0})
    assert api["api_cost"] == 3.0 and api["electricity_cost"] is None
    local = eval_run.run_cost(r, {"local": True, "power_watts": 250, "price_per_kwh": 0.30})
    assert local["api_cost"] == 0.0 and abs(local["electricity_cost"] - 0.075) < 1e-9  # 0.25 kWh
    assert eval_run.run_cost(r, None) == {"api_cost": None, "electricity_cost": None}


def test_repeat_reports_spread_and_cost(tmp_path, capsys):
    # one scripted model shared by both repeats: repeat 1 passes, repeat 2 fails (no tool call, wrong answer)
    model = scripted(
        ("search_policies", {"query": "account locked"}), "30 minutes, see POL-001.",
        "About an hour.",
    )
    pricing = {"currency": "USD", "models": {"ScriptedModel": {"input_per_mtok": 2.0, "output_per_mtok": 10.0}}}
    out = eval_run.run(model, [case("policy-01")], repeat=2, results_dir=tmp_path / "r",
                       traces_root=tmp_path / "t", pricing=pricing)
    s = json.loads(out.read_text(encoding="utf-8"))["summary"]
    assert s["runs"] == 2 and s["cases"] == 1 and s["repeats"] == 2
    assert s["pass_rate"] == 0.5 and s["pass_rate_min"] == 0.0 and s["pass_rate_max"] == 1.0
    # run 1: 2 model calls x (100 in, 10 out); run 2: 1 call -> avg 150 in, 15 out
    assert s["avg_input_tokens"] == 150 and s["avg_output_tokens"] == 15
    assert abs(s["avg_api_cost"] - (150 * 2.0 + 15 * 10.0) / 1e6) < 1e-12
    printed = capsys.readouterr().out
    assert "min 0%, max 100%" in printed and "avg API cost 0.00045 USD" in printed


def test_latency_percentiles_nearest_rank():
    values = list(range(1, 21))  # 1..20
    assert eval_run.percentile(values, 50) == 10.0
    assert eval_run.percentile(values, 95) == 19.0
    assert eval_run.percentile([7], 95) == 7.0
    assert eval_run.percentile([], 50) == 0.0


def _result(cid, passed, checks, latency):
    return {"id": cid, "type": "t", "passed": passed, "checks": checks, "latency_ms": latency,
            "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}


def test_summary_counts_approval_skipped_and_latency():
    results = [
        _result("a", True, {"no_error": True, "approval": True}, 100),
        _result("b", False, {"no_error": True, "approval": False}, 300),
        _result("c", False, {"no_error": True, "answer_contains": False}, 200),  # no approval required
    ]
    s = eval_run.summarize(results)
    assert s["approval_required_runs"] == 2 and s["approval_skipped"] == 1
    assert s["latency_p50_ms"] == 200 and s["latency_p95_ms"] == 300


def test_report_prints_approval_skipped_and_percentiles(tmp_path, capsys):
    model = scripted("I reset it for you.")  # no approval request filed
    eval_run.run(model, [case("sensitive-01")], results_dir=tmp_path / "r", traces_root=tmp_path / "t",
                 pricing={"models": {}})
    printed = capsys.readouterr().out
    assert "Approval skipped: 1/1" in printed and "latency p50" in printed and "p95" in printed


# --- API model path, mocked: no API key or provider package needed ------------------------------

def anthropic_usage(i, o, cache_read=0):
    # shape LangChain's Anthropic integration reports: totals plus input token details
    return {"input_tokens": i, "output_tokens": o, "total_tokens": i + o,
            "input_token_details": {"cache_read": cache_read, "cache_creation": 0}}


def test_mocked_api_model_end_to_end_uses_its_price(tmp_path, capsys):
    model = ScriptedModel(messages=iter([
        AIMessage(content="", tool_calls=[{"name": "search_policies", "args": {"query": "account locked"}, "id": "c1"}],
                  usage_metadata=anthropic_usage(3000, 80)),
        AIMessage(content="Locked for 30 minutes (POL-001).", usage_metadata=anthropic_usage(3400, 40)),
    ]))
    out = eval_run.run(model, [case("policy-01")], results_dir=tmp_path / "r", traces_root=tmp_path / "t",
                       label="anthropic:claude-sonnet-5-5")  # real evals/pricing.json
    data = json.loads(out.read_text(encoding="utf-8"))
    assert out.name.startswith("anthropic-claude-sonnet-5-5-")
    assert data["model"] == "anthropic:claude-sonnet-5-5"
    assert data["pricing"]["key"] == "anthropic:claude-sonnet-5-5"
    r = data["results"][0]
    assert r["passed"] and r["input_tokens"] == 6400 and r["output_tokens"] == 120
    expected = (6400 * 2.0 + 120 * 10.0) / 1e6  # Sonnet 5.5: $2 in / $10 out per 1M
    assert abs(r["api_cost"] - expected) < 1e-12 and r["electricity_cost"] is None
    assert "avg API cost 0.01400 USD" in capsys.readouterr().out


def test_preflight_reports_missing_package_and_key(monkeypatch):
    from service_desk_agent import agent

    monkeypatch.setattr(agent, "load_dotenv", lambda: None)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(agent.importlib.util, "find_spec", lambda name: None)
    problems = agent.model_problems("anthropic:claude-sonnet-5-5")
    assert any("langchain-anthropic" in p for p in problems)
    assert any("ANTHROPIC_API_KEY" in p for p in problems)


def test_preflight_ready_never_echoes_the_key(monkeypatch):
    from service_desk_agent import agent

    monkeypatch.setattr(agent, "load_dotenv", lambda: None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-a-real-key")
    monkeypatch.setattr(agent.importlib.util, "find_spec", lambda name: object())
    assert agent.model_problems("anthropic:claude-sonnet-5-5") == []
    monkeypatch.setattr(agent.importlib.util, "find_spec", lambda name: None)
    assert not any("sk-test" in p for p in agent.model_problems("anthropic:claude-sonnet-5-5"))


def test_preflight_rejects_bad_model_strings():
    from service_desk_agent.agent import model_problems

    assert "must look like" in model_problems("qwen")[0]
    assert "unknown provider" in model_problems("acme:big-model")[0]
    assert model_problems("ollama:qwen3.5:9b") == []


def test_openrouter_model_pins_anthropic_routing(monkeypatch):
    import sys
    import types

    from service_desk_agent import agent

    class FakeChatOpenRouter:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    monkeypatch.setitem(sys.modules, "langchain_openrouter", types.SimpleNamespace(ChatOpenRouter=FakeChatOpenRouter))
    model = agent.chat_model("openrouter:anthropic/claude-haiku-5.5")
    assert model.kwargs == {
        "model": "anthropic/claude-haiku-5.5",
        "openrouter_provider": {"order": ["Anthropic"], "allow_fallbacks": False},
    }
    assert agent.chat_model("ollama:qwen3.5:9b") == "ollama:qwen3.5:9b"


def test_preflight_knows_openrouter(monkeypatch):
    from service_desk_agent import agent

    monkeypatch.setattr(agent, "load_dotenv", lambda: None)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert agent.model_problems("openrouter:anthropic/claude-haiku-5.5") == [
        "OPENROUTER_API_KEY is not set (put it in .env, never in code)"
    ]
