from __future__ import annotations
"""
[الطبقة 5: المخرج الفني والمشرف 3D]
وضع خطط التصميم (JSON Blueprint) وتنفيذ محاكيات الفيزياء والكيمياء 3D بدقة حتمية.
"""
import json
from pathlib import Path
import re
from typing import Any

class CreativeDesignDirector:
    def __init__(self, state_path: Path) -> None:
        self.state_path = state_path

    def plan_3d_reaction(self, reaction_query: str, agent: Any) -> dict[str, Any]:
        prompt = (
            "You are a 3D Computational Chemistry Director. Output ONLY valid JSON (no markdown, no HTML) for: "
            f"{reaction_query}\n"
            "Keys: `title` (Arabic), `equation` (clean unicode like CH4 + 2O2 -> CO2 + 2H2O), `enthalpy`, "
            "`reactants` (list of {sym, x, y, z, color, r}), `products` (list of {sym, x, y, z, color, r}), "
            "`bonds_react` (list of [i, j]), `bonds_prod` (list of [i, j]), `notes` (Arabic)."
        )
        raw = agent._generate_direct_simulation(prompt, prefer_local=False)
        m = re.search(r"\{[\s\S]*\}", raw)
        try:
            plan = json.loads(m.group(0)) if m else {}
        except Exception:
            plan = {}

        default_rxn = {
            "title": "محاكاة تفاعل احتراق الميثان ثلاثي الأبعاد (3D Combustion Lab)",
            "equation": "CH₄ + 2O₂  ⟶  CO₂ + 2H₂O",
            "enthalpy": "ΔH = -890.4 kJ/mol (طارد للحرارة)",
            "reactants": [
                {"sym": "C", "x": -1.8, "y": 0.0, "z": 0.0, "color": "#64748b", "r": 22},
                {"sym": "H", "x": -2.6, "y": 0.8, "z": 0.6, "color": "#f8fafc", "r": 14},
                {"sym": "H", "x": -2.6, "y": -0.8, "z": -0.6, "color": "#f8fafc", "r": 14},
                {"sym": "H", "x": -1.0, "y": 0.8, "z": -0.6, "color": "#f8fafc", "r": 14},
                {"sym": "H", "x": -1.0, "y": -0.8, "z": 0.6, "color": "#f8fafc", "r": 14},
                {"sym": "O", "x": 1.4, "y": 0.9, "z": 0.0, "color": "#ef4444", "r": 19},
                {"sym": "O", "x": 2.4, "y": 0.9, "z": 0.0, "color": "#ef4444", "r": 19},
                {"sym": "O", "x": 1.4, "y": -0.9, "z": 0.0, "color": "#ef4444", "r": 19},
                {"sym": "O", "x": 2.4, "y": -0.9, "z": 0.0, "color": "#ef4444", "r": 19},
            ],
            "products": [
                {"sym": "C", "x": 0.0, "y": 0.9, "z": 0.0, "color": "#64748b", "r": 22},
                {"sym": "H", "x": -2.5, "y": -0.5, "z": 0.5, "color": "#f8fafc", "r": 14},
                {"sym": "H", "x": -1.3, "y": -0.5, "z": -0.5, "color": "#f8fafc", "r": 14},
                {"sym": "H", "x": 1.3, "y": -0.5, "z": 0.5, "color": "#f8fafc", "r": 14},
                {"sym": "H", "x": 2.5, "y": -0.5, "z": -0.5, "color": "#f8fafc", "r": 14},
                {"sym": "O", "x": -1.1, "y": 0.9, "z": 0.0, "color": "#ef4444", "r": 19},
                {"sym": "O", "x": 1.1, "y": 0.9, "z": 0.0, "color": "#ef4444", "r": 19},
                {"sym": "O", "x": -1.9, "y": -1.0, "z": 0.0, "color": "#ef4444", "r": 19},
                {"sym": "O", "x": 1.9, "y": -1.0, "z": 0.0, "color": "#ef4444", "r": 19},
            ],
            "bonds_react": [[0,1],[0,2],[0,3],[0,4],[5,6],[7,8]],
            "bonds_prod": [[0,5],[0,6],[7,1],[7,2],[8,3],[8,4]],
            "notes": "تتكسر روابط C-H و O=O عند طاقة التنشيط وتتكون روابط C=O و O-H المستقرة مع تحرير طاقة حرارية."
        }
        for k, v in default_rxn.items():
            if not plan.get(k):
                plan[k] = v
        return plan


    def render_3d_chemistry_lab(self, plan: dict[str, Any]) -> str:
        data_json = json.dumps(plan, ensure_ascii=False)
        html_tpl = """
<div class="pro-container">
  <h2>__TITLE__</h2>
  <div class="math-banner">
    <div class="formulae"><span>__EQ__</span> &nbsp;|&nbsp; <span style="color:#fbbf24">__ENTH__</span></div>
  </div>
  <div class="viewport-box">
    <canvas id="chem3d" width="800" height="360"></canvas>
    <div class="legend-overlay">
      <div class="legend-item"><span class="dot" style="background:#64748b"></span> كربون (C)</div>
      <div class="legend-item"><span class="dot" style="background:#ef4444"></span> أكسجين (O)</div>
      <div class="legend-item"><span class="dot" style="background:#f8fafc"></span> هيدروجين (H)</div>
      <div class="legend-item" style="color:#38bdf8;">🖱️ اسحب بالماوس أو اللمس للتدوير 3D</div>
    </div>
  </div>
  <div class="control-panel">
    <div>
      <label for="rxnProgress">مسار التفاعل: <span id="lblProg" style="color:#38bdf8">0% (متفاعلات)</span></label>
      <input type="range" id="rxnProgress" min="0" max="100" step="1" value="0">
    </div>
    <div>
      <label for="rotSpeed">سرعة الدوران: <span id="lblRot" style="color:#34d399">متوسط</span></label>
      <input type="range" id="rotSpeed" min="0" max="3" step="0.5" value="1">
    </div>
    <div class="ergo-btn-pair">
      <button id="btnReact" class="primary-btn">⚡ بدء التفاعل الكيميائي</button>
      <button id="btnResetChem" class="secondary-btn">🔄 إعادة للمتفاعلات</button>
    </div>
  </div>
</div>
<script>
  const RXN = __DATA__;
  const cv = document.getElementById('chem3d');
  const ctx = cv.getContext('2d');
  let rotY = 0.4, rotX = 0.25, dragging = false, lastX = 0, lastY = 0;
  let progress = 0, autoPlay = false;

  cv.addEventListener('mousedown', e => { dragging = true; lastX = e.clientX; lastY = e.clientY; });
  window.addEventListener('mouseup', () => dragging = false);
  window.addEventListener('mousemove', e => {
    if (!dragging) return;
    rotY += (e.clientX - lastX) * 0.01;
    rotX += (e.clientY - lastY) * 0.01;
    lastX = e.clientX; lastY = e.clientY;
  });

  function project3D(x, y, z) {
    const cosY = Math.cos(rotY), sinY = Math.sin(rotY);
    const x1 = x * cosY - z * sinY, z1 = z * cosY + x * sinY;
    const cosX = Math.cos(rotX), sinX = Math.sin(rotX);
    const y2 = y * cosX - z1 * sinX, z2 = z1 * cosX + y * sinX;
    const fov = 420 / (6 + z2);
    return { px: 400 + x1 * fov, py: 180 + y2 * fov, z: z2, scale: fov / 70 };
  }

  function draw3D() {
    const speed = parseFloat(document.getElementById('rotSpeed').value);
    if (!dragging) rotY += 0.008 * speed;
    if (autoPlay && progress < 100) {
      progress = Math.min(100, progress + 0.8);
      document.getElementById('rxnProgress').value = progress;
    }
    const t = progress / 100;
    document.getElementById('lblProg').textContent = t < 0.3 ? `${Math.round(progress)}% (متفاعلات)` : (t < 0.7 ? `${Math.round(progress)}% (حالة انتقالية)` : `${Math.round(progress)}% (نواتج)`);

    ctx.clearRect(0, 0, 800, 360);
    const n = Math.min(RXN.reactants.length, RXN.products.length);
    const atoms = [];
    for (let i = 0; i < n; i++) {
      const a = RXN.reactants[i], b = RXN.products[i];
      const x = a.x + (b.x - a.x) * t;
      const y = a.y + (b.y - a.y) * t + Math.sin(t * Math.PI) * 0.4;
      const z = a.z + (b.z - a.z) * t;
      const p = project3D(x, y, z);
      atoms.push({ ...p, sym: a.sym, color: a.color, r: a.r * p.scale });
    }

    const bonds = t < 0.5 ? RXN.bonds_react : RXN.bonds_prod;
    ctx.strokeStyle = t > 0.35 && t < 0.65 ? '#fbbf24' : 'rgba(148, 163, 184, 0.65)';
    ctx.lineWidth = 4;
    bonds.forEach(([i, j]) => {
      if (atoms[i] && atoms[j]) {
        ctx.beginPath(); ctx.moveTo(atoms[i].px, atoms[i].py); ctx.lineTo(atoms[j].px, atoms[j].py); ctx.stroke();
      }
    });

    atoms.sort((a, b) => b.z - a.z).forEach(at => {
      const grad = ctx.createRadialGradient(at.px - at.r*0.3, at.py - at.r*0.3, at.r*0.1, at.px, at.py, at.r);
      grad.addColorStop(0, '#ffffff'); grad.addColorStop(0.3, at.color); grad.addColorStop(1, '#0f172a');
      ctx.fillStyle = grad;
      ctx.beginPath(); ctx.arc(at.px, at.py, Math.max(8, at.r), 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = at.color === '#f8fafc' ? '#0f172a' : '#ffffff';
      ctx.font = 'bold 13px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText(at.sym, at.px, at.py);
    });
    requestAnimationFrame(draw3D);
  }

  document.getElementById('rxnProgress').addEventListener('input', e => { autoPlay = false; progress = parseFloat(e.target.value); });
  document.getElementById('btnReact').addEventListener('click', () => { if (progress >= 100) progress = 0; autoPlay = true; });
  document.getElementById('btnResetChem').addEventListener('click', () => { autoPlay = false; progress = 0; document.getElementById('rxnProgress').value = 0; });
  draw3D();
</script>
"""
        return (
            html_tpl.replace("__TITLE__", plan["title"])
            .replace("__EQ__", plan["equation"])
            .replace("__ENTH__", plan["enthalpy"])
            .replace("__DATA__", data_json)
        )
