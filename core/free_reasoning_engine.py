"""
[المنسّق المعرفي الموحد - Unified Free Abstraction & Reasoning Engine]
يدير دورة التفكير الكاملة:
1. سحب المفاتيح بأمان من Colab Secrets / Environment.
2. الاكتشاف الحي للموديلات المتاحة (Zero Hardcoded Models).
3. التبديل التلقائي بين المزودات + الاستكمال التسلسلي عند انقطاع التوكن.
4. حفظ السياق التراكمي في STATE.json دون أي قوالب جامدة.
"""
from __future__ import annotations
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from core.storage_and_telemetry import load_state, save_state_atomic

def _get_secret(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    try:
        from google.colab import userdata
        return (userdata.get(name) or "").strip()
    except Exception:
        return ""

def _http_json(url: str, method: str = "GET", headers: dict[str, str] | None = None, body: dict | None = None, timeout: int = 35) -> dict[str, Any]:
    req_headers = {"Content-Type": "application/json", **(headers or {})}
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def _discover_gemini_models(api_key: str) -> list[str]:
    try:
        data = _http_json("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": api_key}, timeout=10)
        models = [
            m["name"].replace("models/", "")
            for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", []) and "embedding" not in m.get("name", "")
        ]
        return list(reversed(models))
    except Exception:
        return []

def _discover_groq_models(api_key: str) -> list[str]:
    try:
        data = _http_json("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=10)
        return [
            m["id"] for m in data.get("data", [])
            if not any(x in m["id"].lower() for x in ("whisper", "guard", "tts"))
        ]
    except Exception:
        return []

class FreeAdaptiveReasoner:
    def __init__(self, state_path: Path):
        self.state_path = state_path

    def _call_gemini_chain(self, api_key: str, system_msg: str, messages: list[dict[str, str]], max_tokens: int) -> tuple[str, str] | None:
        models = _discover_gemini_models(api_key)
        contents = [
            {"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
            for m in messages
        ]
        for model_name in models[:4]:
            accumulated = ""
            working_contents = json.loads(json.dumps(contents))
            for _ in range(3):  # دعم الاستكمال التلقائي حتى 3 مقاطع عند MAX_TOKENS
                try:
                    payload = {
                        "systemInstruction": {"parts": [{"text": system_msg}]},
                        "contents": working_contents,
                        "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.35},
                    }
                    res = _http_json(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
                        method="POST",
                        headers={"x-goog-api-key": api_key},
                        body=payload,
                        timeout=45,
                    )
                    cand = (res.get("candidates") or [{}])[0]
                    parts = cand.get("content", {}).get("parts", [])
                    chunk = "".join(p.get("text", "") for p in parts)
                    reason = cand.get("finishReason", "STOP")
                    if chunk:
                        accumulated += chunk
                        if reason != "MAX_TOKENS":
                            return accumulated.strip(), f"Gemini ({model_name})"
                        working_contents.append({"role": "model", "parts": [{"text": chunk}]})
                        working_contents.append({"role": "user", "parts": [{"text": "أكمل من آخر حرف توقفت عنده بالضبط دون تكرار أي كلمة."}]})
                    else:
                        break
                except Exception:
                    break
            if accumulated.strip():
                return accumulated.strip(), f"Gemini ({model_name})"
        return None

    def _call_groq_chain(self, api_key: str, system_msg: str, messages: list[dict[str, str]], max_tokens: int) -> tuple[str, str] | None:
        models = _discover_groq_models(api_key)
        full_msgs = [{"role": "system", "content": system_msg}] + messages
        for model_name in models[:4]:
            try:
                res = _http_json(
                    "https://api.groq.com/openai/v1/chat/completions",
                    method="POST",
                    headers={"Authorization": f"Bearer {api_key}"},
                    body={"model": model_name, "messages": full_msgs, "max_tokens": max_tokens, "temperature": 0.35},
                    timeout=45,
                )
                txt = res["choices"][0]["message"]["content"].strip()
                if txt:
                    return txt, f"Groq ({model_name})"
            except Exception:
                continue
        return None

    def reason(self, message: str, history: list[dict[str, str]] | None = None, deep_thinking: bool = True) -> dict[str, Any]:
        state = load_state(self.state_path, default_state={})
        past_dialogue = state.get("contextual_dialogue", [])

        # بناء سياق الحوار التراكمي تلقائياً من الذاكرة أو من الوسيط الممرر
        effective_history: list[dict[str, str]] = []
        if history:
            effective_history = history[-8:]
        else:
            for turn in past_dialogue[-4:]:
                effective_history.append({"role": "user", "content": turn.get("user", "")})
                effective_history.append({"role": "assistant", "content": turn.get("assistant", "")})

        effective_history.append({"role": "user", "content": message})

        system_directive = (
            "أنت عقل تحليلي حر قادر على التجريد، بناء الفرضيات، الاستدلال المنطقي، والبحث في أي مجال معرفي. "
            "تفاعل بذكاء طبيعي يتناسب مع سياق الحديث: "
            "إذا كان الحوار تحية عادية فكن طبيعياً وموجزاً، "
            "وإذا كان سؤالاً فلسفياً أو علمياً فغص في جوهر الفكرة، جرّد افتراضاتها، وميّز بين المستويات المنطقية والفيزيائية بعمق دون أي قوالب جامدة أو أكواد غير مطلوبة."
        )

        max_toks = 4096 if deep_thinking else 1024
        g_key = _get_secret("GEMINI_API_KEY") or _get_secret("GOOGLE_API_KEY")
        q_key = _get_secret("GROQ_API_KEY")

        result = None
        if g_key:
            result = self._call_gemini_chain(g_key, system_directive, effective_history, max_toks)
        if not result and q_key:
            result = self._call_groq_chain(q_key, system_directive, effective_history, max_toks)

        if not result:
            return {
                "answer": "⚠️ لم يتم العثور على مفتاح نشط (GEMINI_API_KEY أو GROQ_API_KEY) في Colab Secrets أو تعذر الاتصال بالشبكة.",
                "provider": "Offline-Fallback",
            }

        answer, provider_label = result
        past_dialogue.append({"user": message, "assistant": answer, "provider": provider_label})
        state["contextual_dialogue"] = past_dialogue[-40:]
        save_state_atomic(state, self.state_path)

        return {"answer": answer, "provider": provider_label}
