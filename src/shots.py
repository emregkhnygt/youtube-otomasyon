"""Sahne içi planlar (shot): her sahneyi 2-4 saniyelik farklı görsellere böler.

Bir sahne eskiden tek görselle ~10 saniye duruyordu. Artık senaryo her sahne için
birkaç plan yazar; plan, seslendirmede geçen `cue` sözcüğünde devreye girer:
  * photo : telifsiz gerçek fotoğraf (Openverse / Wikimedia Commons)
  * image : AI görsel (ücretsiz katman; video başına sayısı sınırlı)
  * card  : hareketli bilgi kartı (rakam, yıl, kısa çarpıcı söz)
Plan yetmezse eldeki görselin yakın kadrajı kullanılır; kota harcamaz.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

from . import assemble, visuals
from .thumbnail import (
    BRAND_CREAM,
    BRAND_GREEN,
    BRAND_INK,
    BRAND_ORANGE,
    _cover,
    _draw_eyes,
    _title_font_path,
    _wrap,
)

log = logging.getLogger(__name__)

SHOT_TYPES = ("photo", "image", "card")
MIN_SHOT = 1.3
# Bilgi kartı renkleri: zemin, büyük yazı, küçük yazı
CARD_THEMES = [
    (BRAND_GREEN, BRAND_ORANGE, BRAND_CREAM),
    (BRAND_ORANGE, BRAND_INK, BRAND_INK),
    (BRAND_CREAM, BRAND_GREEN, BRAND_INK),
]


def _norm(text: str) -> str:
    text = str(text or "").replace("İ", "i").replace("I", "ı").lower()
    return re.sub(r"[^\w%]+", "", text)


def cue_time(cue: str, words: list[tuple[float, float, str]], after: float = 0.0) -> float | None:
    """`cue` ifadesinin seslendirmede başladığı an (sahne içi saniye)."""
    parts = [p for p in (_norm(w) for w in str(cue or "").split()) if p][:3]
    if not parts:
        return None
    flat = [(start, _norm(text)) for start, _end, text in words]
    for size in range(len(parts), 0, -1):
        for i in range(len(flat) - size + 1):
            if flat[i][0] < after:
                continue
            if all(flat[i + k][1].startswith(parts[k]) for k in range(size)):
                return flat[i][0]
    return None


def plan_scene(
    shots: list[dict[str, Any]],
    words: list[tuple[float, float, str]],
    duration: float,
    target: float,
) -> list[dict[str, Any]]:
    """Planlara başlangıç/süre ver; uzun kalanları yakın kadraj planlarıyla böl."""
    shots = [dict(s) for s in shots if s]
    while len(shots) > 1 and duration / len(shots) < MIN_SHOT:
        shots.pop()
    if not shots:
        return []

    starts = [0.0]
    for index, shot in enumerate(shots[1:], 1):
        remaining = len(shots) - index
        latest = duration - remaining * MIN_SHOT
        found = cue_time(shot.get("cue", ""), words, after=starts[-1] + MIN_SHOT * 0.7)
        if found is None:
            found = starts[-1] + (duration - starts[-1]) / (remaining + 1)
        starts.append(max(starts[-1] + MIN_SHOT, min(found - 0.08, latest)))

    planned: list[dict[str, Any]] = []
    for index, shot in enumerate(shots):
        end = starts[index + 1] if index + 1 < len(shots) else duration
        length = end - starts[index]
        # Kart okununca biter; görsel ise hedef plan süresini aşınca kadraj değiştirir.
        limit = target * (1.5 if shot["type"] == "card" else 1.35)
        pieces = max(1, round(length / target)) if length > limit else 1
        if shot["type"] == "card":
            # Kart okununca biter; kalan sürede eldeki görsel başka kadrajla döner.
            shown = min(length, target) if pieces > 1 else length
            planned.append({**shot, "duration": shown, "reframe": 0})
            rest = length - shown
            extra = max(1, round(rest / target)) if rest > 0 else 0
            for piece in range(extra):
                planned.append({"type": "image", "cue": "", "query": "", "prompt": "", "filler": True,
                                "duration": rest / extra, "reframe": piece + 1})
            continue
        for piece in range(pieces):
            planned.append({**shot, "duration": length / pieces, "reframe": piece})
    return planned


# --------------------------------------------------------------------------
# Kareleri hazırlama
# --------------------------------------------------------------------------

def compose(source: Path, out_path: Path, width: int, height: int, reframe: int = 0) -> Path:
    """Görseli kadraja oturt: karanlıksa aydınlat, yatay fotoğrafı bulanık zeminle doldur."""
    img = Image.open(source).convert("RGB")
    mean = ImageStat.Stat(img.convert("L")).mean[0]
    if mean < 95:
        img = ImageEnhance.Brightness(img).enhance(min(1.6, 95 / max(mean, 1)))
    img = ImageEnhance.Color(img).enhance(1.12)

    aspect = img.width / img.height
    target = width / height
    if aspect > target * 1.75 and reframe == 0:
        back = _cover(img, width // 8, height // 8).filter(ImageFilter.GaussianBlur(6))
        back = ImageEnhance.Brightness(back.resize((width, height), Image.BICUBIC)).enhance(0.62)
        # Yatay fotoğraf: kenarlardan biraz kırpılır, ekranın yarıya yakınını kaplar
        box_h = min(height, int(width / aspect * 1.45))
        front = _cover(img, width, box_h)
        top = int(height * 0.44) - box_h // 2
        back.paste(front, (0, max(0, top)))
        img = back
    elif reframe:
        img = _cover(img, int(width * 1.55), int(height * 1.55))
        fx, fy = [(0.5, 0.30), (0.22, 0.55), (0.78, 0.45)][(reframe - 1) % 3]
        left = int((img.width - width) * fx)
        top = int((img.height - height) * fy)
        img = img.crop((left, top, left + width, top + height))
    else:
        img = _cover(img, width, height)
    img.save(out_path, quality=93)
    return out_path


def _card_parts(text: str) -> tuple[str, int | None, str]:
    """"36.521 TL" -> ("", 36521, " TL"). Yıllar ve karışık metinler sayılmaz."""
    match = re.fullmatch(r"(\D{0,3}?)(\d{1,3}(?:\.\d{3})+|\d{1,6})(\D{0,12})", text.strip())
    if not match:
        return "", None, text
    number = int(match.group(2).replace(".", ""))
    if "." not in match.group(2) and 1000 <= number <= 2100:
        return "", None, text
    return match.group(1), number, match.group(3)


def card_clip(
    shot: dict[str, Any], duration: float, out_path: Path, width: int, height: int, fps: int, theme: int
) -> Path:
    """Büyük yazısı zıplayarak gelen, rakamı sayarak artan bilgi kartı."""
    ground, strong, soft = CARD_THEMES[theme % len(CARD_THEMES)]
    text = str(shot.get("card") or "").strip()
    sub = str(shot.get("card_sub") or "").strip()
    before, number, after = _card_parts(text)

    font_path = _title_font_path()
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    box_w = int(width * 0.84)
    max_h = int(height * (0.30 if height > width else 0.42))
    for size in range(int(min(width, height) * 0.36), 40, -6):
        font = ImageFont.truetype(font_path, size)
        lines = [text] if number is not None or len(text) <= 9 else _wrap(probe, text, font, box_w)
        if max(probe.textlength(x, font=font) for x in lines) <= box_w and len(lines) * size * 1.02 <= max_h:
            break
    sub_size = int(min(width, height) * 0.066)
    sub_font = ImageFont.truetype(font_path, sub_size)
    sub_lines = _wrap(probe, sub, sub_font, int(box_w * 0.94))[:3] if sub else []

    step = int(size * 1.02)
    block = step * len(lines) + (int(sub_size * 0.8) + int(sub_size * 1.25) * len(sub_lines) if sub_lines else 0)
    top = int(height * (0.46 if height > width else 0.52)) - block // 2
    eyes = 0.62 * min(width, height) / 1080

    def frame(t: float) -> Image.Image:
        img = Image.new("RGB", (width, height), ground)
        if ground == BRAND_GREEN:
            _draw_eyes(img, width // 2, int(height * (0.24 if height > width else 0.17)), eyes)
        grow = min(1.0, t / 0.22)
        ease = 1 + 1.9 * (grow - 1) ** 3 + 0.9 * (grow - 1) ** 2  # hafif taşan yay
        shown = lines
        if number is not None and len(lines) == 1:
            count = min(1.0, t / 0.65)
            value = int(round(number * (1 - (1 - count) ** 3)))
            digits = f"{value:,}".replace(",", ".") if number >= 1000 else str(value)
            shown = [f"{before}{digits}{after}"]
        scale = max(0.05, ease)
        big = ImageFont.truetype(font_path, max(8, int(size * scale)))
        draw = ImageDraw.Draw(img)
        for i, line in enumerate(shown):
            draw.text((width / 2, top + step * i + step / 2), line, font=big, fill=strong, anchor="mm")
        if sub_lines and t > 0.18:
            shift = int(40 * max(0.0, 1 - (t - 0.18) / 0.2) ** 2)
            y = top + step * len(lines) + int(sub_size * 0.8) + shift
            for line in sub_lines:
                draw.text((width / 2, y), line, font=sub_font, fill=soft, anchor="ma")
                y += int(sub_size * 1.25)
        return img

    frames = max(1, int(round(duration * fps)))
    moving = min(frames, int(0.75 * fps))
    assemble.encode_frames((frame(i / fps) for i in range(moving)), frames, moving, out_path, width, height, fps)
    return out_path


# --------------------------------------------------------------------------
# Üst düzey
# --------------------------------------------------------------------------

MAX_PHOTO_CREDITS = 12  # hepsi açıklamaya sığmalı; atıfsız CC BY fotoğraf kullanılamaz


class ShotBuilder:
    """Video boyunca AI kotasını, kullanılmış fotoğrafları ve atıfları izler."""

    def __init__(self, cfg: dict[str, Any], kind: str, width: int, height: int, fps: int, workdir: Path, scenes: int = 1):
        vcfg = cfg.get("visuals") or {}
        self.cfg, self.kind, self.workdir = cfg, kind, workdir
        self.width, self.height, self.fps = width, height, fps
        self.target = float((vcfg.get("shot_seconds") or {}).get(kind, 3.0 if kind == "short" else 5.0))
        self.ai_left = int((vcfg.get("max_ai_images") or {}).get(kind, 8 if kind == "short" else 14))
        self.ai_failures = 0
        self.ai_total, self.scenes, self.scene = self.ai_left, max(1, scenes), 0
        self.photos_on = bool(vcfg.get("photos_enabled", True))
        self.stock_on = bool(vcfg.get("pexels_enabled", True))
        self.credits: list[str] = []
        self.used: set[str] = set()
        self.cards = 0
        self.card_seconds = 0.0
        self.count = 0
        self.pool: list[dict[str, Any]] = []  # indirilmiş görseller; yenisi bulunamazsa en az görüneni döner
        self.screen: dict[str, float] = {}  # görsel -> ekranda kaldığı saniye
        self.stats = {"photo": 0, "ai": 0, "stock": 0, "card": 0, "reuse": 0}

    def _ai_allowed(self) -> bool:
        """AI kotasını videoya yay; yoksa ilk sahneler hepsini harcar, sonu görselsiz kalır."""
        spent = self.ai_total - self.ai_left
        return self.ai_left > 0 and spent < -(-self.ai_total * (self.scene + 1) // self.scenes)

    def top_share(self) -> float:
        """En çok görünen tek görselin videodaki payı (0-1); bilgi kartları sayılmaz."""
        total = sum(self.screen.values()) + self.card_seconds
        return max(self.screen.values(), default=0.0) / total if total else 0.0

    def _fetch_stock(self, query: str, stem: str) -> dict[str, Any] | None:
        if not (query and self.stock_on):
            return None
        clip = visuals.stock_clip(query, self.width, self.height, self.workdir / f"{stem}.mp4", self.used)
        if not clip:
            return None
        self.stats["stock"] += 1
        return {"kind": "video", "path": clip, "source": "stock"}

    def _fetch(self, shot: dict[str, Any], stem: str) -> dict[str, Any] | None:
        if shot.get("file"):  # elle seçilmiş fotoğraf
            path = Path(shot["file"])
            self.stats["photo"] += 1
            kind = "video" if path.suffix.lower() == ".mp4" else "image"  # elle seçilmiş klip de olabilir
            return {"kind": kind, "path": path, "source": "photo"}
        query = str(shot.get("query") or "").strip()
        # Hareketli gerçek çekim varsa her zaman önce o
        order = ["stock", "photo", "image"] if shot["type"] == "photo" else ["stock", "image", "photo"]
        for kind in order:
            try:
                if kind == "stock":
                    found = self._fetch_stock(query, stem)
                    if found:
                        return found
                if kind == "photo" and query:
                    if self.photos_on and len(self.credits) < MAX_PHOTO_CREDITS:
                        found = visuals.free_photo(query, self.workdir / f"{stem}-foto.jpg", self.used)
                        if found:
                            self.stats["photo"] += 1
                            if found["credit"] and found["credit"] not in self.credits:
                                self.credits.append(found["credit"])
                            return {"kind": "image", "path": found["path"], "source": "photo"}
                if kind == "image" and self._ai_allowed():
                    vcfg = self.cfg.get("visuals") or {}
                    path = self.workdir / f"{stem}-ai.jpg"
                    visuals.ai_image(
                        shot.get("prompt") or query, self.width, self.height, path,
                        model=vcfg.get("ai_model", "flux"),
                        min_interval=float(vcfg.get("ai_min_interval_seconds", visuals.POLLINATIONS_MIN_INTERVAL)),
                        max_attempts=int(vcfg.get("ai_max_attempts", visuals.POLLINATIONS_MAX_ATTEMPTS)),
                    )
                    self.ai_left -= 1
                    self.stats["ai"] += 1
                    return {"kind": "image", "path": path, "source": "ai"}
            except Exception as exc:  # noqa: BLE001
                if kind == "image":
                    # Başarısız deneme kotadan düşmez; ama servis çökükse her sahnede dakikalarca beklenmez.
                    self.ai_failures += 1
                    if self.ai_failures >= 3:
                        self.ai_left = 0
                log.warning("Plan görseli alınamadı (%s, '%s'): %s", kind, query[:40], exc)
        return None

    def build_scene(
        self, scene: dict[str, Any], words: list[tuple[float, float, str]], duration: float, index: int
    ) -> tuple[list[Path], list[dict[str, Any]]]:
        """Sahnenin plan kliplerini üret; süreleri kare sayısına yuvarlanmış toplam = sahne süresi."""
        self.scene = index
        planned = plan_scene(scene.get("shots") or [], words, duration, self.target)
        if not planned:
            planned = plan_scene([{"type": "image", "prompt": scene["visual_prompt"]}], words, duration, self.target)

        clips: list[Path] = []
        used_visuals: list[dict[str, Any]] = []
        current: dict[str, Any] | None = None
        elapsed, frames_done = 0.0, 0
        for number, shot in enumerate(planned):
            elapsed += shot["duration"]
            frames = max(1, round(elapsed * self.fps) - frames_done)
            frames_done += frames
            length = frames / self.fps
            stem = f"s{index:02d}-{number:02d}"
            clip = self.workdir / f"{stem}-clip.mp4"
            if shot["type"] == "card":
                card_clip(shot, length, clip, self.width, self.height, self.fps, self.cards)
                self.cards += 1
                self.card_seconds += length
                self.stats["card"] += 1
                clips.append(clip)
                continue

            reframe = int(shot["reframe"])
            if shot.get("filler") and self.pool:
                current = min(self.pool, key=lambda v: self.screen.get(str(v["path"]), 0.0))
                current["uses"] += 1
                reframe = current["uses"]
            elif reframe and current and current["source"] == "stock":
                # Aynı klibin başını tekrar göstermek yerine aynı aramadan başka bir çekim
                another = self._fetch_stock(str(shot.get("query") or "").strip(), stem)
                if another:
                    another["uses"] = 0
                    self.pool.append(another)
                    used_visuals.append(another)
                    current = another
            elif reframe == 0:
                current = self._fetch(shot, stem)
                if current:
                    current["uses"] = 0
                    self.pool.append(current)
                    used_visuals.append(current)
                elif self.pool:
                    previous = self.pool[-1] if len(self.pool) > 1 else None
                    choices = [v for v in self.pool if v is not previous]
                    current = min(choices, key=lambda v: self.screen.get(str(v["path"]), 0.0))
                    current["uses"] += 1
                    reframe = current["uses"]
                    self.stats["reuse"] += 1
            if current:
                key = str(current["path"])
                self.screen[key] = self.screen.get(key, 0.0) + length
            if not current:
                self.card_seconds += length
                text = shot.get("card") or scene.get("text_overlay") or " ".join(scene["narration"].split()[:4])
                card_clip({"card": text}, length, clip, self.width, self.height, self.fps, self.cards)
                self.cards += 1
                clips.append(clip)
                continue

            visual = current
            if current["kind"] == "image":
                framed = compose(current["path"], self.workdir / f"{stem}-kare.jpg", self.width, self.height, reframe)
                visual = {**current, "path": framed}
            assemble.build_scene_clip(visual, length, clip, self.width, self.height, self.fps, self.count)
            self.count += 1
            clips.append(clip)
        return clips, used_visuals
