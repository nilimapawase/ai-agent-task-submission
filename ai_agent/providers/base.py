from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class AgentRun:
    transcript: list = field(default_factory=list)
    final_summary: str = ""


def short(obj, n: int = 200) -> str:
    s = str(obj)
    return s if len(s) <= n else s[:n] + "...(truncated)"
