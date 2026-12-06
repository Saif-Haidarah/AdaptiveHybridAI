from __future__ import annotations
"""
[الطبقة 5: عارض الواجهات المريح للعين]
عرض HTML/Canvas التفاعلي داخل المحادثة بألوان مريحة نفسياً وتمدد تلقائي.
"""
import re
import html
import uuid
from pathlib import Path
from core.storage_and_telemetry import load_state, save_state_atomic

# إطار التصميم المريح نفسياً وبصرياً وعقلياً (Cognitive & Color Psychology Shell)
PRO_UI_CSS_SHELL = """
<link rel="stylesheet" href="https://jsdelivr.net">
<script defer src="https://jsdelivr.net"></script>
<script defer src="https://jsdelivr.net"
  onload="renderMathInElement(document.body, {delimiters:[{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}],throwOnError:false});"></script>
<style>
  @import url('https://googleapis.com');
  :root {
    /* لوحة ألوان هادئة تقلل إجهاد العين والحمل المعرفي */
    --bg-canvas: #131822;
    --bg-surface: #1c2331;
    --bg-elevated: #242d3d;
    --text-primary: #f1f5f9;
    --text-secondary: #94a3b8;
    --calm-blue: #38bdf8;
    --warm-amber: #fbbf24;
    --mint-green: #34d399;
    --soft-border: rgba(148, 163, 184, 0.18);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 100%;
    min-height: 100%;
    font-family: 'Cairo', system-ui, -apple-system, sans-serif;
    background-color: var(--bg-canvas);
    color: var(--text-primary);
    line-height: 1.65;
    direction: rtl;
    overflow-x: hidden;
  }
  body {
    padding: clamp(10px, 2.5vw, 22px);
  }
  .pro-container {
    width: 100%;
    max-width: 920px;
    margin: 0 auto;
    background: var(--bg-surface);
    border: 1px solid var(--soft-border);
    border-radius: 18px;
    padding: clamp(14px, 3vw, 26px);
    display: flex;
    flex-direction: column;
    gap: 18px; /* مسافات تنفس مريحة تقلل التشتت الذهني */
  }
  h1, h2, h3 {
    color: var(--text-primary);
    font-weight: 700;
    text-align: center;
    font-size: clamp(1.1rem, 2.8vw, 1.45rem);
    letter-spacing: -0.01em;
  }
  .psy-subtitle {
    text-align: center;
    color: var(--text-secondary);
    font-size: 0.9rem;
    margin-top: -10px;
  }
  /* بطاقة المعادلات بأسلوب بصري هادئ */
  .math-banner, .formula-box {
    background: var(--bg-elevated);
    border-right: 4px solid var(--calm-blue);
    border-radius: 10px;
    padding: 12px 16px;
    font-size: 0.92rem;
    color: #e2e8f0;
    direction: ltr;
    text-align: center;
  }
  .viewport-box {
    width: 100%;
    background: #0f131c;
    border: 1px solid var(--soft-border);
    border-radius: 14px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 10px;
  }
  svg, canvas {
    width: 100%;
    max-width: 100%;
    height: 300px;
    min-height: 260px;
    display: block;
    border-radius: 8px;
  }
  .control-panel {
    background: var(--bg-elevated);
    border: 1px solid var(--soft-border);
    border-radius: 14px;
    padding: 16px;
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(min(100%, 200px), 1fr));
    gap: 14px 18px;
    align-items: center;
  }
  .control-panel > div { display: flex; flex-direction: column; gap: 6px; }
  label {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    font-weight: 600;
    font-size: 0.9rem;
    color: #cbd5e1;
    margin-bottom: 6px;
  }
  input[type="range"] {
    width: 100%;
    accent-color: var(--calm-blue);
    cursor: pointer;
    height: 6px;
    border-radius: 6px;
  }
  .ergo-btn-pair {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    width: 100%;
    grid-column: 1 / -1;
  }
  .ergo-btn {
    flex: 1 1 140px;
    min-height: 44px;
    padding: 10px 16px;
    background: var(--calm-blue);
    color: #0f172a;
    font-weight: 700;
    font-size: 0.92rem;
    border: none;
    border-radius: 10px;
    cursor: pointer;
    font-family: inherit;
    transition: opacity 0.2s ease;
  }
  .ergo-btn:hover { opacity: 0.9; }
  .ergo-btn.secondary {
    background: rgba(148, 163, 184, 0.16);
    color: var(--text-primary);
    border: 1px solid var(--soft-border);
  }
  .table-wrap { width: 100%; overflow-x: auto; border-radius: 12px; border: 1px solid var(--soft-border); }
  table { width: 100%; border-collapse: collapse; font-size: 0.9rem; background: var(--bg-elevated); }
  th, td { padding: 11px 12px; text-align: center; border-bottom: 1px solid var(--soft-border); }
  th { background: rgba(56, 189, 248, 0.12); color: var(--calm-blue); font-weight: 700; }
  tr:last-child td { border-bottom: none; }
  .formulae { display: flex; flex-wrap: wrap; justify-content: center; gap: 14px; margin-top: 8px; font-weight: 600; color: #38bdf8; }
  .legend-overlay { display: flex; flex-wrap: wrap; justify-content: center; gap: 18px; font-size: 0.88rem; color: #cbd5e1; }
  .legend-item { display: flex; align-items: center; gap: 6px; }
  .dot { width: 12px; height: 12px; border-radius: 50%; display: inline-block; }
  .dot.ideal { background: #38bdf8; }
  .dot.drag { background: #fbbf24; }
  .primary-btn, .secondary-btn {
    flex: 1 1 140px; min-height: 44px; padding: 10px 16px; border-radius: 10px;
    font-weight: 700; font-size: 0.92rem; cursor: pointer; font-family: inherit; border: none;
  }
  .primary-btn { background: #38bdf8; color: #0f172a; }
  .secondary-btn { background: rgba(148,163,184,0.18); color: #f1f5f9; border: 1px solid rgba(148,163,184,0.25); }
</style>
<script>
  // تمديد ارتفاع الإطار تلقائياً لضمان عرض المحتوى بالكامل بدون قص
  function notifyFullHeight() {
    const h = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
    window.parent.postMessage({ type: 'resize-artifact', height: h + 24 }, '*');
  }
  window.addEventListener('load', () => { setTimeout(notifyFullHeight, 120); setTimeout(notifyFullHeight, 600); });
  window.addEventListener('resize', notifyFullHeight);
</script>
"""

def sanitize_and_harmonize_html(raw_html: str) -> str:
    """يزيل علامات الماركداون ويجرد الوسوم من style المضمن المتعارض ليفرض التصميم الموحد المريح للعين."""
    cleaned = re.sub(r"^```(?:html)?\s*", "", raw_html.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    # حذف وسوم <body> المكررة إن وجدت
    cleaned = re.sub(r"</?body[^>]*>", "", cleaned, flags=re.IGNORECASE)
    # تجريد جميع العناصر من style="..." المضمنة المتعارضة مع النظام البصري الهادئ
    cleaned = re.sub(r'\s+style\s*=\s*"[^"]*"', "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+style\s*=\s*'[^']*'", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def inject_pro_shell(raw_html: str) -> str:
    harmonized = sanitize_and_harmonize_html(raw_html)
    if "<head>" in harmonized.lower():
        return harmonized.replace("</head>", f"{PRO_UI_CSS_SHELL}\n</head>", 1)
    inner = harmonized if "pro-container" in harmonized else f"<div class='pro-container'>{harmonized}</div>"
    return f"<!DOCTYPE html><html lang='ar' dir='rtl'><head><meta charset='UTF-8'><meta name='viewport' content='width=device-width, initial-scale=1.0'>{PRO_UI_CSS_SHELL}</head><body>{inner}</body></html>"


def render_artifact_inside_chat(artifact_html: str, sources_list: list[str] | None = None, height: int = 760) -> None:
    from IPython.display import HTML, display
    polished_html = inject_pro_shell(artifact_html)
    escaped_srcdoc = html.escape(polished_html, quote=True)
    uid = uuid.uuid4().hex[:8]

    sources_html = ""
    if sources_list:
        items = "".join(f"<li style='margin-bottom:4px;'>{html.escape(s)}</li>" for s in sources_list)
        sources_html = f"""
        <details style="margin-top:8px;background:#1c2331;border:1px solid rgba(148,163,184,0.2);border-radius:10px;padding:8px 14px;color:#94a3b8;font-family:sans-serif;direction:rtl;">
          <summary style="cursor:pointer;font-weight:600;color:#38bdf8;">📚 سجل التحقق والمصادر ({len(sources_list)}) — اضغط للعرض</summary>
          <ul style="margin-top:8px;padding-right:18px;font-size:13px;direction:ltr;text-align:left;">{items}</ul>
        </details>
        """

    wrapper = f"""
    <div style="width:100%;margin:12px 0;font-family:system-ui,-apple-system,sans-serif;">
      <div style="display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;align-items:center;background:#1c2331;border:1px solid rgba(148,163,184,0.2);border-bottom:none;border-radius:14px 14px 0 0;padding:8px 14px;direction:rtl;">
        <span style="color:#cbd5e1;font-size:12.5px;font-weight:600;">🧠 معاينة مريحة بصرياً ومعرفياً (Full-View Adaptive UI)</span>
        <div style="display:flex;gap:8px;">
          <button id="copy_btn_{uid}" onclick="
            const code = document.getElementById('raw_code_{uid}').value;
            navigator.clipboard.writeText(code);
            this.textContent = '✅ تم النسخ!';
            setTimeout(() => this.textContent = '📋 نسخ الكود', 2000);
          " style="background:#38bdf8;color:#0f172a;border:none;border-radius:8px;padding:5px 12px;font-size:12px;font-weight:700;cursor:pointer;">📋 نسخ الكود</button>
          <button onclick="
            const code = document.getElementById('raw_code_{uid}').value;
            const blob = new Blob([code], {{type: 'text/html;charset=utf-8'}});
            const a = document.createElement('a');
            a.href = URL.createObjectURL(blob);
            a.download = 'cognitive_ui_{uid}.html';
            a.click();
          " style="background:rgba(148,163,184,0.16);color:#f1f5f9;border:1px solid rgba(148,163,184,0.25);border-radius:8px;padding:5px 12px;font-size:12px;font-weight:600;cursor:pointer;">⬇️ تحميل HTML</button>
        </div>
      </div>
      <textarea id="raw_code_{uid}" style="display:none;">{html.escape(polished_html)}</textarea>
      <iframe id="frame_{uid}" srcdoc="{escaped_srcdoc}" sandbox="allow-scripts"
              style="width:100%;height:{height}px;border:1px solid rgba(148,163,184,0.2);border-radius:0 0 14px 14px;background:#131822;display:block;"></iframe>
      <script>
        window.addEventListener('message', function(e) {{
          if (e.data && e.data.type === 'resize-artifact' && e.data.height) {{
            const fr = document.getElementById('frame_{uid}');
            if (fr) fr.style.height = Math.max(520, e.data.height) + 'px';
          }}
        }});
      </script>
      {sources_html}
    </div>
    """
    display(HTML(wrapper))

def save_active_artifact_for_patching(state_path: Path, blocks: dict[str, str]) -> None:
    state = load_state(state_path, default_state={})
    state["active_ui_artifact"] = blocks
    save_state_atomic(state, state_path)

def load_active_artifact(state_path: Path) -> dict[str, str]:
    state = load_state(state_path, default_state={})
    return state.get("active_ui_artifact", {})
