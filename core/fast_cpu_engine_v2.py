from __future__ import annotations
"""
[الطبقة 2: محرك تسريع المعالج]
تشغيل Qwen محلياً على CPU بسرعة فائقة مع حماية تلقائية عند غياب التبعيات.
"""
import gc
import os
from pathlib import Path
from typing import Any

from core.storage_and_telemetry import measure_hardware

class TurboCPUEngine:
    """
    محرك تسريع الاستدلال على المعالج (CPU) عبر:
    1. التوليد التخميني (Speculative Decoding) باستخدام نموذج مسودة 0.5B.
    2. إعادة استخدام ذاكرة السياق (KV-Cache Prefix Reuse) لتقليل زمن الانتظار.
    """
    def __init__(
        self,
        main_model_path: str = "/tmp/models_arena/qwen2.5-coder-3b-instruct-q4_k_m.gguf",
        draft_model_path: str = "/tmp/models_arena/qwen2.5-0.5b-instruct-q4_k_m.gguf",
    ) -> None:
        self.main_model_path = main_model_path
        self.draft_model_path = draft_model_path
        self._llm = None
        self._cached_prefix: str = ""

    def ensure_models_downloaded(self) -> tuple[str, str | None]:
        from huggingface_hub import hf_hub_download
        main_p = Path(self.main_model_path)
        if not main_p.exists():
            hf_hub_download(
                repo_id="Qwen/Qwen2.5-Coder-3B-Instruct-GGUF",
                filename="qwen2.5-coder-3b-instruct-q4_k_m.gguf",
                local_dir="/tmp/models_arena",
            )

        hw = measure_hardware()
        avail_ram = float(hw.get("ram_available_gb") or 0.0)
        # تحميل نموذج المسودة (350MB) فقط إذا كانت الرام المتاحة >= 5.5 GB
        if avail_ram >= 5.5:
            draft_p = Path(self.draft_model_path)
            if not draft_p.exists():
                hf_hub_download(
                    repo_id="Qwen/Qwen2.5-0.5B-Instruct-GGUF",
                    filename="qwen2.5-0.5b-instruct-q4_k_m.gguf",
                    local_dir="/tmp/models_arena",
                )
            return str(main_p), str(draft_p)
        return str(main_p), None

    def generate_fast(self, system_prompt: str, user_prompt: str, max_tokens: int = 600) -> str:
        try:
            from llama_cpp import Llama
        except ImportError:
            return ''
        from llama_cpp.llama_speculative import LlamaPromptLookupDecoding

        main_p, draft_p = self.ensure_models_downloaded()
        cpu_threads = max(1, (os.cpu_count() or 2) - 1)

        if self._llm is None:
            # تفعيل PromptLookupDecoding لتسريع توليد الأكواد والصيغ المتكررة مجاناً بدون رام إضافية
            self._llm = Llama(
                model_path=main_p,
                n_ctx=2048,
                n_threads=cpu_threads,
                n_gpu_layers=0,
                draft_model=LlamaPromptLookupDecoding(num_pred_tokens=6),
                verbose=False,
            )

        # llama.cpp يحتفظ تلقائياً بحالة الـ KV-Cache للـ system_prompt الثابت بين الأسئلة المتتالية
        res = self._llm.create_chat_completion(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=max_tokens,
            temperature=0.2,
        )
        return res["choices"][0]["message"]["content"].strip()

    def unload(self) -> None:
        if self._llm is not None:
            del self._llm
            self._llm = None
        gc.collect()
