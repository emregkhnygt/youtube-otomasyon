"""Gemini anlatıcısı: gruplama, hizalama ve sahnelere bölme (ağ ve model kullanmaz)."""

from __future__ import annotations

from src import gemini_tts as g


def test_sahneler_istek_sinirina_gore_gruplanir():
    texts = ["a " * 80, "b " * 80, "c " * 80, "d " * 20]
    assert g.group_scenes(texts, 190) == [[0, 1], [2, 3]]


def test_yanlis_duyulan_sozcuk_arada_zaman_alir():
    metin = "1933'te evinde altın saklamak suçtu.".split()
    duyulan = [(0.0, 0.5, "1933'te"), (0.6, 1.0, "evin"), (1.1, 1.5, "altın"), (1.5, 2.0, "saklamak"), (2.0, 2.5, "suçtu")]
    words, score = g.align(metin, duyulan, 3.0)
    assert [w[2] for w in words] == metin
    assert 0.5 <= words[1][0] <= words[1][1] <= 1.1
    assert score == 0.8
    assert all(a[1] <= b[0] + 1e-9 for a, b in zip(words, words[1:]))


def test_yonergeyi_okuyan_kayit_elenir():
    metin = "altın saklamak suçtu".split()
    duyulan = [(i * 0.5, i * 0.5 + 0.4, w) for i, w in enumerate("sen sevilen bir anlatıcısın altın saklamak suçtu".split())]
    assert g.align(metin, duyulan, 5.0)[1] < g.MIN_MATCH
    assert g.align(metin, [], 5.0) == ([], 0.0)


def test_sahne_kesimi_sessizligin_ortasinda():
    words = [(0.0, 1.0, "a"), (1.0, 2.0, "b"), (3.0, 4.0, "c")]
    assert g.scene_cuts([2, 1], words, 5.0) == [(0.0, 2.5), (2.5, 5.0)]
