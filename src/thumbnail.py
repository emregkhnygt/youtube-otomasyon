"""Video kapağı (thumbnail) üretimi — 1280x720, PIL ile, ücretsiz."""

from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

from .config import ASSETS_DIR
from .fonts import find_font

log = logging.getLogger(__name__)


def _cover(image: Image.Image, width: int, height: int) -> Image.Image:
    """Görseli kırpmadan kutuya kapla."""
    src_w, src_h = image.size
    scale = max(width / src_w, height / src_h)
    new_size = (int(src_w * scale + 0.5), int(src_h * scale + 0.5))
    resized = image.resize(new_size, Image.LANCZOS)
    left = (resized.width - width) // 2
    top = (resized.height - height) // 2
    return resized.crop((left, top, left + width, top + height))


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


BRAND_GREEN = (14, 94, 84)
BRAND_CREAM = (255, 244, 222)
BRAND_ORANGE = (255, 181, 46)
BRAND_INK = (16, 35, 31)
BRAND_FONT = ASSETS_DIR / "brand" / "baslik.ttf"


def _title_font_path() -> str:
    return str(BRAND_FONT if BRAND_FONT.exists() else find_font(bold=True))


def _draw_eyes(img: Image.Image, cx: int, cy: int, scale: float) -> None:
    """Kanal maskotu: bir kaşı kalkık, yana bakan gözler (4x çizilip küçültülür)."""
    k = 4 * scale
    w, h = int(560 * k), int(440 * k)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    def point(x: float, y: float) -> tuple[float, float]:
        return w / 2 + x * k, h / 2 + (y + 30) * k

    def dot(x: float, y: float, r: float, fill: tuple[int, int, int]) -> None:
        px, py = point(x, y)
        draw.ellipse([px - r * k, py - r * k, px + r * k, py + r * k], fill=fill)

    for x in (-118, 118):
        dot(x, 40, 98, BRAND_CREAM)
        dot(x + 36, 18, 46, BRAND_INK)
        dot(x + 52, 2, 14, BRAND_CREAM)
    for step in range(121):
        t = step / 120
        dot(-208 + 172 * t, -92 + 16 * t, 22, BRAND_ORANGE)
        x = (1 - t) ** 2 * 34 + 2 * (1 - t) * t * 120 + t * t * 212
        y = (1 - t) ** 2 * -132 + 2 * (1 - t) * t * -226 + t * t * -146
        dot(x, y, 22, BRAND_ORANGE)

    layer = layer.resize((w // 4, h // 4), Image.LANCZOS)
    img.paste(layer, (cx - layer.width // 2, cy - layer.height // 2), layer)


def make_thumbnail(
    title: str,
    background: Path | None,
    out_path: Path,
    width: int = 1280,
    height: int = 720,
    blur: float = 0.0,
) -> Path:
    """Solda marka renginde başlık, sağda karartılmamış görsel olan kapağı üret.

    blur > 0 ise görsel bulanıklaştırılır (ör. görsel bir yazı kartıysa
    üzerindeki büyük metin başlıkla yarışmasın diye).
    """
    img = Image.new("RGB", (width, height), BRAND_GREEN)
    panel = int(width * 0.60)
    has_photo = False
    if background and background.exists():
        try:
            photo = _cover(Image.open(background).convert("RGB"), width - panel, height)
            if blur and blur > 0:
                photo = photo.filter(ImageFilter.GaussianBlur(radius=float(blur)))
            # Karanlık AI görselleri küçük boyda kaybolmasın
            mean = ImageStat.Stat(photo.convert("L")).mean[0]
            if mean < 105:
                photo = ImageEnhance.Brightness(photo).enhance(min(1.7, 105 / max(mean, 1)))
            img.paste(photo, (panel, 0))
            has_photo = True
        except Exception as exc:  # noqa: BLE001
            log.warning("Kapak arka planı açılamadı: %s", exc)

    draw = ImageDraw.Draw(img)
    margin = 64
    max_width = (panel if has_photo else width) - 2 * margin
    top, bottom = 230, height - 56
    font_path = _title_font_path()

    for size in range(112, 35, -4):
        font = ImageFont.truetype(font_path, size)
        lines = _wrap(draw, title, font, max_width)
        line_height = int(size * 1.08)
        widest = max((draw.textlength(line, font=font) for line in lines), default=0)
        if widest <= max_width and line_height * len(lines) <= bottom - top:
            break

    _draw_eyes(img, margin + 118, 128, 0.5)
    y = top + (bottom - top - line_height * len(lines)) // 2
    for line in lines:
        draw.text((margin, y), line, font=font, fill=BRAND_CREAM)
        y += line_height

    img.save(out_path, "JPEG", quality=90)
    log.info("Kapak üretildi: %s", out_path.name)
    return out_path
