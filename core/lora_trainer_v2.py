from __future__ import annotations
"""
[الطبقة 6: محرك التقطير والتدريب]
تجهيز عينات التدريب من الثلاثيات المعرفية لتطوير النموذج.
"""
import gc
import json
from pathlib import Path
from typing import Any

from core.storage_and_telemetry import load_state, measure_hardware, save_state_atomic
from core.triplet_memory_v2 import PriorityTripletStore

def build_distillation_samples_from_triplets(state_path: Path, min_importance: float = 6.0) -> list[dict[str, str]]:
    """
    يحوّل الثلاثيات الهندسية عالية الجودة المخزنة في STATE.json إلى أزواج تدريب (سؤال/إجابة)
    تعلّم النموذج الربط بين المصطلحات الإنجليزية والشرح العربي المنضبط.
    """
    store = PriorityTripletStore(state_path=state_path)
    _, triplets = store._load_triplets()
    high_value = [t for t in triplets if t.importance >= min_importance]

    samples: list[dict[str, str]] = []
    for t in high_value:
        prompt = (
            f"اشرح العلاقة الهندسية والعلمية بين `{t.subject}` و `{t.obj}` "
            f"في مجال {t.domain} مع الحفاظ على المصطلحات التقنية بالإنجليزية."
        )
        response = (
            f"في مجال **{t.domain}**، نجد أن المفهوم التقني **`{t.subject}`** "
            f"يرتبط بعلاقة مباشرة (**{t.predicate}**) مع **`{t.obj}`**.\n"
            f"- **التمثيل المضغوط (Triplet):** `{t.to_compact_str()}`\n"
            f"- **الخلاصة الهندسية:** يُعد فهم `{t.subject}` أساسياً لضمان دقة وأمان التنفيذ عند التعامل مع `{t.obj}`."
        )
        samples.append({"instruction": prompt, "output": response})
    return samples

def run_fast_lora_speedrun(
    state_path: Path,
    adapter_output_dir: Path,
    model_name: str = "unsloth/Qwen2.5-Coder-3B-Instruct-bnb-4bit",
    max_steps: int = 30,
) -> dict[str, Any]:
    """
    ينفّذ جلسة تدريب سريع (LoRA Speed-Run) فقط عند توفر GPU كافٍ،
    ويحفظ الـ Adapter الصغير (~40MB) على Google Drive لحماية المساحة.
    """
    hw = measure_hardware()
    if not hw.get("gpu_available"):
        return {
            "status": "skipped_no_gpu",
            "reason": "التدريب السريع يتطلب GPU (مثل T4). النظام يعمل حالياً على CPU لذا تم تجاوز التدريب بأمان.",
        }

    vram_gb = float(hw.get("vram_total_gb") or 0.0)
    if vram_gb < 10.0:
        return {
            "status": "skipped_low_vram",
            "reason": f"ذاكرة كرت الشاشة ({vram_gb} GB) أقل من الحد الآمن للتدريب (10 GB).",
        }

    samples = build_distillation_samples_from_triplets(state_path=state_path)
    if len(samples) < 3:
        return {
            "status": "skipped_insufficient_data",
            "reason": f"عدد الثلاثيات عالية الجودة ({len(samples)}) قليل جداً للتدريب. اجمع 3 ثلاثيات على الأقل أولاً.",
        }

    try:
        from datasets import Dataset
        from transformers import TrainingArguments
        from trl import SFTTrainer
        from unsloth import FastLanguageModel
    except ImportError as exc:
        return {
            "status": "missing_training_libs",
            "reason": f"ثبّت unsloth أولاً لتشغيل التدريب السريع: (!pip install unsloth). التفاصيل: {exc}",
        }

    gc.collect()
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_name,
        max_seq_length=1024,
        dtype=None,
        load_in_4bit=True,
    )

    model = FastLanguageModel.get_peft_model(
        model,
        r=8,  # رتبة خفيفة جداً لحفظ مساحة Google Drive وتسريع التدريب
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        lora_alpha=16,
        lora_dropout=0,
        bias="none",
        use_gradient_checkpointing="unsloth",
    )

    def format_chat(example: dict[str, str]) -> dict[str, str]:
        msgs = [
            {"role": "user", "content": example["instruction"]},
            {"role": "assistant", "content": example["output"]},
        ]
        return {"text": tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=False)}

    dataset = Dataset.from_list(samples).map(format_chat)
    adapter_output_dir.mkdir(parents=True, exist_ok=True)

    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=dataset,
        dataset_text_field="text",
        max_seq_length=1024,
        args=TrainingArguments(
            per_device_train_batch_size=2,
            gradient_accumulation_steps=2,
            warmup_steps=3,
            max_steps=max_steps,
            learning_rate=2e-4,
            fp16=True,
            logging_steps=5,
            output_dir="/tmp/lora_checkpoints",
            optim="adamw_8bit",
            report_to="none",
        ),
    )

    trainer.train()

    # حفظ المحوّل الصغير فقط (~40MB) في Google Drive
    model.save_pretrained(str(adapter_output_dir))
    tokenizer.save_pretrained(str(adapter_output_dir))

    # تحديث STATE.json ذرياً بتسجيل نجاح التدريب
    state = load_state(state_path, default_state={})
    state["last_lora_training"] = {
        "model": model_name,
        "samples_trained": len(samples),
        "max_steps": max_steps,
        "adapter_path": str(adapter_output_dir),
    }
    save_state_atomic(state, state_path)

    del model, tokenizer, trainer
    gc.collect()

    return {
        "status": "training_completed",
        "samples_trained": len(samples),
        "adapter_saved_to": str(adapter_output_dir),
    }
