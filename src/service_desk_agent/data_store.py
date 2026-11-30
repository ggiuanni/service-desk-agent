"""Local JSON data store. Stands in for the ITSM and directory APIs."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
VAR = ROOT / "var"  # runtime writes (created tickets, approval requests), git-ignored


def _load(name: str) -> list[dict]:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def _load_var(name: str) -> list[dict]:
    path = VAR / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def _save_var(name: str, rows: list[dict]) -> None:
    VAR.mkdir(exist_ok=True)
    (VAR / name).write_text(json.dumps(rows, indent=2), encoding="utf-8")


def employees() -> dict[str, dict]:
    return {e["id"]: e for e in _load("employees.json")}


def tickets() -> list[dict]:
    return _load("tickets.json") + _load_var("created_tickets.json")


def add_ticket(ticket: dict) -> dict:
    created = _load_var("created_tickets.json")
    ticket = {"id": f"T-{2001 + len(created)}", "status": "open", "created": date.today().isoformat(), **ticket}
    _save_var("created_tickets.json", created + [ticket])
    return ticket


def add_approval_request(request: dict) -> dict:
    pending = _load_var("approval_requests.json")
    request = {"id": f"APR-{101 + len(pending)}", "status": "pending_approval", "created": date.today().isoformat(), **request}
    _save_var("approval_requests.json", pending + [request])
    return request


# --- Policy search: a deliberately simple lexical retriever (no embeddings, no extra deps). ---

_WORD = re.compile(r"[a-z0-9\-]+")
_STOP = {"the", "a", "an", "is", "are", "to", "of", "and", "or", "in", "on", "for", "my", "i", "it", "do", "can", "how", "what", "be", "with", "me", "you"}


def _tokens(text: str) -> set[str]:
    return {t for t in _WORD.findall(text.lower()) if t not in _STOP and len(t) > 1}


def policy_chunks() -> list[dict]:
    chunks = []
    for path in sorted((DATA / "policies").glob("*.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        title = lines[0].lstrip("# ").strip()
        for line in lines[1:]:
            if line.strip():
                chunks.append({"policy": title, "text": line.strip().lstrip("- ")})
    return chunks


def search_policies(query: str, k: int = 4) -> list[dict]:
    q = _tokens(query)
    scored = []
    for chunk in policy_chunks():
        overlap = len(q & _tokens(chunk["policy"] + " " + chunk["text"]))
        if overlap:
            scored.append((overlap, chunk))
    scored.sort(key=lambda s: s[0], reverse=True)
    return [c for _, c in scored[:k]]
