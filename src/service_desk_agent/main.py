"""Minimal CLI: `uv run service-desk --user E003`."""

from __future__ import annotations

import argparse

from .agent import build_agent, resolve_model
from .tracing import traced_invoke


def main() -> None:
    parser = argparse.ArgumentParser(description="Halden Systems IT service desk agent")
    parser.add_argument("--user", default="E003", help="requester employee id (see data/employees.json)")
    parser.add_argument("--model", default=None, help="override MODEL, e.g. ollama:qwen3.5:9b")
    args = parser.parse_args()

    model = resolve_model(args.model)
    agent = build_agent(args.user, model)
    messages = []
    print(f"Service desk ready for {args.user} on {model}. Empty line to quit.")
    while (text := input("> ").strip()):
        messages.append({"role": "user", "content": text})
        result, trace = traced_invoke(agent, messages, args.user, model)
        messages = result["messages"]
        print(messages[-1].content)
        print(f"  [trace: {trace}]")


if __name__ == "__main__":
    main()
