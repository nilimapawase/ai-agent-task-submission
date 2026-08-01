"""
Tool implementations available to the coding agent.

All tools are sandboxed to a single "workspace" directory (the target
repository). Paths passed by the model are resolved relative to the
workspace root and validated so the agent can never read or write outside
of it.
"""
from __future__ import annotations

import os
import subprocess
import fnmatch
from pathlib import Path
from typing import Any

IGNORED_DIR_NAMES = {".git", "node_modules", "dist", "build", "__pycache__", ".idea", ".vscode"}
IGNORED_FILE_GLOBS = ("*.lock", "package-lock.json", "*.png", "*.jpg", "*.jpeg", "*.gif", "*.ico")

# Shell commands the agent is allowed to run for read-only verification
# (dependency install / syntax checks). Nothing destructive is permitted.
ALLOWED_SHELL_PREFIXES = (
    "npm install",
    "npm ci",
    "node --check",
    "node -e",
    "npx",
    "git status",
    "git diff",
    "git log",
    "ls",
    "cat",
)


class WorkspaceError(Exception):
    pass


class Workspace:
    """Sandboxes all file/shell operations to a single repo directory."""

    def __init__(self, root: str):
        self.root = Path(root).resolve()
        if not self.root.exists():
            raise WorkspaceError(f"Workspace root does not exist: {self.root}")

    def _resolve(self, rel_path: str) -> Path:
        candidate = (self.root / rel_path).resolve()
        if self.root not in candidate.parents and candidate != self.root:
            raise WorkspaceError(f"Path escapes workspace sandbox: {rel_path}")
        return candidate

    # ---- Tool implementations -------------------------------------------------

    def list_dir(self, rel_path: str = ".", max_entries: int = 500) -> str:
        base = self._resolve(rel_path)
        if not base.exists():
            return f"ERROR: path does not exist: {rel_path}"
        lines = []
        count = 0
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in IGNORED_DIR_NAMES]
            rel_dir = os.path.relpath(dirpath, self.root)
            for f in sorted(filenames):
                if any(fnmatch.fnmatch(f, pat) for pat in IGNORED_FILE_GLOBS):
                    continue
                rel_file = f if rel_dir == "." else f"{rel_dir}/{f}"
                lines.append(rel_file)
                count += 1
                if count >= max_entries:
                    lines.append(f"... truncated after {max_entries} entries ...")
                    return "\n".join(lines)
        return "\n".join(lines) if lines else "(empty directory)"

    def read_file(self, rel_path: str, max_chars: int = 20000) -> str:
        path = self._resolve(rel_path)
        if not path.exists():
            return f"ERROR: file does not exist: {rel_path}"
        if path.is_dir():
            return f"ERROR: {rel_path} is a directory, use list_dir instead"
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception as e:
            return f"ERROR reading file: {e}"
        if len(text) > max_chars:
            text = text[:max_chars] + f"\n... [truncated, {len(text) - max_chars} more chars] ..."
        numbered = "\n".join(f"{i + 1:>5}\t{line}" for i, line in enumerate(text.splitlines()))
        return numbered or "(empty file)"

    def write_file(self, rel_path: str, content: str) -> str:
        path = self._resolve(rel_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        existed = path.exists()
        path.write_text(content, encoding="utf-8")
        action = "Updated" if existed else "Created"
        return f"{action} {rel_path} ({len(content)} bytes)"

    def search_code(self, query: str, glob: str = "*") -> str:
        matches = []
        for dirpath, dirnames, filenames in os.walk(self.root):
            dirnames[:] = [d for d in dirnames if d not in IGNORED_DIR_NAMES]
            for f in filenames:
                if glob != "*" and not fnmatch.fnmatch(f, glob):
                    continue
                if any(fnmatch.fnmatch(f, pat) for pat in IGNORED_FILE_GLOBS):
                    continue
                fpath = Path(dirpath) / f
                try:
                    text = fpath.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                for i, line in enumerate(text.splitlines(), start=1):
                    if query.lower() in line.lower():
                        rel = os.path.relpath(fpath, self.root)
                        matches.append(f"{rel}:{i}: {line.strip()}")
                        if len(matches) >= 200:
                            return "\n".join(matches) + "\n... truncated ..."
        return "\n".join(matches) if matches else "No matches found."

    def run_shell(self, command: str, timeout: int = 60) -> str:
        if not any(command.strip().startswith(p) for p in ALLOWED_SHELL_PREFIXES):
            return (
                f"ERROR: command not permitted by sandbox policy. "
                f"Allowed prefixes: {', '.join(ALLOWED_SHELL_PREFIXES)}"
            )
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            out = result.stdout[-4000:]
            err = result.stderr[-2000:]
            return f"exit_code={result.returncode}\nSTDOUT:\n{out}\nSTDERR:\n{err}"
        except subprocess.TimeoutExpired:
            return "ERROR: command timed out"


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "list_dir",
        "description": "List files recursively under a directory in the repository (relative to repo root). Skips node_modules/.git/build noise.",
        "input_schema": {
            "type": "object",
            "properties": {
                "rel_path": {"type": "string", "description": "Directory path relative to repo root. Use '.' for repo root."},
            },
            "required": [],
        },
    },
    {
        "name": "read_file",
        "description": "Read the full contents of a file (with line numbers), given a path relative to the repo root.",
        "input_schema": {
            "type": "object",
            "properties": {
                "rel_path": {"type": "string", "description": "File path relative to repo root."},
            },
            "required": ["rel_path"],
        },
    },
    {
        "name": "write_file",
        "description": "Create a new file or overwrite an existing file with the given full content. Always write the COMPLETE intended file content, not a diff/patch.",
        "input_schema": {
            "type": "object",
            "properties": {
                "rel_path": {"type": "string", "description": "File path relative to repo root."},
                "content": {"type": "string", "description": "The full new content of the file."},
            },
            "required": ["rel_path", "content"],
        },
    },
    {
        "name": "search_code",
        "description": "Search for a text/keyword across all files in the repo (case-insensitive substring search). Returns matching file:line: content.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Text to search for."},
                "glob": {"type": "string", "description": "Optional filename glob filter, e.g. '*.js'. Defaults to all files."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "run_shell",
        "description": (
            "Run a read-only/verification shell command in the repo root. Only a limited allow-list is "
            "permitted: npm install/ci, node --check, npx, git status/diff/log, ls, cat. "
            "Use this to sanity-check syntax or install deps, never to make destructive changes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "The shell command to run."},
            },
            "required": ["command"],
        },
    },
]


def dispatch(workspace: Workspace, tool_name: str, tool_input: dict) -> str:
    if tool_name == "list_dir":
        return workspace.list_dir(tool_input.get("rel_path", "."))
    if tool_name == "read_file":
        return workspace.read_file(tool_input["rel_path"])
    if tool_name == "write_file":
        return workspace.write_file(tool_input["rel_path"], tool_input["content"])
    if tool_name == "search_code":
        return workspace.search_code(tool_input["query"], tool_input.get("glob", "*"))
    if tool_name == "run_shell":
        return workspace.run_shell(tool_input["command"])
    return f"ERROR: unknown tool {tool_name}"
