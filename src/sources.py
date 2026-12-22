"""Gerçekçi içerik için kanıt ve kaynakça toplama / doğrulama.

Gerçekçi modda video mutlaka kanıt ve kaynakça ile gelmelidir. LLM'in
uydurma bağlantı üretmesini engellemek için:
  * Türkçe Wikipedia'dan konuyla ilgili gerçek maddeler çekilir (özet + URL)
  * LLM'in önerdiği ek adresler HTTP ile doğrulanır; açılmayanlar atılır
  * Kaynakça en az `content.min_sources` doğrulanmış kaynakla tamamlanır

Hiçbiri ücretli değil, API anahtarı gerektirmez.
"""

from __future__ import annotations

import logging
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import requests

log = logging.getLogger(__name__)

UA = "youtube-otomasyon/1.0 (egitim ve arastirma amacli; https://github.com)"
WIKI_API = "https://{lang}.wikipedia.org/w/api.php"
WIKI_SUMMARY = "https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}"
WIKI_SKIP_PREFIXES = ("vikipedi:", "wikipedia:", "dosya:", "file:", "özel:", "special:", "tartışma:", "kategori:")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _wiki_language(cfg: dict[str, Any] | None) -> str:
    cfg = cfg or {}
    tcfg = cfg.get("trends", {}) or {}
    explicit = str(tcfg.get("wiki_language") or "").strip()
    if explicit:
        return explicit.split("-")[0]
    language = str((cfg.get("channel") or {}).get("language") or "tr-TR")
    return language.split("-")[0] or "tr"


def _search_wikipedia(topic: str, lang: str, limit: int, timeout: float = 10.0) -> list[str]:
    try:
        resp = requests.get(
            WIKI_API.format(lang=lang),
            params={
                "action": "query",
                "list": "search",
                "srsearch": topic,
                "srlimit": max(limit * 2, 6),
                "srnamespace": 0,
                "format": "json",
            },
            headers={"User-Agent": UA},
            timeout=timeout,
        )
        resp.raise_for_status()
        hits = (resp.json().get("query") or {}).get("search") or []
    except Exception as exc:  # noqa: BLE001
        log.warning("Wikipedia araması başarısız: %s", exc)
        return []

    titles: list[str] = []
    for hit in hits:
        title = str(hit.get("title") or "").strip()
        if not title or title.lower().startswith(WIKI_SKIP_PREFIXES):
            continue
        titles.append(title)
    return titles[: max(limit + 3, limit)]


def _wiki_summary(title: str, lang: str, timeout: float = 10.0) -> dict[str, str] | None:
    try:
        resp = requests.get(
            WIKI_SUMMARY.format(lang=lang, title=urllib.parse.quote(title.replace(" ", "_"), safe="")),
            headers={"User-Agent": UA},
            timeout=timeout,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        kind = str(data.get("type") or "").lower()
        if "disambiguation" in kind:
            return None
        extract = _clean(str(data.get("extract") or ""))
        if len(extract) < 80:
            return None
        content_urls = data.get("content_urls") or {}
        url = str(((content_urls.get("desktop") or {}).get("page")) or "")
        if not url:
            url = f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
        return {
            "title": str(data.get("title") or title),
            "url": url,
            "publisher": "Wikipedia",
            "extract": extract[:900],
        }
    except Exception as exc:  # noqa: BLE001
        log.debug("Wikipedia özeti alınamadı (%s): %s", title, exc)
        return None


_QUERY_STOPWORDS = {
    "neden", "nasıl", "nasil", "nedir", "ne", "mi", "mı", "mu", "mü", "midir", "mudur",
    "kim", "kimdir", "nerede", "nereye", "zaman", "zamanla", "gerçekten", "acaba",
    "olur", "olurdu", "oldu", "olacak", "olsaydı", "olsaydi", "olmasaydı", "olmasaydi",
    "var", "yok", "mıdır", "eğer", "eger", "peki", "daha", "en", "çok", "cok", "bir",
    "bu", "şu", "su", "o", "ve", "ile", "için", "icin", "gibi", "kadar", "hakkında",
    "hakkinda", "aslında", "aslinda", "biliyor", "musun", "misin", "müsün", "mısın",
}


def _simplify_query(topic: str, max_words: int = 4) -> str:
    """Soru cümlesini Wikipedia araması için kısa anahtar kelimelere indir."""
    words = re.findall(r"[\wçğıöşüÇĞİÖŞÜ]+", (topic or "").lower())
    keep = [w for w in words if len(w) >= 3 and w not in _QUERY_STOPWORDS]
    if not keep:
        keep = [w for w in words if len(w) >= 3]
    return " ".join(keep[:max_words])


def _collect(titles: list[str], lang: str, limit: int, timeout: float) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    if not titles:
        return results
    with ThreadPoolExecutor(max_workers=min(5, len(titles))) as pool:
        for item in pool.map(lambda t: _wiki_summary(t, lang, timeout=timeout), titles):
            if not item:
                continue
            key = item["url"].rstrip("/").lower()
            if key in seen:
                continue
            seen.add(key)
            results.append(item)
            if len(results) >= limit:
                break
    return results


def fetch_wikipedia_sources(
    topic: str,
    language: str = "tr-TR",
    limit: int = 4,
    timeout: float = 10.0,
) -> list[dict[str, str]]:
    """Konuyla ilgili Wikipedia maddelerini (başlık, URL, özet) getir.

    Önce tam konuyla arar; sonuç yoksa soru eklerini atıp kısaltılmış sorguyla,
    o da boşsa İngilizce Wikipedia ile dener. Böylece gerçekçi modda
    kaynak bulma şansı yükselir.
    """
    lang = (language or "tr").split("-")[0] or "tr"
    queries: list[tuple[str, str]] = [(topic, lang)]
    simplified = _simplify_query(topic)
    if simplified and simplified.lower() != (topic or "").strip().lower():
        queries.append((simplified, lang))
    if lang != "en":
        queries.append((simplified or topic, "en"))

    for query, query_lang in queries:
        titles = _search_wikipedia(query, query_lang, limit, timeout=timeout)
        results = _collect(titles, query_lang, limit, timeout)
        if results:
            log.info("Wikipedia kaynağı: '%s' (%s) -> %d madde", query, query_lang, len(results))
            return results
    return []


def verify_url(url: str, timeout: float = 8.0) -> bool:
    """Adresin gerçekten açıldığını doğrula (2xx/3xx). Wikipedia bağlantıları güvenilir sayılır."""
    url = str(url or "").strip()
    if not re.match(r"^https?://[^\s]+$", url, re.I):
        return False
    if "wikipedia.org/" in url.lower():
        return True
    try:
        resp = requests.get(
            url,
            headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            },
            timeout=timeout,
            stream=True,
            allow_redirects=True,
        )
        ok = 200 <= resp.status_code < 400
        resp.close()
        return ok
    except Exception as exc:  # noqa: BLE001
        log.debug("Kaynak adresi doğrulanamadı (%s): %s", url[:80], exc)
        return False


def fetch_research(topic: str, cfg: dict[str, Any] | None = None, limit: int | None = None) -> list[dict[str, str]]:
    """Gerçekçi modda senaryodan önce toplanan doğrulanmış kaynaklar."""
    cfg = cfg or {}
    ccfg = cfg.get("content", {}) or {}
    try:
        max_sources = max(1, int(ccfg.get("max_sources", 5) or 5))
    except (TypeError, ValueError):
        max_sources = 5
    count = max(1, limit or max_sources)
    results = fetch_wikipedia_sources(topic, language=_wiki_language(cfg), limit=count)
    log.info("Araştırma: %d doğrulanmış Wikipedia kaynağı bulundu", len(results))
    return results
