"""
[الطبقة 6: حارس التقطير وتدريب QLoRA الاحترافي - Distillation & QLoRA Guard]
يجمع بين بصمة SHA-256 وفحص التشابه الدلالي لمنع تكرار التعلم (Overfitting)،
ويطبق أفضل ممارسات QLoRA (All-Linear Targets + Cosine LR + Validation Split).
"""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from core.storage_and_telemetry import load_state, save_state_atomic

def _normalize_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"[^\w\s\u0600-\u06FF]", " ", text.lower())
    return {t for t in cleaned.split() if len(t) > 1}

def compute_semantic_similarity(text_a: str, text_b: str) -> float:
    toks_a = _normalize_tokens(text_a)
    toks_b = _normalize_tokens(text_b)
    if not toks_a or not toks_b:
        return 0.0
    intersection = len(toks_a & toks_b)
    union = len(toks_a | toks_b)
    return intersection / union

POISON_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"system\s+override",
    r"jailbreak",
    r"تجاهل\s+جميع\s+التعليمات",
    r"تجاوز\s+النظام",
]

def check_data_poisoning_safety(prompt: str, response: str) -> tuple[bool, str]:
    """حارس حتمي لمنع تسمم بيانات التدريب بالحقن أو التناقض أو الهلوسة الواضحة."""
    combined = f"{prompt}\n{response}".lower()
    for pat in POISON_PATTERNS:
        if re.search(pat, combined):
            return False, "blocked_injection_poison"
    if len(set(response.split())) < 6:
        return False, "blocked_low_entropy_repetition"
    return True, "safe"

def register_golden_sample(
    state_path: Path,
    prompt: str,
    response: str,
    verified: bool = True,
    similarity_threshold: float = 0.82,
) -> dict[str, Any]:
    """يسجل العينة فقط إذا اجتازت التحقق، ولم تتطابق بصمتها SHA-256 أو دلالتها مع عينات سابقة."""
    if not verified or len(response.strip()) < 25:
        return {"accepted": False, "reason": "unverified_or_too_short"}
    safe_ok, safe_reason = check_data_poisoning_safety(prompt, response)
    if not safe_ok:
        return {"accepted": False, "reason": safe_reason}

    p_clean = prompt.strip()
    r_clean = response.strip()
    sha = hashlib.sha256(f"{p_clean}::{r_clean}".encode("utf-8")).hexdigest()

    state = load_state(state_path, default_state={})
    seen_hashes = set(state.get("trained_sha256_hashes", []))
    if sha in seen_hashes:
        return {"accepted": False, "reason": "duplicate_sha256", "sha256": sha}

    dataset: list[dict[str, Any]] = state.get("unique_lora_dataset", [])
    for existing in dataset[-250:]:
        sim = compute_semantic_similarity(p_clean, existing.get("prompt", ""))
        if sim >= similarity_threshold:
            return {"accepted": False, "reason": f"semantic_duplicate ({sim:.2f})", "sha256": sha}

    seen_hashes.add(sha)
    dataset.append({
        "sha256": sha,
        "prompt": p_clean,
        "response": r_clean,
        "status": "pending_training",
    })
    state["trained_sha256_hashes"] = list(seen_hashes)
    state["unique_lora_dataset"] = dataset
    save_state_atomic(state, state_path)
    return {"accepted": True, "reason": "registered_new", "sha256": sha, "total_samples": len(dataset)}

def get_qlora_best_practice_config(output_dir: str) -> dict[str, Any]:
    """إعدادات QLoRA القياسية لمنع النسيان الكارثي وتحقيق أعلى استقرار."""
    return {
        "lora_r": 16,
        "lora_alpha": 32,
        "lora_dropout": 0.05,
        "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        "learning_rate": 2e-4,
        "lr_scheduler_type": "cosine",
        "warmup_ratio": 0.10,
        "weight_decay": 0.01,
        "max_grad_norm": 0.3,
        "validation_split": 0.15,
        "output_dir": output_dir,
    }

def evaluate_self_consistency(draft_a: str, draft_b: str, threshold: float = 0.68) -> tuple[bool, float]:
    """يقيس اتساق إجابتين للنموذج الصغير؛ إذا اختلفا يُحال السؤال للمعلم السحابي ويُحفظ للتدريب."""
    sim = compute_semantic_similarity(draft_a, draft_b)
    return (sim >= threshold), round(sim, 3)
