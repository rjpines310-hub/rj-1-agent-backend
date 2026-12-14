import os
import shlex
import subprocess
import uuid
from pathlib import Path
from typing import Any
from app.config import settings
from app.security import resolve_workspace_path, is_sensitive

PENDING: dict[str, dict[str, Any]] = {}

TOOL_SCHEMAS = [
    {
        "name": "list_files",
        "description": "List files and folders inside the authorized workspace. Hidden, sensitive, dependency and build folders are excluded.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Workspace-relative directory, default '.'"}},
            "required": []
        }
    },
    {
        "name": "read_file",
        "description": "Read a text file inside the authorized workspace. Sensitive files are blocked and reads are size-limited.",
        "input_schema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Workspace-relative file path"}},
            "required": ["path"]
        }
    },
    {
        "name": "search_text",
        "description": "Search for a literal text string in readable text files inside the authorized workspace.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "path": {"type": "string", "description": "Workspace-relative directory, default '.'"}
            },
            "required": ["query"]
        }
    },
    {
        "name": "propose_write_file",
        "description": "Propose creating or replacing a workspace file. This NEVER writes immediately; it creates a pending approval.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"}
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "propose_run_command",
        "description": "Propose a terminal command in the workspace. This NEVER executes immediately; it creates a pending approval. Use a simple command and arguments, not shell operators or pipelines.",
        "input_schema": {
            "type": "object",
            "properties": {"command": {"type": "string"}},
            "required": ["command"]
        }
    }
]

def _safe_text_file(path: Path) -> bool:
    return path.is_file() and not is_sensitive(path) and path.stat().st_size <= settings.rj1_max_read_bytes

def list_files(path: str = ".") -> dict:
    folder = resolve_workspace_path(path)
    if not folder.exists() or not folder.is_dir():
        return {"error": "Directory not found."}
    items = []
    for item in sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
        if item.name.startswith(".") or item.name.lower() in {
            ".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"
        } or is_sensitive(item):
            continue
        items.append({"name": item.name, "type": "directory" if item.is_dir() else "file"})
        if len(items) >= 200:
            break
    return {"path": path, "items": items}

def read_file(path: str) -> dict:
    target = resolve_workspace_path(path)
    if not target.exists() or not target.is_file():
        return {"error": "File not found."}
    if not _safe_text_file(target):
        return {"error": "File is too large or is not an allowed text file."}
    try:
        content = target.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return {"error": "File is not UTF-8 text."}
    return {"path": path, "content": content}

def search_text(query: str, path: str = ".") -> dict:
    if not query:
        return {"error": "Search query cannot be empty."}
    folder = resolve_workspace_path(path)
    if not folder.is_dir():
        return {"error": "Directory not found."}
    matches = []
    for current, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d.lower() not in {
            ".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build"
        }]
        for name in names:
            candidate = Path(current) / name
            if is_sensitive(candidate) or candidate.stat().st_size > settings.rj1_max_read_bytes:
                continue
            try:
                lines = candidate.read_text(encoding="utf-8").splitlines()
            except (UnicodeDecodeError, OSError):
                continue
            for number, line in enumerate(lines, 1):
                if query.casefold() in line.casefold():
                    matches.append({"path": str(candidate.relative_to(settings.workspace)), "line": number, "text": line[:500]})
                    if len(matches) >= 100:
                        return {"matches": matches, "truncated": True}
    return {"matches": matches, "truncated": False}

def propose_write_file(path: str, content: str) -> dict:
    target = resolve_workspace_path(path)
    if len(content.encode("utf-8")) > settings.rj1_max_file_bytes:
        return {"error": "Proposed file exceeds configured size limit."}
    if target.exists() and target.is_dir():
        return {"error": "Target path is a directory."}
    approval_id = uuid.uuid4().hex
    PENDING[approval_id] = {
        "type": "write_file", "path": str(target.relative_to(settings.workspace)),
        "content": content
    }
    return {"status": "approval_required", "approval_id": approval_id, "action": "write_file", "path": str(target.relative_to(settings.workspace))}

def _parse_command(command: str) -> list[str]:
    # No shell=True, redirection, chaining, pipes, variable expansion or subshells.
    if any(token in command for token in ["&&", "||", ";", "|", ">", "<", "`", "$", "\n", "\r"]):
        raise ValueError("Shell operators and multiline commands are not allowed.")
    args = shlex.split(command, posix=False)
    if not args:
        raise ValueError("Command is empty.")
    executable = Path(args[0].strip('"')).name.lower()
    if executable not in settings.allowed_commands:
        raise ValueError(f"Executable '{executable}' is not in RJ1_ALLOWED_COMMANDS.")
    return args

def propose_run_command(command: str) -> dict:
    args = _parse_command(command)
    approval_id = uuid.uuid4().hex
    PENDING[approval_id] = {"type": "run_command", "command": command, "args": args}
    return {"status": "approval_required", "approval_id": approval_id, "action": "run_command", "command": command}

def execute_tool(name: str, tool_input: dict) -> dict:
    try:
        if name == "list_files":
            return list_files(**tool_input)
        if name == "read_file":
            return read_file(**tool_input)
        if name == "search_text":
            return search_text(**tool_input)
        if name == "propose_write_file":
            return propose_write_file(**tool_input)
        if name == "propose_run_command":
            return propose_run_command(**tool_input)
        return {"error": f"Unknown tool: {name}"}
    except (ValueError, OSError) as exc:
        return {"error": str(exc)}

def approve_action(approval_id: str, approved: bool) -> dict:
    action = PENDING.pop(approval_id, None)
    if not action:
        return {"error": "Approval not found or already handled."}
    if not approved:
        return {"status": "rejected", "action": action["type"]}
    if action["type"] == "write_file":
        target = resolve_workspace_path(action["path"])
        target.parent.mkdir(parents=True, exist_ok=True)
        # Re-check immediately before writing.
        if len(action["content"].encode("utf-8")) > settings.rj1_max_file_bytes:
            return {"error": "File exceeds configured size limit."}
        target.write_text(action["content"], encoding="utf-8", newline="\n")
        return {"status": "written", "path": action["path"]}
    if action["type"] == "run_command":
        args = _parse_command(action["command"])
        completed = subprocess.run(
            args, cwd=str(settings.workspace), capture_output=True, text=True,
            timeout=settings.rj1_max_command_seconds, shell=False,
            env={**os.environ, "PYTHONNOUSERSITE": "1"}
        )
        return {
            "status": "completed", "returncode": completed.returncode,
            "stdout": completed.stdout[-12000:], "stderr": completed.stderr[-12000:]
        }
    return {"error": "Unsupported pending action."}
