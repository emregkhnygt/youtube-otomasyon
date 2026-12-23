"""Zamanlanmış iş günde bir kez yükler; yedek saatler ikinci video üretmez (ağ kullanmaz)."""

from __future__ import annotations

import argparse
from datetime import datetime

import pytest

from src import main, state
from src.config import load_config, tz_of

TZ = tz_of(load_config())


class Basladi(Exception):
    """Üretim kontrolü geçti."""


def calistir(monkeypatch, tmp_path, saat, gecmis=(), **kw):
    class Saat(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime.fromisoformat(saat).replace(tzinfo=TZ).astimezone(tz)

    def basla(*_a, **_k):
        raise Basladi

    monkeypatch.setattr(main, "datetime", Saat)
    monkeypatch.setattr(main, "OUTPUT_DIR", tmp_path)
    monkeypatch.setattr(main, "_resolve_mode", basla)
    monkeypatch.setattr(main.state_mod, "load_state", lambda: {"videos": list(gecmis)})
    for name in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
        monkeypatch.setenv(name, "x")
    args = dict(topic=None, type="short", force=False, dry_run=False, content_type=None, series=None, directive=None, publish_at=None)
    try:
        assert main.run(argparse.Namespace(**{**args, **kw})) == 0
        return "atlandı"
    except Basladi:
        return "üretti"


def video(**kw):
    return {"type": "short", "dry_run": False, "video_id": "v1", "publish_at_utc": "2026-12-23T15:30:00.000Z", **kw}


# 2026-12-23 çarşamba
@pytest.mark.parametrize(
    "saat, gecmis, secenek, sonuc",
    [
        ("2026-12-23T03:17", [], {}, "üretti"),
        ("2026-12-23T07:17", [video()], {}, "atlandı"),
        ("2026-12-23T07:17", [video(publish_at_utc="2026-12-23T18:30:00.000Z")], {}, "atlandı"),  # bu geceki gerçek kayıt
        ("2026-12-23T07:17", [video(dry_run=True, video_id=None)], {}, "üretti"),
        ("2026-12-23T07:17", [video(type="long")], {}, "üretti"),
        ("2026-12-23T07:17", [video(publish_at_utc="2026-12-22T15:30:00.000Z")], {}, "üretti"),
        ("2026-12-23T07:17", [video(publish_at_utc=None)], {}, "üretti"),
        ("2026-12-23T07:17", [video()], {"force": True}, "üretti"),  # elle Şimdi Üret
        ("2026-12-23T18:00", [], {}, "atlandı"),  # yayına 30 dakika: yetişmez
        ("2026-12-23T19:00", [], {}, "atlandı"),  # yarının videosunu bugünden üretme
        ("2026-12-23T16:17", [], {"type": "long"}, "üretti"),
        ("2026-12-23T19:00", [], {"type": "long"}, "atlandı"),
        ("2026-12-24T04:17", [], {"type": "long"}, "atlandı"),  # perşembe uzun video yok
    ],
)
def test_zamanlanmis_is(monkeypatch, tmp_path, saat, gecmis, secenek, sonuc):
    assert calistir(monkeypatch, tmp_path, saat, gecmis, **secenek) == sonuc


def test_yukleme_kaydi_tek_basina_yeter():
    st = {"videos": []}
    state.record_upload(st, "short", "v9", "2026-12-23T15:30:00.000Z")
    gun = datetime(2026, 12, 23).date()
    assert state.uploaded_for_day(st, "short", gun, TZ) == "v9"
    assert state.uploaded_for_day(st, "long", gun, TZ) is None


def _yukleme_govdesi(monkeypatch, tmp_path, cfg):
    from src import upload
    gonderilen = {}

    class Istek:
        def next_chunk(self):
            return None, {"id": "v1"}

    class Servis:
        def videos(self):
            return self

        def insert(self, part, body, media_body):
            gonderilen.update(body)
            return Istek()

    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    monkeypatch.setattr(upload, "_service", lambda: Servis())
    script = {"title": "Başlık", "description": "", "scenes": [], "tags": [], "hashtags": []}
    upload.upload_video(video, script, "short", cfg, "2026-12-24T15:30:00.000Z")
    return gonderilen["status"]


def test_onay_bekleyen_video_gizli_kalir_zamanlanmaz(monkeypatch, tmp_path):
    status = _yukleme_govdesi(monkeypatch, tmp_path, {"upload": {"manual_publish": True}})
    assert status["privacyStatus"] == "private" and "publishAt" not in status


def test_onay_kapaliyken_zamanlanir(monkeypatch, tmp_path):
    assert _yukleme_govdesi(monkeypatch, tmp_path, {})["publishAt"] == "2026-12-24T15:30:00.000Z"


def test_depo_ayari_otomatik_yayinlar():
    from src import upload
    from src.config import load_config
    assert not upload.waits_for_approval(load_config())
