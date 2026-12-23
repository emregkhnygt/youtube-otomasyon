"""Plan zamanlaması, bilgi seçimi ve senaryo denetimi (ağ ve LLM kullanmaz)."""

from __future__ import annotations

from src import llm, shots, sources, subtitles, visuals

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
