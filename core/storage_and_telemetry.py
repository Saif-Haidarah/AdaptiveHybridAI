"""
[الطبقة 3: التخزين وقياس العتاد]
الحفظ الذري الآمن لحالة النظام STATE.json وقياس موارد الجهاز.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any


def _get_gpu_vram_gb() -> tuple[bool, float | None]:
    """
    يفحص وجود GPU ويقرأ إجمالي VRAM بالجيجابايت عبر nvidia-smi.
    وُضع في دالة مستقلة لأن جلسات Colab قد تبدأ بدون GPU أو تفقدها، لذا يجب التعامل مع غيابها
    بشكل آمن دون إسقاط التهيئة حتى نتمكن من الاعتماد على CPU و RAM عند الحاجة.
    """
    # التحقق من وجود nvidia-smi أولاً لتجنب فشل استدعاء أمر غير موجود في بيئات CPU فقط.
    if shutil.which("nvidia-smi") is None:
        return False, None

    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            check=True,
            timeout=5,
        )
        first_line = result.stdout.strip().splitlines()[0].strip()
        # تحويل الميجابايت إلى جيجابايت عشري (1000 MB = 1 GB) لتوحيد القياس مع مؤشرات الذاكرة.
        vram_gb = round(float(first_line) / 1000.0, 2)
        return True, vram_gb
    except Exception:
        # إرجاع حالة حذرة عند أي خطأ مؤقت في الاستعلام لتفادي تعطل بدء الجلسة.
        return False, None


def measure_hardware() -> dict[str, Any]:
    """
    يقيس RAM الكلية والمتاحة، حالة GPU و VRAM، والمساحة الحرة على القرص المؤقت.
    وُضع قبل تحميل أي نموذج أو بيانات كبيرة لحساب ميزانية الذاكرة ومنع انهيار الجلسة (OOM).
    """
    ram_total_gb: float | None = None
    ram_available_gb: float | None = None

    # قراءة /proc/meminfo مباشرة في لينكس لأنها سريعة ولا تحتاج إلى مكتبات إضافية.
    meminfo_path = Path("/proc/meminfo")
    if meminfo_path.exists():
        mem_values: dict[str, float] = {}
        with open(meminfo_path, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.split(":")
                if len(parts) == 2:
                    key = parts[0].strip()
                    # القسمة على 1024^2 تحوّل القيم من كيلوبايت (kB) إلى جيجابايت ثنائي (GB).
                    num_str = parts[1].strip().split()[0]
                    mem_values[key] = float(num_str) / (1024 ** 2)

        if "MemTotal" in mem_values:
            ram_total_gb = round(mem_values["MemTotal"], 2)
        if "MemAvailable" in mem_values:
            ram_available_gb = round(mem_values["MemAvailable"], 2)

    gpu_available, vram_total_gb = _get_gpu_vram_gb()

    # فحص /content لأنه مساحة العمل المؤقتة للملفات والأوزان العابرة أثناء الجلسة.
    disk_usage = shutil.disk_usage("/content")
    disk_free_gb = round(disk_usage.free / (1024 ** 3), 2)

    return {
        "ram_total_gb": ram_total_gb,
        "ram_available_gb": ram_available_gb,
        "gpu_available": gpu_available,
        "vram_total_gb": vram_total_gb,
        "disk_free_gb": disk_free_gb,
        "measured_at": datetime.now(timezone.utc).isoformat(),
    }


def _strip_secrets_recursive(obj):
    if isinstance(obj, dict):
        return {
            k: _strip_secrets_recursive(v)
            for k, v in obj.items()
            if not any(s in str(k).lower() for s in ("token", "secret", "password", "api_key"))
        }
    if isinstance(obj, list):
        return [_strip_secrets_recursive(i) for i in obj]
    return obj

def save_state_atomic(state: dict[str, Any], state_path: Path) -> Path:
    """
    يحفظ قاموس الحالة في Google Drive عبر الكتابة الذرية (ملف مؤقت -> flush -> fsync -> os.replace).
    وُضع لحماية STATE.json من التلف أو الكتابة الجزئية إذا انقطعت جلسة Colab أثناء الحفظ.
    """
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = datetime.now(timezone.utc).isoformat()

    # وضع الملف المؤقت في نفس مجلد الهدف يضمن أن os.replace يتم ذرياً على نفس نظام الملفات.
    temp_path = state_path.with_suffix(state_path.suffix + ".tmp")

    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.flush()
        # os.fsync يجبر نظام التشغيل على تفريغ البيانات فعلياً إلى القرص قبل الاستبدال.
        os.fsync(f.fileno())

    os.replace(temp_path, state_path)
    return state_path


def load_state(state_path: Path, default_state: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    يقرأ ملف STATE.json ويعيد نسخة من الحالة الافتراضية فقط إذا لم يكن الملف موجوداً بعد.
    وُضع لاستعادة حالة المشروع بأمان عند بدء جلسة Colab جديدة أو بعد انقطاعها.
    """
    if not state_path.exists():
        if default_state is None:
            raise FileNotFoundError(f"State file not found: {state_path}")
        return json.loads(json.dumps(default_state))

    with open(state_path, "r", encoding="utf-8") as f:
        return json.load(f)
