"""yayin/plan.json'daki videoları yükler ve yayın saatine zamanlar.

plan.json: [{"ad": "uzun", "tur": "long", "yayin": "2027-01-01T17:00:00Z"}]  -> yayin/uzun.mp4 + .json + .jpg
Anahtarın yalnız yükleme izni var, kanal listesi okunamaz: yarıda kalan işte günlükte "YUKLENDI" yazan
videoyu yeniden denemeden önce plandan çıkar, yoksa ikinci kez yüklenir.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import logging; logging.basicConfig(level=logging.INFO, format="%(message)s")
from src import upload
from src.config import load_config

cfg = load_config()
cfg["upload"]["manual_publish"] = False
plan = json.loads(Path("yayin/plan.json").read_text(encoding="utf-8"))
saatler = [datetime.fromisoformat(v["yayin"].replace("Z", "+00:00")).astimezone(timezone.utc) for v in plan]
assert min(saatler) > datetime.now(timezone.utc) + timedelta(minutes=20), "yayın saati geçmiş: video hemen yayına çıkardı"
for v, ne_zaman in zip(plan, saatler):
    script = json.loads(Path(f"yayin/{v['ad']}.json").read_text(encoding="utf-8"))
    saat = ne_zaman.strftime("%Y-%m-%dT%H:%M:%S.000Z")
    vid = upload.upload_video(Path(f"yayin/{v['ad']}.mp4"), script, v["tur"], cfg, saat, Path(f"yayin/{v['ad']}.jpg"))
    print("YUKLENDI", v["ad"], vid, "zamanlandı", saat, script["title"], flush=True)
