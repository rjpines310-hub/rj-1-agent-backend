# RJ-1 Agent Backend — MVP

A workspace-scoped coding agent using Claude's Messages API and client-side tool use.

## Safety model
- Reads and searches are available inside the configured workspace.
- File writes and terminal commands are **proposed**, not executed automatically.
- A proposal returns an approval ID. The user must explicitly approve it.
- Commands are parsed into argument arrays (never passed to a shell), limited to configured executables, and run with a timeout.
- Workspace path traversal and symlink escapes are rejected.
- `.env`, private keys, credential files, `.git`, and dependency/build folders are excluded from reads/searches.
- This is a local-development MVP, not a hardened multi-user production service. Use an OS-level sandbox/container before allowing untrusted projects or remote users.

## Requirements
- Windows 11
- Python 3.11+
- Git (optional but recommended)
- An Anthropic Console API key with API billing enabled

## Install (PowerShell)
```powershell
cd "$HOME\Projects\RJ-1"
# Extract this project here, or copy its contents into your RJ-1 folder.
python -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Put your real key in `ANTHROPIC_API_KEY`. Do not share it, commit `.env`, or paste it into chat.
Set `RJ1_WORKSPACE` to the absolute path of the project RJ-1 is allowed to access, for example:
`RJ1_WORKSPACE=C:/Users/YOUR_WINDOWS_USER/Projects/test-project`

For a first test, create a separate disposable folder and point RJ1_WORKSPACE there. Do not point it at your whole user profile or production project.

## Run
```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000/docs

If `RJ1_API_TOKEN` is configured, send it as:
`Authorization: Bearer YOUR_LOCAL_TOKEN`

## First test
1. `GET /health`
2. `POST /agent/run` with:
```json
{
  "session_id": "demo",
  "message": "Inspect this workspace and tell me what it contains. Do not change anything."
}
```
3. Try asking it to create `hello.py`. It should return a pending approval.
4. Copy the approval ID and call `POST /agent/approve` with:
```json
{"approval_id":"PASTE_ID","approved":true}
```
5. Test command proposals only in a disposable project.

## API endpoints
- `GET /health`
- `GET /workspace`
- `POST /agent/run`
- `GET /agent/pending`
- `POST /agent/approve`

## Notes
- Model ID is configurable with `RJ1_MODEL`. Confirm the model is enabled for your Anthropic account; model availability and pricing can change.
- Claude API usage is billed separately from a Claude chat subscription.
- The agent loop is capped by `RJ1_MAX_STEPS`.
- Sessions are held in memory in this MVP and reset when the server restarts.
- Do not expose this API to the public internet. Add authentication, rate limiting, durable approval records, audit logging, and container isolation before deployment.
