from pathlib import Path
from fastapi import Header, HTTPException
from app.config import settings

IGNORED_PARTS = {
    ".git", ".venv", "venv", "node_modules", "__pycache__",
    ".pytest_cache", "dist", "build", ".next"
}
SENSITIVE_NAMES = {
    ".env", ".env.local", ".env.production", "id_rsa", "id_ed25519",
    "credentials.json", "secrets.json"
}
SENSITIVE_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}

def is_sensitive(path: Path) -> bool:
    name = path.name.lower()
    return name in SENSITIVE_NAMES or path.suffix.lower() in SENSITIVE_SUFFIXES

def resolve_workspace_path(relative_path: str = ".") -> Path:
    root = settings.workspace.resolve()
    candidate = (root / relative_path).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        raise ValueError("Path is outside the configured workspace.")
    # Reject paths traversing ignored directories.
    try:
        parts = candidate.relative_to(root).parts
    except ValueError:
        parts = ()
    if any(part.lower() in IGNORED_PARTS for part in parts):
        raise ValueError("Access to this directory is blocked.")
    if is_sensitive(candidate):
        raise ValueError("Access to sensitive files is blocked.")
    return candidate

async def require_local_token(authorization: str | None = Header(default=None)):
    expected = settings.rj1_api_token
    if not expected:
        return
    supplied = authorization.removeprefix("Bearer ").strip() if authorization else ""
    if supplied != expected:
        raise HTTPException(status_code=401, detail="Missing or invalid RJ-1 API token.")
