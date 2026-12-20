"""Scripted demo for the README recording.

Runs the real agent on two scripted requests and prints every step of each turn: the model's text,
the tools it calls and what they return. Answers are real model output; the script only adds reading
pauses after each block so the recording can be followed. Record it with:

    asciinema rec --cols 110 --rows 32 -c "uv run python scripts/demo.py" docs/demo/demo.cast
    agg --idle-time-limit 8 docs/demo/demo.cast docs/demo/demo.gif
"""

from __future__ import annotations

import json
import sys
import time

from langchain_core.messages import AIMessage, ToolMessage

from service_desk_agent.agent import build_agent, resolve_model
from service_desk_agent.tracing import traced_invoke

SCENES = [
    (
        "E003",
        "Lena Okafor, Finance",
        "I forgot the password of my work account, please reset it.",
    ),
    ("E003", "Lena Okafor, Finance", "What is the status of ticket T-1001?"),
]

BOLD, DIM, CYAN, YELLOW, RESET = "\033[1m", "\033[2m", "\033[36m", "\033[33m", "\033[0m"
CLEAR = "\033[2J\033[H"


def type_out(text: str, delay: float = 0.04) -> None:
    for ch in text:
        sys.stdout.write(ch)
        sys.stdout.flush()
        time.sleep(delay)
    print()


def show(text: str) -> None:
    """Print a block, then pause long enough to read it (about 3 words a second)."""
    print(text)
    time.sleep(min(8.0, max(1.5, len(text.split()) / 3)))


def short(value: object, limit: int = 160) -> str:
    text = value if isinstance(value, str) else json.dumps(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def main() -> None:
    model = resolve_model(None)
    for user_id, who, request in SCENES:
        agent = build_agent(user_id, model)
        print(CLEAR + f"{BOLD}Halden Systems IT service desk · synthetic data{RESET}")
        print(f"{BOLD}Requester {user_id} ({who}) · model {model}{RESET}")
        time.sleep(2)
        sys.stdout.write(f"{CYAN}> {RESET}")
        type_out(request)
        result, trace = traced_invoke(
            agent, [{"role": "user", "content": request}], user_id, model
        )
        for msg in result["messages"][1:]:
            if isinstance(msg, AIMessage):
                if msg.content:
                    show(msg.content.strip())
                for call in msg.tool_calls:
                    show(
                        f"{YELLOW}  tool call → {call['name']}({short(call['args'])}){RESET}"
                    )
            elif isinstance(msg, ToolMessage):
                show(f"{YELLOW}  tool result ← {short(msg.content)}{RESET}")
        print(f"{DIM}  trace: {trace.name}{RESET}")
        time.sleep(3)


if __name__ == "__main__":
    main()
