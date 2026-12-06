from __future__ import annotations
"""
[الطبقة 6: مخطط المشاريع والحارس المناعي]
إدارة خارطة طريق المشاريع ومنع تكرار الأخطاء البرمجية.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any
import zipfile

from core.fullstack_architect_v2 import AutoRepairSystemArchitect
from core.storage_and_telemetry import load_state, save_state_atomic

class ImmuneAntiPatternGuard:
    """
    ذاكرة المناعة البرمجية: تسجل الأخطاء المتكررة كتحذيرات حمراء
    تُحقن تلقائياً في البرومبت لمنع النموذج من الوقوع في نفس الخطأ مرتين.
    """
    def __init__(self, state_path: Path, max_rules: int = 25) -> None:
        self.state_path = state_path
        self.max_rules = max_rules

    def record_anti_pattern(self, error_signature: str, prevention_rule: str) -> int:
        state = load_state(self.state_path, default_state={})
        immune_list: list[dict[str, Any]] = state.setdefault("immune_anti_patterns", [])

        sig_clean = error_signature.strip()[:90]
        for item in immune_list:
            if item.get("signature", "").lower() == sig_clean.lower():
                item["hits"] = int(item.get("hits", 1)) + 1
                item["rule"] = prevention_rule[:140]
                save_state_atomic(state, self.state_path)
                return len(immune_list)

        immune_list.append({
            "signature": sig_clean,
            "rule": prevention_rule[:140],
            "hits": 1,
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        })
        immune_list.sort(key=lambda x: x.get("hits", 1), reverse=True)
        state["immune_anti_patterns"] = immune_list[: self.max_rules]
        save_state_atomic(state, self.state_path)
        return len(state["immune_anti_patterns"])

    def get_red_flags_prompt(self, top_k: int = 5) -> str:
        state = load_state(self.state_path, default_state={})
        immune_list = state.get("immune_anti_patterns", [])[:top_k]
        if not immune_list:
            return ""
        nl = chr(10)
        lines = [f"- AVOID [{it['signature']}]: {it['rule']}" for it in immune_list]
        return "=== IMMUNE SYSTEM RED FLAGS (STRICTLY AVOID) ===" + nl + nl.join(lines)

class HierarchicalProjectPlanner:
    """
    مخطط المشاريع الكبيرة بنظام نقاط الاسترجاع الذرية (Checkpointing) + ضاغط المشاريع (Zipper).
    يقسم المشروع الكبير إلى مراحل متتالية ويحفظ كل مرحلة في Drive لاستئنافها عند انقطاع الجلسة.
    """
    def __init__(self, state_path: Path, ui_output_dir: Path, builds_dir: Path) -> None:
        self.state_path = state_path
        self.ui_output_dir = ui_output_dir
        self.builds_dir = builds_dir
        self.architect = AutoRepairSystemArchitect(state_path=state_path, ui_output_dir=ui_output_dir)
        self.immune = ImmuneAntiPatternGuard(state_path=state_path)

    def create_or_resume_project(self, project_name: str, goal_description: str, stages: list[str]) -> dict[str, Any]:
        state = load_state(self.state_path, default_state={})
        projects = state.setdefault("checkpointed_projects", {})

        if project_name not in projects:
            projects[project_name] = {
                "goal": goal_description,
                "stages": stages,
                "completed_index": 0,
                "artifacts": {},
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
            save_state_atomic(state, self.state_path)
        return projects[project_name]

    def execute_next_stage(self, project_name: str, prefer_local: bool = False) -> dict[str, Any]:
        state = load_state(self.state_path, default_state={})
        proj = state.get("checkpointed_projects", {}).get(project_name)
        if not proj:
            return {"status": "not_found", "reason": f"Project `{project_name}` not initialized."}

        idx = int(proj.get("completed_index", 0))
        stages = proj.get("stages", [])
        if idx >= len(stages):
            return {"status": "all_stages_completed", "project": project_name}

        current_stage = stages[idx]
        red_flags = self.immune.get_red_flags_prompt()
        nl = chr(10)
        stage_prompt = (
            f"Project: {project_name}{nl}Overall Goal: {proj['goal']}{nl}"
            f"Current Stage ({idx + 1}/{len(stages)}): {current_stage}{nl}{red_flags}"
        )

        res = self.architect.build_and_verify_system(requirement=stage_prompt, prefer_local=prefer_local)
        if res.get("status") != "Verified":
            for err in res.get("errors", []):
                self.immune.record_anti_pattern(err[:60], f"Fix error encountered in stage `{current_stage}`")

        # حفظ نقطة الاسترجاع (Checkpoint) ذرياً على Google Drive
        refreshed = load_state(self.state_path, default_state={})
        p_ref = refreshed["checkpointed_projects"][project_name]
        p_ref["artifacts"][f"stage_{idx + 1}"] = res.get("answer", "")
        p_ref["completed_index"] = idx + 1
        p_ref["updated_at"] = datetime.now(timezone.utc).isoformat()
        save_state_atomic(refreshed, self.state_path)

        return {
            "status": "stage_checkpoint_saved",
            "stage_completed": f"{idx + 1}/{len(stages)}: {current_stage}",
            "verification": res.get("status"),
        }

    def export_project_zip(self, project_name: str) -> Path:
        """يجمع مخرجات المشروع وملفات الواجهة في أرشيف .zip نظيف جاهز للتحميل أو GitHub."""
        self.builds_dir.mkdir(parents=True, exist_ok=True)
        state = load_state(self.state_path, default_state={})
        proj = state.get("checkpointed_projects", {}).get(project_name, {})

        proj_folder = self.builds_dir / project_name
        proj_folder.mkdir(parents=True, exist_ok=True)

        # كتابة ملفات المراحل والملخص
        readme_out = f"# {project_name}\n\nGoal: {proj.get('goal', '')}\n"
        (proj_folder / "README.md").write_text(readme_out, encoding="utf-8")

        for stage_key, content in proj.get("artifacts", {}).items():
            (proj_folder / f"{stage_key}_spec.md").write_text(str(content), encoding="utf-8")

        # نسخ ملفات الواجهة المتكيفة داخل مجلد ui في الحزمة
        if self.ui_output_dir.exists():
            ui_sub = proj_folder / "ui"
            ui_sub.mkdir(exist_ok=True)
            for f in self.ui_output_dir.iterdir():
                if f.is_file():
                    (ui_sub / f.name).write_bytes(f.read_bytes())

        zip_path = self.builds_dir / f"{project_name}_bundle.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for item in proj_folder.rglob("*"):
                if item.is_file():
                    zf.write(item, arcname=item.relative_to(proj_folder))

        return zip_path
