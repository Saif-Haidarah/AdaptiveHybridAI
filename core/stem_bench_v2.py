from __future__ import annotations
"""
[الطبقة 4: مختبر الاختبارات المعيارية]
تشغيل التجارب الفيزيائية والهندسية والتحقق من دقتها.
"""
import re
from pathlib import Path
from typing import Any

from core.apr_verifier_v2 import APRCodeVerifier
from core.contracts_v2 import ExecutionResult

# عقد التفكير المنهجي الموحد لعلوم STEM (فرضية -> معادلة -> تحقق رمزي -> شرح)
SYSTEMATIC_STEM_PROMPT = """You are a Systematic STEM Research Engineer.
Solve the problem using strict systematic thinking:
1. **Given & Unknowns:** List variables with standard SI units in English/Latin.
2. **Governing Law:** State the exact mathematical/physical/chemical formula in LaTeX.
3. **Symbolic Verification Code:** Write ONE clean Python function `solve_stem()` using `sympy` that computes and returns the exact numerical answer (float or dict). Put it inside ```python ... ```.
4. **Arabic Explanation:** Explain the logic clearly in Arabic while keeping all symbols, units, and formulas in English/Latin."""

# بنك التحديات المعيارية لاختبار التفكير المنهجي في الفروع الأربعة
STEM_BENCHMARK_SUITES: dict[str, dict[str, Any]] = {
    "mathematics_calculus": {
        "domain": "Mathematics (Calculus)",
        "problem": "Find the definite integral of f(x) = 3*x**2 + 2*x from x = 1 to x = 4. Return float.",
        "test_code": "from solution import solve_stem\nassert abs(float(solve_stem()) - 78.0) < 1e-5",
    },
    "physics_kinematics": {
        "domain": "Physics (Mechanics)",
        "problem": "A projectile is launched vertically upward at v0 = 29.4 m/s (g = 9.8 m/s^2). Calculate max height h in meters. Return float.",
        "test_code": "from solution import solve_stem\nassert abs(float(solve_stem()) - 44.1) < 1e-4",
    },
    "chemistry_stoichiometry": {
        "domain": "Chemistry (Ideal Gas & Moles)",
        "problem": "Calculate the pressure P (in kPa) exerted by n = 2.0 moles of an ideal gas in V = 0.05 m^3 at T = 300 K (R = 8.314 J/(mol*K)). Return float.",
        "test_code": "from solution import solve_stem\nassert abs(float(solve_stem()) - 99.768) < 1e-2",
    },
    "engineering_circuits": {
        "domain": "Electrical Engineering (RC Time Constant)",
        "problem": "An RC circuit has R = 4700 Ohms and C = 100e-6 Farads. Calculate the time constant tau = R * C in seconds. Return float.",
        "test_code": "from solution import solve_stem\nassert abs(float(solve_stem()) - 0.47) < 1e-5",
    },
}

class SystematicStemLab:
    """
    مختبر التجريب والتحقق المنهجي (Systematic Thinking Lab) لفروع STEM الأربعة.
    """
    def __init__(self, state_path: Path) -> None:
        self.state_path = state_path
        self.verifier = APRCodeVerifier(state_path=state_path, max_ram_mb=640, timeout_sec=10)

    def extract_python_solver(self, model_response: str) -> str:
        match = re.search(r"```python\s*(.*?)\s*```", model_response, flags=re.DOTALL)
        return match.group(1).strip() if match else ""

    def verify_stem_solution(
        self,
        domain_key: str,
        model_response: str,
        custom_test_code: str | None = None,
    ) -> ExecutionResult:
        """
        يستخرج كود المحاكاة الذي كتبه النموذج ويشغله داخل الساندبوكس للتحقق الرياضي الفعلي.
        """
        code = self.extract_python_solver(model_response)
        if not code:
            return ExecutionResult(
                request_id=domain_key,
                status="Executed",
                ok=False,
                errors=["لم يكتب النموذج بلوك كود Python للتحقق الرمزي."],
            )

        suite = STEM_BENCHMARK_SUITES.get(domain_key, {})
        test_script = custom_test_code or suite.get("test_code", "import solution")
        res = self.verifier.run_isolated_test(
            candidate_code=code,
            test_script=test_script,
            request_id=f"stem_{domain_key}",
        )

        # إذا نجح التحقق، نسجل القاعدة العلمية في ذاكرة الثلاثيات تلقائياً
        if res.ok and suite:
            self.verifier.record_repair_lesson(
                bug_summary=f"STEM Solver [{suite.get('domain', domain_key)}]",
                fix_summary=suite.get("problem", "Verified symbolic solver")[:110],
            )
        return res
