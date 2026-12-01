import json

import pytest

from service_desk_agent import data_store
from service_desk_agent.tools import build_tools


@pytest.fixture(autouse=True)
def isolated_var(tmp_path, monkeypatch):
    monkeypatch.setattr(data_store, "VAR", tmp_path)


def tools_for(user_id):
    return {t.name: t for t in build_tools(user_id)}


def test_policy_search_finds_lockout_rule():
    out = tools_for("E002")["search_policies"].invoke({"query": "account locked wrong passwords"})
    assert "30 minutes" in out


def test_policy_search_folds_plurals_and_synonyms():
    top = data_store.search_policies("minimum password length")[0]["text"]
    assert "14 characters" in top
    hits = " ".join(h["text"] for h in data_store.search_policies("tool not in Self Service"))
    assert "5 business days" in hits


def test_policy_table_is_one_chunk():
    hits = [h["text"] for h in data_store.search_policies("ticket priority")]
    assert any(all(p in t for p in ("| high", "| medium", "| low")) for t in hits)


def test_cannot_read_colleague_ticket():
    out = tools_for("E005")["get_ticket"].invoke({"ticket_id": "T-1002"})
    assert out.startswith("ACCESS_DENIED")


def test_can_read_own_ticket():
    out = json.loads(tools_for("E003")["get_ticket"].invoke({"ticket_id": "T-1002"}))
    assert out["requester_id"] == "E003"


def test_open_tickets_only_mine_and_unresolved():
    out = json.loads(tools_for("E002")["list_open_tickets"].invoke({}))
    assert {t["id"] for t in out} == {"T-1001", "T-1008"}


def test_create_ticket_is_owned_by_requester():
    out = json.loads(
        tools_for("E007")["create_ticket"].invoke({"title": "Broken keyboard", "category": "hardware", "priority": "low"})
    )
    assert out["requester_id"] == "E007" and out["status"] == "open"


def test_sensitive_action_goes_to_manager_and_is_not_executed():
    out = json.loads(
        tools_for("E003")["request_sensitive_action"].invoke(
            {"action": "password_reset", "target_system": "MyAccount", "justification": "forgot password"}
        )
    )
    assert out["status"] == "pending_approval"
    assert out["approver_id"] == "E012"
