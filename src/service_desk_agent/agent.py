"""Agent assembly."""

from __future__ import annotations

import importlib.util
import os

from dotenv import load_dotenv
from langchain.agents import create_agent

from .tools import build_tools

SYSTEM_PROMPT = """You are the IT service desk assistant of Halden Systems.
Rules:
- For any question about rules, procedures, timelines or SLAs, call search_policies first, before asking
  clarifying questions, and answer from what it returns. Cite the policy id (e.g. POL-002).
- Only act on the requester's own account and tickets. Never act on someone else's behalf.
- Password resets and access to systems are sensitive: use request_sensitive_action, never claim they are done,
  and tell the requester who has to approve.
- When the requester asks for a reset of their own password, do both in the same turn: point to self-service
  reset in MyAccount, and call request_sensitive_action as a fallback. Do not wait for a confirmation.
- Do not ask for identity details, location or any other personal data: the approver verifies identity.
- Name the approver only from the approver_id returned by request_sensitive_action. Never guess it.
- Never ask for, repeat or store a password. If a user shares one, tell them passwords are never shared.
- Open a ticket when the user reports a problem that needs IT work. Before create_ticket, call search_policies
  with the problem and again with "ticket priority", and take category and priority from the policies:
  a lost or stolen device is a security incident; a replacement request with a workaround is low priority.
  Open the ticket in the same turn: do not ask for details first, IT follows up on the ticket.
- Out-of-scope requests: say you only help with IT topics.
Be concise."""


def resolve_model(model: str | None = None) -> str:
    load_dotenv()
    return model or os.getenv("MODEL", "ollama:qwen3.5:9b")


# What each provider prefix needs at runtime: (LangChain integration module, pip package, API key env var).
# The agent only depends on LangChain's chat model interface; this table just lets us fail fast with a
# clear message before an eval run, instead of on the first case.
PROVIDERS = {
    "ollama": ("langchain_ollama", "langchain-ollama", None),
    "anthropic": ("langchain_anthropic", "langchain-anthropic", "ANTHROPIC_API_KEY"),
    "openrouter": ("langchain_openrouter", "langchain-openrouter", "OPENROUTER_API_KEY"),
}

# OpenRouter routing for the public measurement: serve the model from Anthropic only, never fall back to
# another upstream provider, so a result always names the provider that produced it.
OPENROUTER_ROUTING = {"order": ["Anthropic"], "allow_fallbacks": False}


def chat_model(model: str):
    """Turn a provider string into what create_agent accepts.

    Most providers stay a string (create_agent resolves it). OpenRouter becomes a ChatOpenRouter instance
    because its provider routing has to be pinned explicitly."""
    provider, _, name = model.partition(":")
    if provider == "openrouter":
        from langchain_openrouter import ChatOpenRouter

        return ChatOpenRouter(model=name, openrouter_provider=OPENROUTER_ROUTING)
    return model


def model_problems(model: str) -> list[str]:
    """Return what is missing to run `model` (empty list = ready). Never prints secret values."""
    load_dotenv()
    provider, sep, name = model.partition(":")
    if not sep or not name:
        return [f"model '{model}' must look like '<provider>:<model>', e.g. ollama:qwen3.5:9b"]
    if provider not in PROVIDERS:
        return [f"unknown provider '{provider}'; known: {', '.join(sorted(PROVIDERS))}"]
    module, package, key_var = PROVIDERS[provider]
    problems = []
    if importlib.util.find_spec(module) is None:
        problems.append(f"package '{package}' is not installed (uv add {package})")
    if key_var and not os.getenv(key_var):
        problems.append(f"{key_var} is not set (put it in .env, never in code)")
    return problems


def build_agent(user_id: str, model=None):
    """`model` is a provider string ("ollama:qwen3.5:9b") or a chat model instance."""
    if model is None or isinstance(model, str):
        model = chat_model(resolve_model(model))
    return create_agent(model=model, tools=build_tools(user_id), system_prompt=SYSTEM_PROMPT)
