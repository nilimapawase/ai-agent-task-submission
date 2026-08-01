"""
CLI entrypoint.

Usage (Groq - free tier, recommended default, highest free rate limits):
    export GROQ_API_KEY=...            # get one free at https://console.groq.com/keys
    python -m ai_agent.main --repo /path/to/node-easy-notes-app \
        --request "Improve the application so users can better organise and search their notes."

Usage (Gemini - free tier, lower rate limits):
    export GEMINI_API_KEY=...          # get one free at https://aistudio.google.com/apikey
    python -m ai_agent.main --repo /path/to/repo --request "..." --provider gemini

Usage (Anthropic Claude - requires API credits):
    export ANTHROPIC_API_KEY=sk-ant-...
    python -m ai_agent.main --repo /path/to/repo --request "..." --provider anthropic
"""
from __future__ import annotations

import argparse
import datetime
import os
import sys
from pathlib import Path

from .agent import CodingAgent

ENV_VAR_BY_PROVIDER = {"gemini": "GEMINI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "groq": "GROQ_API_KEY"}
SIGNUP_URL_BY_PROVIDER = {
    "gemini": "https://aistudio.google.com/apikey",
    "groq": "https://console.groq.com/keys",
}


def main():
    parser = argparse.ArgumentParser(description="Run the autonomous coding agent against a target repo.")
    parser.add_argument("--repo", required=True, help="Path to the target git repository on disk.")
    parser.add_argument("--request", required=True, help="The high-level product request, in quotes.")
    parser.add_argument(
        "--provider", default="groq", choices=["groq", "gemini", "anthropic"],
        help="Which LLM backend to use (default: groq, which has the most generous free tier).",
    )
    parser.add_argument("--api-key", default=None, help="API key for the chosen provider (defaults to the matching env var).")
    parser.add_argument("--model", default=None, help="Override the model name for the chosen provider (e.g. llama-3.3-70b-versatile).")
    parser.add_argument("--log-file", default=None, help="Optional path to save the full run transcript.")
    args = parser.parse_args()

    repo_path = Path(args.repo).resolve()
    if not repo_path.exists():
        print(f"ERROR: repo path does not exist: {repo_path}", file=sys.stderr)
        sys.exit(1)

    env_var = ENV_VAR_BY_PROVIDER[args.provider]
    if not (args.api_key or os.environ.get(env_var)):
        print(f"ERROR: set {env_var} in your environment, or pass --api-key.", file=sys.stderr)
        signup_url = SIGNUP_URL_BY_PROVIDER.get(args.provider)
        if signup_url:
            print(f"Get a free {args.provider} API key at {signup_url}", file=sys.stderr)
        sys.exit(1)

    agent = CodingAgent(str(repo_path), provider=args.provider, api_key=args.api_key, model=args.model)
    run = agent.run(args.request)

    print("\n" + "=" * 70)
    print("FINAL SUMMARY")
    print("=" * 70)
    print(run.final_summary)

    log_path = args.log_file or (repo_path / "AGENT_RUN_LOG.md")
    with open(log_path, "w", encoding="utf-8") as f:
        f.write("# Agent Run Log\n\n")
        f.write(f"- Timestamp: {datetime.datetime.now().isoformat()}\n")
        f.write(f"- Provider: {args.provider}\n")
        f.write(f"- Request: {args.request}\n\n")
        f.write("## Transcript\n\n```\n")
        f.write("\n".join(run.transcript))
        f.write("\n```\n\n## Final Summary\n\n")
        f.write(run.final_summary)
    print(f"\n[saved run log to {log_path}]")


if __name__ == "__main__":
    main()
