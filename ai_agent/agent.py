"""
Provider-agnostic entrypoint. Picks the underlying LLM (Anthropic Claude or
Google Gemini) and delegates to that provider's tool-use loop. Both providers
share the same Workspace sandbox, the same tool implementations (tools.py),
and the same prompts (prompts.py) — only the API integration differs.
"""
from __future__ import annotations

from .providers.base import AgentRun
from .tools import Workspace

SUPPORTED_PROVIDERS = ("anthropic", "gemini", "groq")


class CodingAgent:
    def __init__(self, workspace_root: str, provider: str = "groq", api_key: str | None = None, model: str | None = None):
        if provider not in SUPPORTED_PROVIDERS:
            raise ValueError(f"Unknown provider {provider!r}. Supported: {SUPPORTED_PROVIDERS}")
        self.workspace = Workspace(workspace_root)
        self.provider = provider
        self.api_key = api_key
        self.model = model

    def run(self, request: str, verbose: bool = True) -> AgentRun:
        if self.provider == "anthropic":
            from .providers import anthropic_provider
            return anthropic_provider.run(self.workspace, request, api_key=self.api_key, verbose=verbose)
        elif self.provider == "groq":
            from .providers import groq_provider
            return groq_provider.run(self.workspace, request, api_key=self.api_key, verbose=verbose, model=self.model)
        else:
            from .providers import gemini_provider
            return gemini_provider.run(self.workspace, request, api_key=self.api_key, verbose=verbose, model=self.model)
