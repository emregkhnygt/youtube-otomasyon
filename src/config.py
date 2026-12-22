"""Yapılandırma ve ortam değişkeni yardımcıları."""

from __future__ import annotations

import logging
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "state"
ASSETS_DIR = ROOT / "assets"
OUTPUT_DIR = ROOT / "output"

DAY_MAP = {
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
    "sun": 6,
}


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)-10s | %(message)s",
        datefmt="%H:%M:%S",
        stream=sys.stdout,
    )


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    cfg_path = Path(path) if path else ROOT / "config.yaml"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Ayar dosyası bulunamadı: {cfg_path}")
    with cfg_path.open("r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh) or {}
    return cfg


def env(name: str, default: str | None = None, required: bool = False) -> str | None:
    """Ortam değişkeni oku; required ise yokluğunda hata ver."""
    value = os.environ.get(name, default)
    if required and not value:
        raise RuntimeError(
            f"Zorunlu ortam değişkeni eksik: {name}. "
            "GitHub reposunda Settings > Secrets and variables > Actions bölümüne ekle."
        )
    return value


def tz_of(cfg: dict[str, Any]) -> ZoneInfo:
    return ZoneInfo(cfg.get("schedule", {}).get("timezone", "Europe/Istanbul"))


def parse_hhmm(value: str) -> tuple[int, int]:
    hour, _, minute = value.partition(":")
    return int(hour), int(minute or 0)


def next_publish_time(cfg: dict[str, Any], kind: str, now: datetime | None = None) -> datetime:
    """Bugün için hedeflenen yayın anını döndürür; geçmişteyse yarına kaydırır.

    Dönüş değeri kanal saat diliminde, saniye/mikrosaniye sıfırlanmış bir datetime.
    """
    tz = tz_of(cfg)
    now = now or datetime.now(tz)
    block = cfg["schedule"]["shorts" if kind == "short" else "long"]
    hour, minute = parse_hhmm(block["publish_at"])

    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    # Yayın anına en az 15 dakika kaldıysa bugün, aksi halde yarın.
    if target - now < timedelta(minutes=15):
        target += timedelta(days=1)
    return target


def is_publish_day(cfg: dict[str, Any], kind: str, now: datetime | None = None) -> bool:
    """Bugün bu içerik türü için yayın günü mü?"""
    tz = tz_of(cfg)
    now = now or datetime.now(tz)
    block = cfg["schedule"]["shorts" if kind == "short" else "long"]
    days = block.get("days") or list(DAY_MAP)
    allowed = {DAY_MAP[d.lower()] for d in days if d.lower() in DAY_MAP}
    return now.weekday() in allowed
