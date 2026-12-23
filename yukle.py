"""İki Voyager videosunu GİZLİ yükler; yayın zamanı verilmez."""
import json
from pathlib import Path
from src import upload
from src.config import load_config
cfg = load_config()
assert upload.waits_for_approval(cfg), "manual_publish kapalı: gizli kalacağı garanti değil"
for kind, name in (("short", "shorts"), ("long", "uzun")):
    script = json.loads(Path(f"yayin/{name}.json").read_text(encoding="utf-8"))
    vid = upload.upload_video(Path(f"yayin/{name}.mp4"), script, kind, cfg, "", Path(f"yayin/{name}.jpg"))
    durum = upload._service().videos().list(part="status,snippet", id=vid).execute()["items"][0]
    print("YUKLENDI", name, vid, durum["status"]["privacyStatus"], durum["status"].get("publishAt"), durum["snippet"]["channelTitle"], durum["snippet"]["title"])
