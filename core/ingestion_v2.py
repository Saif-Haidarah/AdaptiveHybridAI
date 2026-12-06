from __future__ import annotations
"""
[الطبقة 3: منسق استيعاب الملفات]
قراءة وتقطير الكتب والمستندات الطويلة إلى الذاكرة الدائمة.
"""
import ast
import gc
import io
import json
from pathlib import Path
import re
from typing import Any

import pymupdf
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

from core.contracts_v2 import KnowledgeTriplet
from core.storage_and_telemetry import measure_hardware
from core.triplet_extractor_v2 import ingest_and_distill_triplets
from core.triplet_memory_v2 import PriorityTripletStore

class SmartIngestionOrchestrator:
    """
    منسق معالجة الملفات والصور (PDF, Images, Python Code) بوضع معزول (Zero-Overlap)
    مع تقطير محلي تلقائي عبر Qwen عند غياب الاتصال السحابي.
    """
    def __init__(self, state_path: Path, local_qwen_path: str = "/tmp/models_arena/qwen2.5-coder-3b-instruct-q4_k_m.gguf") -> None:
        self.state_path = state_path
        self.local_qwen_path = local_qwen_path
        self._ocr_engine: RapidOCR | None = None

    def _get_ocr(self) -> RapidOCR:
        if self._ocr_engine is None:
            self._ocr_engine = RapidOCR()
        return self._ocr_engine

    def release_heavy_tools(self) -> None:
        """تفريغ أدوات الرؤية من الرام قبل تحميل أي نموذج لغوي."""
        if self._ocr_engine is not None:
            del self._ocr_engine
            self._ocr_engine = None
        gc.collect()

    def process_image_bytes(self, img_bytes: bytes, max_dim: int = 1280) -> str:
        with Image.open(io.BytesIO(img_bytes)) as img:
            img = img.convert("L")
            w, h = img.size
            if max(w, h) > max_dim:
                scale = max_dim / float(max(w, h))
                img = img.resize((int(w * scale), int(h * scale)), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            resized_bytes = buf.getvalue()

        ocr = self._get_ocr()
        result, _ = ocr(resized_bytes)
        if not result:
            return ""
        lines = [item[1].strip() for item in result if len(item) >= 2 and item[1].strip()]
        return " ".join(lines)

    def process_pdf_streaming(self, pdf_path: Path, max_pages: int = 15) -> list[str]:
        extracted_chunks: list[str] = []
        with pymupdf.open(pdf_path) as doc:
            for page_idx in range(min(len(doc), max_pages)):
                text = doc[page_idx].get_text("text")
                cleaned = " ".join(text.split())
                if len(cleaned) >= 60:
                    extracted_chunks.append(cleaned[:800])
        return extracted_chunks

    def prune_python_code(self, code_str: str) -> str:
        try:
            tree = ast.parse(code_str)
        except SyntaxError:
            return " ".join(code_str.split())[:600]

        summaries: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = [a.arg for a in node.args.args]
                doc = ast.get_docstring(node) or ""
                summaries.append(f"def {node.name}({', '.join(args)}): {doc[:100]}")
            elif isinstance(node, ast.ClassDef):
                doc = ast.get_docstring(node) or ""
                summaries.append(f"class {node.name}: {doc[:100]}")
        return "\n".join(summaries) if summaries else code_str[:600]

    def _distill_locally_with_qwen(self, text_snippet: str, domain: str = "STEM") -> list[KnowledgeTriplet]:
        """تقطير احتياطي محلي 100% باستخدام Qwen2.5-Coder-3B عند انقطاع السحابة."""
        if not Path(self.local_qwen_path).exists():
            return []

        from llama_cpp import Llama
        hw = measure_hardware()
        gpu_layers = -1 if hw.get("gpu_available") else 0

        llm = Llama(model_path=self.local_qwen_path, n_ctx=1024, n_gpu_layers=gpu_layers, verbose=False)
        prompt = (
            "Extract compact STEM/Engineering triplets from this text as JSON list with keys: subject, predicate, obj.\n"
            f'Text: "{text_snippet[:700]}"\nOutput ONLY valid JSON:'
        )
        try:
            res = llm.create_chat_completion(
                messages=[{"role": "user", "content": prompt}],
                max_tokens=160,
                temperature=0.1,
            )
            raw = res["choices"][0]["message"]["content"].strip()
            match = re.search(r"\[.*\]", raw, flags=re.DOTALL)
            if not match:
                return []
            items = json.loads(match.group(0))
            triplets: list[KnowledgeTriplet] = []
            for it in items:
                if isinstance(it, dict) and it.get("subject") and it.get("predicate") and it.get("obj"):
                    triplets.append(
                        KnowledgeTriplet(
                            subject=str(it["subject"])[:80],
                            predicate=str(it["predicate"])[:50],
                            obj=str(it["obj"])[:120],
                            domain=domain,
                            importance=7.5,
                            source_url="local_file_ingestion",
                        )
                    )
            return triplets
        except Exception:
            return []
        finally:
            del llm
            gc.collect()

    def ingest_file(self, file_path: Path, topic: str = "General STEM") -> dict[str, Any]:
        """
        نقطة الدخول الموحدة لإرفاق أي ملف (.pdf, .py, .png, .jpg) وتحويله لثلاثيات محفوظة ذرياً.
        """
        if not file_path.exists():
            return {"status": "error", "reason": f"File not found: {file_path}"}

        ext = file_path.suffix.lower()
        chunks: list[str] = []

        if ext in (".png", ".jpg", ".jpeg", ".webp"):
            text = self.process_image_bytes(file_path.read_bytes())
            if text:
                chunks.append(text)
        elif ext == ".pdf":
            chunks = self.process_pdf_streaming(file_path)
        elif ext == ".py":
            pruned = self.prune_python_code(file_path.read_text(encoding="utf-8", errors="ignore"))
            if pruned:
                chunks.append(pruned)
        else:
            raw_txt = " ".join(file_path.read_text(encoding="utf-8", errors="ignore").split())
            if raw_txt:
                chunks.append(raw_txt[:800])

        # تفريغ أدوات المعالجة فوراً قبل استدعاء النماذج (قاعدة Zero-Overlap)
        self.release_heavy_tools()

        if not chunks:
            return {"status": "empty_or_low_density", "extracted": 0}

        # المحاولة 1: التقطير السحابي السريع (إذا توفر مفتاح مجاني)
        raw_docs = [{"source": file_path.name, "trust_score": 0.95, "text": ch} for ch in chunks[:3]]
        cloud_res = ingest_and_distill_triplets(
            query=topic,
            state_path=self.state_path,
            raw_texts=raw_docs,
        )
        if cloud_res.get("extracted", 0) > 0:
            return cloud_res

        # المحاولة 2 (الاستقلالية الكاملة): التقطير المحلي عبر Qwen2.5-Coder-3B
        local_triplets = self._distill_locally_with_qwen(" ".join(chunks[:2]))
        if local_triplets:
            store = PriorityTripletStore(state_path=self.state_path)
            total = store.upsert_triplets(local_triplets)
            return {
                "status": "distilled_locally_with_qwen",
                "extracted": len(local_triplets),
                "total_stored": total,
                "preview": [t.to_compact_str() for t in local_triplets],
            }

        return {"status": "failed_extraction", "extracted": 0}
