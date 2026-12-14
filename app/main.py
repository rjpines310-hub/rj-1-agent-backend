from uuid import uuid4
from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel, Field
from app.config import settings
from app.security import require_local_token
from app.agent import run_agent
from app.tools import PENDING, approve_action

app = FastAPI(title="RJ-1 Agent API", version="0.1.0")
histories: dict[str, list] = {}

class RunRequest(BaseModel):
    session_id: str | None = None
    message: str = Field(min_length=1, max_length=12000)

class ApprovalRequest(BaseModel):
    approval_id: str
    approved: bool

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "RJ-1 Agent API"}

@app.get("/workspace", dependencies=[Depends(require_local_token)])
async def workspace_info():
    return {"workspace": str(settings.workspace), "model": settings.rj1_model}

@app.post("/agent/run", dependencies=[Depends(require_local_token)])
async def agent_run(request: RunRequest):
    session_id = request.session_id or uuid4().hex
    try:
        return await run_agent(request.message, session_id, histories)
    except Exception as exc:
        # Do not expose provider internals, request headers, or secrets.
        raise HTTPException(status_code=502, detail=f"Model request failed: {type(exc).__name__}")

@app.get("/agent/pending", dependencies=[Depends(require_local_token)])
async def pending_actions():
    return [
        {"approval_id": key, "type": value["type"],
         "path": value.get("path"), "command": value.get("command")}
        for key, value in PENDING.items()
    ]

@app.post("/agent/approve", dependencies=[Depends(require_local_token)])
async def approve(request: ApprovalRequest):
    result = approve_action(request.approval_id, request.approved)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result
