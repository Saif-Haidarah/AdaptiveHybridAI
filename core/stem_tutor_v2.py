from __future__ import annotations
"""
[الطبقة 4: المنسق العلمي والبيانات]
حل المسائل العلمية العميقة وتحليل ملفات البيانات الرقمية بدون هلوسة.
"""
import gc
import re
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = "/content/drive/MyDrive/AdaptiveHybridAI"
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.providers import (
    _build_provider_failover_order,
    call_gemini_with_model_fallback,
    call_openai_compatible_with_fallback,
    get_colab_secret,
    select_provider_for_task,
)
from core.storage_and_telemetry import load_state, measure_hardware, save_state_atomic
from core.triplet_memory_v2 import PriorityTripletStore
from core.graph_context_v2 import MultiHopGraphContextManager
from core.ui_exporter_v2 import export_ergonomic_ui_bundle as export_github_ui_bundle

DEEP_PEDAGOGICAL_CONTRACT = """You are an exceptional STEM and Computer Science educator.
Take your time to give a complete, crystal-clear, human-friendly explanation without cutting corners.
Follow this exact 4-part structure:
1. **الفكرة الأساسية والحدس (Core Intuition):** Explain the "Why" and big picture in clear, engaging Arabic.
2. **الشرح التفصيلي خطوة بخطوة (Step-by-Step Breakdown):** Explain logically in Arabic while keeping ALL technical terms, variables, chemical formulas, math notation (LaTeX), and code strictly in English/Latin.
3. **مثال عملي وتطبيق (Practical Example):** Provide a complete, well-commented code snippet or solved example.
4. **مخطط بصري (Mermaid Diagram):** ALWAYS end with ONE clean, valid ```mermaid ... ``` diagram summarizing the flow.
Ground your explanation in the provided Engineering Triplets when relevant."""

class AdvancedDataAnalyzer:
    TECH_PATTERN = re.compile(r"\b(def|class|import|return|O\([^)]+\)|SELECT|HTTPS?|SHA-256|AES|SQL|API|AST|JSON|RAM|CPU|GPU)\b|[=<>+\-*/^]{1,2}")

    @classmethod
    def analyze_and_score_text(cls, text: str) -> dict[str, Any]:
        words = re.findall(r"[\w\u0600-\u06FF+-]+", text.lower())
        total_words = len(words)
        if total_words < 8:
            return {"accepted": False, "quality_score": 0.0, "reason": "Text too short"}

        unique_words = len(set(words))
        lexical_diversity = unique_words / float(total_words)
        tech_hits = len(cls.TECH_PATTERN.findall(text))
        tech_density = min(1.0, tech_hits / max(1.0, total_words / 8.0))

        quality_score = round((0.45 * lexical_diversity + 0.55 * tech_density) * 10.0, 2)
        return {
            "accepted": quality_score >= 3.2,
            "quality_score": quality_score,
            "lexical_diversity": round(lexical_diversity, 3),
            "tech_hits": tech_hits,
            "total_words": total_words,
        }

class AdaptiveStemTutorOrchestrator:
    def __init__(
        self,
        state_path: Path,
        ui_output_dir: Path,
        local_qwen_path: str = "/tmp/models_arena/qwen2.5-coder-3b-instruct-q4_k_m.gguf",
    ) -> None:
        self.state_path = state_path
        self.ui_output_dir = ui_output_dir
        self.local_qwen_path = local_qwen_path
        self.triplet_store = PriorityTripletStore(state_path=state_path)
        self.context_mgr = MultiHopGraphContextManager(state_path=state_path)

    def _freeze_and_reclaim_ram(self, task_name: str) -> dict[str, Any]:
        """
        يجمّد العمليات المؤقتة، يفرغ الكاش من الرام، ويحجز الذاكرة حصرياً للتوليد الطويل.
        """
        try:
            import core.web_research as wr
            if hasattr(wr, "_RESEARCH_CACHE"):
                wr._RESEARCH_CACHE.clear()
        except Exception:
            pass

        gc.collect()
        hw = measure_hardware()
        state = load_state(self.state_path, default_state={})
        state["orchestrator_lock"] = {
            "active_heavy_task": task_name,
            "exclusive_mode": True,
            "frozen_caches": True,
            "ram_available_gb": hw.get("ram_available_gb"),
            "gpu_available": hw.get("gpu_available"),
        }
        save_state_atomic(state, self.state_path)
        return hw

    def _resume_normal_operations(self) -> None:
        """يحرر قفل التركيز الحصري ويعيد النظام للوضع الطبيعي."""
        gc.collect()
        state = load_state(self.state_path, default_state={})
        state["orchestrator_lock"] = {
            "active_heavy_task": None,
            "exclusive_mode": False,
            "frozen_caches": False,
        }
        save_state_atomic(state, self.state_path)

    def _extract_mermaid_block(self, text: str) -> str:
        match = re.search(r"```mermaid\s*(.*?)\s*```", text, flags=re.DOTALL)
        return match.group(1).strip() if match else ""

    def ask_deep_tutor(
        self,
        question: str,
        prefer_local: bool = False,
        max_cloud_tokens: int = 3000,
        max_local_tokens: int = 1800,
    ) -> dict[str, Any]:
        """
        يجيب بشرح طويل ومفصل دون بتر، مع تجميد بقية الوحدات المؤقتة لحماية الرام.
        """
        hw = self._freeze_and_reclaim_ram(task_name="deep_untruncated_explanation")
        try:
            avail_ram = float(hw.get("ram_available_gb") or 8.0)
            # ضبط نافذة السياق ديناميكياً لمنع اختناق الرام مهما طال الرد
            safe_local_ctx = 3072 if avail_ram >= 5.5 else 2048

            context_triplets = self.context_mgr.retrieve_2hop_knowledge(question, max_chars=900)
            full_prompt = (
                f"{DEEP_PEDAGOGICAL_CONTRACT}\n\n"
                f"Verified Engineering Triplets in Memory:\n{context_triplets or 'None'}\n\n"
                f"Student Question:\n{question}"
            )

            answer_text = ""
            used_provider = "none"
            used_model = "none"

            if not prefer_local:
                primary_spec = select_provider_for_task(needs_reasoning=True, requested_ctx=4096)
                for spec in _build_provider_failover_order(primary_spec):
                    api_key = get_colab_secret(spec.secret_key_name)
                    if not api_key:
                        continue
                    try:
                        if spec.name == "gemini":
                            answer_text, _, used_model = call_gemini_with_model_fallback(
                                spec=spec, api_key=api_key, prompt=full_prompt, max_output_tokens=max_cloud_tokens
                            )
                        else:
                            answer_text, _, used_model = call_openai_compatible_with_fallback(
                                spec=spec, api_key=api_key, prompt=full_prompt, max_output_tokens=max_cloud_tokens
                            )
                        used_provider = spec.name
                        break
                    except Exception:
                        continue

            if not answer_text:
                from core.fast_cpu_engine_v2 import TurboCPUEngine
                turbo = TurboCPUEngine(main_model_path=self.local_qwen_path)
                try:
                    user_ctx_prompt = f"Context:\n{context_triplets}\n\nQuestion:\n{question}"
                    answer_text = turbo.generate_fast(
                        system_prompt=DEEP_PEDAGOGICAL_CONTRACT,
                        user_prompt=user_ctx_prompt,
                        max_tokens=max_local_tokens,
                    )
                    used_provider = "turbo_cpu_speculative"
                    used_model = "Qwen2.5-Coder-3B-GGUF (Turbo)"
                finally:
                    turbo.unload()

            if not answer_text:
                return {"status": "failed", "reason": "No cloud API key or local GGUF model found."}

            mermaid_code = self._extract_mermaid_block(answer_text)

            ui_payload = {
                "provider": used_provider,
                "model": used_model,
                "explanation": answer_text,
                "mermaid_code": mermaid_code or "flowchart TD\n    A[Input Data] --> B[Triplet Memory]\n    B --> C[Deep Explanation]",
                "sandbox_html": f"<div dir='rtl' style='font-family:sans-serif;padding:12px;'><h4>تم التوليد بواسطة: {used_model}</h4><p>الرام المتاحة أثناء التوليد: {avail_ram} GB ✅</p></div>",
            }
            export_github_ui_bundle(output_dir=self.ui_output_dir, payload_data=ui_payload)
            self.context_mgr.push_and_compress_turn(question, answer_text)

            return {
                "status": "completed",
                "provider": used_provider,
                "model": used_model,
                "ram_guarded_gb": avail_ram,
                "mermaid_extracted": bool(mermaid_code),
                "answer": answer_text,
            }
        finally:
            self._resume_normal_operations()
