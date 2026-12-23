"""Bitmiş videoda alakasız görüntüleri, sesi yeniden üretmeden değiştirir.

python -m atolye.parca_degistir video.mp4 parcalar.json cikti.mp4
parcalar.json: [{"bas": kare, "son": kare, "foto": "x.jpg", "hareket": 0-4, "etiket": "Kaynak: NASA",
                 "altyazi": [[saniye, saniye, "en çok 7 kelime"], ...]}]   (saniyeler parçanın başına göre)
Kesim karesi: ffmpeg -vf "select='gt(scene,0.2)',showinfo" ile bulunan saniye x 30.
"""
import json, subprocess, sys, tempfile
from pathlib import Path
from src import assemble, subtitles
from src.config import load_config

W, H, FPS = 1920, 1080, 30


def main(video: str, liste: str, cikti: str) -> None:
    parcalar = sorted(json.loads(Path(liste).read_text(encoding="utf-8")), key=lambda p: p["bas"])
    toplam = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames",
                                 "-of", "csv=p=0", video], capture_output=True, text=True, check=True).stdout.strip().strip(","))
    is_yeri = Path(tempfile.mkdtemp())
    girdiler, filtre, etiketler, sira = [], [], [], []
    imlec = 0
    for n, p in enumerate(parcalar):
        assert imlec <= p["bas"] < p["son"] <= toplam, f"{n}. parça sırası hatalı"
        sure = (p["son"] - p["bas"]) / FPS
        klip = is_yeri / f"k{n}.mp4"
        assemble.build_scene_clip({"kind": "image", "path": p["foto"]}, sure, klip, W, H, FPS, int(p.get("hareket", 0)))
        sozler = []
        for bas, son, metin in p["altyazi"]:
            kel = metin.split()
            assert len(kel) <= 7 and son - bas >= 0.35, f"altyazı 7 kelimeden uzun ya da çok kısa: {metin}"
            adim = (son - bas) / len(kel)
            sozler.append([(bas + adim * i, bas + adim * (i + 1), k) for i, k in enumerate(kel)])
        ass = subtitles.build_ass(sozler, [0.0] * len(sozler), load_config(), "long", W, H, is_yeri / f"k{n}.ass",
                                  scene_notes=[p.get("etiket", "")] + [""] * (len(sozler) - 1), scene_ends=[sure] * len(sozler))
        yazili = is_yeri / f"y{n}.mp4"
        vf = f"ass={assemble._filter_path(ass)}:fontsdir={assemble._filter_path(assemble.ASSETS_DIR / 'brand')}"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(klip), "-vf", vf, "-crf", "14", str(yazili)], check=True)
        girdiler += ["-i", str(yazili)]
        if p["bas"] > imlec:
            sira.append((None, imlec, p["bas"]))
        sira.append((n, 0, p["son"] - p["bas"]))
        imlec = p["son"]
    if imlec < toplam:
        sira.append((None, imlec, toplam))
    asil = [s for s in sira if s[0] is None]
    filtre.append(f"[0:v]split={len(asil)}" + "".join(f"[o{i}]" for i in range(len(asil))))
    i = 0
    for k, (n, a, b) in enumerate(sira):
        kaynak = f"[o{i}]" if n is None else f"[{n + 1}:v]"
        i += n is None
        filtre.append(f"{kaynak}trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[c{k}]")
        etiketler.append(f"[c{k}]")
    filtre.append("".join(etiketler) + f"concat=n={len(sira)}:v=1:a=0[v]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, *girdiler, "-filter_complex", ";".join(filtre),
                    "-map", "[v]", "-map", "0:a", "-c:a", "copy", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
                    "-maxrate", "2600k", "-bufsize", "5200k", "-pix_fmt", "yuv420p", "-movflags", "+faststart", cikti], check=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
