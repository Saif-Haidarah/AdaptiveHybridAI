from __future__ import annotations
"""
[الطبقة 3: مدير السياق الشبكي]
الربط متعدد القفزات (Multi-Hop) بين المفاهيم في الذاكرة.
"""
import re
from pathlib import Path
from typing import Any

from core.contracts_v2 import KnowledgeTriplet
from core.storage_and_telemetry import load_state, save_state_atomic
from core.triplet_memory_v2 import PriorityTripletStore

class MultiHopGraphContextManager:
    """
    محرك الاستدلال الشبكي (2-Hop Graph Traversal) ومدير ميزانية السياق الديناميكي.
    يربط المفاهيم غير المباشرة ويضغط تاريخ المحادثة لحماية ذاكرة KV Cache على CPU.
    """
    def __init__(self, state_path: Path) -> None:
        self.state_path = state_path
        self.store = PriorityTripletStore(state_path=state_path)

    def _tokenize(self, text: str) -> set[str]:
        return set(re.findall(r"[\w\u0600-\u06FF+-]{2,}", text.lower()))

    def retrieve_2hop_knowledge(self, query: str, max_chars: int = 850) -> str:
        """
        استدلال من خطوتين:
        Hop 1: إيجاد الثلاثيات المرتبطة مباشرة بالسؤال.
        Hop 2: تتبع مخرجات الخطوة الأولى (obj) للعثور على ثلاثيات مرتبطة بها (subject).
        """
        _, triplets = self.store._load_triplets()
        if not triplets:
            return ""

        q_terms = self._tokenize(query)
        hop1_scored: list[tuple[float, KnowledgeTriplet]] = []

        for t in triplets:
            t_terms = self._tokenize(f"{t.subject} {t.predicate} {t.obj}")
            overlap = len(q_terms & t_terms)
            if overlap > 0:
                score = (overlap * 2.5) + (t.importance * 0.4)
                hop1_scored.append((score, t))

        hop1_scored.sort(key=lambda x: x[0], reverse=True)
        selected_hop1 = [t for _, t in hop1_scored[:4]]

        # استخراج الكيانات الوسيطة (Bridge Entities) للبحث في الخطوة الثانية
        bridge_terms: set[str] = set()
        for t in selected_hop1:
            bridge_terms.update(self._tokenize(t.obj))
            bridge_terms.update(self._tokenize(t.subject))

        hop2_candidates: list[tuple[float, KnowledgeTriplet]] = []
        seen_keys = {(t.subject.lower(), t.predicate.lower(), t.obj.lower()) for t in selected_hop1}

        for t in triplets:
            key = (t.subject.lower(), t.predicate.lower(), t.obj.lower())
            if key in seen_keys:
                continue
            subj_terms = self._tokenize(t.subject)
            bridge_overlap = len(bridge_terms & subj_terms)
            if bridge_overlap > 0:
                hop2_candidates.append(((bridge_overlap * 1.8) + (t.importance * 0.3), t))

        hop2_candidates.sort(key=lambda x: x[0], reverse=True)
        selected_hop2 = [t for _, t in hop2_candidates[:3]]

        lines: list[str] = []
        used = 0
        for label, group in (("Direct", selected_hop1), ("2-Hop Inference", selected_hop2)):
            for t in group:
                entry = f"[{label}] {t.to_compact_str()}"
                if used + len(entry) + 1 > max_chars:
                    break
                lines.append(entry)
                used += len(entry) + 1

        return chr(10).join(lines)

    def push_and_compress_turn(self, user_msg: str, assistant_msg: str, max_recent_turns: int = 2) -> None:
        """
        إدارة نافذة المحادثة: تبقي آخر تفاعلين فقط، وتضغط التفاعلات الأقدم في ملخص متراكم ذرياً.
        """
        state = load_state(self.state_path, default_state={})
        ctx_mem = state.setdefault("rolling_context_v2", {"summary": "", "recent_turns": []})

        recent: list[dict[str, str]] = ctx_mem.get("recent_turns", [])
        recent.append({"user": user_msg[:300], "assistant": assistant_msg[:450]})

        if len(recent) > max_recent_turns:
            oldest = recent.pop(0)
            old_summary = ctx_mem.get("summary", "")
            compressed_note = f"Q: {oldest['user'][:90]} -> A: {oldest['assistant'][:120]}"
            new_summary = f"{old_summary} | {compressed_note}".strip(" |")
            # سقف صارم للملخص المتراكم (600 حرف) لمنع تضخم التوكنز
            ctx_mem["summary"] = new_summary[-600:]

        ctx_mem["recent_turns"] = recent
        save_state_atomic(state, self.state_path)

    def assemble_budgeted_prompt(self, system_contract: str, current_query: str, total_char_budget: int = 2800) -> str:
        """
        يبني البرومبت النهائي بتقسيم الميزانية حسب الأولوية:
        1. العقد والسؤال الحالي (أولوية قصوى - لا يُقتطع).
        2. المعرفة الشبكية 2-Hop (40% من المتبقي).
        3. الملخص المتراكم وآخر المحادثات (60% من المتبقي).
        """
        fixed_part = f"{system_contract}{chr(10)}{chr(10)}Current Request:{chr(10)}{current_query}"
        remaining = max(400, total_char_budget - len(fixed_part))

        kg_budget = int(remaining * 0.45)
        hist_budget = remaining - kg_budget

        kg_text = self.retrieve_2hop_knowledge(current_query, max_chars=kg_budget)

        state = load_state(self.state_path, default_state={})
        ctx_mem = state.get("rolling_context_v2", {"summary": "", "recent_turns": []})
        summary = ctx_mem.get("summary", "")
        turns = ctx_mem.get("recent_turns", [])

        hist_lines: list[str] = []
        if summary:
            hist_lines.append(f"Session Summary: {summary[:int(hist_budget * 0.45)]}")
        for turn in turns:
            hist_lines.append(f"Prev Q: {turn['user'][:140]} | Prev A: {turn['assistant'][:180]}")

        hist_text = chr(10).join(hist_lines)[:hist_budget]

        sections = [system_contract]
        if kg_text:
            sections.append(f"=== Connected Knowledge Graph (2-Hop) ==={chr(10)}{kg_text}")
        if hist_text:
            sections.append(f"=== Compressed Session Context ==={chr(10)}{hist_text}")
        sections.append(f"=== Current Request ==={chr(10)}{current_query}")

        return (chr(10) + chr(10)).join(sections)
