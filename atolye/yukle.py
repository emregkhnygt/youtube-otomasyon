"""yayin/plan.json'daki videoları yükler ve yayın saatine zamanlar. Aynı başlık kanalda varsa atlar.

plan.json: [{"ad": "uzun", "tur": "long", "yayin": "2027-01-01T17:00:00Z"}]  -> yayin/uzun.mp4 + .json + .jpg
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from src import upload
from src.config import load_config

cfg = load_config()
cfg["upload"]["manual_publish"] = False
yt = upload._service()
liste = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
var = {i["snippet"]["title"] for i in yt.playlistItems().list(part="snippet", playlistId=liste, maxResults=50).execute().get("items", [])}
for v in json.loads(Path("yayin/plan.json").read_text(encoding="utf-8")):
    ne_zaman = datetime.fromisoformat(v["yayin"].replace("Z", "+00:00"))
    assert ne_zaman > datetime.now(timezone.utc) + timedelta(minutes=20), "yayın saati geçmiş: video hemen yayına çıkardı"
    script = json.loads(Path(f"yayin/{v['ad']}.json").read_text(encoding="utf-8"))
    if upload.build_title(script, v["tur"], cfg) in var:
        print("ZATEN VAR", v["ad"])
        continue
    saat = ne_zaman.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    vid = upload.upload_video(Path(f"yayin/{v['ad']}.mp4"), script, v["tur"], cfg, saat, Path(f"yayin/{v['ad']}.jpg"))
    d = yt.videos().list(part="status,snippet", id=vid).execute()["items"][0]
    print("YUKLENDI", v["ad"], vid, d["status"]["privacyStatus"], d["status"].get("publishAt"), d["snippet"]["title"])
for d in yt.videos().list(part="status,snippet", id="2ETKsk4Zg4c").execute()["items"]:
    print("ESKI", d["status"]["privacyStatus"], d["status"].get("publishAt"), d["snippet"]["title"])
