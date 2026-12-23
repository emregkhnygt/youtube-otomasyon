"""Plan zamanlaması, bilgi seçimi ve senaryo denetimi (ağ ve LLM kullanmaz)."""

from __future__ import annotations

from datetime import datetime, timezone

from src import llm, main, shots, sources, subtitles, visuals

WORDS = [(0.0, 0.4, "1933'te"), (0.4, 0.9, "Amerika'da"), (0.9, 1.5, "altın"), (1.5, 2.1, "saklamak"),
         (2.1, 2.6, "suçtu."), (3.0, 3.5, "Ceza"), (3.5, 4.0, "10.000"), (4.0, 4.6, "dolardı.")]


def test_plan_soylenen_sozcukte_girer_ve_sure_korunur():
    plan = shots.plan_scene(
        [{"type": "photo", "cue": "1933'te"}, {"type": "card", "cue": "10.000 dolardı", "card": "10.000 $"}],
        WORDS, 6.0, 2.8,
    )
    assert abs(sum(p["duration"] for p in plan) - 6.0) < 1e-6
    before_card = sum(p["duration"] for p in plan if p["type"] != "card")
    assert abs(before_card - 3.42) < 0.01
    assert all(p["duration"] >= shots.MIN_SHOT for p in plan)


def test_uzun_plan_yakin_kadrajla_bolunur():
    plan = shots.plan_scene([{"type": "image", "cue": ""}], WORDS, 9.0, 3.0)
    assert [p["reframe"] for p in plan] == [0, 1, 2]


def test_yil_sayilmaz_miktar_sayilir():
    assert shots._card_parts("1933")[1] is None
    assert shots._card_parts("36.521 TL") == ("", 36521, " TL")
    assert shots._card_parts("%41") == ("%", 41, "")
    assert shots._card_parts("YASAK")[1] is None


def test_altyazi_okunan_sozcugu_vurgular():
    events = subtitles._karaoke(WORDS, 3)
    assert len(events) == len(WORDS)
    assert events[0][2].count(subtitles.ACCENT) == 1
    assert "Ceza" not in events[4][2]  # cümleler aynı öbeğe karışmaz


def test_somut_cumleler_secilir():
    text = "Altın bir elementtir ve çok sevilir, herkes tarafından bilinir.\nABD Başkanı 1933'te altın saklamayı yasakladı ve 500 ton altın topladı.\n== Kaynakça ==\nAltın üzerine 1999 tarihli bir kitap, sayfa 12, yayınevi bilinmiyor."
    assert sources.pick_facts(text, "Altın neden yasaklandı?") == [
        "ABD Başkanı 1933'te altın saklamayı yasakladı ve 500 ton altın topladı."
    ]


def _script(text, card=""):
    shot = {"type": "photo", "cue": "", "query": "gold", "prompt": "", "card": "", "card_sub": ""}
    return {"scenes": [{"narration": text, "shots": [shot, {**shot, "type": "card", "card": card}]}]}


def test_kaynakta_olmayan_sayi_yakalanir():
    research = [{"title": "Altın", "extract": "", "facts": ["In 1933 the fine was $10,000."]}]
    assert llm.unsupported_numbers(_script("1933'te ceza 10.000 dolardı.", "10.000"), research) == []
    assert llm.unsupported_numbers(_script("1934'te ceza 10.000 dolardı.", "%77"), research) == ["1934", "77"]


def test_dolgu_ve_soru_kancasi_yakalanir():
    issues = " ".join(llm.quality_issues(_script("Hiç düşündün mü?"), "short", "fiction", []))
    assert "soru" in issues and "hiç düşündün mü" in issues


def test_kaynaksiz_sayi_videodan_cikar():
    research = [{"title": "Altın", "extract": "", "facts": ["In 1933 the fine was $10,000."]}]
    script = _script("1933'te evinde altın saklamak bir suçtu. Tam 67 kişi hapse girdi.", "67")
    assert llm.drop_unsupported(script, research) == []
    assert script["scenes"][0]["narration"] == "1933'te evinde altın saklamak bir suçtu."
    assert [s["type"] for s in script["scenes"][0]["shots"]] == ["photo"]


def test_fotograf_aranan_nesneyi_gostermeli():
    assert not visuals.photo_matches("New York 1933", "Photo-enhanced version USS Macon (ZRS-5)", "new york 1933 airship")
    assert visuals.photo_matches("gold vault", "Kennett, California. Old bank vault", "gold mining town")
    assert visuals.photo_matches("gold bars", "Gold bar", "bullion bars")
    assert not visuals.photo_matches("1933", "Chicago 1933", "")


def test_haber_dili_yakalanir():
    issues = " ".join(llm.quality_issues(_script("Küresel çarklar kilitlendi, üretim felç oldu."), "short", "fiction", []))
    assert "plaza dili" in issues


def _builder(monkeypatch, tmp_path, scenes, ai, fetch=None):
    cfg = {"visuals": {"max_ai_images": {"long": ai}, "shot_seconds": {"long": 5}, "photos_enabled": False, "pexels_enabled": False}}
    monkeypatch.setattr(shots.visuals, "ai_image", lambda *a, **k: None)
    monkeypatch.setattr(shots, "compose", lambda src, out, *a: out)
    monkeypatch.setattr(shots, "card_clip", lambda *a: None)
    monkeypatch.setattr(shots.assemble, "build_scene_clip", lambda *a: None)
    return shots.ShotBuilder(cfg, "long", 192, 108, 30, tmp_path, scenes)


def test_ai_kotasi_videoya_yayilir_ve_gorseller_doner(monkeypatch, tmp_path):
    builder = _builder(monkeypatch, tmp_path, scenes=9, ai=14)
    scene = {"narration": "a b c d", "shots": [{"type": "image", "cue": "", "query": "", "prompt": "x"}] * 5}
    son = 0
    for index in range(9):
        _clips, yeni = builder.build_scene(scene, [], 40.0, index)
        son = len(yeni)
    assert son >= 1  # son sahnede de yeni görsel var
    assert builder.stats["ai"] == 14
    assert builder.top_share() < 0.12  # eskiden tek görsel videonun yarısından fazlasını kaplıyordu


def test_basarisiz_ai_kotadan_dusmez(monkeypatch, tmp_path):
    builder = _builder(monkeypatch, tmp_path, scenes=1, ai=4)
    cevaplar = [RuntimeError("503"), None, None]

    def ai(*_a, **_k):
        sonuc = cevaplar.pop(0)
        if sonuc:
            raise sonuc

    monkeypatch.setattr(shots.visuals, "ai_image", ai)
    builder.build_scene({"narration": "a b", "shots": [{"type": "image", "cue": "", "query": "", "prompt": "x"}] * 3}, [], 12.0, 0)
    assert builder.stats["ai"] == 2 and builder.ai_left == 2


def test_soylenmeyen_rakamin_karti_kalkar():
    script = _script("Altın saklamak 1933'te suçtu.", "%40")
    llm.sync_cards(script)
    assert [s["type"] for s in script["scenes"][0]["shots"]] == ["photo"]


def test_son_denemede_tekrar_etmeyen_kuyruk_konusu(monkeypatch):
    now = datetime.now(timezone.utc).isoformat()
    st = {"used_topics": [], "videos": [{"topic": "Altın neden değerli?", "created_at": now}]}
    monkeypatch.setattr(main, "_pick_topic", lambda *a: ("Altın nereye gidiyor?", "trend", {}))
    monkeypatch.setattr(main, "_research", lambda *a: [{}, {}])
    monkeypatch.setattr(main.state_mod, "load_topic_queue", lambda: ["Altın nasıl çıkarılır?", "Yıldırım neden zikzak çizer?"])
    assert main._pick_sourced_topic(None, st, {"content": {"min_sources": 2}}, "short")[0] == "Yıldırım neden zikzak çizer?"


def test_tek_gorselli_video_yakalanir(monkeypatch, tmp_path):
    builder = _builder(monkeypatch, tmp_path, scenes=3, ai=1)
    for index in range(3):
        builder.build_scene({"narration": "a b", "shots": [{"type": "image", "cue": "", "query": "", "prompt": "x"}] * 2}, [], 10.0, index)
    assert builder.top_share() == 1.0


def test_uzun_kart_donuk_kalmaz():
    plan = shots.plan_scene([{"type": "image", "cue": ""}, {"type": "card", "cue": "suçtu", "card": "1933"}], WORDS, 12.0, 2.8)
    kart = [p for p in plan if p["type"] == "card"]
    assert len(kart) == 1 and kart[0]["duration"] <= 2.8
    assert abs(sum(p["duration"] for p in plan) - 12.0) < 1e-6
    assert plan[-1].get("filler")


def test_ayni_konu_14_gun_tekrarlanmaz():
    now = datetime(2026, 12, 24, tzinfo=timezone.utc)
    st = {"videos": [{"topic": "Gram altın fiyatı yükselirken insanlar neden altına hücum ediyor?", "created_at": "2026-12-23T02:27:48+00:00"},
                     {"topic": "Van depremleri neden sık oluyor?", "created_at": "2026-12-01T00:00:00+00:00"}]}
    assert main._repeated_subject("Devletler kriz anında halkın elindeki altını neden toplar?", st, now)
    assert main._repeated_subject("Denizin altında internet kablosu nasıl duruyor?", st, now) is None
    assert main._repeated_subject("Depremde binalar neden çöker?", st, now) is None  # 14 günden eski


def _senaryo(*metinler):
    return {"scenes": [{"narration": m, "shots": []} for m in metinler]}


def test_kart_alt_yazisindaki_kaynaksiz_sayi_yakalanir():
    script = _senaryo("Bu cümlede hiç rakam geçmiyor ama kart öyle demiyor.")
    script["scenes"][0]["shots"] = [{"type": "card", "card": "Altın", "card_sub": "4500 ton"}]
    assert llm.unsupported_numbers(script, [{"title": "Altın", "extract": "", "facts": []}]) == ["4500"]


def test_bilgi_denetimi_duzeltir_cikarir_ve_kalani_bildirir(monkeypatch):
    research = [{"title": "Ses", "extract": "Ses havada 340 m/s, 8000 yazan bir satır", "facts": []}]
    script = _senaryo(
        "Ses havada saniyede 340 metre yol alır. Çelikte ses 8000 metreye fırlar.",
        "Uzayda hava olmadığı için ses yayılmaz ve duyulmaz. Ay peynirden yapılmıştır.",
        "Dünya düzdür.",
    )
    monkeypatch.setattr(llm, "_generate_json", lambda *a, **k: {"errors": [
        {"sentence": "Çelikte ses 8000 metreye fırlar.", "reason": "", "corrected": "Çelikte ses çok daha hızlı gider."},
        {"sentence": "Ay peynirden yapılmıştır.", "reason": "", "corrected": "Ay 4500 milyon yaşındadır."},
        {"sentence": "Dünya düzdür.", "reason": "", "corrected": ""},
        {"sentence": "Metinde olmayan cümle.", "reason": "", "corrected": "x"},
    ]})
    assert llm.check_facts(script, {}, research) == ["Dünya düzdür."]
    assert script["scenes"][0]["narration"] == "Ses havada saniyede 340 metre yol alır. Çelikte ses çok daha hızlı gider."
    assert script["scenes"][1]["narration"] == "Uzayda hava olmadığı için ses yayılmaz ve duyulmaz."


def test_bilgi_denetimi_calismazsa_yukleme_engellenir(monkeypatch):
    def hata(*a, **k):
        raise RuntimeError("503")
    monkeypatch.setattr(llm, "_generate_json", hata)
    assert llm.check_facts(_senaryo("Bir cümle."), {}, []) == ["bilgi denetimi yapılamadı"]


def test_artik_soylenmeyen_kanit_aciklamadan_cikar():
    script = _senaryo("Altın saklamak 1933 yılında Amerika'da suç sayıldı.")
    script["evidence"] = [
        {"claim": "1933'te Amerika'da altın saklamak suçtu", "proof": "a"},
        {"claim": "Altın rezervi 8133 ton", "proof": "b"},
    ]
    llm.refresh_evidence(script, [], "short")
    assert [e["proof"] for e in script["evidence"]] == ["a"]


def test_bilgi_denetimi_yanlis_karti_kaldirir(monkeypatch):
    script = _senaryo("Bu sahnede kart yanlış ama anlatım doğru kalıyor.")
    script["scenes"][0]["shots"] = [
        {"type": "card", "card": "İlk maden", "card_sub": "Çin'de bulundu"}, {"type": "image", "query": "mine"}]
    seen = []

    def denet(prompt, *a, **k):
        seen.append(prompt)
        return {"errors": [{"sentence": "İlk maden — Çin'de bulundu", "reason": "", "corrected": ""}]}
    monkeypatch.setattr(llm, "_generate_json", denet)
    assert llm.check_facts(script, {}, []) == []
    assert "İlk maden — Çin'de bulundu" in seen[0]
    assert [s["type"] for s in script["scenes"][0]["shots"]] == ["image"]


def test_kaynaksiz_11_yuzunden_2011_cumlesi_silinmez():
    script = _senaryo("Olay 2011 yılında büyük bir şehirde yaşandı. Tam 11 bin kişi bunu izledi.")
    llm.drop_unsupported(script, [{"title": "Olay", "extract": "2011", "facts": []}])
    assert script["scenes"][0]["narration"] == "Olay 2011 yılında büyük bir şehirde yaşandı."


def test_uzun_videoda_rakam_yigini_isaretlenir():
    dolu = _senaryo("1857 yılında 275 ton, 1860 yılında 15 milyon litre, 1891 yılında 40 dolar oldu.", "Sakin bir sahne.")
    assert "Rakam yığını" in " ".join(llm.quality_issues(dolu, "long", "fiction", []))
    assert "Rakam yığını" not in " ".join(llm.quality_issues(dolu, "short", "fiction", []))
    sade = _senaryo("1857 yılında bir adam toprağı kazdı.", "Sonra her şey değişti.")
    assert "Rakam yığını" not in " ".join(llm.quality_issues(sade, "long", "fiction", []))


def test_uzun_senaryo_hikaye_omurgasiyla_yazilir(monkeypatch):
    from src.config import load_config
    research = [{"title": "Altın", "url": "https://tr.wikipedia.org/wiki/Alt%C4%B1n", "facts": ["1933'te yasaklandı."]}]
    plan = {"question": "Neden yasaklandı?", "thread": "bir kuyumcu", "opening": "kapı çalar", "answer": "para bitti",
            "beats": [{"event": f"olay {i}", "because": "önceki", "fact": ""} for i in range(5)]}
    monkeypatch.setattr(llm, "_generate_json", lambda *a, **k: plan)
    prompt = llm._long_prompt("Altın", load_config(), research=research)
    assert "HİKÂYE OMURGASI" in prompt and "bir kuyumcu" in prompt and "TEK HİKÂYE" in prompt

    def hata(*a, **k):
        raise RuntimeError("503")
    monkeypatch.setattr(llm, "_generate_json", hata)
    assert "HİKÂYE OMURGASI" not in llm._long_prompt("Altın", load_config(), research=research)


def test_hazir_senaryo_okunur_eksik_foto_bastan_soylenir(tmp_path):
    import json
    import pytest
    from src import main as m
    dosya = tmp_path / "s.json"
    veri = {"title": "T", "scenes": [{"narration": "Bir cümle.", "shots": [{"type": "photo", "file": "a.jpg"}]}]}
    dosya.write_text(json.dumps(veri), encoding="utf-8")
    with pytest.raises(ValueError, match="a.jpg"):
        m._load_script(str(dosya), "long")
    (tmp_path / "a.jpg").write_bytes(b"x")
    script = m._load_script(str(dosya), "long")
    assert script["scenes"][0]["shots"][0]["file"] == str(tmp_path / "a.jpg") and script["kind"] == "long"
