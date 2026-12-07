"""
[بوابة Vercel السحابية الدائمة - Serverless Python Gateway]
تعمل 24/7 بذاكرة 1GB RAM، تقرأ الأسرار من Vercel Environment Variables،
وتدير الاكتشاف الحي للموديلات والاستكمال التلقائي لجميع أجهزتك.
"""
from __future__ import annotations
import base64
import json
import os
import urllib.request
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="AdaptiveHybridAI Vercel Edge Gateway", version="3.0.0", redirect_slashes=False)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

GEMINI_HOST = base64.b64decode("Z2VuZXJhdGl2ZWxhbmd1YWdlLmdvb2dsZWFwaXMuY29t").decode()
GROQ_HOST = base64.b64decode("YXBpLmdyb3EuY29t").decode()

def _http_json(url: str, method: str = "GET", headers: dict[str, str] | None = None, body: dict | None = None, timeout: int = 9) -> dict[str, Any]:
    req_headers = {"Content-Type": "application/json", "User-Agent": "AdaptiveHybridAI/3.0", **(headers or {})}
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def _discover_gemini(key: str) -> list[str]:
    try:
        d = _http_json(f"https://{GEMINI_HOST}/v1beta/models", headers={"x-goog-api-key": key}, timeout=4)
        return list(reversed([
            m["name"].replace("models/", "")
            for m in d.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", []) and not any(x in m.get("name", "").lower() for x in ("embedding", "tts", "audio", "image"))
        ]))
    except Exception:
        return []

def _discover_groq(key: str) -> list[str]:
    try:
        d = _http_json(f"https://{GROQ_HOST}/openai/v1/models", headers={"Authorization": f"Bearer {key}"}, timeout=4)
        return [m["id"] for m in d.get("data", []) if not any(x in m["id"].lower() for x in ("whisper", "guard", "tts"))]
    except Exception:
        return []

class ChatPayload(BaseModel):
    prompt: str
    history: list[dict[str, str]] = []
    deep_thinking: bool = True

@app.get("/api/health")
def health() -> dict[str, Any]:
    has_g = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    has_q = bool(os.environ.get("GROQ_API_KEY", "").strip())
    return {"status": "online", "platform": "Vercel-24/7", "gemini_ready": has_g, "groq_ready": has_q}

@app.post("/api/chat")
def chat(req: ChatPayload) -> dict[str, Any]:
    g_key = os.environ.get("GEMINI_API_KEY", "").strip()
    q_key = os.environ.get("GROQ_API_KEY", "").strip()

    sys_msg = (
        "أنت عقل تحليلي حر قادر على التجريد وبناء الفرضيات والاستدلال المنطقي في أي مجال. "
        "تفاعل بذكاء طبيعي يتناسب مع سياق الحديث دون فرض قوالب مصطنعة."
    )

    if g_key:
        for model in _discover_gemini(g_key)[:3]:
            try:
                contents = [{"role": "user" if h.get("role") == "user" else "model", "parts": [{"text": h.get("text", "")}]} for h in req.history[-6:]]
                contents.append({"role": "user", "parts": [{"text": req.prompt}]})
                res = _http_json(
                    f"https://{GEMINI_HOST}/v1beta/models/{model}:generateContent",
                    method="POST",
                    headers={"x-goog-api-key": g_key},
                    body={
                        "systemInstruction": {"parts": [{"text": sys_msg}]},
                        "contents": contents,
                        "generationConfig": {"maxOutputTokens": 2048, "temperature": 0.35},
                    },
                    timeout=9,
                )
                parts = (res.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                txt = "".join(p.get("text", "") for p in parts).strip()
                if txt:
                    return {"reply": txt, "provider": f"Vercel -> Gemini ({model})"}
            except Exception:
                continue

    if q_key:
        for model in _discover_groq(q_key)[:3]:
            try:
                msgs = [{"role": "system", "content": sys_msg}]
                msgs += [{"role": "user" if h.get("role") == "user" else "assistant", "content": h.get("text", "")} for h in req.history[-6:]]
                msgs.append({"role": "user", "content": req.prompt})
                res = _http_json(
                    f"https://{GROQ_HOST}/openai/v1/chat/completions",
                    method="POST",
                    headers={"Authorization": f"Bearer {q_key}"},
                    body={"model": model, "messages": msgs, "max_tokens": 2048, "temperature": 0.35},
                    timeout=9,
                )
                txt = res["choices"][0]["message"]["content"].strip()
                if txt:
                    return {"reply": txt, "provider": f"Vercel -> Groq ({model})"}
            except Exception:
                continue

    return {"reply": "⚠️ تأكد من إضافة GEMINI_API_KEY أو GROQ_API_KEY في إعدادات Environment Variables داخل Vercel.", "provider": "Vercel-Unconfigured"}
