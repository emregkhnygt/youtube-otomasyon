"""İki Voyager videosunu yükler ve yayın saatine zamanlar (İstanbul)."""
import json
from pathlib import Path
from src import upload
from src.config import load_config
cfg = load_config()
cfg["upload"]["manual_publish"] = False
YAYIN = {"shorts": "2026-12-24T18:00:00.000Z", "uzun": "2026-12-25T17:00:00.000Z"}  # 24 Aralık 21:00, 25 Aralık 20:00
yt = upload._service()
liste = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
son = yt.playlistItems().list(part="snippet", playlistId=liste, maxResults=50).execute().get("items", [])
var = {i["snippet"]["title"] for i in son}
for kind, name in (("short", "shorts"), ("long", "uzun")):
    script = json.loads(Path(f"yayin/{name}.json").read_text(encoding="utf-8"))
    if upload.build_title(script, kind, cfg) in var:
        print("ZATEN VAR", name)
        continue
    vid = upload.upload_video(Path(f"yayin/{name}.mp4"), script, kind, cfg, YAYIN[name], Path(f"yayin/{name}.jpg"))
    durum = upload._service().videos().list(part="status,snippet", id=vid).execute()["items"][0]
    print("YUKLENDI", name, vid, durum["status"]["privacyStatus"], durum["status"].get("publishAt"), durum["snippet"]["channelTitle"], durum["snippet"]["title"])
