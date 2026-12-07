"""
أداة تغليف سياق المشروع في ملف واحد (AI_HANDOFF_CONTEXT.md)
لتقديمه لأي نموذج ذكاء اصطناعي للتقييم أو التطوير دون تشتت.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def generate_handoff_bundle() -> Path:
    lines = [
        "# 📦 ملف تسليم السياق المعماري الكامل — AdaptiveHybridAI\n",
        "## 1. ملخص النظام ومسار العمل (Work Process)",
        "- **الواجهة (`docs/`):** تطبيق PWA متكيف يعمل على الجوال والكمبيوتر مع 4 مسارات احتياطية واكتشاف حي للموديلات.",
        "- **البوابة (`api_server.py`):** خادم FastAPI محمي بترويسة `X-Workspace-Token` مع مزامنة مضغوطة GZIP.",
        "- **العقل (`core/cognitive_agent_v2.py`):** يوجه الطلبات تلقائياً للمهارات المناسبة.",
        "- **المختبر (`core/apr_verifier_v2.py`):** ينفذ بايثون في ساندبوكس مع حارس مطابقة المعطيات (`Parameter Fidelity Gate`).\n",
        "## 2. خريطة الصيانة السريعة",
        "- لتعديل الواجهة: `docs/index.html`, `docs/style.css`, `docs/app.js`",
        "- لتعديل التوجيه والذكاء: `core/cognitive_agent_v2.py`",
        "- لتشغيل الفحص الآلي: `python tests/test_full_architecture.py`\n",
        "## 3. فهرس الوحدات والدوال البرمجية في المشروع\n"
    ]

    py_files = [f for f in sorted(ROOT.rglob("*.py")) if "_archive" not in str(f) and "builds" not in str(f)]
    for f in py_files:
        rel = f.relative_to(ROOT)
        code = f.read_text(encoding="utf-8", errors="ignore")
        try:
            tree = ast.parse(code)
            doc = (ast.get_docstring(tree) or "").strip().replace("\n", " ")
            classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
            funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")]
            lines.append(f"### `{rel}`")
            if doc:
                lines.append(f"- **الوصف:** {doc}")
            if classes:
                lines.append(f"- **Classes:** `{', '.join(classes)}`")
            if funcs:
                lines.append(f"- **Functions:** `{', '.join(funcs)}`")
            lines.append("")
        except Exception:
            pass

    content = "\n".join(lines)
    out_path = ROOT / "AI_HANDOFF_CONTEXT.md"
    out_path.write_text(content, encoding="utf-8")
    bp_path = ROOT / "MASTER_BLUEPRINT.md"
    bp_path.write_text(content.replace("ملف تسليم السياق المعماري الكامل", "المخطط المعماري الموحد والمزامَن آلياً"), encoding="utf-8")
    return out_path

if __name__ == "__main__":
    p = generate_handoff_bundle()
    print(f"✅ تم توليد ملف التسليم الذكي بنجاح: {p} ({p.stat().st_size / 1024:.1f} KB)")
