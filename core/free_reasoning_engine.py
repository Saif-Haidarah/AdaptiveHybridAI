from __future__ import annotations
import base64, json, os, urllib.request
from pathlib import Path
from typing import Any
from core.storage_and_telemetry import load_state, save_state_atomic

GEMINI_HOST = base64.b64decode("Z2VuZXJhdGl2ZWxhbmd1YWdlLmdvb2dsZWFwaXMuY29t").decode()
GROQ_HOST = base64.b64decode("YXBpLmdyb3EuY29t").decode()

def _get_secret(name: str) -> str:
    val = os.environ.get(name, "").strip()
    if val:
        return val
    try:
        from google.colab import userdata
        return (userdata.get(name) or "").strip()
    except Exception:
        return ""

def _http_json(url: str, method: str = "GET", headers: dict[str, str] | None = None, body: dict | None = None, timeout: int = 40) -> dict[str, Any]:
    req_headers = {"Content-Type": "application/json", "User-Agent": "AdaptiveHybridAI/3.0", **(headers or {})}
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))

def _discover_text_gemini(api_key: str) -> list[str]:
    try:
        data = _http_json(f"https://{GEMINI_HOST}/v1beta/models", headers={"x-goog-api-key": api_key}, timeout=10)
        excluded = ("embedding", "tts", "audio", "image", "vision", "aqa", "robotics")
        models = [
            m["name"].replace("models/", "") for m in data.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", []) and not any(ex in m["name"].lower() for ex in excluded)
        ]
        preferred = [m for m in reversed(models) if any(k in m for k in ("flash", "pro", "gemma"))]
        return preferred or list(reversed(models))
    except Exception:
        return []

def _discover_text_groq(api_key: str) -> list[str]:
    try:
        data = _http_json(f"https://{GROQ_HOST}/openai/v1/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=10)
        excluded = ("whisper", "guard", "tts", "compound")
        models = [m["id"] for m in data.get("data", []) if not any(ex in m["id"].lower() for ex in excluded)]
        preferred = [m for m in models if any(k in m.lower() for k in ("gpt-oss", "llama-3.3", "qwen", "allam"))]
        return preferred + [m for m in models if m not in preferred]
    except Exception:
        return []

class FreeAdaptiveReasoner:
    def __init__(self, state_path: Path):
        self.state_path = state_path

    def _call_gemini_chain(self, api_key: str, sys_msg: str, messages: list[dict[str, str]], max_tokens: int, temp: float) -> tuple[str, str] | None:
        models = _discover_text_gemini(api_key)
        contents = [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]} for m in messages]
        for model_name in models[:4]:
            accumulated = ""
            working_contents = json.loads(json.dumps(contents))
            for _ in range(3):
                try:
                    payload = {
                        "systemInstruction": {"parts": [{"text": sys_msg}]},
                        "contents": working_contents,
                        "generationConfig": {"maxOutputTokens": max_tokens, "temperature": temp},
                    }
                    res = _http_json(f"https://{GEMINI_HOST}/v1beta/models/{model_name}:generateContent", method="POST", headers={"x-goog-api-key": api_key}, body=payload, timeout=45)
                    cand = (res.get("candidates") or [{}])[0]
                    chunk = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
                    if chunk:
                        accumulated += chunk
                        if cand.get("finishReason", "STOP") != "MAX_TOKENS":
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

    def _call_groq_chain(self, api_key: str, sys_msg: str, messages: list[dict[str, str]], max_tokens: int, temp: float) -> tuple[str, str] | None:
        models = _discover_text_groq(api_key)
        full_msgs = [{"role": "system", "content": sys_msg}] + messages
        for model_name in models[:4]:
            try:
                res = _http_json(f"https://{GROQ_HOST}/openai/v1/chat/completions", method="POST", headers={"Authorization": f"Bearer {api_key}"}, body={"model": model_name, "messages": full_msgs, "max_tokens": max_tokens, "temperature": temp}, timeout=45)
                txt = res["choices"][0]["message"]["content"].strip()
                if txt:
                    return txt, f"Groq ({model_name})"
            except Exception:
                continue
        return None

    def reason(self, message: str, history: list[dict[str, str]] | None = None, deep_thinking: bool = True) -> dict[str, Any]:
        state = load_state(self.state_path, default_state={})
        past_dialogue = state.get("contextual_dialogue", [])
        effective_history = history[-8:] if history else [
            item for turn in past_dialogue[-4:]
            for item in ({"role": "user", "content": turn.get("user", "")}, {"role": "assistant", "content": turn.get("assistant", "")})
        ]
        effective_history.append({"role": "user", "content": message})

        directive = (
            "منهجيتك الذهنية: لا تعتمد على القوالب الجامدة، بل فكّر بالتجريد وبناء الفرضيات واختبارها نقدياً: "
            "عند مواجهة فرضية غير مؤكدة، فكّك افتراضاتها الخفية، واختبر الاتساق المنطقي أو الرقمي لكل فرضية، "
            "وابحث عن أقوى اعتراض ممكن عليها قبل صياغة استنتاجك النهائي. وإذا كانت الرسالة تحية عادية، رد بود واختصار طبيعي."
        )
        max_toks = 4096 if deep_thinking else 1024
        temp = 0.52 if deep_thinking else 0.30
        g_key = _get_secret("GEMINI_API_KEY") or _get_secret("GOOGLE_API_KEY")
        q_key = _get_secret("GROQ_API_KEY")

        result = self._call_gemini_chain(g_key, directive, effective_history, max_toks, temp) if g_key else None
        if not result and q_key:
            result = self._call_groq_chain(q_key, directive, effective_history, max_toks, temp)
        if not result:
            return {"answer": "⚠️ تعذر الحصول على رد نصي من المزودات حالياً.", "provider": "Offline-Fallback"}

        answer, provider_label = result
        past_dialogue.append({"user": message, "assistant": answer, "provider": provider_label})
        state["contextual_dialogue"] = past_dialogue[-40:]
        save_state_atomic(state, self.state_path)
        return {"answer": answer, "provider": provider_label}
