"""
[مصنع البيانات الاصطناعية عالية النقاء - Phi & DeepSeek-R1 Curriculum Factory]
يعمل في Colab فقط (معزول عن Vercel والحوارات العابرة) لتوليد بيانات تدريب
بأسلوب الفصول الدراسية (Phi) ومسارات التفكير المتحقق منها (DeepSeek-R1).
"""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from core.free_reasoning_engine import FreeAdaptiveReasoner
from core.distillation_guard_v2 import compute_semantic_similarity, check_data_poisoning_safety

POOL_PATH = Path("/content/drive/MyDrive/AdaptiveHybridAI/builds/golden_distill_pool.json")

def _load_pool() -> dict[str, Any]:
    POOL_PATH.parent.mkdir(parents=True, exist_ok=True)
    if POOL_PATH.exists():
        return json.loads(POOL_PATH.read_text(encoding="utf-8"))
    return {"sha256_ledger": [], "samples": []}

def synthesize_phi_r1_curriculum(topics: list[str], state_path: Path) -> list[dict[str, Any]]:
    """يولّد عينات تدريب بأسلوب Phi (شروحات كتابية نقية) + DeepSeek-R1 (مسار تفكير <think>)."""
    reasoner = FreeAdaptiveReasoner(state_path=state_path)
    pool = _load_pool()
    accepted_batch = []

    for topic in topics:
        curriculum_prompt = (
            f"اكتب وحدة تعليمية عالية النقاء حول: ({topic}).\n"
            "التزم بهيكلة المعرفة العميقة المستلهمة من نماذج Phi و DeepSeek-R1:\n"
            "1. ابدأ بوسم <think> وحلّل فيه المبادئ الأولى، الافتراضات الخفية، والحالات الحدية خطوة بخطوة، ثم أغلقه بـ </think>.\n"
            "2. بعد </think>، قدّم الشرح الصافي والدقيق بأسلوب فصل دراسي محكم خالٍ من الحشو والإنشاء."
        )

        res = reasoner.reason(message=curriculum_prompt, history=[], deep_thinking=True)
        ans = (res.get("answer") or "").strip()

        # بوابة جودة صارمة (Rejection Sampling)
        if len(ans) < 200 or "<think>" not in ans or "</think>" not in ans:
            continue

        safe_ok, _ = check_data_poisoning_safety(topic, ans)
        if not safe_ok:
            continue

        sha = hashlib.sha256(f"{topic.strip()}::{ans}".encode("utf-8")).hexdigest()
        if sha in pool["sha256_ledger"]:
            continue

        is_dup = any(
            compute_semantic_similarity(topic, existing.get("prompt", "")) >= 0.80
            for existing in pool["samples"][-200:]
        )
        if is_dup:
            continue

        record = {
            "sha256": sha,
            "style": "Phi-R1-Trace",
            "prompt": topic.strip(),
            "response": ans,
            "teacher": res.get("provider", "Cloud-Teacher"),
        }
        pool["sha256_ledger"].append(sha)
        pool["samples"].append(record)
        accepted_batch.append(record)

    POOL_PATH.write_text(json.dumps(pool, ensure_ascii=False, indent=2), encoding="utf-8")
    return accepted_batch
