from pathlib import Path
import pytest
from app.security import resolve_workspace_path
from app.tools import _parse_command

def test_path_traversal_rejected():
    with pytest.raises(ValueError):
        resolve_workspace_path("../outside.txt")

def test_sensitive_file_rejected():
    with pytest.raises(ValueError):
        resolve_workspace_path(".env")

def test_shell_chaining_rejected():
    with pytest.raises(ValueError):
        _parse_command("python --version && whoami")

def test_unapproved_executable_rejected():
    with pytest.raises(ValueError):
        _parse_command("powershell -Command whoami")
