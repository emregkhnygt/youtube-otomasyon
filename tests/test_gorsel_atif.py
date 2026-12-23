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
    monkeypatch.delenv("PIXABAY_API_KEY", raising=False)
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


def _pixabay(vid, w, h, tags="maden, kazi"):
    return {"id": vid, "tags": tags, "duration": 9, "videos": {"large": {"url": f"http://p/{vid}", "width": w, "height": h}}}


def test_pexels_anahtari_yoksa_pixabay_dikeyi_once_verir(monkeypatch):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setenv("PIXABAY_API_KEY", "gizli")
    yanit = _Yanit()
    yanit.status_code = 200
    yanit.json = lambda: {"hits": [_pixabay(1, 1920, 1080), _pixabay(2, 1080, 1920), _pixabay(3, 640, 360)]}
    monkeypatch.setattr(visuals.requests, "get", lambda url, **k: yanit)
    assert visuals._pexels_videos("maden", 1080, 1920) == []
    assert [k for k, _ in visuals._pixabay_videos("maden", 1080, 1920)] == ["pixabay:2", "pixabay:1"]


def test_pixabay_hatasinda_anahtar_gunluge_yazilmaz(monkeypatch, tmp_path, caplog):
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)
    monkeypatch.setenv("PIXABAY_API_KEY", "gizli-anahtar")

    def hata(url, **k):
        raise visuals.requests.ConnectionError(f"{url}?key={k['params']['key']}")
    monkeypatch.setattr(visuals.requests, "get", hata)
    assert visuals.stock_clip("maden", 1080, 1920, tmp_path / "a.mp4") is None
    assert "Pixabay" in caplog.text and "gizli-anahtar" not in caplog.text


def test_pixabay_konuyla_ilgisiz_videoyu_atar_en_uygunu_one_alir(monkeypatch):
    monkeypatch.setenv("PIXABAY_API_KEY", "gizli")
    yanit = _Yanit()
    yanit.status_code = 200
    yanit.json = lambda: {"hits": [
        _pixabay(1, 1080, 1920, "carpenter, wood, plane"), _pixabay(2, 1080, 1920, "factory, smoke"),
        _pixabay(3, 1920, 1080, "watches, factory, gears"), _pixabay(4, 1080, 1920, "watch, factory")]}
    sorulan = {}

    def get(url, **k):
        sorulan.update(k["params"])
        return yanit
    monkeypatch.setattr(visuals.requests, "get", get)
    assert [k for k, _ in visuals._pixabay_videos("watch factory 1983", 1080, 1920)] == ["pixabay:4", "pixabay:3"]
    assert sorulan["q"] == "watch factory"


def test_uzun_sahnede_ayni_klip_yerine_yeni_cekim_gelir(monkeypatch, tmp_path):
    from src import shots
    monkeypatch.setattr(visuals, "stock_clip", lambda q, w, h, out, used=None: out)
    secilen = []
    monkeypatch.setattr(shots.assemble, "build_scene_clip", lambda v, *a, **k: secilen.append(v["path"]))
    builder = shots.ShotBuilder({}, "short", 1080, 1920, 30, tmp_path)
    builder.build_scene({"narration": "a b", "visual_prompt": "x", "shots": [{"type": "image", "query": "watch"}]}, [], 9.0, 0)
    assert len(secilen) >= 3 and len(set(secilen)) == len(secilen)
