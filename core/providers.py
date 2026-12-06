from __future__ import annotations
"""
[الطبقة 2: المزودات السحابية والمحلية]
إدارة الاتصال المجاني بـ Gemini والنماذج المحلية وضغط السياق الذكي.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import re
import sys
from typing import Any
from urllib import request

PROJECT_ROOT = "/content/drive/MyDrive/AdaptiveHybridAI"
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.memory_engine import SixLayerMemoryStore, evaluate_memory_guardrail, persist_memory_to_state
from core.storage_and_telemetry import load_state, save_state_atomic

# عقد تعليمي وتقني موحد يخدم الشرح في الرياضيات والفيزياء والكيمياء والبرمجة ومخططات Mermaid
# مع ضبط الإيجاز لتقليل استهلاك التوكن وتفادي تداخل فلسفات النماذج.
TEACHING_STEM_CONTRACT = (
    "You are a concise, rigorous STEM and software tutor. "
    "Use clear Markdown, exact math/physics/chemistry notation, and valid mermaid code blocks when helpful. "
    "Explain step by step concisely without filler. Ground claims in provided reference snippets when present."
)

# نماذج غير مناسبة لتوليد الشرح النصي أو الكود في Groq.
NON_CHAT_MODEL_MARKERS: tuple[str, ...] = (
    "whisper",
    "orpheus",
    "prompt-guard",
    "guard",
    "tts",
    "stt",
    "embedding",
)


@dataclass
class ProviderSpec:
    """
    يعرّف مواصفات مزوّد مجاني مع دعم اكتشاف النماذج ديناميكياً وضبط ميزانية التوكن.
    وُضع لتجاوز تغير أسماء النماذج في Groq وOpenShare والحفاظ على كفاءة الحصص المجانية.
    """

    name: str
    kind: str
    secret_key_name: str
    endpoint_url: str
    default_model: str
    fallback_models: list[str] = field(default_factory=list)
    reasoning_focused: bool = False
    estimated_model_gb: float = 1.5
    free_tier: bool = True
    max_output_tokens: int = 768


FREE_AND_REASONING_PROVIDERS: dict[str, ProviderSpec] = {
    "gemini": ProviderSpec(
        name="gemini",
        kind="free_api",
        secret_key_name="GEMINI_API_KEY",
        endpoint_url='https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
        default_model="gemini-2.5-flash",
        fallback_models=["gemini-2.0-flash-lite", "gemini-2.5-flash-lite"],
        reasoning_focused=True,
        estimated_model_gb=0.2,
        free_tier=True,
        max_output_tokens=768,
    ),
    "groq": ProviderSpec(
        name="groq",
        kind="free_api",
        secret_key_name="GROQ_API_KEY",
        endpoint_url='https://api.groq.com/openai/v1/chat/completions',
        default_model="openai/gpt-oss-20b",
        fallback_models=["openai/gpt-oss-120b", "allam-2-7b"],
        reasoning_focused=True,
        estimated_model_gb=0.2,
        free_tier=True,
        max_output_tokens=768,
    ),
    "openshare": ProviderSpec(
        name="openshare",
        kind="free_api",
        secret_key_name="OPENSHARE_API_KEY",
        endpoint_url='https://api.openshare.ai/v1/chat/completions',
        default_model="openshare-free",
        fallback_models=[],
        reasoning_focused=False,
        estimated_model_gb=0.2,
        free_tier=True,
        max_output_tokens=768,
    ),
    "deepseek_v1": ProviderSpec(
        name="deepseek_v1",
        kind="reasoning_local_or_api",
        secret_key_name="DEEPSEEK_API_KEY",
        endpoint_url='https://api.deepseek.com/v1/chat/completions',
        default_model="deepseek-chat",
        fallback_models=["deepseek-reasoner"],
        reasoning_focused=True,
        estimated_model_gb=2.2,
        free_tier=True,
        max_output_tokens=900,
    ),
    "phi": ProviderSpec(
        name="phi",
        kind="reasoning_local_or_api",
        secret_key_name="PHI_API_KEY",
        endpoint_url='http://localhost:11434/api/chat',
        default_model="phi4-mini",
        fallback_models=[],
        reasoning_focused=True,
        estimated_model_gb=2.5,
        free_tier=True,
        max_output_tokens=768,
    ),
}


def _tokenize_terms(text: str) -> set[str]:
    """
    يستخرج الكلمات والرموز التقنية المهمة من النص لتقييم التطابق الدقيق.
    وُضع لأن RAG التقليدي قد يغفل المصطلحات الدقيقة أو الرموز العلمية عند الاعتماد على التشابه وحده.
    """
    tokens = re.findall(r"[\w\u0600-\u06FF+-]{2,}", text.lower())
    return {t for t in tokens if len(t) >= 2}


def rank_reference_chunks(
    query: str,
    chunks: list[str] | list[dict[str, str]],
    top_k: int = 4,
) -> list[str]:
    """
    يرتب المقتطفات المرجعية (من كتب أو fetch أو SearXNG أو embedding) بترتيب هجين يوازن التغطية والإيجاز.
    وُضع كبديل عملي أكثر دقة وكفاءة للتوكن من RAG البسيط عبر انتقاء أكثر المقاطع صلة وإسناد مصدرها.
    """
    query_terms = _tokenize_terms(query)
    if not query_terms or not chunks:
        return []

    scored: list[tuple[float, str]] = []
    for item in chunks:
        if isinstance(item, dict):
            source = str(item.get("source", "ref")).strip()
            body = " ".join(str(item.get("text", "")).split())
        else:
            source = "ref"
            body = " ".join(str(item).split())

        if not body:
            continue

        chunk_terms = _tokenize_terms(body)
        if not chunk_terms:
            continue

        overlap = len(query_terms & chunk_terms)
        jaccard = overlap / max(1, len(query_terms | chunk_terms))
        coverage = overlap / max(1, len(query_terms))
        length_penalty = 1.0 / (1.0 + math.log1p(len(body) / 250.0))
        score = (0.55 * coverage) + (0.35 * jaccard) + (0.10 * length_penalty)

        if score > 0:
            scored.append((score, f"[{source}] {body[:420]}"))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    selected: list[str] = []
    seen: set[str] = set()
    for _, formatted in scored:
        if formatted not in seen:
            seen.add(formatted)
            selected.append(formatted)
        if len(selected) >= top_k:
            break
    return selected


def get_colab_secret(secret_name: str) -> str | None:
    """
    يقرأ مفتاح API من Colab Secrets أولاً ثم من متغيرات البيئة كبديل آمن.
    وُضع لتجنب تضمين المفاتيح داخل الكود أو حفظها في STATE.json.
    """
    try:
        from google.colab import userdata  # type: ignore

        val = userdata.get(secret_name)
        if val and str(val).strip():
            return str(val).strip()
    except Exception:
        pass

    env_val = os.environ.get(secret_name)
    if env_val and env_val.strip():
        return env_val.strip()
    return None


def discover_chat_models(spec: ProviderSpec, api_key: str, timeout_sec: int = 12) -> list[str]:
    """
    يجلب النماذج النصية النشطة من مزوّد متوافق مع OpenAI مثل Groq ويبني قائمة مرتبة دون 404.
    وُضع لأن نماذج Groq وOpenShare تتغير باستمرار مع ضرورة استبعاد النماذج الصوتية أو الحماية.
    """
    fallback_chain = [spec.default_model] + [m for m in spec.fallback_models if m != spec.default_model]
    if "chat/completions" not in spec.endpoint_url:
        return fallback_chain

    models_url = spec.endpoint_url.split("/chat/completions")[0] + "/models"
    req = request.Request(
        models_url,
        method="GET",
        headers={
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "AdaptiveHybridAI-Colab/1.0",
        },
    )
    try:
        with request.urlopen(req, timeout=timeout_sec) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            raw_ids = [
                str(item.get("id"))
                for item in payload.get("data", [])
                if isinstance(item, dict) and item.get("id")
            ]
            text_models = [
                m for m in raw_ids
                if not any(marker in m.lower() for marker in NON_CHAT_MODEL_MARKERS)
            ]
            ordered: list[str] = []
            for preferred in fallback_chain:
                if preferred in text_models and preferred not in ordered:
                    ordered.append(preferred)
            for m in text_models:
                if m not in ordered:
                    ordered.append(m)
            return ordered if ordered else fallback_chain
    except Exception:
        return fallback_chain


def compress_prompt_with_references(
    prompt: str,
    reference_snippets: list[str] | list[dict[str, str]] | None = None,
    max_chars: int = 2400,
) -> str:
    """
    يدمج السؤال مع أكثر المقتطفات المرجعية صلة ويضغطها بكفاءة لتقليل استهلاك التوكن.
    وُضع لإتاحة الاستناد إلى الكتب ونتائج fetch أو SearXNG دون إغراق السياق.
    """
    clean_prompt = "\n".join(line.strip() for line in prompt.strip().splitlines() if line.strip())
    refs_section = ""
    if reference_snippets:
        ranked = rank_reference_chunks(clean_prompt, reference_snippets, top_k=4)
        if ranked:
            refs_section = "\n[Ranked References]\n" + "\n".join(f"- {r}" for r in ranked)

    combined = f"{clean_prompt}{refs_section}".strip()
    if len(combined) <= max_chars:
        return combined

    head_len = int(max_chars * 0.65)
    tail_len = max_chars - head_len - 28
    return f"{combined[:head_len]}\n...[trimmed for tokens]...\n{combined[-tail_len:]}"


def list_configured_free_providers() -> dict[str, bool]:
    """
    يفحص توفر مفاتيح API المخزنة في Colab لكل مزوّد دون إظهار قيمة المفتاح.
    وُضع لتمكين التوجيه من معرفة المزوّدات المجانية الجاهزة فعلياً.
    """
    return {
        name: bool(get_colab_secret(spec.secret_key_name))
        for name, spec in FREE_AND_REASONING_PROVIDERS.items()
    }


def select_provider_for_task(
    needs_reasoning: bool = False,
    requested_ctx: int = 4096,
) -> ProviderSpec:
    """
    يختار المزوّد المجاني المهيأ الأنسب للمهمة مع مراعاة التفكير وحارس الذاكرة.
    وُضع لتفضيل المزوّدات الجاهزة وتجنب الوقوف عند مزوّد غير مهيأ.
    """
    configured = list_configured_free_providers()

    if needs_reasoning:
        for candidate_name in ("gemini", "groq", "deepseek_v1", "phi"):
            spec = FREE_AND_REASONING_PROVIDERS[candidate_name]
            guard = evaluate_memory_guardrail(
                model_size_gb=spec.estimated_model_gb,
                requested_ctx=requested_ctx,
            )
            if configured.get(candidate_name) and guard.allowed:
                return spec

    for free_name in ("gemini", "groq", "openshare"):
        if configured.get(free_name):
            return FREE_AND_REASONING_PROVIDERS[free_name]

    return FREE_AND_REASONING_PROVIDERS["gemini"]


def _build_provider_failover_order(primary_spec: ProviderSpec) -> list[ProviderSpec]:
    """
    يرتب قائمة المزوّدات البديلة بحيث يبدأ بالمزوّد الأساسي ثم ينتقل إلى Groq وباقي المزوّدات المهيأة.
    وُضع لضمان استمرار الشرح والبرمجة حتى عند حد المعدل في مزوّد واحد.
    """
    configured = list_configured_free_providers()
    order: list[ProviderSpec] = [primary_spec]
    for fallback_name in ("groq", "gemini", "openshare", "deepseek_v1"):
        spec = FREE_AND_REASONING_PROVIDERS[fallback_name]
        if spec.name != primary_spec.name and configured.get(spec.name):
            order.append(spec)
    return order


def call_gemini_with_model_fallback(
    spec: ProviderSpec,
    api_key: str,
    prompt: str,
    reference_snippets: list[str] | list[dict[str, str]] | None = None,
    max_output_tokens: int | None = None,
    timeout_sec: int = 30,
) -> tuple[str, dict[str, int], str]:
    """
    يستدعي Gemini مع نماذج بديلة وعقد تعليمي منضبط لضمان وضوح الشرح وكفاءة التوكن.
    وُضع لتقديم شرح تعليمي ومخططات دقيقة دون إهدار رصيد الحصة المجانية.
    """
    token_cap = max_output_tokens or spec.max_output_tokens
    prepared_prompt = compress_prompt_with_references(prompt, reference_snippets=reference_snippets)
    models_to_try = [spec.default_model] + [m for m in spec.fallback_models if m != spec.default_model]

    last_err: Exception | None = None
    for model_name in models_to_try:
        endpoint = spec.endpoint_url.format(model=model_name)
        payload = {
            "systemInstruction": {"parts": [{"text": TEACHING_STEM_CONTRACT}]},
            "contents": [{"role": "user", "parts": [{"text": prepared_prompt}]}],
            "generationConfig": {"temperature": 0.25, "maxOutputTokens": token_cap},
        }
        req = request.Request(
            f"{endpoint}?key={api_key}",
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with request.urlopen(req, timeout=timeout_sec) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                candidates = body.get("candidates", [])
                text_out = ""
                if candidates and isinstance(candidates, list):
                    parts = candidates[0].get("content", {}).get("parts", [])
                    text_out = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
                usage = body.get("usageMetadata", {}) or {}
                stats = {
                    "prompt_tokens": int(usage.get("promptTokenCount", 0) or 0),
                    "output_tokens": int(usage.get("candidatesTokenCount", 0) or 0),
                    "total_tokens": int(usage.get("totalTokenCount", 0) or 0),
                }
                return text_out.strip(), stats, model_name
        except Exception as exc:
            last_err = exc
            continue

    raise RuntimeError(f"All Gemini models failed: {last_err}")


def call_openai_compatible_with_fallback(
    spec: ProviderSpec,
    api_key: str,
    prompt: str,
    reference_snippets: list[str] | list[dict[str, str]] | None = None,
    max_output_tokens: int | None = None,
    timeout_sec: int = 30,
) -> tuple[str, dict[str, int], str]:
    """
    يستدعي مزوّداً متوافقاً مع OpenAI (مثل Groq وOpenShare) مع اكتشاف النماذج النصية ديناميكياً.
    وُضع لتجاوز تغير أسماء النماذج المستمر في Groq وتفادي حدود المعدل بأقل استهلاك للتوكن.
    """
    token_cap = max_output_tokens or spec.max_output_tokens
    prepared_prompt = compress_prompt_with_references(prompt, reference_snippets=reference_snippets)
    models_to_try = discover_chat_models(spec=spec, api_key=api_key)

    last_err: Exception | None = None
    for model_name in models_to_try:
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": TEACHING_STEM_CONTRACT},
                {"role": "user", "content": prepared_prompt},
            ],
            "temperature": 0.25,
            "max_tokens": token_cap,
        }
        req = request.Request(
            spec.endpoint_url,
            data=json.dumps(payload).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "AdaptiveHybridAI-Colab/1.0",
            },
        )
        try:
            with request.urlopen(req, timeout=timeout_sec) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                choices = body.get("choices", [])
                content_out = ""
                if choices and isinstance(choices, list):
                    content_out = str(choices[0].get("message", {}).get("content", "") or "")
                usage = body.get("usage", {}) or {}
                stats = {
                    "prompt_tokens": int(usage.get("prompt_tokens", 0) or 0),
                    "output_tokens": int(usage.get("completion_tokens", 0) or 0),
                    "total_tokens": int(usage.get("total_tokens", 0) or 0),
                }
                return content_out.strip(), stats, model_name
        except Exception as exc:
            last_err = exc
            continue

    raise RuntimeError(f"All models failed on {spec.name}: {last_err}")


def execute_provider_step(
    prompt: str,
    reference_snippets: list[str] | list[dict[str, str]] | None = None,
    url: str | None = None,
    searxng_url: str | None = None,
    needs_reasoning: bool = False,
    requested_ctx: int = 4096,
    max_output_tokens: int = 768,
    state_path: Path | None = None,
    dry_run_if_missing_key: bool = True,
) -> dict[str, Any]:
    """
    ينفّذ خطوة تعليمية أو برمجية مع تفعيل كسول للبحث/الجلب عند تمرير url أو searxng_url فقط.
    وُضع لتجنب استهلاك الرام في الخلفية وتمرير المقاطع المفلترة إلى الترتيب الهجين قبل الاستدعاء.
    """
    merged_refs: list[str | dict[str, str]] = list(reference_snippets or [])
    if url or searxng_url:
        # استيراد كسول داخل المسار المطلوب فقط حتى لا يُحمّل كود الشبكة عند عدم الحاجة.
        from core.web_research import fetch_url_chunks_lazy, query_searxng_lazy

        if url:
            merged_refs.extend(fetch_url_chunks_lazy(url=url))
        if searxng_url:
            merged_refs.extend(query_searxng_lazy(searxng_base_url=searxng_url, query=prompt))

    refs_for_call = merged_refs if merged_refs else None
    refs_count = len(merged_refs)
    primary_spec = select_provider_for_task(needs_reasoning=needs_reasoning, requested_ctx=requested_ctx)
    failover_chain = _build_provider_failover_order(primary_spec)

    result_record: dict[str, Any] | None = None
    failover_notes: list[str] = []

    for candidate_spec in failover_chain:
        api_key = get_colab_secret(candidate_spec.secret_key_name)
        if not api_key:
            continue

        try:
            if candidate_spec.name == "gemini":
                reply_text, token_stats, used_model = call_gemini_with_model_fallback(
                    spec=candidate_spec,
                    api_key=api_key,
                    prompt=prompt,
                    reference_snippets=refs_for_call,
                    max_output_tokens=max_output_tokens,
                )
            else:
                reply_text, token_stats, used_model = call_openai_compatible_with_fallback(
                    spec=candidate_spec,
                    api_key=api_key,
                    prompt=prompt,
                    reference_snippets=refs_for_call,
                    max_output_tokens=max_output_tokens,
                )

            result_record = {
                "provider": candidate_spec.name,
                "model": used_model,
                "free_tier": candidate_spec.free_tier,
                "status": "completed",
                "failover_from": failover_notes if failover_notes else None,
                "references_count": refs_count,
                "secret_key_name": candidate_spec.secret_key_name,
                "token_stats": token_stats,
                "output_preview": reply_text[:500],
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            }
            break
        except Exception as exc:
            failover_notes.append(f"{candidate_spec.name}: {exc}")
            continue

    if result_record is None:
        if dry_run_if_missing_key:
            result_record = {
                "provider": primary_spec.name,
                "model": primary_spec.default_model,
                "free_tier": primary_spec.free_tier,
                "status": "ready_awaiting_secret",
                "failover_from": failover_notes if failover_notes else None,
                "references_count": refs_count,
                "secret_key_name": primary_spec.secret_key_name,
                "token_stats": {"prompt_tokens": 0, "output_tokens": 0, "total_tokens": 0},
                "output_preview": f"Add {primary_spec.secret_key_name} in Colab Secrets to call {primary_spec.name}.",
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            }
        else:
            raise RuntimeError(f"All providers failed: {failover_notes}")

    if state_path is not None:
        state = load_state(state_path, default_state={})
        state["last_provider_step"] = result_record
        save_state_atomic(state, state_path)

        refreshed = load_state(state_path, default_state={})
        mem = SixLayerMemoryStore.from_dict(refreshed.get("six_layer_memory"))
        mem.add_entry(
            layer="L5_execution_episodes",
            content=(
                f"Provider [{result_record['provider']}] ({result_record['model']}) -> "
                f"{result_record['status']}, tokens={result_record['token_stats'].get('total_tokens', 0)}."
            ),
            protected=False,
            metadata={"provider": result_record["provider"], "status": result_record["status"]},
        )
        persist_memory_to_state(mem, state_path)

    return result_record
