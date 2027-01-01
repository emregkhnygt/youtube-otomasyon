"""Ana orkestratör: konu -> senaryo -> ses -> görsel -> kurgu -> zamanlanmış yayın.

İçerik türleri:
  * realistic : gerçekçi — Wikipedia'dan doğrulanmış kaynaklar toplanır, senaryoya
                kanıt + kaynakça eklenir, videoda kaynak etiketi, açıklamada listesi olur
  * fiction   : hayal ürünü — kurgu; açıklamada kurgu notu, videoda "kurgu" etiketi
  * story     : hikâye serisi — state/stories.json'daki önceki bölümler, karakterler
                ve dünya kuralları otomatik olarak LLM'e verilir; bölüm sonunda kaydedilir
  * auto      : trend motoru karar verir (çoğunlukla gerçekçi, arada hayal ürünü)

Bulut: durum dosyaları repoda (state/), video + kapak + senaryo ayrıca Google Drive'a yedeklenir.
"""

from __future__ import annotations

import argparse
import json
import logging
import random
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import assemble, audiofx, gemini_tts, llm, music, shots, subtitles, thumbnail, trends, tts, upload
from . import sources as sources_mod
from . import state as state_mod
from . import storage as storage_mod
from . import story as story_mod
from .config import (
    OUTPUT_DIR,
    ROOT,
    STATE_DIR,
    env,
    is_publish_day,
    load_config,
    next_publish_time,
    setup_logging,
    tz_of,
)

log = logging.getLogger("main")

TAIL_SHORT = 0.22
TAIL_LONG = 0.45
ARCHIVE_KEEP = 200
TOPIC_TRIES = 4
TOPIC_REPEAT_DAYS = 14
# Tek başına aynı konu sayılmayan genel sözcükler (kök hâlinde karşılaştırılır)
GENERIC_WORDS = (
    "insan dünya dünyadaki dünyanın küresel üretim türkiye amerika avrupa devlet ülke halk para fiyat kriz gün yıl zaman şey neden nasıl gerçek "
    "tarih bilim teknoloji ekonomi büyük küçük yeni eski ilk son bir iki milyon olsaydı olurdu yükselir artar düşer "
    "elindeki evdeki beyin beyni psikoloji etkiler değer hava ses su tamamen"
)
# Zamanlanmış işin yayın anından en az bu kadar önce başlaması gerekir (iş akışı zaman aşımları).
PRODUCTION_LEAD = {"short": timedelta(minutes=45), "long": timedelta(minutes=90)}
# GitHub yedek saatleri çoğu gün yayın saatinden sonra başlatıyor; kota dolunca iş kapanmaz, açık kalıp bekler.
# Üst sınır iş akışının zaman aşımından (short.yml > timeout-minutes) küçük kalmalı.
QUOTA_WAIT_MAX = {"short": timedelta(hours=4, minutes=30), "long": timedelta(0)}  # long.yml beklemez
QUOTA_RETRY = timedelta(minutes=10)


def _fmt_ts(seconds: float) -> str:
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="YouTube otomasyonu üretim hattı")
    parser.add_argument("--type", choices=["short", "long"], required=True, help="Video türü")
    parser.add_argument("--topic", default=None, help="Bu çalışma için konu (kuyruğu/trendi atlar)")
    parser.add_argument(
        "--content-type",
        choices=list(llm.VALID_MODES) + ["auto"],
        default=None,
        help="İçerik türü (varsayılan: config.yaml content.type)",
    )
    parser.add_argument(
        "--series",
        default=None,
        help="Hikâye serisi kimliği; 'new' = yeni seri, boş = en son seri",
    )
    parser.add_argument("--script", default=None,
                        help="Elle yazılmış senaryo (JSON); LLM kullanılmaz, fotoğraflar dosyanın yanından alınır")
    parser.add_argument("--directive", default=None, help="Hikâye bölümü için yönlendirme")
    parser.add_argument("--force", action="store_true", help="Yayın günü kontrolünü atla")
    parser.add_argument("--dry-run", action="store_true", help="Yükleme yapma, sadece üret")
    parser.add_argument("--publish-at", default=None, help="ISO yayın zamanı (test için)")
    parser.add_argument("--verbose", action="store_true")
    return parser.parse_args(argv)


# --------------------------------------------------------------------------
# İçerik türü
# --------------------------------------------------------------------------

def _resolve_mode(args: argparse.Namespace, cfg: dict[str, Any]) -> str:
    """İçerik türünü belirle: CLI > ortam değişkeni > config > auto (zar)."""
    default = str((cfg.get("content") or {}).get("type") or "auto").strip().lower()
    cli = getattr(args, "content_type", None)
    env_value = (env("CONTENT_TYPE") or "").strip().lower()
    chosen = (cli or env_value or default).strip().lower()
    if chosen not in ("auto", "realistic", "fiction", "story"):
        chosen = "auto"
    if chosen != "auto":
        log.info("İçerik türü: %s", chosen)
        return chosen

    try:
        chance = float((cfg.get("trends") or {}).get("scifi_chance", 0.25))
    except (TypeError, ValueError):
        chance = 0.25
    chance = max(0.0, min(1.0, chance))
    roll = random.random()
    mode = "fiction" if roll < chance else "realistic"
    log.info("İçerik türü otomatik: %s (zar %.2f / bilim kurgu şansı %.2f)", mode, roll, chance)
    return mode


# --------------------------------------------------------------------------
# Konu seçimi
# --------------------------------------------------------------------------

def _pick_topic(
    args: argparse.Namespace,
    st: dict[str, Any],
    cfg: dict[str, Any],
    kind: str,
    mode: str = "realistic",
) -> tuple[str, str, dict[str, Any]]:
    """(konu, kaynak, ek bilgi) döndür.

    kaynak: manual | trend | curiosity | scifi | queue | generated
    """
    manual = (args.topic or env("TOPIC_OVERRIDE") or "").strip()
    if manual:
        return manual, "manual", {}

    tcfg = cfg.get("trends", {}) or {}
    trends_on = bool(tcfg.get("enabled", True))
    prefer_trends = bool(tcfg.get("prefer_over_queue", True))
    avoid = state_mod.recent_topics(st, 30)

    signals: list[dict[str, Any]] = []
    if trends_on:
        signals = trends.fetch_trends(cfg)
        log.info("Güncel trend sinyali: %d", len(signals))

    def _from_trends() -> tuple[str, str, dict[str, Any]] | None:
        try:
            meta = llm.generate_trend_topic(cfg, kind, signals, avoid=avoid, mode=mode)
        except Exception as exc:  # noqa: BLE001
            log.warning("Trend tabanlı konu üretilemedi: %s", exc)
            return None
        angle = str(meta.get("angle") or "curiosity")
        source = angle if angle in ("trend", "curiosity", "scifi") else "trend"
        return meta["topic"], source, meta

    if trends_on and prefer_trends:
        picked = _from_trends()
        if picked:
            return picked

    # Kuyruk gerçekçi konular için anlamlı; hayal ürünü seçildiyse kuyruğu atla.
    if mode == "realistic":
        queued = state_mod.next_topic(st)
        if queued:
            return queued, "queue", {}

    if trends_on and not prefer_trends:
        picked = _from_trends()
        if picked:
            return picked

    log.info("Yeni konu üretiliyor (mod: %s)", mode)
    return llm.generate_topic(cfg, avoid=avoid, mode=mode), "generated", {}


class YetersizKaynak(RuntimeError):
    """Gerçekçi video için yeterli doğrulanmış kaynak yok."""


class YetersizGorsel(RuntimeError):
    """Video neredeyse tek görselden oluşuyor; kanala gönderilmez."""


def _min_sources(cfg: dict[str, Any]) -> int:
    try:
        return max(1, int((cfg.get("content") or {}).get("min_sources", 2) or 2))
    except (TypeError, ValueError):
        return 2


def _research(topic: str, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    queries, queries_en = llm.suggest_source_queries(topic, cfg)
    return sources_mod.fetch_research(topic, cfg, queries=queries, queries_en=queries_en)


def _topic_words(text: str) -> list[str]:
    # "denizin altında" yer bildirir, altın madeni değil
    text = re.sub(r"\baltında(n|ki)?\b", " ", str(text or ""), flags=re.I)
    stop = {sources_mod._fold(w) for w in sources_mod._QUERY_STOPWORDS}
    words = re.findall(r"[^\W\d_]+", sources_mod._fold(text))
    return [w for w in words if len(w) >= 4 and w not in stop]


def _same_word(a: str, b: str) -> bool:
    """Ortak kökten sonra iki sözcükte de yalnız çekim eki kalıyorsa aynı sözcüktür (altın / altını / altına)."""
    size = 0
    while size < min(len(a), len(b)) and a[size] == b[size]:
        size += 1
    endings = {"", *sources_mod._SUFFIXES}
    return size >= 4 and a[size:] in endings and b[size:] in endings


def _quota_reset(now: datetime) -> datetime:
    """Gemini günlük kotasının bir sonraki yenilenme anı (Pasifik saatiyle gece yarısı)."""
    pacific = now.astimezone(ZoneInfo("America/Los_Angeles"))
    return (pacific + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


def _quota_returns_in_time(kind: str, cfg: dict[str, Any], now: datetime) -> bool:
    """Gemini günlük kotası bugünkü yayına yetişecek şekilde yenilenecek mi?"""
    return _quota_reset(now) < next_publish_time(cfg, kind, now) - PRODUCTION_LEAD[kind]


def _retry_wait(kind: str, cfg: dict[str, Any], now: datetime) -> timedelta | None:
    """Güçlü model yanıt vermedi: ne kadar bekleyip yeniden denenmeli? None: bugünkü yayına yetişmez."""
    if _quota_returns_in_time(kind, cfg, now):
        return _quota_reset(now) + timedelta(minutes=2) - now
    slot = next_publish_time(cfg, kind, now)
    if QUOTA_WAIT_MAX[kind] and slot.date() == now.date() and now + QUOTA_RETRY < slot - PRODUCTION_LEAD[kind]:
        return QUOTA_RETRY
    return None


def _write_script(args: argparse.Namespace, cfg: dict[str, Any], kind: str, topic: str, **kwargs: Any) -> dict[str, Any] | None:
    """Senaryoyu yazdır; kota doluysa yenilenmesini bekle. None: iş çok erken başladı, yedek saat dener."""
    while True:
        try:
            return llm.generate_script(topic, kind, cfg, **kwargs)
        except llm.GucluModelYok as exc:
            wait = None
            if exc.gecici and not args.force and not args.dry_run:
                wait = _retry_wait(kind, cfg, datetime.now(tz_of(cfg)))
            if wait is None:
                raise
            reason = str(exc)[:200]
        if wait > QUOTA_WAIT_MAX[kind]:
            log.warning("%s. Video üretilmedi; kota yenilenince sonraki yedek saat dener.", reason)
            return None
        log.warning("%s. %d dakika beklenip yeniden denenecek.", reason, round(wait.total_seconds() / 60))
        time.sleep(wait.total_seconds())


def _load_script(path: str, kind: str) -> dict[str, Any]:
    """Elle yazılmış senaryoyu oku; eksik alanı üretimin ortasında değil baştan söyle."""
    file = Path(path).resolve()
    script = json.loads(file.read_text(encoding="utf-8"))
    if not script.get("title") or not script.get("scenes"):
        raise ValueError(f"{file.name}: title ve scenes zorunlu")
    for number, scene in enumerate(script["scenes"], 1):
        if not str(scene.get("narration") or "").strip():
            raise ValueError(f"{file.name}: {number}. sahnenin anlatımı boş")
        for key in ("text_overlay", "source_note", "visual_prompt", "stock_query"):
            scene.setdefault(key, "")
        scene.setdefault("shots", [])
        for shot in scene["shots"]:
            if shot.get("file"):
                photo = file.parent / Path(str(shot["file"])).name
                if not photo.is_file():
                    raise ValueError(f"{file.name}: {number}. sahnedeki {photo.name} bulunamadı")
                shot["file"] = str(photo)
    for key in ("sources", "evidence", "hashtags", "tags"):
        script.setdefault(key, [])
    script.update(topic=script.get("topic") or script["title"], kind=kind, trend_ref="", story=None, mode="realistic",
                  unresolved_errors=[], unverified_numbers=[])
    return script


def _sensitive_subject(topic: str, cfg: dict[str, Any]) -> str | None:
    """Kendiliğinden seçilmemesi gereken acı/hassas konu (config.yaml > content.avoid_topics)."""
    words = re.findall(r"[^\W\d_]+", sources_mod._fold(topic))
    for stem in (cfg.get("content") or {}).get("avoid_topics") or []:
        if any(w.startswith(sources_mod._fold(str(stem))) for w in words):
            return str(stem)
    return None


def _repeated_subject(topic: str, st: dict[str, Any], now: datetime | None = None) -> str | None:
    """Konunun ana sözcüğü son günlerde işlendiyse o sözcüğü döndür (ör. "altın")."""
    since = (now or datetime.now(timezone.utc)) - timedelta(days=TOPIC_REPEAT_DAYS)
    recent: list[str] = []
    # uploads: yükleme olup sonraki adım çöktüyse konu yalnız orada kayıtlıdır
    for video in [*(st.get("uploads") or []), *(st.get("videos") or [])]:
        if video.get("dry_run"):
            continue  # deneme yayına çıkmadı
        try:
            created = datetime.fromisoformat(str(video.get("created_at")))
        except ValueError:
            continue
        if created.tzinfo and created >= since:
            recent.append(str(video.get("topic") or ""))
    generic = _topic_words(GENERIC_WORDS)
    old = {w for text in recent for w in _topic_words(text)}
    for word in _topic_words(topic):
        if any(_same_word(word, g) for g in generic):
            continue
        if any(_same_word(word, o) for o in old):
            return word
    return None


def _pick_sourced_topic(
    args: argparse.Namespace,
    st: dict[str, Any],
    cfg: dict[str, Any],
    kind: str,
) -> tuple[str, str, dict[str, Any], list[dict[str, Any]]]:
    """Gerçekçi mod: kaynağı bulunan bir konu seç. Elle verilen konu değiştirilmez."""
    needed = _min_sources(cfg)
    trial = dict(st, used_topics=list(st.get("used_topics") or []))
    best: tuple[str, str, dict[str, Any], list[dict[str, Any]]] | None = None
    for attempt in range(1, TOPIC_TRIES + 1):
        # Trend hep aynı konuyu dayatıyorsa son denemede hazır konu kuyruğuna geç.
        use_cfg = cfg if attempt < TOPIC_TRIES else {**cfg, "trends": {**(cfg.get("trends") or {}), "enabled": False}}
        topic, source, meta = _pick_topic(args, trial, use_cfg, kind, "realistic")
        if source != "manual":
            sensitive = _sensitive_subject(topic, cfg)
            repeated = sensitive or _repeated_subject(topic, st)
            if repeated and attempt == TOPIC_TRIES:
                fresh = next((t for t in state_mod.load_topic_queue()
                              if t not in trial["used_topics"] and not _repeated_subject(t, st)
                              and not _sensitive_subject(t, cfg)), None)
                if fresh:
                    topic, source, meta = fresh, "queue", {}
                elif sensitive and best:
                    log.warning("'%s' hassas konu; daha az kaynaklı '%s' kullanılıyor", topic, best[0])
                    return best
                elif sensitive:
                    raise YetersizKaynak(f"Uygun konu bulunamadı ('{topic}' hassas konu). topics.yaml'a konu ekle.")
                else:
                    log.warning("Tekrar etmeyen konu kalmadı, '%s' kullanılıyor (topics.yaml'a konu ekle).", topic)
            elif repeated:
                why = "hassas konu" if sensitive else f"son {TOPIC_REPEAT_DAYS} günde işlendi"
                log.info("Konu denemesi %d: '%s' atlandı, '%s' %s", attempt, topic, repeated, why)
                trial["used_topics"].append(topic)
                continue
        research = _research(topic, cfg)
        log.info("Konu denemesi %d: '%s' -> %d ilgili kaynak", attempt, topic, len(research))
        if best is None or len(research) > len(best[3]):
            best = (topic, source, meta, research)
        if len(research) >= needed or source == "manual":
            break
        trial["used_topics"].append(topic)
    assert best is not None
    return best


def _prepare_story(
    args: argparse.Namespace,
    st: dict[str, Any],
    cfg: dict[str, Any],
    kind: str,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], str, str, str, str]:
    """Hikâye serisini bul (veya yenisini kur) ve LLM bağlamını hazırla.

    Dönüş: (stories_data, series, story_ctx, topic, topic_source, directive, trend_ref)
    """
    data = story_mod.load_stories()
    manual = (args.topic or env("TOPIC_OVERRIDE") or "").strip()
    directive = (args.directive or env("STORY_DIRECTIVE") or "").strip()
    series_arg = (args.series or env("STORY_SERIES") or "").strip()
    cfg_series = str((cfg.get("story") or {}).get("active_series") or "").strip()

    want_new = series_arg.lower() in ("new", "yeni")
    series: dict[str, Any] | None = None
    if not want_new:
        wanted = series_arg or cfg_series
        series = story_mod.find_series(data, wanted) if wanted else story_mod.latest_series(data)
        if wanted and series is None:
            log.warning("Hikâye serisi bulunamadı: '%s' — en son seriye dönülüyor", wanted)
            series = story_mod.latest_series(data)

    trend_ref = ""
    if series is None:
        # Yeni seri: öncül = kullanıcının verdiği konu ya da trend/LLM önerisi
        premise = manual
        if not premise:
            signals: list[dict[str, Any]] = []
            if bool((cfg.get("trends") or {}).get("enabled", True)):
                signals = trends.fetch_trends(cfg)
            try:
                meta = llm.generate_trend_topic(
                    cfg, kind, signals, avoid=state_mod.recent_topics(st, 20), mode="story"
                )
                premise = str(meta.get("topic") or "").strip()
                trend_ref = str(meta.get("trend_ref") or "")
            except Exception as exc:  # noqa: BLE001
                log.warning("Hikâye öncülü trendlerden üretilemedi: %s", exc)
            if not premise:
                premise = llm.generate_topic(cfg, avoid=state_mod.recent_topics(st, 20), mode="story")
        series = story_mod.new_series(premise, data, kind=kind)
        topic = premise
        topic_source = "story_new"
    else:
        # Mevcut seri devam ediyor: kullanıcı konu yazdıysa bu bölüm için yönlendirme say
        if manual and not directive:
            directive = manual
        ctx_peek = story_mod.story_context(series, directive)
        series_title = str(ctx_peek.get("series_title") or "").strip() or "Hikâye"
        topic = f"{series_title} — Bölüm {ctx_peek.get('episode_number')}"
        topic_source = "story_continue"

    ctx = story_mod.story_context(series, directive)
    return data, series, ctx, topic, topic_source, directive, trend_ref


# --------------------------------------------------------------------------
# Yardımcılar
# --------------------------------------------------------------------------

def _thumbnail_background(
    scene_visuals: list[dict[str, Any]],
    workdir: Path,
    cfg: dict[str, Any],
) -> tuple[Path | None, float]:
    """Kapak için (arka plan yolu, bulanıklık) seç.

    Öncelik: AI görsel -> stok video karesi -> yazı kartı (bulanıklaştırılır).
    """
    for source in ("photo", "ai", "stock"):
        for visual in scene_visuals:
            if visual.get("source") != source:
                continue
            if visual["kind"] == "video":
                frame_path = workdir / "thumb-bg.jpg"
                try:
                    assemble.extract_frame(visual["path"], 0.5, frame_path)
                    return frame_path, 0.0
                except Exception as exc:  # noqa: BLE001
                    log.warning("Stok videodan kapak karesi alınamadı: %s", exc)
                    continue
            return visual["path"], 0.0

    for visual in scene_visuals:
        if visual.get("source") == "text":
            blur = float((cfg.get("thumbnail") or {}).get("blur_text_bg", 16))
            return visual["path"], blur
    return None, 0.0


def _build_chapters(scenes: list[dict], scene_starts: list[float]) -> list[tuple[str, str]]:
    chapters: list[tuple[str, str]] = []
    for index, (scene, start) in enumerate(zip(scenes, scene_starts)):
        label = (scene.get("text_overlay") or "").strip()
        if not label:
            words = scene["narration"].split()
            label = " ".join(words[:6]).rstrip(".,!?") + "…"
        label = label[:55]
        stamp = "0:00" if index == 0 else _fmt_ts(start)
        chapters.append((stamp, label))
    return chapters


def _scene_notes(mode: str, script: dict[str, Any]) -> list[str]:
    """Videonun sol üstünde görünecek küçük etiketler (kaynak / kurgu / bölüm)."""
    count = len(script.get("scenes") or [])
    if count == 0:
        return []
    if mode == "realistic":
        return [str(scene.get("source_note") or "").strip() for scene in script["scenes"]]
    if mode == "fiction":
        return ["Hayal ürünü — kurgu"] + [""] * (count - 1)
    if mode == "story":
        meta = script.get("story") if isinstance(script.get("story"), dict) else {}
        series_title = str(meta.get("series_title") or "").strip()
        ep_no = meta.get("episode_number") or 1
        label = f"Hikâye • {series_title} — Bölüm {ep_no}" if series_title else f"Hikâye — Bölüm {ep_no}"
        return [label[:56]] + [""] * (count - 1)
    return [""] * count


def _write_archive(stamp: str, kind: str, bundle: dict[str, Any]) -> Path:
    archive_dir = STATE_DIR / "archive"
    archive_dir.mkdir(parents=True, exist_ok=True)
    path = archive_dir / f"{stamp}-{kind}.json"
    path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    files = sorted(archive_dir.glob("*.json"))
    for old in files[:-ARCHIVE_KEEP]:
        try:
            old.unlink()
        except OSError:
            pass
    return path


# --------------------------------------------------------------------------
# Ana akış
# --------------------------------------------------------------------------

def run(args: argparse.Namespace) -> int:
    cfg = load_config()
    tz = tz_of(cfg)
    now = datetime.now(tz)
    kind = args.type
    if args.dry_run:  # deneme yüklenmez; yedek modelle de sürebilir
        cfg.setdefault("content", {})["require_strong_writer"] = False

    if not args.force and not is_publish_day(cfg, kind, now):
        log.info("Bugün (%s) '%s' için yayın günü değil — atlanıyor.", now.strftime("%A"), kind)
        return 0

    if not args.force and not args.dry_run:
        # Zamanlanmış iş: aynı gün birkaç yedek saatte tetiklenir, yalnız ilk başarılı olan yükler.
        slot = next_publish_time(cfg, kind, now)
        if slot.date() != now.date() or slot - now < PRODUCTION_LEAD[kind]:
            log.info("Bugünkü %s yayınına yetişecek süre kalmadı — atlanıyor.", slot.strftime("%H:%M"))
            return 0
        existing = state_mod.uploaded_for_day(state_mod.load_state(), kind, now.date(), tz)
        if existing:
            log.info("Bugünün '%s' videosu zaten yüklü (https://youtu.be/%s) — atlanıyor.", kind, existing)
            return 0

    if not args.dry_run:
        # Eksik anahtarı 20-30 dakikalık üretimden sonra değil, baştan söyle.
        for name in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
            env(name, required=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    workdir = OUTPUT_DIR / f"{kind}-{stamp}"
    scenes_dir = workdir / "scenes"
    scenes_dir.mkdir(parents=True, exist_ok=True)

    vcfg = cfg["video"][kind]
    width, height, fps = vcfg["width"], vcfg["height"], vcfg["fps"]

    # ------------------------------------------------------ içerik türü + konu
    mode = _resolve_mode(args, cfg)
    st = state_mod.load_state()

    story_data: dict[str, Any] | None = None
    series: dict[str, Any] | None = None
    story_ctx: dict[str, Any] | None = None
    directive = ""
    trend_ref = ""
    topic_meta: dict[str, Any] = {}
    research: list[dict[str, Any]] = []

    ready = _load_script(args.script, kind) if getattr(args, "script", None) else None
    if ready:
        mode, topic, topic_source = "realistic", ready["topic"], "senaryo"
        log.info("Hazır senaryo: %s", ready["title"])
    elif mode == "story":
        (
            story_data,
            series,
            story_ctx,
            topic,
            topic_source,
            directive,
            story_trend_ref,
        ) = _prepare_story(args, st, cfg, kind)
        trend_ref = story_trend_ref
        topic_meta = {"angle": "story", "trend_ref": trend_ref}
        log.info("Konu (%s): %s", topic_source, topic)
        log.info(
            "Hikâye serisi: '%s' — Bölüm %s (%s)",
            story_ctx.get("series_title") or series.get("premise"),
            story_ctx.get("episode_number"),
            "yeni seri" if story_ctx.get("new_series") else "devam",
        )
        last = story_ctx.get("last_episode") or None
        if isinstance(last, dict):
            log.info(
                "Önceki bölüm: %s — kanca: %s",
                last.get("title") or last.get("number"),
                str(last.get("ending_hook") or "")[:160],
            )
        if directive:
            log.info("Hikâye yönlendirmesi: %s", directive)
    else:
        if mode == "realistic":
            topic, topic_source, topic_meta, research = _pick_sourced_topic(args, st, cfg, kind)
        else:
            topic, topic_source, topic_meta = _pick_topic(args, st, cfg, kind, mode)
        trend_ref = str(topic_meta.get("trend_ref") or "")
        log.info("Konu (%s): %s", topic_source, topic)

    # ---------------------------------------------------------------- senaryo
    script = ready or _write_script(
        args,
        cfg,
        kind,
        topic,
        trend_ref=trend_ref,
        mode=mode,
        story=story_ctx,
        directive=directive,
        research=research,
    )
    if script is None:
        return 0
    if mode == "realistic" and len(script.get("sources") or []) < _min_sources(cfg):
        message = (
            f"'{topic}' için {len(script.get('sources') or [])} ilgili kaynak bulundu, en az "
            f"{_min_sources(cfg)} gerekiyor (config.yaml > content.min_sources)."
        )
        if bool((cfg.get("content") or {}).get("require_min_sources", False)) and not args.dry_run:
            raise YetersizKaynak(message + " content.require_min_sources açık: video yayına gönderilmedi.")
        log.warning("%s Kaynak durumu açıklamada belirtilecek.", message)
        script["sources_insufficient"] = True
    if script.get("unverified_numbers"):
        message = "Kaynaklarda bulunmayan sayılar kaldı: " + ", ".join(script["unverified_numbers"]) + "."
        if not args.dry_run:
            raise YetersizKaynak(message + " Video YouTube'a gönderilmedi.")
        log.warning("%s Gerçek çalışmada yüklenmezdi.", message)
    if script.get("unresolved_errors"):
        message = "Bilgi denetimi geçilemedi: " + " | ".join(script["unresolved_errors"])[:400]
        if not args.dry_run:
            raise YetersizKaynak(message + " Video YouTube'a gönderilmedi.")
        log.warning("%s Gerçek çalışmada yüklenmezdi.", message)
    (workdir / "script.json").write_text(
        json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # ------------------------------------------------------------------ ses
    channel = cfg.get("channel", {})
    voice = channel.get("voice", "tr-TR-EmelNeural")
    pitch = channel.get("pitch", "+0Hz")
    rate = channel.get("voice_rate_short" if kind == "short" else "voice_rate_long", "+0%")
    language = (channel.get("language", "tr-TR") or "tr-TR").split("-")[0]
    tail = TAIL_SHORT if kind == "short" else TAIL_LONG
    voice_fx_on = bool((cfg.get("voice_fx") or {}).get("enabled", True))

    # Anlatıcı sesi tüm video için baştan üretilir; olmazsa her sahne edge-tts ile okunur
    narrated = None
    if channel.get("gemini_voice") and env("GEMINI_API_KEY"):
        narrated = gemini_tts.synthesize_scenes(
            [scene["narration"].strip() for scene in script["scenes"]], str(channel["gemini_voice"]), scenes_dir
        )
        if narrated:
            tail = min(tail, 0.12)  # sahne sonundaki doğal es zaten kayıtta

    # --------------------------------------------------------- sahne döngüsü
    scene_words: list[list[tuple[float, float, str]]] = []
    scene_audio: list[Path] = []
    scene_tails: list[float] = []
    scene_clips: list[Path] = []
    scene_visuals: list[dict[str, Any]] = []
    scene_durations: list[float] = []

    builder = shots.ShotBuilder(cfg, kind, width, height, fps, scenes_dir, len(script["scenes"]))
    total_scenes = len(script["scenes"])
    for index, scene in enumerate(script["scenes"]):
        log.info("--- Sahne %d/%d ---", index + 1, total_scenes)

        text = scene["narration"].strip()
        audio_path = scenes_dir / f"scene-{index:02d}.wav"
        if narrated:
            audio_path, words = narrated[index]
        else:
            words = tts.synthesize(
                text,
                voice,
                rate,
                audio_path,
                language=language,
                pitch=pitch,
                cfg=cfg,
            )
        if voice_fx_on:
            fx_path = scenes_dir / f"scene-{index:02d}-fx.wav"
            audio_path = audiofx.apply_voice_fx(audio_path, fx_path, cfg)
        audio_duration = tts.probe_duration(audio_path)
        clip_duration = audio_duration + tail

        if kind == "long":
            word_count = len(text.split())
            log.info("Ses: %.1fs (%d kelime)", audio_duration, word_count)

        clips, used = builder.build_scene(scene, words, clip_duration, index)

        scene_words.append(words)
        scene_audio.append(audio_path)
        scene_tails.append(tail)
        scene_clips.extend(clips)
        scene_visuals.extend(used)
        scene_durations.append(clip_duration)

    script["photo_credits"] = [*(script.get("photo_credits") or []), *builder.credits]
    # Fotoğraf atıfları planlardan sonra belli olur; deneme çıktısında da bulunsun.
    (workdir / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    share = builder.top_share()
    log.info("Planlar: %d klip %s | en çok görünen görsel: %%%d", len(scene_clips), builder.stats, round(share * 100))
    limit = float(((cfg.get("visuals") or {}).get("max_visual_share") or {}).get(kind, 0.25))
    if share > limit:
        message = f"Görsel çeşitliliği yetersiz: tek görsel videonun %{share * 100:.0f}'ini kaplıyor (sınır %{limit * 100:.0f})."
        if not args.dry_run:
            raise YetersizGorsel(message + " Video YouTube'a gönderilmedi.")
        log.warning("%s Gerçek çalışmada yüklenmezdi.", message)

    # Zaman çizelgesi
    scene_starts: list[float] = []
    cursor = 0.0
    for duration in scene_durations:
        scene_starts.append(cursor)
        cursor += duration
    total_duration = cursor
    scene_ends = [
        scene_starts[i] + scene_durations[i] - 0.15 for i in range(len(scene_durations))
    ]
    log.info("Toplam süre: %.1f s (%d sahne)", total_duration, total_scenes)

    max_seconds = vcfg.get("target_seconds", 60) * 1.6
    if total_duration > max_seconds:
        log.warning("Video hedeflenenden uzun: %.0fs > %.0fs", total_duration, max_seconds)

    # ------------------------------------------------------------ birleştirme
    silent_video = assemble.concat_clips(
        scene_clips, workdir / "video-silent.mp4", width, height, fps
    )
    voice_audio = assemble.concat_audio(scene_audio, scene_tails, workdir / "voice.wav")

    ass_path: Path | None = None
    if cfg.get("subtitles", {}).get("enabled", True):
        ass_path = subtitles.build_ass(
            scene_words,
            scene_starts,
            cfg,
            kind,
            width,
            height,
            workdir / "subs.ass",
            scene_notes=_scene_notes(mode, script),
            scene_ends=scene_ends,
        )

    final_audio = voice_audio
    if cfg.get("music", {}).get("enabled", True):
        music_path = music.build_music(total_duration, workdir / "music.wav")
        final_audio = assemble.mix_audio(
            voice_audio, music_path, workdir / "mix.wav",
            float(cfg.get("music", {}).get("volume", 0.07)), total_duration,
        )

    final_video = assemble.finalize(
        silent_video, final_audio, ass_path, workdir / "final.mp4", total_duration, kind
    )
    final_size_mb = final_video.stat().st_size / 1e6
    log.info("Video hazır: %s (%.1f MB, %.1f s)", final_video.name, final_size_mb, total_duration)

    # -------------------------------------------------------------- kapak
    bg_source, bg_blur = _thumbnail_background(scene_visuals, workdir, cfg)
    thumb_path = thumbnail.make_thumbnail(
        script["title"], bg_source, workdir / "thumb.jpg", blur=bg_blur
    )

    # ------------------------------------------------------- zamanlama + yayın
    if args.publish_at:
        publish_dt = datetime.fromisoformat(args.publish_at.replace("Z", "+00:00"))
        if publish_dt.tzinfo is None:
            publish_dt = publish_dt.replace(tzinfo=timezone.utc)
        publish_utc = publish_dt.astimezone(timezone.utc)
    else:
        # Kanal saatini UTC'ye çevir: YouTube'a giden "Z" ekli değer gerçekten UTC olmalı.
        publish_utc = next_publish_time(cfg, kind, now).astimezone(timezone.utc)

    publish_iso = publish_utc.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    log.info(
        "Yayın zamanı: %s (İstanbul) / %s (UTC)",
        publish_utc.astimezone(tz).strftime("%d.%m.%Y %H:%M"),
        publish_iso,
    )

    if kind == "long":
        script["_chapters"] = _build_chapters(script["scenes"], scene_starts)

    video_id = None
    if args.dry_run:
        log.info("DRY-RUN: yükleme atlandı. Çıktı: %s", final_video)
    else:
        video_id = upload.upload_video(final_video, script, kind, cfg, publish_iso, thumb_path)
        # Hemen kaydet: aşağıdaki yedekleme/arşiv adımı çökerse yedek saat aynı videoyu yinelemesin.
        state_mod.record_upload(st, kind, video_id, publish_iso, topic)
        state_mod.save_state(st)

    # ---------------------------------------------------- bulut arşivi + Drive
    bundle: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "mode": mode,
        "topic": topic,
        "topic_source": topic_source,
        "topic_angle": topic_meta.get("angle"),
        "trend_ref": trend_ref or topic_meta.get("trend_ref") or "",
        "title": script.get("title"),
        "description": upload.build_description(script, kind, cfg),
        "tags": upload.build_tags(script, cfg),
        "hashtags": upload.build_hashtags(script, kind, cfg),
        "publish_at_utc": publish_iso,
        "video_id": video_id,
        "duration_seconds": round(total_duration, 1),
        "scenes": script.get("scenes") or [],
        "sources": script.get("sources") or [],
        "evidence": script.get("evidence") or [],
        "story": script.get("story"),
        "story_series_id": series.get("id") if series else None,
        "directive": directive or None,
    }

    drive_info: dict[str, Any] | None = None
    archive_rel: str | None = None
    if not args.dry_run:
        drive_info = storage_mod.backup_to_drive(
            final_video,
            thumb_path,
            bundle,
            kind,
            publish_iso,
            video_id=video_id,
            cfg=cfg,
        )
        if drive_info:
            bundle["drive"] = drive_info
            log.info("Bulut yedeği: %s", drive_info.get("link") or drive_info.get("video_id"))
        archive_path = _write_archive(stamp, kind, bundle)
        archive_rel = str(archive_path.relative_to(ROOT)).replace("\\", "/")
        log.info("Senaryo arşivi: %s", archive_rel)

    # ------------------------------------------------- hikâye devamlılığı kaydı
    if mode == "story" and series is not None and story_data is not None and not args.dry_run:
        story_mod.record_episode(
            series,
            script.get("story"),
            kind=kind,
            topic=topic,
            title=script.get("title") or topic,
            video_id=video_id,
            publish_at_utc=publish_iso,
            status="uploaded",
            archive_path=archive_rel,
            duration_seconds=round(total_duration, 1),
            description=script.get("description") or "",
        )
        if story_mod.find_series(story_data, str(series.get("id") or "")) is None:
            story_data.setdefault("stories", []).append(series)
        story_mod.save_stories(story_data)
        log.info(
            "Hikâye hafızası güncellendi: '%s' — Bölüm %s kaydedildi",
            series.get("title"), story_mod.next_episode_number(series) - 1,
        )

    # ---------------------------------------------------------------- durum
    story_meta = script.get("story") if isinstance(script.get("story"), dict) else None
    state_mod.mark_topic(st, topic)
    state_mod.record_video(
        st,
        {
            "type": kind,
            "mode": mode,
            "topic": topic,
            "topic_source": topic_source,
            "topic_angle": topic_meta.get("angle"),
            "trend_ref": trend_ref or topic_meta.get("trend_ref"),
            "title": script["title"],
            "video_id": video_id,
            "url": f"https://youtu.be/{video_id}" if video_id else None,
            "publish_at_utc": publish_iso,
            "duration_seconds": round(total_duration, 1),
            "scenes": total_scenes,
            "dry_run": bool(args.dry_run),
            "sources_count": len(script.get("sources") or []),
            "evidence_count": len(script.get("evidence") or []),
            "sources": script.get("sources") or [],
            "story": (
                {
                    "series_id": series.get("id") if series else None,
                    "series_title": story_meta.get("series_title"),
                    "episode_number": story_meta.get("episode_number"),
                    "episode_title": story_meta.get("episode_title"),
                }
                if story_meta and mode == "story"
                else None
            ),
            "drive_link": drive_info.get("link") if drive_info else None,
            "archive_path": archive_rel,
        },
    )
    state_mod.save_state(st)

    log.info("=" * 60)
    log.info("Bitti! Başlık: %s", script["title"])
    if mode == "realistic":
        log.info("Kanıt: %d | Kaynak: %d", len(script.get("evidence") or []), len(script.get("sources") or []))
        for source in (script.get("sources") or [])[:5]:
            log.info("  Kaynak: %s — %s", source.get("title"), source.get("url"))
    if video_id:
        log.info("Video: https://youtu.be/%s", video_id)
        log.info("Yayın: %s (İstanbul)", publish_utc.astimezone(tz).strftime("%d.%m.%Y %H:%M"))
    log.info("Kuyrukta kalan konu: %d", state_mod.remaining_topics(st))
    log.info("=" * 60)
    return 0


def main() -> None:
    args = _parse_args()
    setup_logging(args.verbose)
    try:
        code = run(args)
    except Exception:
        log.exception("Üretim başarısız oldu")
        sys.exit(1)
    sys.exit(code)


if __name__ == "__main__":
    main()
