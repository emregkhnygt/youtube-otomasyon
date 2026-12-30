"""YouTube Data API v3 yükleme — zamanlanmış yayın (publishAt) ile.

Önemli: publishAt verildiğinde gizlilik "private" olmak zorundadır.
YouTube videoyu belirtilen anda otomatik olarak herkese açar; bilgisayar
kapalı olsa, iş kapansa da yayın gerçekleşir.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from .config import env

log = logging.getLogger(__name__)

HASHTAG_RE = re.compile(r"#[\wçğıöşüÇĞİÖŞÜ]+")

DEFAULT_HASHTAGS = ["#keşfet", "#ilginçbilgiler", "#bilgi", "#merak"]
DEFAULT_FICTION_DISCLAIMER = "Bu video hayal ürünü bir kurgudur; gerçek olay, kişi ve kurumlarla ilgisi yoktur."


def _clip_title(text: str, limit: int) -> str:
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)].rstrip(" :•-–—,.;") + "…"


def _compose_story_title(story: dict[str, Any], episode_title: str, budget: int) -> str:
    """Hikâye bölümü başlığı: 'Seri Adı • Bölüm N: Bölüm Başlığı' (bütçeye sığdırılır)."""
    series_title = " ".join(str(story.get("series_title") or "").split())
    try:
        ep_no = int(story.get("episode_number") or 1)
    except (TypeError, ValueError):
        ep_no = 1
    ep = " ".join(str(episode_title or "").split()) or f"Bölüm {ep_no}"
    suffix = f" • Bölüm {ep_no}"
    if series_title and series_title.lower() not in ep.lower():
        prefix = f"{series_title}{suffix}: "
        room = budget - len(prefix)
        if room >= 14:
            return prefix + _clip_title(ep, room)
        return _clip_title(f"{series_title}{suffix}", budget)
    if f"bölüm {ep_no}" not in ep.lower():
        room = budget - len(suffix)
        if room >= 14:
            return _clip_title(ep, room) + suffix
        return _clip_title(ep, budget)
    return _clip_title(ep, budget)


def _service():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials(
        token=None,
        refresh_token=env("YOUTUBE_REFRESH_TOKEN", required=True),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=env("YOUTUBE_CLIENT_ID", required=True),
        client_secret=env("YOUTUBE_CLIENT_SECRET", required=True),
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _clean_hashtag(raw: Any) -> str:
    text = str(raw or "").strip()
    if not text:
        return ""
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[^\w#çğıöşüÇĞİÖŞÜ]", "", text)
    text = text.lstrip("#")
    if not text:
        return ""
    return "#" + text.replace("İ", "i").replace("I", "ı").lower()


def build_hashtags(script: dict[str, Any], kind: str, cfg: dict[str, Any]) -> list[str]:
    """Açıklama sonuna eklenecek hashtag listesini oluştur.

    YouTube açıklamadaki İLK ÜÇ hashtag'i video başlığının üstünde gösterir.
    Bu yüzden Shorts'ta ilk üçe konuya özel iki etiket + #shorts koyuyoruz.
    """
    upload_cfg = cfg.get("upload", {}) or {}
    try:
        max_tags = max(5, int(upload_cfg.get("max_hashtags", 8)))
    except (TypeError, ValueError):
        max_tags = 8
    defaults = upload_cfg.get("default_hashtags") or DEFAULT_HASHTAGS

    topic_tags: list[str] = []
    seen: set[str] = set()

    def add(raw: Any) -> None:
        hashtag = _clean_hashtag(raw)
        if not hashtag or hashtag == "#shorts":
            return
        if hashtag not in seen:
            seen.add(hashtag)
            topic_tags.append(hashtag)

    raw_tags = script.get("hashtags") or []
    if isinstance(raw_tags, str):
        raw_tags = [raw_tags]
    for item in raw_tags:
        current = ""
        for token in re.split(r"[\s,;]+", str(item or "").strip()):
            if not token:
                continue
            if token.startswith("#"):
                if current:
                    add(current)
                current = token
            elif current:
                current += token
            else:
                current = "#" + token
        if current:
            add(current)
    for leftover in HASHTAG_RE.findall(str(script.get("description") or "")):
        add(leftover)

    topic_tags = topic_tags[: max(3, max_tags - 3)]

    if kind == "short":
        ordered = topic_tags[:2] + ["#shorts"] + topic_tags[2:6]
    else:
        ordered = topic_tags[:6]

    def contains(hashtag: str) -> bool:
        return hashtag in {t.lower() for t in ordered}

    # Geniş erişim etiketleriyle tamamla
    for item in defaults:
        if len(ordered) >= max_tags:
            break
        hashtag = _clean_hashtag(item)
        if hashtag and not contains(hashtag):
            ordered.append(hashtag)

    # Hâlâ eksikse anahtar kelimelerden türet
    for tag in script.get("tags") or []:
        if len(ordered) >= max_tags:
            break
        words = re.findall(r"[\wçğıöşüÇĞİÖŞÜ]+", str(tag))
        if not words:
            continue
        hashtag = _clean_hashtag("".join(words[:2]))
        if hashtag and not contains(hashtag):
            ordered.append(hashtag)

    return ordered[:max_tags]


def build_description(script: dict[str, Any], kind: str, cfg: dict[str, Any]) -> str:
    """Kısa açıklama + (varsa) bölümler, kanıt & kaynakça, kurgu notu + hashtag'ler."""
    upload_cfg = cfg.get("upload", {}) or {}
    mode = str(script.get("mode") or "realistic").strip().lower()
    story = script.get("story") if isinstance(script.get("story"), dict) else None

    # Kısa ve açıklayıcı metin; hashtag'ler ayrı satırda gelir
    raw_description = str(script.get("description") or "").strip()
    description = HASHTAG_RE.sub("", raw_description)
    description = re.sub(r"\s+", " ", description).strip()

    parts: list[str] = []

    if mode == "story" and story:
        series_title = str(story.get("series_title") or "").strip()
        ep_no = story.get("episode_number") or 1
        ep_title = str(story.get("episode_title") or "").strip()
        header = f"{series_title} — Bölüm {ep_no}" if series_title else f"Hikâye — Bölüm {ep_no}"
        if ep_title:
            header += f": {ep_title}"
        parts.append(header)

    if description:
        parts.append(description)
    elif mode == "story" and story and str(story.get("summary") or "").strip():
        parts.append(str(story["summary"]).strip())

    # Uzun videolarda bölüm zaman damgaları
    if kind == "long" and upload_cfg.get("chapters", True):
        chapters = script.get("_chapters") or []
        if chapters:
            lines = ["Bölümler:"]
            for start, label in chapters:
                lines.append(f"{start} {label}")
            parts.append("\n".join(lines))

    # Gerçekçi mod: kanıtlar ve kaynakça (doğrulanmış kaynaklar)
    if mode == "realistic" and upload_cfg.get("show_sources", True):
        evidence = [e for e in (script.get("evidence") or []) if isinstance(e, dict)]
        if evidence:
            lines = ["Kanıtlar:"]
            for index, item in enumerate(evidence, 1):
                claim = str(item.get("claim") or "").strip()
                proof = str(item.get("proof") or "").strip()
                source = str(item.get("source") or "").strip()
                if not claim and not proof:
                    continue
                base = claim.rstrip(" .:;…")
                if base and proof:
                    line = f"{index}. {base}: {proof}"
                else:
                    line = f"{index}. {base or proof}"
                if source:
                    line += f" (Kaynak: {source})"
                lines.append(line)
            if len(lines) > 1:
                parts.append("\n".join(lines))

        sources = [s for s in (script.get("sources") or []) if isinstance(s, dict) and s.get("url")]
        if sources:
            lines = ["Kaynakça:"]
            for index, item in enumerate(sources, 1):
                title = str(item.get("title") or "Kaynak").strip()
                publisher = str(item.get("publisher") or "").strip()
                url = str(item.get("url") or "").strip()
                meta = f" ({publisher})" if publisher and publisher.lower() not in title.lower() else ""
                lines.append(f"{index}. {title}{meta}: {url}")
            parts.append("\n".join(lines))

    # CC BY fotoğraflar yazar adı ve bağlantı ister
    credits = [str(c).strip() for c in script.get("photo_credits") or [] if str(c).strip()]

    # show_sources kapalı olsa da izleyici kaynak eksikliğini bilmeli
    if mode == "realistic" and script.get("sources_insufficient"):
        parts.append(
            "Kaynak notu: Bu konu için yeterli sayıda doğrulanmış kaynak bulunamadı; "
            "bilgileri başka kaynaklardan da kontrol et."
        )

    # Kurgu / hikâye notu
    if mode == "fiction":
        disclaimer = str(upload_cfg.get("fiction_disclaimer") or DEFAULT_FICTION_DISCLAIMER).strip()
        if disclaimer:
            parts.append(disclaimer)
    elif mode == "story":
        parts.append("Bu bir hikâye serisidir; olaylar ve karakterler kurgudur.")

    hashtags = build_hashtags(script, kind, cfg)
    # Atıflar ve etiketler sona eklenir; açıklama uzarsa kısalan gövde olur, atıf değil
    footer = "\n\n".join(
        part for part in ("Fotoğraflar:\n" + "\n".join(credits) if credits else "", " ".join(hashtags)) if part
    )
    body = "\n\n".join(parts).strip()
    limit = 4900
    if footer:
        room = limit - len(footer) - 2
        if len(body) > room:
            body = body[: max(0, room - 1)].rstrip() + "…"
        return "\n\n".join(part for part in (body, footer) if part)
    return body[:limit]


def build_tags(script: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    """YouTube etiketleri: küçük harf, tekrarsız, toplam uzunluk sınırına uygun."""
    tags: list[str] = []
    seen: set[str] = set()
    for raw in script.get("tags") or []:
        text = " ".join(str(raw).strip().lower().split())
        if not text or text in seen:
            continue
        seen.add(text)
        tags.append(text)
    for hashtag in script.get("hashtags") or []:
        text = _clean_hashtag(hashtag).lstrip("#")
        if text and text != "shorts" and text not in seen:
            seen.add(text)
            tags.append(text)

    # İçerik türüne özel arama etiketleri
    mode = str(script.get("mode") or "").strip().lower()
    extra = {
        "story": ["hikaye", "sesli hikaye", "türkçe hikaye", "hikaye serisi"],
        "fiction": ["bilim kurgu", "kurgu", "hayal ürünü"],
    }.get(mode, [])
    for tag in extra:
        if tag not in seen:
            seen.add(tag)
            tags.append(tag)

    limited: list[str] = []
    total = 0
    for tag in tags:
        # YouTube toplam etiket uzunluğunu 500 karakterle sınırlar
        if len(limited) >= 18 or total + len(tag) + 1 > 450:
            break
        limited.append(tag)
        total += len(tag) + 1
    return limited


def build_title(script: dict[str, Any], kind: str, cfg: dict[str, Any]) -> str:
    base_title = (script.get("title") or "Yeni Video").strip() or "Yeni Video"
    add_shorts = kind == "short" and bool((cfg.get("upload") or {}).get("add_shorts_hashtag", True))
    if "#shorts" in base_title.lower():
        add_shorts = False
    budget = 100 - (8 if add_shorts else 0)  # " #Shorts" = 8 karakter

    story = script.get("story") if isinstance(script.get("story"), dict) else None
    if story and story.get("series_title"):
        title = _compose_story_title(story, base_title, budget)
    else:
        title = _clip_title(base_title, budget)

    if add_shorts:
        title = f"{title} #Shorts"
    return title[:100]


def waits_for_approval(cfg: dict[str, Any]) -> bool:
    """Video gizli yüklenip kanal sahibinin yayınlamasını mı bekleyecek?"""
    return bool((cfg.get("upload") or {}).get("manual_publish", False))


def upload_video(
    video_path: Path,
    script: dict[str, Any],
    kind: str,
    cfg: dict[str, Any],
    publish_at_utc: str,
    thumbnail_path: Path | None = None,
) -> str:
    """Videoyu yükle ve publishAt ile zamanla. Video kimliğini döndür."""
    service = _service()
    channel = cfg.get("channel", {})
    upload_cfg = cfg.get("upload", {}) or {}

    title = build_title(script, kind, cfg)
    description = build_description(script, kind, cfg)

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": build_tags(script, cfg),
            "categoryId": str(channel.get("category_id", "27")),
            "defaultLanguage": channel.get("language", "tr-TR"),
            "defaultAudioLanguage": channel.get("language", "tr-TR"),
        },
        "status": {
            "privacyStatus": "private",  # publishAt için zorunlu
            "publishAt": publish_at_utc,
            "selfDeclaredMadeForKids": bool(channel.get("made_for_kids", False)),
        },
    }

    if waits_for_approval(cfg):
        del body["status"]["publishAt"]  # zaman verilmezse video, sahibi yayınlayana dek gizli kalır

    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        resumable=True,
        chunksize=8 * 1024 * 1024,
    )
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)

    log.info("YouTube'a yükleniyor: %s (%.1f MB)", title, video_path.stat().st_size / 1e6)
    log.info("Açıklama: %s", description.replace("\n", " | ")[:200])
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            log.info("Yükleme: %%%.0f", status.progress() * 100)

    video_id = response["id"]
    log.info("Kanal: %s", (response.get("snippet") or {}).get("channelTitle"))
    if waits_for_approval(cfg):
        log.info("GİZLİ yüklendi, onay bekliyor: https://studio.youtube.com/video/%s/edit", video_id)
    else:
        log.info("Yüklendi: https://youtu.be/%s — yayın zamanı: %s", video_id, publish_at_utc)

    if thumbnail_path and thumbnail_path.exists():
        try:
            service.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/jpeg"),
            ).execute()
            log.info("Kapak yüklendi")
        except Exception as exc:  # noqa: BLE001
            log.warning("Kapak yüklenemedi: %s", exc)

    return video_id


def verify_credentials() -> None:
    """Kimlik bilgilerinin çalıştığını hızlıca doğrula."""
    service = _service()
    service.channels().list(part="snippet", mine=True).execute()
