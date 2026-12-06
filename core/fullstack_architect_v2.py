from __future__ import annotations
"""
[الطبقة 5: مهندس التطبيقات المتكاملة]
تدقيق توازن الوسوم والإصلاح التلقائي لبنية التطبيقات.
"""
from html.parser import HTMLParser
import re
import sqlite3
from pathlib import Path
from typing import Any

from core.apr_verifier_v2 import APRCodeVerifier
from core.contracts_v2 import ExecutionResult
from core.stem_tutor_v2 import AdaptiveStemTutorOrchestrator
from core.ui_exporter_v2 import export_ergonomic_ui_bundle
from core.responsive_ui_guard_v2 import ResponsiveLayoutAuditor, ERGONOMIC_BASE_CSS, BALANCED_UI_DESIGN_CONTRACT

FULLSTACK_INTEGRATION_CONTRACT = """You are a Principal Full-Stack Systems Architect.
Design and build a clean, integrated solution connecting Frontend (HTML/CSS/JS/React), Backend (Python), and Database (SQL).
Rules:
1. Explain the architecture and data flow clearly in Arabic (keep technical terms, schemas, and code in English).
2. Output code in clearly labeled blocks ONLY when needed for the stack:
   - ```sql ... ``` for database schema & parameterized queries.
   - ```python ... ``` for backend logic/API handlers (must include a `verify_backend()` function using `assert` to self-test).
   - ```css ... ``` for clean, responsive ergonomic styling.
   - ```jsx ... ``` (or ```html ... ```) for the React/UI component.
3. End with ONE ```mermaid ... ``` diagram showing how Frontend, Backend, and SQL integrate."""

class _TagBalanceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.errors: list[str] = []
        self.void_tags = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() not in self.void_tags:
            self.stack.append(tag.lower())

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.void_tags:
            return
        if not self.stack:
            self.errors.append(f"Unexpected closing tag </{t}>")
        elif self.stack[-1] != t:
            self.errors.append(f"Mismatched tag: expected </{self.stack[-1]}>, got </{t}>")
            self.stack.pop()
        else:
            self.stack.pop()

class MultiStackVerifier:
    def __init__(self, state_path: Path) -> None:
        self.py_verifier = APRCodeVerifier(state_path=state_path, max_ram_mb=512, timeout_sec=8)
        self.layout_auditor = ResponsiveLayoutAuditor(state_path=state_path)

    def verify_sql(self, sql_code: str) -> tuple[bool, str]:
        if not sql_code.strip():
            return True, "No SQL block"
        try:
            conn = sqlite3.connect(":memory:")
            conn.executescript(sql_code)
            conn.close()
            return True, "SQL executed cleanly in in-memory SQLite"
        except Exception as exc:
            return False, f"SQL Error: {exc}"

    def verify_html(self, html_code: str) -> tuple[bool, str]:
        if not html_code.strip():
            return True, "No HTML block"
        parser = _TagBalanceParser()
        try:
            parser.feed(html_code)
            if parser.errors:
                return False, f"HTML Tag Error: {parser.errors[0]}"
            if parser.stack:
                return False, f"Unclosed HTML tags: {parser.stack}"
            return True, "HTML tags balanced"
        except Exception as exc:
            return False, f"HTML Parse Error: {exc}"

    def verify_brackets_and_jsx(self, code: str, label: str = "JS/React/CSS") -> tuple[bool, str]:
        if not code.strip():
            return True, f"No {label} block"
        pairs = {"(": ")", "[": "]", "{": "}"}
        stack: list[str] = []
        in_str: str | None = None
        prev = ""
        for ch in code:
            if in_str:
                if ch == in_str and prev != "\\":
                    in_str = None
            else:
                if ch in ("'", '"', "`"):
                    in_str = ch
                elif ch in pairs:
                    stack.append(pairs[ch])
                elif ch in pairs.values():
                    if not stack or stack.pop() != ch:
                        return False, f"{label} Syntax Error: unmatched `{ch}`"
            prev = ch
        if stack:
            return False, f"{label} Syntax Error: unclosed `{stack[-1]}`"
        return True, f"{label} syntax balanced"


    def extract_blocks(self, text: str) -> dict[str, str]:
        blocks: dict[str, str] = {}
        for lang in ("sql", "python", "css", "html", "jsx", "javascript", "js", "mermaid"):
            m = re.search(rf"```{lang}\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
            if m:
                blocks[lang.lower()] = m.group(1).strip()
        return blocks

    def verify_integrated_response(self, response_text: str) -> ExecutionResult:
        blocks = self.extract_blocks(response_text)
        errors: list[str] = []
        details: dict[str, str] = {}

        if "sql" in blocks:
            ok, msg = self.verify_sql(blocks["sql"])
            details["sql"] = msg
            if not ok:
                errors.append(msg)

        if "python" in blocks:
            py_code = blocks["python"]
            test_harness = "import solution\nif hasattr(solution, 'verify_backend'):\n    solution.verify_backend()\n"
            py_res = self.py_verifier.run_isolated_test(py_code, test_harness, request_id="fullstack_py")
            details["python"] = "Verified" if py_res.ok else "; ".join(py_res.errors)
            if not py_res.ok:
                errors.extend(py_res.errors)

        if "html" in blocks:
            ok, msg = self.verify_html(blocks["html"])
            details["html"] = msg
            if not ok:
                errors.append(msg)

        if "css" in blocks:
            ok, msg = self.verify_brackets_and_jsx(blocks["css"], label="CSS")
            details["css"] = msg
            if not ok:
                errors.append(msg)

        if "html" in blocks or "css" in blocks:
            js_code_combined = blocks.get("jsx") or blocks.get("javascript") or blocks.get("js") or ""
            layout_res = self.layout_auditor.audit_layout(blocks.get("html", ""), blocks.get("css", ""), js_code_combined)
            details["responsive_balance"] = "Verified" if layout_res.ok else "; ".join(layout_res.errors)
            if not layout_res.ok:
                errors.extend(layout_res.errors)

        js_or_react = blocks.get("jsx") or blocks.get("javascript") or blocks.get("js") or ""
        if js_or_react:
            ok, msg = self.verify_brackets_and_jsx(js_or_react, label="React/JS")
            details["react_js"] = msg
            if not ok:
                errors.append(msg)

        passed = len(errors) == 0
        return ExecutionResult(
            request_id="fullstack_integration",
            status="Verified" if passed else "Executed",
            ok=passed,
            output={"passed": passed, "checks": details, "blocks": blocks},
            errors=errors,
        )

class AutoRepairSystemArchitect:
    def __init__(self, state_path: Path, ui_output_dir: Path) -> None:
        self.state_path = state_path
        self.ui_output_dir = ui_output_dir
        self.tutor = AdaptiveStemTutorOrchestrator(state_path=state_path, ui_output_dir=ui_output_dir)
        self.verifier = MultiStackVerifier(state_path=state_path)

    def _build_live_react_sandbox_html(self, blocks: dict[str, str]) -> str:
        css_part = ERGONOMIC_BASE_CSS + chr(10) + blocks.get("css", "")
        html_part = blocks.get("html", "<div id='root'></div>")
        jsx_part = blocks.get("jsx", "")
        js_part = blocks.get("javascript") or blocks.get("js") or ""

        if jsx_part:
            return (
                f"<!DOCTYPE html><html><head><meta charset='utf-8'/><style>{css_part}</style>"
                f"<script src='https://unpkg.com'></script>"
                f"<script src='https://unpkg.com'></script>"
                f"<script src='https://unpkg.com'></script>"
                f"</head><body>{html_part}"
                f"<script type='text/babel'>{jsx_part}</script></body></html>"
            )
        return f"<!DOCTYPE html><html><head><meta charset='utf-8'/><style>{css_part}</style></head><body>{html_part}<script>{js_part}</script></body></html>"

    def build_and_verify_system(
        self,
        requirement: str,
        max_repair_attempts: int = 2,
        prefer_local: bool = False,
    ) -> dict[str, Any]:
        current_prompt = f"{FULLSTACK_INTEGRATION_CONTRACT}\n\nSystem Requirement:\n{requirement}"
        last_answer = ""
        last_check = ExecutionResult()

        for attempt in range(1, max_repair_attempts + 1):
            res = self.tutor.ask_deep_tutor(question=current_prompt, prefer_local=prefer_local)
            if res.get("status") != "completed":
                return res

            last_answer = res["answer"]
            last_check = self.verifier.verify_integrated_response(last_answer)

            if last_check.ok:
                blocks = last_check.output.get("blocks", {})
                sandbox_html = self._build_live_react_sandbox_html(blocks)
                export_ergonomic_ui_bundle(
                    output_dir=self.ui_output_dir,
                    payload_data={
                        "provider": res.get("provider", "ai"),
                        "model": res.get("model", ""),
                        "explanation": last_answer,
                        "mermaid_code": blocks.get("mermaid", "flowchart LR\n    UI[React/HTML] --> API[Python]\n    API --> DB[(SQL)]"),
                        "sandbox_html": sandbox_html,
                    },
                )
                return {
                    "status": "Verified",
                    "attempts": attempt,
                    "checks": last_check.output.get("checks"),
                    "answer": last_answer,
                }

            err_feedback = "\n".join(last_check.errors)
            self.verifier.py_verifier.record_repair_lesson(
                bug_summary=f"FullStack Error (Attempt {attempt})",
                fix_summary=err_feedback[:110],
            )
            current_prompt = (
                f"{FULLSTACK_INTEGRATION_CONTRACT}\n\n"
                f"Your previous solution had these verification errors:\n{err_feedback}\n\n"
                f"Fix ALL errors and regenerate the complete, integrated solution for:\n{requirement}"
            )

        return {
            "status": "Completed_With_Warnings",
            "attempts": max_repair_attempts,
            "errors": last_check.errors,
            "answer": last_answer,
        }
