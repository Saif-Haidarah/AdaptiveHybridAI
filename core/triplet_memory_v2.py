from __future__ import annotations
"""
[الطبقة 3: مخزن الثلاثيات المعرفية]
حفظ الحقائق المستخلصة بصيغة (كيان - علاقة - قيمة) مرتبة بالأولوية.
"""
from pathlib import Path
import re
from typing import Any
from core.contracts_v2 import KnowledgeTriplet
from core.storage_and_telemetry import load_state, save_state_atomic

class PriorityTripletStore:
    def __init__(self, state_path: Path, max_triplets: int = 250) -> None:
        self.state_path = state_path
        self.max_triplets = max_triplets

    def _load_triplets(self) -> tuple[dict[str, Any], list[KnowledgeTriplet]]:
        state = load_state(self.state_path, default_state={})
        raw_list = state.get("knowledge_triplets_v2", [])
        triplets = [KnowledgeTriplet.from_dict(item) for item in raw_list if isinstance(item, dict)]
        return state, triplets

    def upsert_triplets(self, new_triplets: list[KnowledgeTriplet]) -> int:
        state, existing = self._load_triplets()
        index = {(t.subject.lower(), t.predicate.lower(), t.obj.lower()): t for t in existing}
        for nt in new_triplets:
            key = (nt.subject.lower(), nt.predicate.lower(), nt.obj.lower())
            if key in index:
                index[key].access_count += 1
                index[key].importance = min(10.0, index[key].importance + 0.5)
            else:
                index[key] = nt
        sorted_triplets = sorted(
            index.values(),
            key=lambda t: (t.importance * 0.7) + (min(t.access_count, 10) * 0.3),
            reverse=True,
        )[: self.max_triplets]
        state["knowledge_triplets_v2"] = [t.to_dict() for t in sorted_triplets]
        save_state_atomic(state, self.state_path)
        return len(sorted_triplets)

    def retrieve_budgeted_context(self, query: str, max_chars: int = 600) -> str:
        _, triplets = self._load_triplets()
        if not triplets:
            return ""
        q_terms = set(re.findall(r"[\w\u0600-\u06FF+-]{2,}", query.lower()))
        scored: list[tuple[float, KnowledgeTriplet]] = []
        for t in triplets:
            t_terms = set(re.findall(r"[\w\u0600-\u06FF+-]{2,}", t.to_compact_str().lower()))
            overlap = len(q_terms & t_terms)
            if overlap > 0:
                score = (overlap * 2.0) + (t.importance * 0.5)
                scored.append((score, t))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        lines: list[str] = []
        used_chars = 0
        for _, triplet in scored:
            line = triplet.to_compact_str()
            if used_chars + len(line) + 1 > max_chars:
                break
            lines.append(line)
            used_chars += len(line) + 1
        return "\n".join(lines)

import math
from datetime import datetime, timezone

def rank_triplets_hybrid(query: str, triplets: list[dict], top_k: int = 5, decay_lambda: float = 0.05) -> list[dict]:
    """ترتيب الثلاثيات محلياً (0 توكن) بدمج: الصلة المعجمية + التلاشي الزمني الأسي + لوغاريتم الاستخدام."""
    if not triplets:
        return []
    q_tokens = {w for w in query.lower().split() if len(w) > 1}
    now = datetime.now(timezone.utc)
    scored = []

    for item in triplets:
        text = f"{item.get('subject', '')} {item.get('predicate', '')} {item.get('object', '')}".lower()
        t_tokens = {w for w in text.split() if len(w) > 1}
        relevance = (len(q_tokens & t_tokens) / max(1, len(q_tokens | t_tokens))) if q_tokens else 0.0

        age_days = 0.0
        created_raw = item.get("created_at")
        if created_raw:
            try:
                dt = datetime.fromisoformat(str(created_raw).replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                age_days = max(0.0, (now - dt).total_seconds() / 86400.0)
            except Exception:
                age_days = 1.0

        recency = math.exp(-decay_lambda * age_days)
        access_cnt = int(item.get("access_count", 1))
        access_score = math.log(1.0 + access_cnt) / 3.0

        final_score = (0.55 * relevance) + (0.25 * recency) + (0.20 * min(1.0, access_score))
        scored.append((final_score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [it for _, it in scored[:top_k]]
