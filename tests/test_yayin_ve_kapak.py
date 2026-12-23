"""Yayın saatinin UTC'ye çevrilmesi ve marka kapağı (ağ kullanmaz)."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from PIL import Image

from src import thumbnail
from src.config import load_config, next_publish_time, tz_of


@pytest.mark.parametrize("kind", ["short", "long"])
def test_yayin_saati_utc(kind):
    cfg = load_config()
    now = datetime(2026, 12, 23, 5, 0, tzinfo=tz_of(cfg))
    utc = next_publish_time(cfg, kind, now).astimezone(timezone.utc)
    assert utc.strftime("%H:%M") == {"short": "15:30", "long": "17:00"}[kind]


def test_main_z_eklemeden_once_utcye_cevirir():
    source = Path("src/main.py").read_text(encoding="utf-8")
    assert re.search(r"publish_utc = next_publish_time\(.*\)\.astimezone\(timezone\.utc\)", source)


@pytest.mark.parametrize("title", ["Kısa", "Gram Altın Yükselirken İnsanlar Neden Fiziksel Altına Koşuyor?", "Çok uzun başlık " * 7])
@pytest.mark.parametrize("photo", [True, False])
def test_kapak(tmp_path, title, photo):
    bg = tmp_path / "bg.png"
    Image.new("RGB", (720, 1280), (20, 20, 30)).save(bg)
    out = thumbnail.make_thumbnail(title.strip(), bg if photo else None, tmp_path / "t.jpg")
    img = Image.open(out)
    assert img.size == (1280, 720)
    if photo:
        assert max(img.getpixel((1100, 360))) > 30  # karanlık görsel aydınlatılır
