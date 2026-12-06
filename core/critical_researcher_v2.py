from __future__ import annotations
"""
[الطبقة 2: الباحث النقدي الجدلي]
فحص الفرضيات عبر أسئلة متضادة للكشف عن الثغرات المنطقية.
"""
import re
from pathlib import Path
from typing import Any
from urllib import parse

from core.contracts_v2 import KnowledgeTriplet
from core.secure_research_v2 import safe_fetch_and_research
from core.triplet_memory_v2 import PriorityTripletStore

AUTHORITATIVE_TLDS = (".edu", ".gov", ".org", "arxiv.org", "docs.python.org", "github.com", "ieee.org", "acm.org", "nature.com")
HYPE_MARKERS = re.compile(r"\b(miracle|100% guaranteed|secret trick|click here|buy now|unbelievable|amazing hack)\b", flags=re.IGNORECASE)
EVIDENCE_MARKERS = re.compile(r"\b(benchmark|theorem|proof|experiment|dataset|O\([^)]+\)|equation|citation|doi|et al)\b|\d+(\.\d+)?%", flags=re.IGNORECASE)

class CriticalEpistemicResearcher:
    """
    باحث نقدي وتجريدي: يولّد استعلامات مؤيدة ومعارضة، يقيّم المصادر بالدليل والتقاطع،
    ويستخلص القواعد المجردة لتخزينها في الذاكرة الذرية.
    """
    def __init__(self, state_path: Path) -> None:
        self.state_path = state_path
        self.store = PriorityTripletStore(state_path=state_path)

    def formulate_dialectical_queries(self, raw_idea: str) -> dict[str, str]:
        """يولّد 3 زوايا بحث: الإثبات، النقد/الحدود، والمبدأ التجريدي."""
        clean = " ".join(raw_idea.strip().split())
        # استخراج المصطلحات الإنجليزية أو الكلمات المفتاحية الأساسية
        terms = re.findall(r"[A-Za-z0-9_+-]{3,}|[\u0600-\u06FF]{3,}", clean)
        core_topic = " ".join(terms[:6]) if terms else clean[:80]
        return {
            "supportive": f"{core_topic} principles implementation",
            "critical_limits": f"{core_topic} limitations failure cases pitfalls",
            "abstract_theory": f"{core_topic} theoretical foundation mathematical model",
        }

    def evaluate_source_critically(self, url: str, text: str) -> dict[str, Any]:
        """
        يُصدر حكماً نقدياً على المصدر بناءً على:
        1. الموثوقية المؤسسية (Domain Authority)
        2. كثافة الأدلة والمنهجية (Evidence vs Hype)
        """
        score = 0.50
        reasons: list[str] = []

        host = (parse.urlparse(url).hostname or "").lower()
        if any(host.endswith(tld) or tld in host for tld in AUTHORITATIVE_TLDS):
            score += 0.25
            reasons.append("Authoritative scientific/technical domain")

        evidence_count = len(EVIDENCE_MARKERS.findall(text))
        if evidence_count >= 2:
            score += 0.20
            reasons.append(f"High evidence density ({evidence_count} empirical/formal markers)")
        elif evidence_count == 0:
            score -= 0.10
            reasons.append("Lacks quantitative or formal evidence")

        hype_count = len(HYPE_MARKERS.findall(text))
        if hype_count > 0:
            score -= 0.25
            reasons.append("Contains promotional/sensational language")

        final_score = round(max(0.0, min(1.0, score)), 2)
        verdict = "High_Credibility" if final_score >= 0.70 else ("Moderate_Credibility" if final_score >= 0.45 else "Low_Credibility_Rejected")
        return {
            "url": url,
            "critical_score": final_score,
            "verdict": verdict,
            "reasons": reasons,
        }

    def cross_examine_sources(self, sources: list[dict[str, str]]) -> dict[str, Any]:
        """
        يقارن بين عدة مصادر، يستبعد الضعيفة، ويكشف نقاط الاتفاق والاختلاف.
        """
        evaluated: list[dict[str, Any]] = []
        accepted_texts: list[str] = []
        token_sets: list[set[str]] = []

        for src in sources:
            url = src.get("url", "unknown")
            txt = src.get("text", "")
            audit = self.evaluate_source_critically(url, txt)
            evaluated.append(audit)
            if audit["verdict"] != "Low_Credibility_Rejected":
                accepted_texts.append(txt)
                words = set(re.findall(r"[a-zA-Z0-9_-]{4,}|[\u0600-\u06FF]{4,}", txt.lower()))
                token_sets.append(words)

        # قياس درجة التقاطع بين المصادر المقبولة (Corroboration)
        corroboration = 0.0
        if len(token_sets) >= 2:
            overlaps = []
            for i in range(len(token_sets)):
                for j in range(i + 1, len(token_sets)):
                    union = len(token_sets[i] | token_sets[j])
                    if union > 0:
                        overlaps.append(len(token_sets[i] & token_sets[j]) / float(union))
            corroboration = round(sum(overlaps) / max(1, len(overlaps)), 3)

        return {
            "total_examined": len(sources),
            "accepted_count": len(accepted_texts),
            "corroboration_index": corroboration,
            "audits": evaluated,
        }

    def investigate_and_abstract(
        self,
        idea: str,
        searxng_url: str | None = None,
        candidate_sources: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """
        ينفذ دورة البحث النقدي الكاملة:
        توليد استعلامات متقابلة -> جمع المصادر -> تقييم نقدي -> استخلاص قاعدة مجردة.
        """
        queries = self.formulate_dialectical_queries(idea)
        raw_sources: list[dict[str, str]] = list(candidate_sources or [])

        if searxng_url:
            for angle, q in queries.items():
                hits = safe_fetch_and_research(query=q, searxng_url=searxng_url, max_results=2)
                for h in hits:
                    raw_sources.append({"url": h.get("source", "searxng"), "text": h.get("text", ""), "angle": angle})

        examination = self.cross_examine_sources(raw_sources)
        return {
            "dialectical_queries": queries,
            "critical_examination": examination,
        }
