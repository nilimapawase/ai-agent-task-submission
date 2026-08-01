"""
Agent loop implementation using Groq's API (OpenAI-compatible tool calling).

Groq's free tier has no billing requirement and, at time of writing, allows
roughly 30 requests/minute and 14,400 requests/day per model — a much higher
per-minute ceiling than Gemini's free tier (5 req/min for some models), which
makes it a good default for an agent loop that issues one LLM call per step.

Requires: pip install groq, and GROQ_API_KEY set in the environment.
Get a free key at https://console.groq.com/keys
"""
from __future__ import annotations

import os
import time

from groq import Groq, APIStatusError

from ..prompts import SYSTEM_PROMPT, PLAN_INSTRUCTION
from ..tools import Workspace, TOOL_SCHEMAS, dispatch
from .base import AgentRun, short

# llama-3.3-70b-versatile has the largest free-tier tokens-per-minute budget
# among Groq's general-purpose models, which matters here because each turn
# resends the full growing conversation (system prompt + all prior tool
# results). openai/gpt-oss-120b is a strong alternative for code quality if
# you have TPM headroom to spare — override with --model.
MODEL = "llama-3.3-70b-versatile"
MAX_ITERATIONS = 40

MAX_RETRIES = 6
BASE_BACKOFF_SECONDS = 5.0
MAX_BACKOFF_SECONDS = 90.0
_RETRYABLE_CODES = {429, 500, 502, 503}


def _to_groq_tools() -> list[dict]:
    """Converts our provider-agnostic TOOL_SCHEMAS (Anthropic-style
    input_schema) into OpenAI/Groq-style function tool definitions."""
    return [
        {
            "type": "function",
            "function": {
                "name": schema["name"],
                "description": schema["description"],
                "parameters": schema["input_schema"],
            },
        }
        for schema in TOOL_SCHEMAS
    ]


def _extract_retry_after_seconds(exc: APIStatusError) -> float | None:
    """Reads the server-suggested cooldown out of the Retry-After header, if
    present, falling back to None."""
    try:
        header = exc.response.headers.get("retry-after")
        if header is not None:
            return float(header)
    except Exception:
        pass
    return None


def _call_with_retry(client: Groq, log, **kwargs):
    """Wraps client.chat.completions.create with exponential backoff on
    rate-limit (429) and transient server (5xx) errors."""
    last_exc = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return client.chat.completions.create(**kwargs)
        except APIStatusError as exc:
            status_code = getattr(exc, "status_code", None)
            if status_code not in _RETRYABLE_CODES or attempt == MAX_RETRIES:
                raise
            last_exc = exc
            delay = _extract_retry_after_seconds(exc)
            if delay is None:
                delay = min(BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)), MAX_BACKOFF_SECONDS)
            log(f"[agent] Rate limited (HTTP {status_code}); retrying in {delay:.0f}s "
                f"(attempt {attempt}/{MAX_RETRIES})...")
            time.sleep(delay)
    raise last_exc  # pragma: no cover — loop always returns or raises above


def run(workspace: Workspace, request: str, api_key: str | None = None, verbose: bool = True, model: str | None = None) -> AgentRun:
    client = Groq(api_key=api_key or os.environ.get("GROQ_API_KEY"))
    run_log = AgentRun()
    tools = _to_groq_tools()
    model_name = model or MODEL

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": PLAN_INSTRUCTION.format(request=request)},
    ]

    def log(line: str):
        run_log.transcript.append(line)
        if verbose:
            print(line, flush=True)

    log(f"[agent:groq] Starting run for request: {request!r}")

    for step in range(1, MAX_ITERATIONS + 1):
        response = _call_with_retry(
            client,
            log,
            model=model_name,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.3,
            max_completion_tokens=4096,
        )

        message = response.choices[0].message
        messages.append(message)

        if message.content and message.content.strip():
            log(f"\n[agent:step {step}] {message.content.strip()}\n")

        tool_calls = message.tool_calls or []

        if not tool_calls:
            run_log.final_summary = message.content or ""
            log("[agent] Run complete — no further tool calls.")
            return run_log

        for call in tool_calls:
            import json
            tool_input = json.loads(call.function.arguments) if call.function.arguments else {}
            log(f"[tool] {call.function.name}({short(tool_input)})")
            try:
                result = dispatch(workspace, call.function.name, tool_input)
            except Exception as e:
                result = f"ERROR executing tool: {e}"
            log(f"[tool-result] {short(result, 300)}")
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": result,
            })

    log("[agent] WARNING: reached max iterations without a natural stop.")
    run_log.final_summary = "Agent stopped after reaching the maximum number of steps."
    return run_log
