"""İki Voyager videosunu yükler ve yayın saatine zamanlar (İstanbul). Henüz ikisi de yüklenmedi (24 Aralık 11:20).

Anahtarın yalnız yükleme izni var, kanal listesi okunamaz: biri yüklenip öbürü kalırsa yükleneni YAYIN'dan çıkar.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from src import upload
from src.config import load_config
cfg = load_config()
cfg["upload"]["manual_publish"] = False
YAYIN = {"shorts": "2026-12-24T18:00:00.000Z", "uzun": "2026-12-25T17:00:00.000Z"}  # 24 Aralık 21:00, 25 Aralık 20:00
for saat in YAYIN.values():
    assert datetime.fromisoformat(saat.replace("Z", "+00:00")) > datetime.now(timezone.utc) + timedelta(minutes=20), "yayın saati geçmiş"
for name, saat in YAYIN.items():
    kind = "short" if name == "shorts" else "long"
    script = json.loads(Path(f"yayin/{name}.json").read_text(encoding="utf-8"))
    vid = upload.upload_video(Path(f"yayin/{name}.mp4"), script, kind, cfg, saat, Path(f"yayin/{name}.jpg"))
    print("YUKLENDI", name, vid, "zamanlandı", saat, script["title"], flush=True)
