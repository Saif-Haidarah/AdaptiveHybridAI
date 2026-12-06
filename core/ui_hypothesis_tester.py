from __future__ import annotations
"""
[الطبقة 5: مختبر فرضيات الواجهة]
فحص سلامة الكود التفاعلي قبل عرضه للمستخدم.
"""
import re
from core.contracts_v2 import ExecutionResult

def verify_interactive_ui_hypothesis(html_code: str) -> ExecutionResult:
    """
    يختبر فرضية أن الواجهة التفاعلية غير فارغة وتحتوي على رسم حقيقي (SVG/Canvas)
    ومنطق تحديث مربوط بـ JavaScript.
    """
    errors: list[str] = []
    low = html_code.lower()

    # 1. التحقق من وجود عنصر رسم حقيقي داخل الواجهة
    has_svg = "<svg" in low and "</svg>" in low
    has_canvas = "<canvas" in low and "</canvas>" in low
    if not (has_svg or has_canvas):
        errors.append("EmptyViewportError: Missing complete <svg> or <canvas> inside viewport.")

    # 2. التحقق من وجود عناصر داخل الرسم (خطوط، دوائر، مسارات، أو رسم Canvas)
    if has_svg and not re.search(r"<(line|circle|rect|path|polygon)\b", low):
        errors.append("EmptySVGError: <svg> tag has no geometric primitives drawn inside it.")

    # 3. التحقق من اكتمال كود JavaScript وارتباطه بالأزرار/المتحكمات
    if "<script>" in low and "</script>" not in low:
        errors.append("TruncatedScriptError: <script> block is not closed properly.")

    if "addeventlistener" not in low and "oninput" not in low and "onclick" not in low:
        errors.append("StaticUIError: No interactive event listener found in JavaScript.")

    passed = len(errors) == 0
    return ExecutionResult(
        request_id="ui_hypothesis_verify",
        status="Verified" if passed else "Failed",
        ok=passed,
        output={"has_svg": has_svg, "has_canvas": has_canvas, "passed": passed},
        errors=errors,
    )
