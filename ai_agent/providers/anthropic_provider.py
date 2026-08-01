"""
Agent loop implementation using Anthropic's Claude API (tool-use / function calling).

Requires: pip install anthropic, and ANTHROPIC_API_KEY set in the environment.
"""
from __future__ import annotations

import os

import anthropic

from ..prompts import SYSTEM_PROMPT, PLAN_INSTRUCTION
from ..tools import Workspace, TOOL_SCHEMAS, dispatch
from .base import AgentRun, short

MODEL = "claude-sonnet-4-6"
MAX_ITERATIONS = 40


def run(workspace: Workspace, request: str, api_key: str | None = None, verbose: bool = True) -> AgentRun:
    client = anthropic.Anthropic(api_key=api_key or os.environ.get("ANTHROPIC_API_KEY"))
    run_log = AgentRun()

    messages = [{"role": "user", "content": PLAN_INSTRUCTION.format(request=request)}]

    def log(line: str):
        run_log.transcript.append(line)
        if verbose:
            print(line, flush=True)

    log(f"[agent:anthropic] Starting run for request: {request!r}")

    for step in range(1, MAX_ITERATIONS + 1):
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOL_SCHEMAS,
            messages=messages,
        )

        assistant_content = response.content
        messages.append({"role": "assistant", "content": assistant_content})

        for block in assistant_content:
            if block.type == "text" and block.text.strip():
                log(f"\n[agent:step {step}] {block.text.strip()}\n")

        tool_calls = [b for b in assistant_content if b.type == "tool_use"]

        if not tool_calls:
            run_log.final_summary = "\n".join(b.text for b in assistant_content if b.type == "text")
            log("[agent] Run complete — no further tool calls.")
            return run_log

        tool_results = []
        for call in tool_calls:
            log(f"[tool] {call.name}({short(call.input)})")
            try:
                result = dispatch(workspace, call.name, call.input)
            except Exception as e:
                result = f"ERROR executing tool: {e}"
            log(f"[tool-result] {short(result, 300)}")
            tool_results.append({"type": "tool_result", "tool_use_id": call.id, "content": result})

        messages.append({"role": "user", "content": tool_results})

    log("[agent] WARNING: reached max iterations without a natural stop.")
    run_log.final_summary = "Agent stopped after reaching the maximum number of steps."
    return run_log
