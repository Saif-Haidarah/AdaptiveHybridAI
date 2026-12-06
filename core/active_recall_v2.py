from __future__ import annotations
"""
[الطبقة 6: مدرب الاسترجاع النشط]
توليد اختبارات ذاتية لتثبيت المفاهيم المعرفية.
"""
from pathlib import Path
from typing import Any

from core.apr_verifier_v2 import APRCodeVerifier
from core.contracts_v2 import ExecutionResult
from core.stem_tutor_v2 import AdaptiveStemTutorOrchestrator
from core.storage_and_telemetry import load_state, save_state_atomic
from core.triplet_memory_v2 import PriorityTripletStore

class ActiveRecallTrainer:
    """
    دفتر التمارين التفاعلي (Spaced Repetition & Active Recall):
    يختار المفاهيم الأقل مراجعة في ذاكرتك، يولّد تحدياً عملياً، ويصححه آلياً.
    """
    def __init__(self, state_path: Path, ui_output_dir: Path) -> None:
        self.state_path = state_path
        self.store = PriorityTripletStore(state_path=state_path)
        self.tutor = AdaptiveStemTutorOrchestrator(state_path=state_path, ui_output_dir=ui_output_dir)
        self.verifier = APRCodeVerifier(state_path=state_path)

    def generate_targeted_quiz(self, prefer_local: bool = False) -> dict[str, Any]:
        """يختار أضعف مفهوم في الذاكرة ويولّد عليه سؤالاً تطبيقياً غير محلول."""
        _, triplets = self.store._load_triplets()
        if not triplets:
            return {"status": "empty_memory", "reason": "لا توجد ثلاثيات مخزنة بعد لتوليد تمرين."}

        # اختيار الثلاثية الأقل تكراراً للمراجعة (Spaced Repetition)
        target = min(triplets, key=lambda t: t.access_count)
        quiz_prompt = (
            f"بناءً على هذه القاعدة العلمية/الهندسية: {target.to_compact_str()}\n"
            "اكتب لي تمريناً تطبيقياً واحداً (مسألة قصيرة أو تحدي كود) باللغة العربية مع الرموز الإنجليزية "
            "لاختبار فهمي، **بدون كتابة الحل النهائي**."
        )
        res = self.tutor.ask_deep_tutor(question=quiz_prompt, prefer_local=prefer_local)
        return {
            "status": "quiz_ready",
            "target_concept": target.to_compact_str(),
            "domain": target.domain,
            "question": res.get("answer", ""),
        }

    def grade_student_code_answer(self, student_code: str, assert_test: str, concept_subject: str) -> ExecutionResult:
        """يصحح إجابة الطالب البرمجية أو الرياضية داخل الساندبوكس ويرفع درجة الإتقان."""
        check = self.verifier.run_isolated_test(student_code, assert_test, request_id="active_recall_grade")
        state = load_state(self.state_path, default_state={})
        mastery = state.setdefault("mastery_scores", {})
        current_score = float(mastery.get(concept_subject, 50.0))

        if check.ok:
            mastery[concept_subject] = min(100.0, current_score + 15.0)
        else:
            mastery[concept_subject] = max(0.0, current_score - 5.0)

        save_state_atomic(state, self.state_path)
        check.output["new_mastery_score"] = mastery[concept_subject]
        return check
