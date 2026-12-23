"""Stok video tekrarı ve fotoğraf atıfları."""

from __future__ import annotations

from src import upload, visuals


class _Yanit:
    def __init__(self, videos=None):
        self.videos = videos

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        pass

    def json(self):
        return {"videos": self.videos}

    def iter_content(self, chunk_size):
        yield b"x" * 200_000


def test_ayni_stok_video_ikinci_kez_secilmez(monkeypatch, tmp_path):
    videos = [{"id": i, "duration": 9, "video_files": [{"height": 1080, "link": f"http://v/{i}"}]} for i in (1, 2)]
    monkeypatch.setenv("PEXELS_API_KEY", "x")
    monkeypatch.setattr(visuals.requests, "get", lambda url, **k: _Yanit(videos))
    used: set[str] = set()
    paths = [visuals.stock_clip("maden", 1080, 1920, tmp_path / f"{i}.mp4", used) for i in range(3)]
    assert paths[0] and paths[1] and paths[2] is None
    assert used == {"pexels:1", "pexels:2"}


def test_uzun_aciklamada_fotograf_atiflari_kesilmez():
    credits = [f"Fotoğraf {i} — Yazar {i} (CC BY 4.0) https://ornek.org/{i}" for i in range(12)]
    script = {"title": "Başlık", "description": "uzun metin " * 900, "photo_credits": credits,
              "hashtags": ["#bilim"], "scenes": [], "tags": []}
    text = upload.build_description(script, "long", {})
    assert len(text) <= 4900 and all(c in text for c in credits)
