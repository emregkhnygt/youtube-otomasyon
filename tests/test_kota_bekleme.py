"""Kota dolunca günlük Shorts atlanmaz: iş kotanın yenilenmesini bekler, yeniden dener."""

from argparse import Namespace
from datetime import datetime, timedelta

import pytest

from src import llm, main
from src.config import load_config, tz_of

CFG = load_config()
TZ = tz_of(CFG)


@pytest.fixture
def saat(monkeypatch):
    """Sahte saat: time.sleep beklemeden ileri sarar."""
    durum = {"now": None, "uyku": []}

    class Saat(datetime):
        @classmethod
        def now(cls, tz=None):
            return durum["now"].astimezone(tz)

    def uyu(saniye):
        durum["uyku"].append(round(saniye / 60))
        durum["now"] += timedelta(seconds=saniye)

    monkeypatch.setattr(main, "datetime", Saat)
    monkeypatch.setattr(main.time, "sleep", uyu)
    return durum


def calistir(monkeypatch, saat, baslangic, hatalar, force=False, dry_run=False):
    saat["now"] = datetime.fromisoformat(baslangic).replace(tzinfo=TZ)
    sira = iter(hatalar)

    def uret(*_a, **_k):
        hata = next(sira, None)
        if hata:
            raise hata
        return {"title": "tamam"}

    monkeypatch.setattr(llm, "generate_script", uret)
    return main._write_script(Namespace(force=force, dry_run=dry_run), CFG, "short", "konu")


def kota(n=1):
    return [llm.GucluModelYok("kota")] * n


def test_27_ve_29_aralik_kotayi_bekleyip_uretir(monkeypatch, saat):
    assert calistir(monkeypatch, saat, "2026-12-27T09:09", kota()) == {"title": "tamam"}
    assert saat["uyku"] == [113] and saat["now"].strftime("%H:%M") == "11:02"


def test_kota_acildiktan_sonra_da_birkac_kez_dener(monkeypatch, saat):
    assert calistir(monkeypatch, saat, "2026-12-29T10:10", kota(3))
    assert saat["uyku"] == [52, 10, 10]


def test_yayina_yetismeyecekse_hata_verir(monkeypatch, saat):
    with pytest.raises(llm.GucluModelYok):
        calistir(monkeypatch, saat, "2026-12-29T10:10", kota(50))
    assert saat["now"].strftime("%H:%M") <= "11:45"


def test_cok_erken_baslayan_is_yedek_saate_birakir(monkeypatch, saat):
    assert calistir(monkeypatch, saat, "2026-12-27T03:20", kota()) is None
    assert saat["uyku"] == []


@pytest.mark.parametrize("ayar", [{"force": True}, {"dry_run": True}])
def test_elle_baslatilan_is_beklemez(monkeypatch, saat, ayar):
    with pytest.raises(llm.GucluModelYok):
        calistir(monkeypatch, saat, "2026-12-27T09:09", kota(), **ayar)
    assert saat["uyku"] == []


def test_kalici_hatada_beklenmez(monkeypatch, saat):
    with pytest.raises(llm.GucluModelYok):
        calistir(monkeypatch, saat, "2026-12-27T09:09", [llm.GucluModelYok("anahtar", gecici=False)])
    assert saat["uyku"] == []
