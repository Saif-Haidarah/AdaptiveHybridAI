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
