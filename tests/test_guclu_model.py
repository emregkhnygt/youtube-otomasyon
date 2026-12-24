"""Güçlü model yoksa zayıf modelle yazılmış video yüklenmez (ağ kullanmaz)."""

from __future__ import annotations

from datetime import datetime

import pytest

from src import llm, main
from src.config import load_config, tz_of

CFG = load_config()


@pytest.fixture
def denenen(monkeypatch):
    modeller: list[str] = []

    def post(url, **_k):
        modeller.append(url.split("/models/")[1].split(":")[0])
        if modeller[-1] in llm.GEMINI_WRITER_MODELS:
            raise RuntimeError("HTTP 429")
        return {"candidates": [{"content": {"parts": [{"text": "{}"}]}}]}

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    monkeypatch.setattr(llm, "_post_with_retry", post)
    return modeller


def ayar(zorunlu: bool) -> dict:
    return {**CFG, "content": {**CFG["content"], "require_strong_writer": zorunlu}}


def test_kota_doluysa_zayif_modele_dusulmez(denenen):
    with pytest.raises(llm.GucluModelYok):
        llm._generate_json("x", ayar(True), {}, writer=True)
    assert denenen == llm.GEMINI_WRITER_MODELS


def test_kural_kapaliyken_ve_yardimci_islerde_yedek_model_calisir(denenen):
    assert llm._generate_json("x", ayar(False), {}, writer=True) == {}
    assert llm._generate_json("x", ayar(True), {}) == {}


def test_bilgi_denetimi_zayif_modelle_gecilmez(denenen):
    with pytest.raises(llm.GucluModelYok):
        llm.check_facts({"scenes": [{"narration": "Bir cümle.", "shots": []}]}, ayar(True), None)


@pytest.mark.parametrize("saat,beklenen", [("2026-12-24T09:02", True), ("2026-12-24T11:20", False), ("2026-07-10T09:02", True)])
def test_kota_yayina_yetisir_mi(saat, beklenen):
    now = datetime.fromisoformat(saat).replace(tzinfo=tz_of(CFG))
    assert main._quota_returns_in_time("short", CFG, now) is beklenen


def test_kanal_ayarinda_kural_acik():
    assert CFG["content"]["require_strong_writer"] is True


def test_gemini_anahtari_yoksa_openrouter_yazmaz(denenen, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    with pytest.raises(llm.GucluModelYok) as hata:
        llm._generate_json("x", ayar(True), {}, writer=True)
    assert hata.value.gecici is False and denenen == []


def test_uzunluk_ayarinda_kota_biterse_taslak_kullanilmaz(denenen):
    taslak = {"title": "x", "scenes": [{"narration": "Çok kısa bir taslak.", "shots": []}]}
    with pytest.raises(llm.GucluModelYok):
        llm._enforce_narration_length(taslak, "short", ayar(True), "fiction", None)


@pytest.mark.parametrize("kodlar,gecici", [([403] * 4, False), ([429] * 4, True), ([404, 404, 429, 404], True)])
def test_bozuk_anahtar_kota_sanilmaz(monkeypatch, kodlar, gecici):
    sira = iter(kodlar)

    class Yanit:
        text = "hata"

        def __init__(self, kod):
            self.status_code = kod

    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setattr(llm.time, "sleep", lambda _s: None)
    durum = {}

    def post(url, **_k):
        if url not in durum:
            durum[url] = next(sira)
        return Yanit(durum[url])

    monkeypatch.setattr(llm.requests, "post", post)
    with pytest.raises(llm.GucluModelYok) as hata:
        llm._generate_json("x", ayar(True), {}, writer=True)
    assert hata.value.gecici is gecici
