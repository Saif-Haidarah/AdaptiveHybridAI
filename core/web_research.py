from __future__ import annotations
"""
[الطبقة 2: محرك البحث الموثوق]
البحث عبر الويب وتقييم موثوقية المصادر وتوسيع الاستعلامات.
"""

from collections import OrderedDict
import json
import re
from typing import Any
from urllib import parse, request

# امتدادات ملفات يُستبعد جلبها لتفادي الملفات الثنائية أو غير النصية وتقليل المخاطر.
BLOCKED_EXTENSIONS: tuple[str, ...] = (
    ".exe", ".msi", ".bat", ".sh", ".ps1", ".apk", ".dmg", ".iso",
    ".zip", ".rar", ".7z", ".tar", ".gz", ".bin", ".dll", ".so",
)

TRUSTED_DOMAINS: tuple[str, ...] = (
    "docs.python.org",
    "developer.mozilla.org",
    "github.com",
    "arxiv.org",
    "wikipedia.org",
    "mermaid.js.org",
)

# كاش مؤقت خفيف ومحدود في الرام لتقليل تكرار الجلب دون تضخم الذاكرة.
_RESEARCH_CACHE: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
_MAX_CACHE_ENTRIES = 32


def _cache_get(key: str) -> list[dict[str, Any]] | None:
    """
    يسترجع نتيجة مخزنة مؤقتاً ويحدّث حداثتها دون إبقاء سجل غير محدود في الرام.
    وُضع لتسريع الاستعلامات المتكررة وتقليل ضغط الشبكة عند الطلب.
    """
    if key not in _RESEARCH_CACHE:
        return None
    _RESEARCH_CACHE.move_to_end(key)
    return [dict(item) for item in _RESEARCH_CACHE[key]]


def _cache_put(key: str, value: list[dict[str, Any]]) -> None:
    """
    يخزّن نتيجة محدودة الحجم في الكاش ويطرد الأقدم عند تجاوز الحد الأقصى.
    وُضع للحفاظ على سقف ذاكرة ثابت في بيئة Colab.
    """
    _RESEARCH_CACHE[key] = [dict(item) for item in value[:8]]
    _RESEARCH_CACHE.move_to_end(key)
    while len(_RESEARCH_CACHE) > _MAX_CACHE_ENTRIES:
        _RESEARCH_CACHE.popitem(last=False)


def score_source_trust(url: str, text: str = "") -> float:
    """
    يقيّم ثقة المصدر بناءً على سلامة الرابط، النطاق، وطول النص المفيد.
    وُضع لتمييز المصادر الموثوقة والمحتوى الواضح عن الروابط الضعيفة أو القصيرة جداً.
    """
    score = 0.5
    if not url or url == "searxng":
        score -= 0.1
    else:
        try:
            parsed = parse.urlparse(url.strip())
            host = (parsed.hostname or "").lower()
            if parsed.scheme == "https":
                score += 0.15
            if host in ("127.0.0.1", "localhost") or any(host == d or host.endswith("." + d) for d in TRUSTED_DOMAINS):
                score += 0.25
        except Exception:
            score -= 0.2

    cleaned_len = len(" ".join(text.split()))
    if cleaned_len >= 80:
        score += 0.1
    elif cleaned_len < 20:
        score -= 0.15

    return round(max(0.0, min(1.0, score)), 3)


def _is_safe_http_url(url: str) -> bool:
    """
    يتحقق من أن الرابط يستخدم http/https ولا يشير إلى ملفات تنفيذية أو أرشيفات محظورة.
    وُضع لتقليل مخاطر جلب ملفات غير آمنة أو غير نصية عند استخدام fetch أو SearXNG.
    """
    try:
        parsed = parse.urlparse(url.strip())
    except Exception:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    lower_path = parsed.path.lower()
    if any(lower_path.endswith(ext) for ext in BLOCKED_EXTENSIONS):
        return False
    return True


def _strip_html_to_text(raw_html: str) -> str:
    """
    يحوّل HTML إلى نص نظيف بإزالة الوسوم والسكربتات والأنماط.
    وُضع لتقليص حجم النص في الرام وتصفية الضوضاء قبل التقطيع أو الترتيب.
    """
    no_script = re.sub(r"<(script|style|noscript|iframe|object|embed)[^>]*>.*?</\1>", " ", raw_html, flags=re.S | re.I)
    no_tags = re.sub(r"<[^>]+>", " ", no_script)
    unescaped = (
        no_tags.replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&quot;", '"')
        .replace("&#39;", "'")
    )
    return " ".join(unescaped.split())


def expand_search_queries(query: str, max_variants: int = 3) -> list[str]:
    """
    يولّد صيغ بحث مختصرة ومصطلحات مكملة من الاستعلام الأصلي دون استدعاء نموذج أو استهلاك رام.
    وُضع لتحسين تغطية الاسترجاع عند الأسئلة القصيرة أو متعددة الجوانب في المناهج والبرمجة.
    """
    base_clean = " ".join(query.strip().split())
    if not base_clean:
        return []

    variants: list[str] = [base_clean]
    keywords = re.findall(r"[\w\u0600-\u06FF+-]{3,}", base_clean.lower())
    dedup_kw: list[str] = []
    for kw in keywords:
        if kw not in dedup_kw:
            dedup_kw.append(kw)

    if len(dedup_kw) >= 2:
        variants.append(" ".join(dedup_kw[:5]))
    if len(dedup_kw) >= 3:
        variants.append(f"{dedup_kw[0]} {dedup_kw[1]} best practices guide")

    unique_variants: list[str] = []
    seen: set[str] = set()
    for v in variants:
        norm = v.strip()
        if norm and norm.lower() not in seen:
            seen.add(norm.lower())
            unique_variants.append(norm)
        if len(unique_variants) >= max_variants:
            break
    return unique_variants


def chunk_text_with_source(text: str, source_label: str, chunk_size: int = 360, max_chunks: int = 10) -> list[dict[str, Any]]:
    """
    يقسّم النص إلى مقاطع قصيرة مرتبطة باسم المصدر ودرجة الثقة.
    وُضع لتمكين الترتيب الهجين مع الحفاظ على أصل المرجع وجودته.
    """
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    trust = score_source_trust(source_label, cleaned)
    chunks: list[dict[str, Any]] = []
    for start in range(0, len(cleaned), chunk_size):
        piece = cleaned[start : start + chunk_size].strip()
        if piece:
            chunks.append({"source": source_label, "text": piece, "trust_score": trust})
        if len(chunks) >= max_chunks:
            break
    return chunks


def fetch_url_chunks_lazy(
    url: str,
    max_chunks: int = 6,
    max_bytes: int = 250_000,
    timeout_sec: int = 12,
    use_cache: bool = True,
) -> list[dict[str, Any]]:
    """
    يجلب محتوى رابط نصي/ويب عند الطلب فقط مع سقف بايتات، فحص نوع المحتوى، وكاش محدود.
    وُضع لحماية الرام وتجنب تكرار الجلب لنفس الرابط في الجلسة.
    """
    clean_url = url.strip()
    if not _is_safe_http_url(clean_url):
        return []

    cache_key = f"fetch:{clean_url}:{max_chunks}"
    if use_cache:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

    req = request.Request(
        clean_url,
        method="GET",
        headers={"User-Agent": "AdaptiveHybridAI-LazyResearch/1.0"},
    )
    with request.urlopen(req, timeout=timeout_sec) as resp:
        content_type = (resp.headers.get("Content-Type") or "").lower()
        if content_type and not any(t in content_type for t in ("text/", "json", "xml", "xhtml")):
            return []
        raw_bytes = resp.read(max_bytes + 1)
        if len(raw_bytes) > max_bytes:
            raw_bytes = raw_bytes[:max_bytes]
        charset = resp.headers.get_content_charset() or "utf-8"
        decoded = raw_bytes.decode(charset, errors="ignore")

    clean_text = _strip_html_to_text(decoded) if "<html" in decoded.lower() else " ".join(decoded.split())
    chunks = chunk_text_with_source(text=clean_text, source_label=clean_url, max_chunks=max_chunks)
    del decoded, clean_text
    if use_cache:
        _cache_put(cache_key, chunks)
    return chunks


def query_searxng_lazy(
    searxng_base_url: str,
    query: str,
    use_query_expansion: bool = True,
    max_results: int = 5,
    timeout_sec: int = 12,
    use_cache: bool = True,
) -> list[dict[str, Any]]:
    """
    ينفّذ بحث SearXNG عند الاستدعاء فقط مع تصفية الروابط، تقييم الثقة، والكاش الخفيف.
    وُضع لإبقاء البحث كسولاً وموثوقاً دون استهلاك رام في الخلفية.
    """
    if not _is_safe_http_url(searxng_base_url):
        return []

    base = searxng_base_url.rstrip("/")
    cache_key = f"searx:{base}:{query.strip().lower()}:{int(use_query_expansion)}:{max_results}"
    if use_cache:
        cached = _cache_get(cache_key)
        if cached is not None:
            return cached

    queries = expand_search_queries(query, max_variants=2) if use_query_expansion else [query.strip()]
    snippets: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for q_text in queries:
        if not q_text:
            continue
        encoded_q = parse.quote(q_text)
        search_url = f"{base}/search?q={encoded_q}&format=json"
        req = request.Request(
            search_url,
            method="GET",
            headers={"User-Agent": "AdaptiveHybridAI-LazyResearch/1.0"},
        )
        try:
            with request.urlopen(req, timeout=timeout_sec) as resp:
                payload: dict[str, Any] = json.loads(resp.read(300_000).decode("utf-8", errors="ignore"))
        except Exception:
            continue

        for item in payload.get("results", []):
            if not isinstance(item, dict):
                continue
            src_url = str(item.get("url", "")).strip()
            if src_url and not _is_safe_http_url(src_url):
                continue
            if src_url and src_url in seen_urls:
                continue
            seen_urls.add(src_url)

            title = " ".join(str(item.get("title", "")).split())
            content = " ".join(str(item.get("content", "")).split())
            merged = " - ".join(part for part in (title, content) if part)
            if merged:
                resolved_src = src_url or "searxng"
                snippets.append({
                    "source": resolved_src,
                    "text": merged[:380],
                    "trust_score": score_source_trust(resolved_src, merged),
                })
            if len(snippets) >= max_results:
                break
        if len(snippets) >= max_results:
            break

    snippets.sort(key=lambda row: float(row.get("trust_score", 0.5)), reverse=True)
    if use_cache:
        _cache_put(cache_key, snippets)
    return snippets
