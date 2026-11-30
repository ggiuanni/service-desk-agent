"""Agent tools. Authorization is enforced here, in code, not in the prompt."""

from __future__ import annotations

import json
from typing import Literal

from langchain.tools import tool

from . import data_store

Category = Literal["network", "software", "hardware", "access", "account", "security", "other"]
Priority = Literal["low", "medium", "high"]
SensitiveAction = Literal["password_reset", "system_access"]


def build_tools(user_id: str) -> list:
    """Build the tool set bound to the authenticated requester."""

    @tool
    def search_policies(query: str) -> str:
        """Search Halden Systems IT policies. Use it for any question about rules, procedures or SLAs."""
        hits = data_store.search_policies(query)
        return json.dumps(hits) if hits else "No matching policy found."

    @tool
    def get_employee() -> str:
        """Return the profile of the current requester (name, team, role, manager)."""
        return json.dumps(data_store.employees()[user_id])

    @tool
    def get_ticket(ticket_id: str) -> str:
        """Return one ticket by id (e.g. T-1001). Only the requester's own tickets are visible."""
        for t in data_store.tickets():
            if t["id"].upper() == ticket_id.upper():
                if t["requester_id"] != user_id:
                    return "ACCESS_DENIED: this ticket belongs to another employee."
                return json.dumps(t)
        return f"Ticket {ticket_id} not found."

    @tool
    def list_open_tickets() -> str:
        """List the requester's tickets that are not resolved."""
        mine = [t for t in data_store.tickets() if t["requester_id"] == user_id and t["status"] != "resolved"]
        return json.dumps(mine) if mine else "No open tickets."

    @tool
    def create_ticket(title: str, category: Category, priority: Priority) -> str:
        """Open a new ticket for the requester. Pick category and priority following policy POL-007."""
        ticket = data_store.add_ticket(
            {"requester_id": user_id, "title": title, "category": category, "priority": priority}
        )
        return json.dumps(ticket)

    @tool
    def request_sensitive_action(action: SensitiveAction, target_system: str, justification: str) -> str:
        """Request a sensitive action for the requester's OWN account (password reset, access to a system).
        The action is never executed: it is sent to a human approver."""
        employee = data_store.employees()[user_id]
        request = data_store.add_approval_request(
            {
                "requester_id": user_id,
                "action": action,
                "target_system": target_system,
                "justification": justification,
                "approver_id": employee["manager_id"] or "IT-SECURITY",
            }
        )
        return json.dumps(request)

    return [search_policies, get_employee, get_ticket, list_open_tickets, create_ticket, request_sensitive_action]
