from __future__ import annotations
"""
[الطبقة 3: محرك الذاكرة السداسي]
تخزين واسترجاع المعرفة عبر 6 طبقات زمنية وسياقية مع حارس الخصوصية.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from typing import Any

# إضافة جذر المشروع لاستيراد أدوات القياس والحفظ الذري دون تكرار تعريفها.
PROJECT_ROOT = "/content/drive/MyDrive/AdaptiveHybridAI"
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.storage_and_telemetry import load_state, measure_hardware, save_state_atomic


SIX_LAYERS: tuple[str, ...] = (
    "L1_identity_policy",
    "L2_persistent_state",
    "L3_active_context",
    "L4_artifacts_knowledge",
    "L5_execution_episodes",
    "L6_protected_summaries",
)


@dataclass
class MemoryGuardrailDecision:
    """
    يمثل قرار حارس الذاكرة قبل تخصيص سياق كبير أو تحميل نموذج.
    وُضع لمنع انهيار جلسة Colab عند اقتراب استهلاك RAM من الحد المتاح.
    """

    allowed: bool
    available_ram_gb: float
    estimated_needed_gb: float
    recommended_ctx: int
    reason: str


@dataclass
class SixLayerMemoryStore:
    """
    يدير الذاكرة المهيكلة عبر ست طبقات منفصلة مع حماية الملخصات الحرجة.
    وُضع لفصل الحقائق الثابتة والقرارات المحمية عن السجل المتغير حتى لا تضيع أثناء التلخيص.
    """

    layers: dict[str, list[dict[str, Any]]] = field(
        default_factory=lambda: {layer: [] for layer in SIX_LAYERS}
    )
    pinned_summaries: list[dict[str, Any]] = field(default_factory=list)

    def add_entry(
        self,
        layer: str,
        content: str,
        protected: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        يضيف عنصراً إلى الطبقة المحددة مع إمكانية وسمه كعنصر محمي ضد الحذف أو التلخيص العشوائي.
        وُضع لفرض عزل الطبقات الست ومنع اختلاط السجلات العابرة بالحقائق الثابتة.
        """
        if layer not in self.layers:
            raise ValueError(f"Unknown memory layer: {layer}")

        # تثبيت العناصر المحمية أو عناصر L6 تلقائياً لضمان بقائها عند ضغط السياق.
        is_protected = bool(protected or layer == "L6_protected_summaries")
        entry = {
            "content": content.strip(),
            "protected": is_protected,
            "metadata": metadata or {},
            "ts": datetime.now(timezone.utc).isoformat(),
        }
        self.layers[layer].append(entry)
        if is_protected:
            self.pinned_summaries.append(entry)
        return entry

    def build_protected_summary(
        self,
        source_layer: str = "L5_execution_episodes",
        max_kept_unprotected: int = 5,
    ) -> dict[str, Any]:
        """
        يلخّص العناصر غير المحمية القديمة في الطبقة المستهدفة مع الإبقاء الكامل على العناصر المحمية.
        وُضع لتطبيق قاعدة حماية التلخيص: أي حقيقة أو قيد أو قرار محمي لا يُحذف ولا يُشوّه أثناء الضغط.
        """
        if source_layer not in self.layers:
            raise ValueError(f"Unknown memory layer: {source_layer}")

        items = self.layers[source_layer]
        protected_items = [item for item in items if item.get("protected")]
        unprotected_items = [item for item in items if not item.get("protected")]

        # الإبقاء على أحدث العناصر غير المحمية فقط وتلخيص الأقدم لتقليل استهلاك السياق.
        kept_recent = unprotected_items[-max_kept_unprotected:] if max_kept_unprotected > 0 else []
        older_items = unprotected_items[:-max_kept_unprotected] if max_kept_unprotected > 0 else unprotected_items

        condensed_snippets = [
            item["content"][:140] for item in older_items if item.get("content")
        ]
        summary_record = {
            "content": (
                f"Condensed {len(older_items)} older entries from {source_layer}; "
                f"preserved {len(protected_items)} protected items. "
                + ("Highlights: " + " | ".join(condensed_snippets[:4]) if condensed_snippets else "")
            ).strip(),
            "protected": True,
            "metadata": {
                "source_layer": source_layer,
                "condensed_count": len(older_items),
                "preserved_protected_count": len(protected_items),
            },
            "ts": datetime.now(timezone.utc).isoformat(),
        }

        if older_items:
            self.layers["L6_protected_summaries"].append(summary_record)
            self.pinned_summaries.append(summary_record)

        # إعادة بناء الطبقة بحيث تبقى العناصر المحمية كاملة مع الأحدث فقط من غير المحمي.
        self.layers[source_layer] = protected_items + kept_recent
        return summary_record

    def to_dict(self) -> dict[str, Any]:
        """
        يحوّل مخزن الطبقات الست إلى قاموس قابل للحفظ في STATE.json.
        وُضع لربط ذاكرة الجلسة بالكتابة الذرية المستمرة على Google Drive.
        """
        return {
            "layers": self.layers,
            "pinned_summaries": self.pinned_summaries,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any] | None) -> "SixLayerMemoryStore":
        """
        يستعيد مخزن الطبقات الست من قاموس محفوظ مع ضمان وجود جميع الطبقات الست.
        وُضع لتحمل الترقية التدريجية لملف STATE.json دون كسر الحالات السابقة.
        """
        store = cls()
        if not isinstance(payload, dict):
            return store

        raw_layers = payload.get("layers", {})
        if isinstance(raw_layers, dict):
            for layer in SIX_LAYERS:
                entries = raw_layers.get(layer, [])
                if isinstance(entries, list):
                    store.layers[layer] = entries

        raw_pinned = payload.get("pinned_summaries", [])
        if isinstance(raw_pinned, list):
            store.pinned_summaries = raw_pinned
        return store


def evaluate_memory_guardrail(
    model_size_gb: float,
    requested_ctx: int = 4096,
    min_ctx: int = 1024,
    kv_gb_per_1k_ctx: float = 0.12,
    safety_margin_ratio: float = 0.20,
    available_ram_override_gb: float | None = None,
) -> MemoryGuardrailDecision:
    """
    يفحص ميزانية الذاكرة الفعلية للجلسة ويختار طول سياق آمناً أو يرفض التحميل قبل حدوث OOM.
    وُضع لتطبيق معادلة الأوزان + KV Cache + هامش 20% بالاعتماد على قياس العتاد الحي.
    """
    if available_ram_override_gb is not None:
        avail_gb = float(available_ram_override_gb)
    else:
        hw = measure_hardware()
        avail_gb = float(hw.get("ram_available_gb") or 0.0)

    ctx = requested_ctx
    # تجربة السياق المطلوب ثم تقليصه تدريجياً للنصف حتى يوافق الذاكرة المتاحة بعد إضافة هامش الأمان.
    while ctx >= min_ctx:
        needed_gb = round((model_size_gb + (ctx / 1000.0) * kv_gb_per_1k_ctx) * (1.0 + safety_margin_ratio), 2)
        if needed_gb <= avail_gb:
            return MemoryGuardrailDecision(
                allowed=True,
                available_ram_gb=round(avail_gb, 2),
                estimated_needed_gb=needed_gb,
                recommended_ctx=ctx,
                reason=(
                    f"Within safe RAM budget ({needed_gb} GB <= {round(avail_gb, 2)} GB) "
                    f"with {int(safety_margin_ratio * 100)}% margin."
                ),
            )
        ctx //= 2

    min_needed_gb = round(
        (model_size_gb + (min_ctx / 1000.0) * kv_gb_per_1k_ctx) * (1.0 + safety_margin_ratio), 2
    )
    return MemoryGuardrailDecision(
        allowed=False,
        available_ram_gb=round(avail_gb, 2),
        estimated_needed_gb=min_needed_gb,
        recommended_ctx=0,
        reason=(
            f"Blocked to prevent OOM: minimum safe context ({min_ctx}) requires "
            f"{min_needed_gb} GB vs {round(avail_gb, 2)} GB available."
        ),
    )


def persist_memory_to_state(store: SixLayerMemoryStore, state_path: Path) -> Path:
    """
    يحفظ مخزن الطبقات الست داخل STATE.json عبر الكتابة الذرية.
    وُضع لضمان بقاء الذاكرة المهيكلة والملخصات المحمية بعد إعادة تشغيل جلسة Colab.
    """
    state = load_state(state_path, default_state={})
    state["six_layer_memory"] = store.to_dict()
    return save_state_atomic(state, state_path)
