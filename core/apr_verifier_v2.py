from __future__ import annotations
import re
"""
[الطبقة 4: الساندبوكس وحارس المعطيات]
تنفيذ بايثون المعزول، تقليص الأمثلة المضادة، وحارس مطابقة الأرقام (Parameter Fidelity Gate).
"""
import ast
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

from core.contracts_v2 import ExecutionResult, KnowledgeTriplet
from core.triplet_memory_v2 import PriorityTripletStore

def shrink_counterexample(predicate, candidate: Any, max_steps: int = 20) -> Any:
    """
    يقلّص المدخل الفاشل خطوة بخطوة لعزل أبسط مثال مضاد يسهل على النموذج فهمه وإصلاحه.
    """
    current = candidate
    for _ in range(max_steps):
        options: list[Any] = []
        if isinstance(current, (list, tuple, str)) and len(current) > 0:
            n = len(current)
            options.extend([current[: n // 2], current[n // 2 :]])
            if n > 1:
                options.append(current[:-1])
        elif isinstance(current, int) and not isinstance(current, bool) and current != 0:
            options.extend([0, int(current / 2), current - 1 if current > 0 else current + 1])

        improved = False
        for opt in options:
            if opt == current:
                continue
            try:
                passed = bool(predicate(opt))
            except Exception:
                passed = False
            if not passed:
                current = opt
                improved = True
                break
        if not improved:
            break
    return current


def check_parameter_fidelity(user_prompt: str, generated_code: str) -> tuple[bool, str]:
    import re
    """يتحقق من مطابقة معطيات المسألة ومنع تخمين أرقام النتائج في assert."""
    prompt_nums = set(re.findall(r"\b\d{2,}\b", user_prompt))
    code_nums = set(re.findall(r"\b\d{2,}\b", generated_code))
    missing = sorted(prompt_nums - code_nums)
    if missing:
        return False, f"Parameter Fidelity Error: الأرقام التالية من نص المسألة مفقودة في الكود: {missing}"
    if "linprog" in generated_code and re.search(r"assert\s+.*(?:isclose|==)\s*\(\s*(?:profit|fun)", generated_code):
        return False, "Solver Rule Violation: لا تخمّن قيمة الربح داخل assert؛ تحقق من القيود (A_ub @ x <= b_ub) واطبع النتيجة الفعلية من Solver."
    return True, ""

class APRCodeVerifier:
    """
    مدقق جودة ومنطق الأكواد (APR) بساندبوكس مقيد الموارد + ربط الدروس المستفادة بالثلاثيات.
    """
    def __init__(self, state_path: Path, max_ram_mb: int = 512, timeout_sec: int = 8) -> None:
        self.state_path = state_path
        self.max_ram_mb = max_ram_mb
        self.timeout_sec = timeout_sec

    def _limit_resources(self) -> None:
        mem_bytes = self.max_ram_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))
        resource.setrlimit(resource.RLIMIT_CPU, (self.timeout_sec, self.timeout_sec))

    def check_ast_safety(self, code: str) -> tuple[bool, str]:
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            return False, f"SyntaxError: {e}"

        forbidden = {"eval", "exec", "compile", "__import__", "input"}
        forbidden_modules = {"subprocess", "socket", "urllib", "requests", "httpx", "shutil", "ctypes", "pty"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in forbidden_modules:
                        return False, f"SecurityViolation: Import of `{alias.name}` is blocked in sandbox."
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] in forbidden_modules:
                    return False, f"SecurityViolation: Import from `{node.module}` is blocked in sandbox."
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in forbidden:
                    return False, f"SecurityViolation: Forbidden function `{node.func.id}()` detected."
        return True, "AST Safe"

    def run_isolated_test(self, candidate_code: str, test_script: str, request_id: str = "apr_check") -> ExecutionResult:
        is_safe, safety_msg = self.check_ast_safety(candidate_code)
        if not is_safe:
            return ExecutionResult(
                request_id=request_id, status="Executed", ok=False,
                errors=[safety_msg], rationale="Blocked by static AST security check."
            )

        t0 = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="apr_sbx_") as tmp_dir:
            sbx = Path(tmp_dir)
            (sbx / "solution.py").write_text(candidate_code, encoding="utf-8")
            (sbx / "run_tests.py").write_text(test_script, encoding="utf-8")

            clean_env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(sbx)}
            try:
                proc = subprocess.run(
                    [sys.executable, str(sbx / "run_tests.py")],
                    cwd=str(sbx),
                    env=clean_env,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout_sec,
                    preexec_fn=self._limit_resources,
                )
                ms = round((time.perf_counter() - t0) * 1000, 2)
                passed = proc.returncode == 0
                return ExecutionResult(
                    request_id=request_id,
                    status="Verified" if passed else "Executed",
                    ok=passed,
                    output={"passed": passed, "stdout": proc.stdout.strip()},
                    errors=[proc.stderr.strip()] if not passed else [],
                    metrics={"duration_ms": ms},
                )
            except subprocess.TimeoutExpired:
                return ExecutionResult(
                    request_id=request_id, status="Executed", ok=False,
                    errors=[f"TimeoutExpired ({self.timeout_sec}s)"],
                )

    def record_repair_lesson(self, bug_summary: str, fix_summary: str) -> None:
        store = PriorityTripletStore(state_path=self.state_path)
        store.upsert_triplets([
            KnowledgeTriplet(
                subject=bug_summary[:80],
                predicate="resolved_by",
                obj=fix_summary[:120],
                domain="APR_Verification",
                importance=8.5,
                source_url="local_apr_verifier",
            )
        ])
