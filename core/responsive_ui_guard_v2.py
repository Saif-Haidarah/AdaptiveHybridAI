from __future__ import annotations
"""
[الطبقة 5: حارس التجاوب مع الشاشات]
ضمان عمل الواجهات على الجوال والكمبيوتر والأجهزة المتواضعة.
"""
import re
from pathlib import Path

from core.contracts_v2 import ExecutionResult, KnowledgeTriplet
from core.triplet_memory_v2 import PriorityTripletStore

BALANCED_UI_DESIGN_CONTRACT = (
    "You are a Principal UI/UX Systems Engineer. "
    "Build balanced, responsive, ergonomic web layouts using STRICT design constraints: "
    "1. NEVER use fixed pixel widths > 320px. Always use `width: 100%`, `max-width`, `rem`, `%`, `Flexbox`, or `CSS Grid`. "
    "2. Button Distribution Rules: "
    "   - Single button: wrap in `.ergo-btn-single` (full-width on mobile, auto on desktop). "
    "   - Two buttons: wrap in `.ergo-btn-pair` (equal flex-grow `1 1 140px`, gap `0.75rem`). "
    "   - 3+ buttons: wrap in `.ergo-btn-group` (`repeat(auto-fit, minmax(120px, 1fr))`). "
    "   - Every button MUST have `min-height: 44px` and `gap >= 8px`. "
    "3. JS Wiring Rule: Every `<button>` MUST have a unique `id` bound via `addEventListener` in JS (or valid `onClick` handler in React JSX). No dead buttons allowed. "
    "5. High-DPI & Multi-Screen Canvas/3D Rule: For any `<canvas>` or Three.js scene, scale backing resolution using `window.devicePixelRatio || 1` and use responsive CSS (`width: 100%; max-width: 100%; height: auto; aspect-ratio: 16 / 9;`) so graphics stay razor-sharp on mobile and desktop."
)

ERGONOMIC_BASE_CSS = """
*, *::before, *::after { box-sizing: border-box; }
body { margin: 0; overflow-x: hidden; line-height: 1.7; }
.ergo-container { width: 100%; max-width: 1100px; margin: 0 auto; padding: 1rem; }
.ergo-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 1rem; align-items: stretch; }
.ergo-card { background: var(--bg-surface, #1c1e22); border: 1px solid var(--border-subtle, #2b2e36); border-radius: 12px; padding: 1.25rem; display: flex; flex-direction: column; justify-content: space-between; }

/* حالات توزيع الأزرار المتكيفة وأحجام اللمس المريحة */
.ergo-btn { min-height: 44px; padding: 0.6rem 1.1rem; border-radius: 8px; border: none; background: var(--accent, #10a37f); color: #fff; font-weight: 600; font-size: 0.95rem; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; gap: 0.4rem; }
.ergo-btn-single { display: flex; width: 100%; }
@media (min-width: 640px) { .ergo-btn-single .ergo-btn { width: auto; min-width: 180px; } }
.ergo-btn-pair { display: flex; flex-wrap: wrap; gap: 0.75rem; width: 100%; }
.ergo-btn-pair > button, .ergo-btn-pair > .ergo-btn { flex: 1 1 140px; min-height: 44px; }
.ergo-btn-group { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 0.65rem; width: 100%; }
.ergo-btn-group > button, .ergo-btn-group > .ergo-btn { width: 100%; min-height: 44px; }

img, svg, canvas, iframe { max-width: 100%; height: auto; display: block; }
canvas { width: 100%; aspect-ratio: 16 / 9; image-rendering: crisp-edges; }
"""

class ResponsiveLayoutAuditor:
    def __init__(self, state_path: Path) -> None:
        self.state_path = state_path

    def audit_button_js_wiring(self, html_code: str, js_or_jsx_code: str) -> list[str]:
        """يتحقق من أن كل زر في HTML/JSX مرتبط فعلياً بحدث JavaScript وليس زراً ميتاً."""
        wiring_errors: list[str] = []
        # 1. فحص أزرار HTML التقليدية
        btn_tags = re.findall(r"<button\b([^>]*)>", html_code, flags=re.IGNORECASE)
        for idx, attrs in enumerate(btn_tags, start=1):
            has_inline = bool(re.search(r"\bonclick\s*=", attrs, flags=re.IGNORECASE))
            id_match = re.search(r"\bid\s*=\s*['\"]([^'\"]+)['\"]", attrs, flags=re.IGNORECASE)
            if has_inline:
                continue
            if not id_match:
                wiring_errors.append(f"DeadButtonViolation: <button> #{idx} lacks both `id` and `onclick` handler.")
                continue
            btn_id = id_match.group(1)
            if btn_id not in js_or_jsx_code:
                wiring_errors.append(f"UnwiredButtonViolation: Button `#{btn_id}` is not referenced in JavaScript code.")

        # 2. فحص أزرار React JSX
        jsx_btns = re.findall(r"<button\b([^>]*)>", js_or_jsx_code, flags=re.IGNORECASE)
        for idx, attrs in enumerate(jsx_btns, start=1):
            if "onclick" not in attrs.lower():
                wiring_errors.append(f"DeadReactButtonViolation: JSX <button> #{idx} is missing `onClick={{...}}` handler.")

        return wiring_errors

    def audit_layout(self, html_code: str, css_code: str, js_or_jsx_code: str = "") -> ExecutionResult:
        issues: list[str] = []
        full_css = ERGONOMIC_BASE_CSS + chr(10) + css_code

        # 1. فحص الأبعاد الثابتة الكبيرة
        fixed_widths = re.findall(r"(?<!max-)(?<!min-)width\s*:\s*(\d+)px", full_css, flags=re.IGNORECASE)
        for w_str in fixed_widths:
            if int(w_str) > 320:
                issues.append(f"ResponsiveViolation: Fixed `width: {w_str}px` breaks mobile screens. Use `max-width` or `%`.")

        # 2. فحص توزيع الأزرار المتعددة (2 أو أكثر يجب أن تكون داخل حاوية Flex/Grid متكيفة)
        total_buttons = len(re.findall(r"<button\b", html_code + chr(10) + js_or_jsx_code, flags=re.IGNORECASE))
        if total_buttons >= 2:
            has_btn_container = bool(re.search(r"(ergo-btn-pair|ergo-btn-group|display\s*:\s*(flex|grid))", html_code + full_css, flags=re.IGNORECASE))
            if not has_btn_container:
                issues.append("ButtonLayoutViolation: Multiple buttons detected without `.ergo-btn-pair`, `.ergo-btn-group`, or Flex/Grid container.")

        # 3. فحص صغر حجم الأزرار أقل من معيار اللمس المريح (36px كحد أدنى صارم)
        small_heights = re.findall(r"button[^{]*\{[^}]*height\s*:\s*(\d+)px", css_code, flags=re.IGNORECASE)
        for h_str in small_heights:
            if int(h_str) < 36:
                issues.append(f"TouchTargetViolation: Button height `{h_str}px` is too small for comfortable touch (use >= 44px).")

        # 4. فحص تعدد البطاقات والجداول
        card_count = len(re.findall(r"class\s*=\s*['\"][^'\"]*card", html_code, flags=re.IGNORECASE))
        if card_count >= 2 and not re.search(r"display\s*:\s*(grid|flex)", full_css, flags=re.IGNORECASE):
            issues.append("AlignmentViolation: Multiple cards detected without `display: grid` or `display: flex`.")

        if "<table" in html_code.lower() and "overflow-x" not in full_css.lower():
            issues.append("MobileTableViolation: `<table>` requires `overflow-x: auto` wrapper.")

        # 5. فحص ربط الأزرار بـ JavaScript
        if js_or_jsx_code or "<button" in html_code.lower():
            issues.extend(self.audit_button_js_wiring(html_code, js_or_jsx_code))

        passed = len(issues) == 0
        return ExecutionResult(
            request_id="ui_layout_and_wiring_audit",
            status="Verified" if passed else "Executed",
            ok=passed,
            output={"passed": passed, "total_buttons": total_buttons, "card_count": card_count},
            errors=issues,
        )

    def seed_design_triplets(self) -> int:
        store = PriorityTripletStore(state_path=self.state_path)
        rules = [
            KnowledgeTriplet("Button Pair Layout", "uses", ".ergo-btn-pair with flex: 1 1 140px for equal responsive sizing", "UI_Ergonomics", 9.0),
            KnowledgeTriplet("Multi-Button Toolbar", "uses", ".ergo-btn-group with repeat(auto-fit, minmax(120px, 1fr))", "UI_Ergonomics", 9.0),
            KnowledgeTriplet("Interactive HTML Button", "requires", "unique id bound to addEventListener in JS to prevent dead buttons", "UI_Ergonomics", 9.5),
        ]
        return store.upsert_triplets(rules)
