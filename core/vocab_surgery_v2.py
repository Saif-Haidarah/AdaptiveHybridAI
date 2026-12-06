from __future__ import annotations
"""
[الطبقة 6: جراحة المفردات العربية]
تحسين تمثيل الرموز العربية في النماذج المحلية.
"""
from collections import Counter
from pathlib import Path
import re
from typing import Any

from core.storage_and_telemetry import load_state, measure_hardware

def extract_frequent_arabic_tokens(state_path: Path, min_freq: int = 2, top_n: int = 200) -> list[str]:
    """
    يستخرج أكثر الكلمات والمصطلحات العربية تكراراً من ذاكرة الجلسة والملخصات
    لتجهيزها للإضافة إلى قاموس النموذج وتقليل استهلاك التوكنز.
    """
    state = load_state(state_path, default_state={})
    text_pool = str(state.get("rolling_context_v2", "")) + " " + str(state.get("knowledge_triplets_v2", ""))
    arabic_words = re.findall(r"[\u0621-\u064A]{4,}", text_pool)
    counts = Counter(arabic_words)
    return [word for word, freq in counts.most_common(top_n) if freq >= min_freq]

def expand_qwen_arabic_vocab_smart(
    base_model_id: str,
    new_arabic_tokens: list[str],
    output_dir: Path,
) -> dict[str, Any]:
    """
    يوسّع قاموس Qwen بكلمات عربية جديدة مع تهيئة أوزانها بمتوسط أوزان أجزائها الفرعية
    (Mean Subword Initialization) حتى يفهمها النموذج فوراً دون فقدان ذكائه.
    """
    hw = measure_hardware()
    if float(hw.get("ram_available_gb") or 0.0) < 6.5:
        return {
            "status": "skipped_low_ram",
            "reason": "تعديل أوزان التضمين يتطلب >= 6.5 GB RAM متاحة.",
        }

    if not new_arabic_tokens:
        return {"status": "skipped_no_tokens", "reason": "لا توجد كلمات عربية جديدة كافية."}

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(base_model_id, trust_remote_code=True)
    added_count = tokenizer.add_tokens(new_arabic_tokens)
    if added_count == 0:
        return {"status": "already_exists", "added": 0}

    model = AutoModelForCausalLM.from_pretrained(
        base_model_id, torch_dtype=torch.float16, device_map="cpu", trust_remote_code=True
    )
    model.resize_token_embeddings(len(tokenizer))

    # تهيئة ذكية للأوزان الجديدة بمتوسط أوزان الحروف/المقاطع الأصلية
    input_embeddings = model.get_input_embeddings().weight.data
    output_embeddings = model.get_output_embeddings().weight.data

    with torch.no_grad():
        for tok_str in new_arabic_tokens:
            new_id = tokenizer.convert_tokens_to_ids(tok_str)
            sub_ids = tokenizer.encode(tok_str, add_special_tokens=False)
            if len(sub_ids) > 1 and new_id >= len(tokenizer) - added_count:
                valid_subs = [sid for sid in sub_ids if sid < new_id]
                if valid_subs:
                    input_embeddings[new_id] = input_embeddings[valid_subs].mean(dim=0)
                    output_embeddings[new_id] = output_embeddings[valid_subs].mean(dim=0)

    output_dir.mkdir(parents=True, exist_ok=True)
    tokenizer.save_pretrained(str(output_dir))
    model.save_pretrained(str(output_dir))

    return {"status": "vocab_expanded_successfully", "added_tokens": added_count, "saved_to": str(output_dir)}
