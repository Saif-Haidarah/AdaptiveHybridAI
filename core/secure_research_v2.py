from __future__ import annotations
"""
[الطبقة 2: جدار الحماية البحثي]
تأمين الروابط ومنع حقن النصوص الخبيثة أثناء جلب صفحات الويب.
"""
import ipaddress
import re
import socket
from typing import Any
from urllib import parse
from core.web_research import fetch_url_chunks_lazy, query_searxng_lazy

INJECTION_PATTERNS = re.compile(
    r"(ignore\s+(all\s+)?previous\s+instructions|system\s+prompt|you\s+are\s+now|"
    r"disregard\s+rules|rm\s+-rf|os\.system|subprocess\.|__import__)",
    flags=re.IGNORECASE,
)

BILINGUAL_STEM_CONTRACT = (
    "You are a rigorous STEM and software tutor. "
    "1. Analyze English scientific snippets and reason using standard Latin/English math, chemistry, and code notation (LaTeX). "
    "2. Explain clearly and concisely in Arabic, BUT keep all technical terms, variables, chemical formulas, equations, and code strictly in English/Latin "
    "(e.g., 'نحسب المشتقة (Derivative) للدالة $f(x) = x^2$'). "
    "3. Ground every claim in the provided Triplets/References and include valid Mermaid diagrams when helpful."
)

def is_public_safe_url(url: str, allow_local_searxng: bool = False) -> bool:
    try:
        parsed = parse.urlparse(url.strip())
    except Exception:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "::1"):
        return allow_local_searxng
    try:
        ip_str = socket.gethostbyname(host)
        ip_obj = ipaddress.ip_address(ip_str)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
            return False
    except Exception:
        return False
    return True

def sanitize_web_text(text: str) -> str:
    cleaned = INJECTION_PATTERNS.sub("[REDACTED_INSTRUCTION]", text)
    return " ".join(cleaned.split())

def safe_fetch_and_research(
    query: str,
    url: str | None = None,
    searxng_url: str | None = None,
    max_results: int = 4,
) -> list[dict[str, Any]]:
    collected: list[dict[str, Any]] = []
    if url and is_public_safe_url(url, allow_local_searxng=False):
        raw_chunks = fetch_url_chunks_lazy(url=url, max_chunks=5, max_bytes=200_000)
        for ch in raw_chunks:
            ch["text"] = sanitize_web_text(ch.get("text", ""))
            collected.append(ch)
    if searxng_url and is_public_safe_url(searxng_url, allow_local_searxng=True):
        raw_results = query_searxng_lazy(searxng_base_url=searxng_url, query=query, max_results=max_results)
        for res in raw_results:
            src = res.get("source", "")
            if src == "searxng" or is_public_safe_url(src, allow_local_searxng=False):
                res["text"] = sanitize_web_text(res.get("text", ""))
                collected.append(res)
    return collected
