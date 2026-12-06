from __future__ import annotations
"""
[الطبقة 5: مصدّر حزم الواجهات]
تصدير التطبيقات التفاعلية كملفات HTML/CSS/JS مستقلة.
"""
import json
import os
from pathlib import Path
from typing import Any

def _write_atomic(path: Path, content: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

INDEX_HTML_V2 = """<!DOCTYPE html>
<html lang="ar" dir="rtl" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0" />
  <title>Adaptive Hybrid AI — Ergonomic STEM Workspace</title>
  <link rel="stylesheet" href="./style.css" />
  <link rel="stylesheet" href="https://jsdelivr.net" />
  <script defer src="https://jsdelivr.net"></script>
  <script defer src="https://jsdelivr.net"></script>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <span class="pulse-dot"></span>
      <h1>Adaptive Hybrid AI</h1>
    </div>
    <div class="controls">
      <span id="meta-badge" class="badge">Ready</span>
      <button id="theme-toggle" class="icon-btn" type="button" title="تبديل الإضاءة">☀️</button>
    </div>
  </header>

  <main class="workspace">
    <article class="prose-card">
      <div id="lesson-output" class="prose-body">جاري تحميل الدرس من الذاكرة...</div>
    </article>

    <section class="tool-card">
      <div class="card-header">
        <h2>المخطط البصري (Mermaid Architecture)</h2>
        <button id="render-mermaid-btn" class="action-btn" type="button">عرض المخطط</button>
      </div>
      <div id="mermaid-container" class="diagram-viewport">
        <p class="muted-hint">اضغط على "عرض المخطط" لتوليد الرسم التوضيحي بدون استهلاك الذاكرة مسبقاً.</p>
      </div>
    </section>

    <section class="tool-card">
      <div class="card-header">
        <h2>بيئة المعاينة المعزولة (Interactive Sandbox)</h2>
        <button id="run-sandbox-btn" class="action-btn secondary" type="button">تشغيل المعاينة</button>
      </div>
      <iframe id="sandbox-frame" sandbox="allow-scripts" title="Interactive Sandbox"></iframe>
    </section>
  </main>

  <script src="./app.js" defer></script>
</body>
</html>
"""

STYLE_CSS_V2 = """
:root[data-theme="dark"] {
  --bg-page: #131416;
  --bg-surface: #1c1e22;
  --bg-code: #0d0e10;
  --border-subtle: #2b2e36;
  --text-primary: #ececf1;
  --text-secondary: #a1a5b0;
  --accent: #10a37f;
  --accent-soft: rgba(16, 163, 127, 0.14);
  --inline-code-bg: #262930;
  --inline-code-text: #7dd3fc;
}

:root[data-theme="light"] {
  --bg-page: #f7f7f5;
  --bg-surface: #ffffff;
  --bg-code: #1e2025;
  --border-subtle: #e2e4e9;
  --text-primary: #1f2328;
  --text-secondary: #59636e;
  --accent: #0d8a6a;
  --accent-soft: rgba(13, 138, 106, 0.1);
  --inline-code-bg: #eef1f5;
  --inline-code-text: #0369a1;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans Arabic", sans-serif;
  background: var(--bg-page);
  color: var(--text-primary);
  line-height: 1.8;
  font-size: 16.5px;
  -webkit-font-smoothing: antialiased;
  transition: background 0.2s ease, color 0.2s ease;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.75rem 1.25rem;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border-subtle);
}

.brand { display: flex; align-items: center; gap: 0.6rem; }
.brand h1 { margin: 0; font-size: 1rem; font-weight: 600; }

.pulse-dot {
  width: 9px; height: 9px; border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 8px var(--accent);
}

.controls { display: flex; align-items: center; gap: 0.6rem; }

.badge {
  background: var(--accent-soft);
  color: var(--accent);
  border: 1px solid var(--accent);
  padding: 0.2rem 0.65rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  direction: ltr;
}

.icon-btn {
  background: transparent;
  border: 1px solid var(--border-subtle);
  color: var(--text-primary);
  border-radius: 8px;
  padding: 0.35rem 0.6rem;
  cursor: pointer;
}

.workspace {
  max-width: 74ch;
  margin: 0 auto;
  padding: 1.25rem 1rem 3rem;
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}

.prose-card, .tool-card {
  background: var(--bg-surface);
  border: 1px solid var(--border-subtle);
  border-radius: 14px;
  padding: 1.35rem;
}

.prose-body h2, .prose-body h3 {
  color: var(--accent);
  margin-top: 1.4rem;
  margin-bottom: 0.6rem;
  font-size: 1.15rem;
}

.prose-body p { margin: 0.75rem 0; }

.ltr-inline {
  direction: ltr;
  unicode-bidi: isolate;
  display: inline-block;
  background: var(--inline-code-bg);
  color: var(--inline-code-text);
  padding: 0.1rem 0.42rem;
  border-radius: 6px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.88em;
}

.code-wrapper {
  direction: ltr;
  unicode-bidi: isolate;
  margin: 1rem 0;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid var(--border-subtle);
  background: var(--bg-code);
}

.code-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0.4rem 0.85rem;
  background: rgba(255, 255, 255, 0.04);
  color: #9ca3af;
  font-size: 0.78rem;
  font-family: ui-monospace, monospace;
}

.copy-btn {
  background: transparent;
  border: 1px solid #374151;
  color: #d1d5db;
  border-radius: 6px;
  padding: 0.2rem 0.55rem;
  font-size: 0.75rem;
  cursor: pointer;
}

pre {
  margin: 0;
  padding: 0.95rem;
  overflow-x: auto;
  color: #f3f4f6;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.88rem;
  line-height: 1.55;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 0.85rem;
}

.card-header h2 { margin: 0; font-size: 0.98rem; color: var(--text-primary); }

.action-btn {
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: 8px;
  padding: 0.45rem 0.9rem;
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
}

.action-btn.secondary { background: #3b82f6; }

.diagram-viewport {
  width: 100%;
  overflow-x: auto;
  background: var(--bg-code);
  border-radius: 10px;
  padding: 1rem;
  text-align: center;
  direction: ltr;
}

.muted-hint { color: var(--text-secondary); font-size: 0.88rem; margin: 0; direction: rtl; }


/* Multi-Viewport Fluid Typography & Safe-Area Support */
body {
  font-size: clamp(15px, 2.2vw, 17px);
  padding-bottom: env(safe-area-inset-bottom, 1rem);
  padding-left: env(safe-area-inset-left, 0px);
  padding-right: env(safe-area-inset-right, 0px);
}
.prose-body h2 { font-size: clamp(1.15rem, 3vw, 1.35rem); }
.prose-body h3 { font-size: clamp(1.02rem, 2.5vw, 1.18rem); }
.katex-display { direction: ltr; overflow-x: auto; overflow-y: hidden; padding: 0.4rem 0; }
@media (max-width: 480px) {
  .workspace { padding: 0.75rem 0.65rem 2.5rem; gap: 0.9rem; }
  .prose-card, .tool-card { padding: 1rem; border-radius: 10px; }
  .topbar { padding: 0.6rem 0.85rem; }
}

iframe#sandbox-frame {
  width: 100%;
  height: 280px;
  border: 1px solid var(--border-subtle);
  border-radius: 10px;
  background: #ffffff;
}
"""



APP_JS_V2 = r"""
let sessionPayload = {
  provider: "gemini",
  model: "gemini-2.5-flash",
  explanation: "مرحباً بك في مساحة العمل التعليمية الذكية.",
  mermaid_code: "flowchart LR\n    A[English Source] --> B[Triplet Compression]\n    B --> C[Ergonomic Arabic UI]",
  sandbox_html: "<div dir='rtl' style='font-family:sans-serif;padding:14px;'>جاهز للمعاينة التفاعلية.</div>"
};
let mermaidLoaded = false;

function escapeHtml(str) {
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function formatErgonomicContent(rawText) {
  let cleaned = rawText.replace(/```mermaid[\s\S]*?```/g, "");

  const codeBlocks = [];
  cleaned = cleaned.replace(/```(\w*)\n([\s\S]*?)```/g, (_, lang, code) => {
    const id = codeBlocks.length;
    const label = lang || "code";
    codeBlocks.push(
      `<div class="code-wrapper">` +
      `<div class="code-header"><span>${escapeHtml(label)}</span><button class="copy-btn" onclick="copyCodeBlock(${id})">Copy</button></div>` +
      `<pre id="code-blk-${id}"><code>${escapeHtml(code.trim())}</code></pre></div>`
    );
    return `@@CODE_BLOCK_${id}@@`;
  });

  let html = escapeHtml(cleaned);
  html = html.replace(/^###\s+(.*)$/gm, "<h3>$1</h3>");
  html = html.replace(/^##\s+(.*)$/gm, "<h2>$1</h2>");
  html = html.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
  html = html.replace(/`([^`]+)`/g, '<span class="ltr-inline">$1</span>');
  html = html.replace(/\$([^$]+)\$/g, '<span class="ltr-inline">$1</span>');

  html = html.split(/\n{2,}/).map(p => {
    const trimmed = p.trim();
    if (!trimmed) return "";
    if (trimmed.startsWith("<h") || trimmed.startsWith("@@CODE_BLOCK_")) return trimmed;
    return `<p>${trimmed.replace(/\n/g, "<br/>")}</p>`;
  }).join("");

  codeBlocks.forEach((blk, idx) => {
    html = html.replace(`@@CODE_BLOCK_${idx}@@`, blk);
  });

  return html;
}

window.copyCodeBlock = function(id) {
  const el = document.getElementById(`code-blk-${id}`);
  if (el) navigator.clipboard.writeText(el.textContent);
};

async function loadPayload() {
  try {
    const resp = await fetch("./payload.json", { cache: "no-store" });
    if (resp.ok) sessionPayload = await resp.json();
  } catch (_) {}

  document.getElementById("meta-badge").textContent =
    `${sessionPayload.provider || "ai"} • ${sessionPayload.model || ""}`;
  document.getElementById("lesson-output").innerHTML =
    formatErgonomicContent(sessionPayload.explanation || "");
  if (typeof renderMathInElement === "function") {
    renderMathInElement(document.getElementById("lesson-output"), {
      delimiters: [
        {left: "$$", right: "$$", display: true},
        {left: "$", right: "$", display: false}
      ],
      throwOnError: false
    });
  }
}

async function renderMermaidLazy() {
  const box = document.getElementById("mermaid-container");
  if (!sessionPayload.mermaid_code) {
    box.innerHTML = '<p class="muted-hint">لا يوجد مخطط في هذه الجلسة.</p>';
    return;
  }
  if (!mermaidLoaded) {
    await new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = "https://jsdelivr.net";
      s.onload = () => {
        const isDark = document.documentElement.getAttribute("data-theme") === "dark";
        window.mermaid.initialize({ startOnLoad: false, theme: isDark ? "dark" : "default" });
        mermaidLoaded = true;
        resolve();
      };
      s.onerror = reject;
      document.head.appendChild(s);
    });
  }
  const { svg } = await window.mermaid.render("mmd_" + Date.now(), sessionPayload.mermaid_code);
  box.innerHTML = svg;
}

function runSandboxLazy() {
  document.getElementById("sandbox-frame").srcdoc = sessionPayload.sandbox_html || "";
}

document.getElementById("theme-toggle").addEventListener("click", () => {
  const root = document.documentElement;
  const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
  root.setAttribute("data-theme", next);
  document.getElementById("theme-toggle").textContent = next === "dark" ? "☀️" : "🌙";
});

document.getElementById("render-mermaid-btn").addEventListener("click", renderMermaidLazy);
document.getElementById("run-sandbox-btn").addEventListener("click", runSandboxLazy);
window.addEventListener("DOMContentLoaded", loadPayload);
"""

def export_ergonomic_ui_bundle(output_dir: Path, payload_data: dict[str, Any]) -> list[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    _write_atomic(output_dir / "index.html", INDEX_HTML_V2)
    _write_atomic(output_dir / "style.css", STYLE_CSS_V2)
    _write_atomic(output_dir / "app.js", APP_JS_V2)
    _write_atomic(output_dir / "payload.json", json.dumps(payload_data, ensure_ascii=False, indent=2))
    return sorted(p.name for p in output_dir.iterdir() if p.is_file())
