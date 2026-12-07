from __future__ import annotations
from core.free_reasoning_engine import FreeAdaptiveReasoner
from core.phi_r1_distiller import synthesize_phi_r1_curriculum
"""
[الطبقة 1: القيادة ونقطة الدخول]
الغرفة المركزية الموحدة (AdaptiveWorkspaceHub) التي تجمع كل قدرات النظام في واجهة واحدة.
"""
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path("/content/drive/MyDrive/AdaptiveHybridAI")
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.storage_and_telemetry import load_state, measure_hardware

def _ensure_pkg(import_name: str, pip_name: str) -> None:
    try:
        __import__(import_name)
    except ImportError:
        print(f"📦 جاري تثبيت {pip_name} تلقائياً...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", pip_name])

from core.design_director_v2 import CreativeDesignDirector
from core.stem_3d_chem_v2 import ChemistryAnd3DEngine
from core.ui_hypothesis_tester import verify_interactive_ui_hypothesis
from core.vocab_surgery_v2 import expand_qwen_arabic_vocab_smart, extract_frequent_arabic_tokens

class AdaptiveWorkspaceHub:
    """
    نقطة الدخول الموحدة باستيراد كسول (Lazy Import) لتعمل فوراً في أي جلسة Colab جديدة.
    """
    def __init__(self, root_dir: Path = PROJECT_ROOT) -> None:
        self.root_dir = root_dir
        self.state_path = root_dir / "STATE.json"
        self.ui_dir = root_dir / "ui_bundle"

    def status(self) -> dict[str, Any]:
        hw = measure_hardware()
        state = load_state(self.state_path, default_state={})
        return {
            "ram_available_gb": hw.get("ram_available_gb"),
            "gpu_available": hw.get("gpu_available"),
            "stored_triplets": len(state.get("knowledge_triplets_v2", [])),
            "mastery_scores": state.get("mastery_scores", {}),
        }

    def ingest(self, file_path: str = "", url: str = "", topic: str = "General STEM") -> dict[str, Any]:
        results: dict[str, Any] = {}
        if file_path.strip():
            _ensure_pkg("pymupdf", "pymupdf")
            _ensure_pkg("rapidocr_onnxruntime", "rapidocr_onnxruntime")
            from core.ingestion_v2 import SmartIngestionOrchestrator
            ingestor = SmartIngestionOrchestrator(state_path=self.state_path)
            results["file"] = ingestor.ingest_file(Path(file_path.strip()), topic=topic)
        if url.strip():
            from core.triplet_extractor_v2 import ingest_and_distill_triplets
            results["url"] = ingest_and_distill_triplets(query=topic, state_path=self.state_path, url=url.strip())
        return results

    def ask(self, question: str, prefer_local: bool = False) -> dict[str, Any]:
        if prefer_local:
            _ensure_pkg("llama_cpp", "llama-cpp-python")
        from core.stem_tutor_v2 import AdaptiveStemTutorOrchestrator
        tutor = AdaptiveStemTutorOrchestrator(state_path=self.state_path, ui_output_dir=self.ui_dir)
        return tutor.ask_deep_tutor(question=question, prefer_local=prefer_local)

    def build_system(self, requirement: str, prefer_local: bool = False) -> dict[str, Any]:
        if prefer_local:
            _ensure_pkg("llama_cpp", "llama-cpp-python")
        from core.fullstack_architect_v2 import AutoRepairSystemArchitect
        architect = AutoRepairSystemArchitect(state_path=self.state_path, ui_output_dir=self.ui_dir)
        return architect.build_and_verify_system(requirement=requirement, prefer_local=prefer_local)

    def quiz(self, prefer_local: bool = False) -> dict[str, Any]:
        from core.active_recall_v2 import ActiveRecallTrainer
        trainer = ActiveRecallTrainer(state_path=self.state_path, ui_output_dir=self.ui_dir)
        return trainer.generate_targeted_quiz(prefer_local=prefer_local)

    def train_if_gpu(self, max_steps: int = 30) -> dict[str, Any]:
        from core.lora_trainer_v2 import run_fast_lora_speedrun
        return run_fast_lora_speedrun(
            state_path=self.state_path,
            adapter_output_dir=self.root_dir / "qwen_arabic_stem_adapter",
            max_steps=max_steps,
        )


    def think(self, message: str, deep_thinking: bool = True, history: list | None = None) -> dict:
        reasoner = FreeAdaptiveReasoner(self.state_path)
        return reasoner.reason(message=message, history=history, deep_thinking=deep_thinking)

    def plan_project(self, name: str, goal: str, stages: list[str]) -> dict[str, Any]:
        from core.project_planner_v2 import HierarchicalProjectPlanner
        planner = HierarchicalProjectPlanner(self.state_path, self.ui_dir, self.root_dir / "builds")
        return planner.create_or_resume_project(name, goal, stages)

    def run_project_step(self, name: str, prefer_local: bool = False) -> dict[str, Any]:
        from core.project_planner_v2 import HierarchicalProjectPlanner
        planner = HierarchicalProjectPlanner(self.state_path, self.ui_dir, self.root_dir / "builds")
        return planner.execute_next_stage(name, prefer_local=prefer_local)

    def zip_project(self, name: str) -> str:
        from core.project_planner_v2 import HierarchicalProjectPlanner
        planner = HierarchicalProjectPlanner(self.state_path, self.ui_dir, self.root_dir / "builds")
        return str(planner.export_project_zip(name))

    def think_from_voice(self, audio_file_path: str, deep_thinking: bool = True, prefer_local: bool = False) -> dict[str, Any]:
        _ensure_pkg("faster_whisper", "faster-whisper")
        from core.voice_thought_v2 import LightweightVoiceBridge
        voice = LightweightVoiceBridge(model_size="tiny")
        tr = voice.transcribe_audio_file(Path(audio_file_path))
        if tr.get("status") != "transcribed":
            return tr
        print(f"🎙️ النص الملتقط من صوتك: {tr['text']}")
        return self.think(message=tr["text"], deep_thinking=deep_thinking, prefer_local=prefer_local)


    def write_letter_docx(self, filename: str, title: str, recipient: str, paragraphs: list[str], sender: str = "المهندس") -> str:
        _ensure_pkg("docx", "python-docx")
        from core.office_data_v2 import OfficeAndDataEngine
        engine = OfficeAndDataEngine(self.root_dir / "exports")
        return str(engine.create_formal_docx(filename, title, recipient, paragraphs, sender))

    def export_excel_or_csv(self, filename: str, headers: list[str], rows: list[list[Any]], as_excel: bool = True) -> str:
        from core.office_data_v2 import OfficeAndDataEngine
        engine = OfficeAndDataEngine(self.root_dir / "exports")
        if as_excel:
            _ensure_pkg("openpyxl", "openpyxl")
            return str(engine.create_xlsx_file(filename, "DataSheet", headers, rows))
        return str(engine.create_csv_file(filename, headers, rows))

    def analyze_data_file(self, file_path: str, ask_ai_insight: bool = True) -> dict[str, Any]:
        p = Path(file_path)
        if p.suffix.lower() in (".xlsx", ".xlx"):
            _ensure_pkg("openpyxl", "openpyxl")
        from core.office_data_v2 import OfficeAndDataEngine
        engine = OfficeAndDataEngine(self.root_dir / "exports")
        stats = engine.analyze_tabular_file(p)
        if ask_ai_insight and stats.get("status") == "analyzed":
            insight = self.think(
                f"حلل هذه الإحصائيات المستخرجة بدقة من ملف {p.name} واستنتج أهم الملاحظات والتوصيات:{chr(10)}{stats}",
                deep_thinking=True,
            )
            stats["ai_analysis"] = insight.get("answer", "")
        return stats


    def write_pro_document(
        self,
        filename: str,
        title: str,
        blocks: list[dict[str, Any]],
        recipient: str | None = None,
        chart_data: dict[str, Any] | None = None,
        lang: str = "auto",
    ) -> str:
        _ensure_pkg("docx", "python-docx")
        from core.office_data_v2 import OfficeAndDataEngine
        engine = OfficeAndDataEngine(self.root_dir / "exports")
        return str(engine.create_executive_docx(
            filename=filename, title=title, blocks=blocks, recipient=recipient, chart_data=chart_data, lang=lang
        ))


    def render_3d_reaction(self, reaction_query: str) -> str:
        director = CreativeDesignDirector(state_path=self.state_path)
        plan = director.plan_3d_reaction(reaction_query, agent=self.agent)
        return director.render_3d_chemistry_lab(plan)

    def build_3d_molecule(self, formula: str) -> dict:
        chem = ChemistryAnd3DEngine(state_path=self.state_path, ui_output_dir=self.project_root / "ui_bundle")
        return chem.generate_3d_molecule_view(formula)

    def audit_ui_code(self, html_code: str):
        return verify_interactive_ui_hypothesis(html_code)

    def optimize_arabic_tokenizer(self, corpus_texts: list[str]) -> dict:
        tokens = extract_frequent_arabic_tokens(corpus_texts)
        return {"extracted_tokens": tokens, "status": "ready"}

    def distill_curriculum(self, topics: list[str]) -> list[dict]:
        return synthesize_phi_r1_curriculum(topics=topics, state_path=self.state_path)

