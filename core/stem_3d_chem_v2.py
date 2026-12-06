from __future__ import annotations
"""
[الطبقة 4: محرك الكيمياء والهندسة 3D]
حساب الإحداثيات الجزيئية والهندسية ثلاثية الأبعاد.
"""
import json
from pathlib import Path
from typing import Any
import sympy as sp

from core.apr_verifier_v2 import APRCodeVerifier
from core.contracts_v2 import ExecutionResult
from core.ui_exporter_v2 import export_ergonomic_ui_bundle

class ChemistryAnd3DEngine:
    """
    محرك الكيمياء التحليلية (SymPy) والرسوم الهندسية الفيزيائية ثلاثية الأبعاد (Three.js)
    يعمل بأقل استهلاك للموارد عبر تفريغ التصيير ثلاثي الأبعاد لمتصفح المستخدم.
    """
    def __init__(self, state_path: Path, ui_output_dir: Path) -> None:
        self.state_path = state_path
        self.ui_output_dir = ui_output_dir
        self.verifier = APRCodeVerifier(state_path=state_path, max_ram_mb=512, timeout_sec=8)

    def verify_chemical_balance(
        self,
        reactants: list[dict[str, int]],
        products: list[dict[str, int]],
        coefficients: list[int],
    ) -> ExecutionResult:
        """
        يتحقق رياضياً من قانون حفظ الكتلة (عدد الذرات لكل عنصر) في أي معادلة كيميائية موزونة.
        """
        if len(coefficients) != len(reactants) + len(products):
            return ExecutionResult(
                request_id="chem_balance", status="Executed", ok=False,
                errors=["عدد المعاملات لا يطابق عدد المركبات الكيميائية."]
            )
        if any(c <= 0 for c in coefficients):
            return ExecutionResult(
                request_id="chem_balance", status="Executed", ok=False,
                errors=["جميع المعاملات الكيميائية يجب أن تكون أعداداً صحيحة موجبة."]
            )

        r_coeffs = coefficients[:len(reactants)]
        p_coeffs = coefficients[len(reactants):]

        elements: set[str] = set()
        for comp in reactants + products:
            elements.update(comp.keys())

        imbalances: list[str] = []
        for el in sorted(elements):
            left_atoms = sum(r_coeffs[i] * reactants[i].get(el, 0) for i in range(len(reactants)))
            right_atoms = sum(p_coeffs[j] * products[j].get(el, 0) for j in range(len(products)))
            if left_atoms != right_atoms:
                imbalances.append(f"Element {el}: Left={left_atoms} != Right={right_atoms}")

        passed = len(imbalances) == 0
        if passed:
            self.verifier.record_repair_lesson(
                bug_summary="Chemical Stoichiometry Balance",
                fix_summary=f"Verified conservation of mass for elements {sorted(elements)} with coeffs {coefficients}",
            )

        return ExecutionResult(
            request_id="chem_balance",
            status="Verified" if passed else "Executed",
            ok=passed,
            output={"passed": passed, "coefficients": coefficients, "elements": sorted(elements)},
            errors=imbalances,
        )

    def render_3d_physics_scene(
        self,
        title: str,
        explanation_ar: str,
        objects_3d: list[dict[str, Any]],
        mermaid_code: str = "",
    ) -> list[str]:
        """
        يولّد مشهداً هندسياً فيزيائياً ثلاثي الأبعاد (Three.js) مع تحكم تفاعلي بالماوس/اللمس
        ويصدّره ذرياً إلى واجهة ui_bundle بدون استهلاك رام Colab.
        """
        scene_json = json.dumps(objects_3d, ensure_ascii=False)
        three_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<style>
  body {{ margin: 0; overflow: hidden; background: #0b0f17; font-family: sans-serif; }}
  #hud {{ position: absolute; top: 10px; left: 10px; color: #38bdf8; background: rgba(15,23,42,0.8);
         padding: 6px 12px; border-radius: 8px; font-size: 12px; pointer-events: none; }}
</style>
<script src="https://cloudflare.com"></script>
</head>
<body>
<div id="hud">3D CAD / Physics Viewport • Drag to Rotate</div>
<script>
  const scene = new THREE.Scene();
  scene.add(new THREE.GridHelper(14, 14, 0x334155, 0x1e293b));
  scene.add(new THREE.AxesHelper(5));

  const camera = new THREE.PerspectiveCamera(55, window.innerWidth / window.innerHeight, 0.1, 1000);
  camera.position.set(6, 5, 8);
  camera.lookAt(0, 0, 0);

  const renderer = new THREE.WebGLRenderer({{ antialias: true }});
  renderer.setSize(window.innerWidth, window.innerHeight);
  document.body.appendChild(renderer.domElement);

  const light = new THREE.DirectionalLight(0xffffff, 1.1);
  light.position.set(8, 12, 10);
  scene.add(light);
  scene.add(new THREE.AmbientLight(0x404040, 1.5));

  const items = {scene_json};
  const group = new THREE.Group();
  items.forEach(obj => {{
    let geom;
    if (obj.type === "sphere") geom = new THREE.SphereGeometry(obj.radius || 0.6, 24, 24);
    else if (obj.type === "cylinder") geom = new THREE.CylinderGeometry(obj.radius || 0.3, obj.radius || 0.3, obj.height || 2, 24);
    else geom = new THREE.BoxGeometry(obj.w || 1.5, obj.h || 1.0, obj.d || 1.5);

    const mat = new THREE.MeshStandardMaterial({{ color: obj.color || 0x10a37f, wireframe: !!obj.wireframe }});
    const mesh = new THREE.Mesh(geom, mat);
    mesh.position.set(obj.x || 0, obj.y || 0, obj.z || 0);
    group.add(mesh);
  }});
  scene.add(group);

  let isDragging = false, prevX = 0, prevY = 0;
  document.addEventListener("pointerdown", e => {{ isDragging = true; prevX = e.clientX; prevY = e.clientY; }});
  document.addEventListener("pointerup", () => isDragging = false);
  document.addEventListener("pointermove", e => {{
    if (!isDragging) return;
    group.rotation.y += (e.clientX - prevX) * 0.01;
    group.rotation.x += (e.clientY - prevY) * 0.01;
    prevX = e.clientX; prevY = e.clientY;
  }});

  function animate() {{
    requestAnimationFrame(animate);
    if (!isDragging) group.rotation.y += 0.004;
    renderer.render(scene, camera);
  }}
  animate();
</script>
</body>
</html>"""

        return export_ergonomic_ui_bundle(
            output_dir=self.ui_output_dir,
            payload_data={
                "provider": "STEM 3D & Chemistry Engine",
                "model": "SymPy + Three.js",
                "explanation": explanation_ar,
                "mermaid_code": mermaid_code or "flowchart LR\n    A[Physics/Chem Solver] --> B[SymPy Verified]\n    B --> C[3D Three.js Viewport]",
                "sandbox_html": three_html,
            },
        )
