from __future__ import annotations
"""
[الطبقة 3: مستخلص المعرفة]
تحويل النصوص والأبحاث إلى ثلاثيات معرفية مركزة لتقليل استهلاك التوكنز.
"""
import json
from pathlib import Path
import re
from typing import Any
from core.contracts_v2 import KnowledgeTriplet
from core.providers import (
    FREE_AND_REASONING_PROVIDERS,
    _build_provider_failover_order,
    call_gemini_with_model_fallback,
    call_openai_compatible_with_fallback,
    get_colab_secret,
    select_provider_for_task,
)
from core.secure_research_v2 import safe_fetch_and_research
from core.triplet_memory_v2 import PriorityTripletStore

EXTRACTION_SYSTEM_PROMPT = """You are a strict Senior Software & Security Architect.
Extract ONLY high-value engineering facts, algorithms, complexity (Big-O), or security best practices from the text into compact English Knowledge Triplets.
Ignore fluff, ads, navigation text, or vague statements.
Return ONLY a valid JSON array of objects with exact keys: "subject", "predicate", "obj", "domain", "importance" (float 1.0 to 10.0).
Example:
[{"subject": "Parameterized Queries", "predicate": "prevents", "obj": "SQL Injection (SQLi)", "domain": "Security", "importance": 9.5}]
"""

def _parse_triplets_json(raw_text: str, source_url: str = "") -> list[KnowledgeTriplet]:
    match = re.search(r"\[.*\]", raw_text, flags=re.DOTALL)
    if not match:
        return []
    try:
        items = json.loads(match.group(0))
    except Exception:
        return []
    if not isinstance(items, list):
        return []

    triplets: list[KnowledgeTriplet] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        subj = " ".join(str(item.get("subject", "")).split())[:80]
        pred = " ".join(str(item.get("predicate", "")).split())[:50]
        obj = " ".join(str(item.get("obj", "")).split())[:120]
        if not (subj and pred and obj):
            continue
        imp = float(item.get("importance", 6.0))
        # بوابة جودة: تجاهل المعلومات الضعيفة أقل من 5.0
        if imp < 5.0:
            continue
        triplets.append(
            KnowledgeTriplet(
                subject=subj,
                predicate=pred,
                obj=obj,
                domain=str(item.get("domain", "STEM"))[:30],
                importance=min(10.0, imp),
                source_url=source_url,
            )
        )
    return triplets

def ingest_and_distill_triplets(
    query: str,
    state_path: Path,
    raw_texts: list[dict[str, Any]] | None = None,
    url: str | None = None,
    searxng_url: str | None = None,
    min_trust_score: float = 0.50,
) -> dict[str, Any]:
    """
    يجلب المصادر بأمان، يفلترها حسب الثقة، يستخلص ثلاثيات هندسية عالية الجودة، ويخزنها ذرياً.
    """
    chunks = list(raw_texts or [])
    if url or searxng_url:
        chunks.extend(safe_fetch_and_research(query=query, url=url, searxng_url=searxng_url))

    # 1. فلترة الجودة الأولية مجاناً قبل صرف أي توكن
    trusted_chunks = [
        c for c in chunks
        if float(c.get("trust_score", 0.6)) >= min_trust_score and len(c.get("text", "")) >= 40
    ]
    if not trusted_chunks:
        return {"status": "skipped_low_quality", "extracted": 0, "total_stored": 0}

    combined_source = "\n".join(f"- {c['text'][:450]}" for c in trusted_chunks[:5])
    primary_src = str(trusted_chunks[0].get("source", "curated_input"))

    prompt = (
        f"{EXTRACTION_SYSTEM_PROMPT}\n\n"
        f"Topic: {query}\n"
        f"Source Text:\n{combined_source}"
    )

    primary_spec = select_provider_for_task(needs_reasoning=False, requested_ctx=2048)
    failover_chain = _build_provider_failover_order(primary_spec)

    extracted_triplets: list[KnowledgeTriplet] = []
    used_provider = "none"

    for spec in failover_chain:
        api_key = get_colab_secret(spec.secret_key_name)
        if not api_key:
            continue
        try:
            if spec.name == "gemini":
                reply, _, _ = call_gemini_with_model_fallback(
                    spec=spec, api_key=api_key, prompt=prompt, max_output_tokens=450
                )
            else:
                reply, _, _ = call_openai_compatible_with_fallback(
                    spec=spec, api_key=api_key, prompt=prompt, max_output_tokens=450
                )
            extracted_triplets = _parse_triplets_json(reply, source_url=primary_src)
            used_provider = spec.name
            break
        except Exception:
            continue

    store = PriorityTripletStore(state_path=state_path)
    if extracted_triplets:
        total = store.upsert_triplets(extracted_triplets)
        return {
            "status": "distilled_and_stored",
            "provider": used_provider,
            "extracted": len(extracted_triplets),
            "total_stored": total,
            "preview": [t.to_compact_str() for t in extracted_triplets],
        }

    return {"status": "no_triplets_or_missing_api_key", "extracted": 0, "total_stored": 0}
