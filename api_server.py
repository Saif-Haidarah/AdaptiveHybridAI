"""
[الطبقة 1: خادم الربط الآمن متعدد المسارات والاكتشاف الحي للموديلات]
يعتمد على الاكتشاف الديناميكي للموديلات من المزودات (Dynamic Model Discovery)
بحيث لا يرتبط بأي اسم موديل ثابت قد يتغير أو يتوقف مستقبلاً.
"""
from __future__ import annotations
import gzip
import json
import os
import secrets
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import main_workspace
from core.providers import list_configured_free_providers
from core.storage_and_telemetry import load_state, save_state_atomic

PROJECT_ROOT = Path(__file__).resolve().parent
STATE_PATH = PROJECT_ROOT / "STATE.json"

def get_expected_workspace_token() -> str:
    env_tok = os.environ.get("WORKSPACE_TOKEN", "").strip()
    if env_tok:
        return env_tok
    try:
        from google.colab import userdata
        col_tok = (userdata.get("WORKSPACE_TOKEN") or "").strip()
        if col_tok:
            return col_tok
    except Exception:
        pass
    state = load_state(STATE_PATH, default_state={})
    if not state.get("workspace_api_token"):
        state["workspace_api_token"] = secrets.token_urlsafe(24)
        save_state_atomic(state, STATE_PATH)
    return state["workspace_api_token"]

app = FastAPI(title="AdaptiveHybridAI Dynamic Gateway", version="2.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_origin_regex=r"https://.*\.github\.io",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Workspace-Token"],
)

def verify_token(x_workspace_token: str = Header(default="")) -> None:
    expected = get_expected_workspace_token()
    if not x_workspace_token or not secrets.compare_digest(x_workspace_token, expected):
        raise HTTPException(status_code=401, detail="Unauthorized: Invalid X-Workspace-Token")

hub = main_workspace.AdaptiveWorkspaceHub()

class ChatRequest(BaseModel):
    prompt: str
    history: list[dict[str, str]] = []
    deep_thinking: bool = True

class Chem3DRequest(BaseModel):
    reaction_query: str

@app.get("/api/health")
def health_check() -> dict[str, Any]:
    live_providers = list_configured_free_providers()
    return {
        "status": "online",
        "service": "AdaptiveHybridAI",
        "discovered_providers": list(live_providers.keys()) if isinstance(live_providers, dict) else [str(p) for p in live_providers],
        "discovered_models": {k: (v[:4] if isinstance(v, list) else v) for k, v in live_providers.items()} if isinstance(live_providers, dict) else {},
    }

@app.get("/api/models", dependencies=[Depends(verify_token)])
def get_live_models() -> dict[str, Any]:
    """يكتشف لحظياً جميع الموديلات المتاحة حالياً لدى المزودين دون أي أسماء ثابتة."""
    live = list_configured_free_providers()
    return {"providers": live}

@app.post("/api/chat", dependencies=[Depends(verify_token)])
def chat_endpoint(req: ChatRequest) -> dict[str, Any]:
    context_prefix = ""
    if req.history:
        recent = req.history[-6:]
        lines = [f"{m.get('role', 'user')}: {m.get('text', '')[:350]}" for m in recent]
        context_prefix = "سياق المحادثة السابقة:\n" + "\n".join(lines) + "\n\nالسؤال الحالي:\n"
    reply = hub.think(message=context_prefix + req.prompt, deep_thinking=req.deep_thinking)
    return {
        "reply": reply.get("answer", ""),
        "skills": reply.get("planned_skills", []),
        "trace": reply.get("trace", []),
        "provider": "Dynamic-MultiProvider-Hub",
    }

@app.post("/api/chem3d", dependencies=[Depends(verify_token)])
def chem3d_endpoint(req: Chem3DRequest) -> dict[str, Any]:
    html_lab = hub.render_3d_reaction(req.reaction_query)
    return {"html": html_lab, "provider": "3D-Chemistry-Director"}

@app.post("/api/sync_gzip", dependencies=[Depends(verify_token)])
async def sync_gzip_endpoint(request: Request) -> dict[str, Any]:
    raw_body = await request.body()
    if request.headers.get("content-encoding") == "gzip":
        raw_body = gzip.decompress(raw_body)
    payload = json.loads(raw_body.decode("utf-8"))
    entries = payload.get("entries", [])
    state = load_state(STATE_PATH, default_state={})
    existing = state.get("synced_pwa_sessions", {})
    added = 0
    for item in entries:
        item_id = str(item.get("id", ""))
        if item_id and item_id not in existing:
            existing[item_id] = item
            added += 1
    state["synced_pwa_sessions"] = existing
    save_state_atomic(state, STATE_PATH)
    return {"status": "synced", "newly_added": added, "total_synced": len(existing)}
