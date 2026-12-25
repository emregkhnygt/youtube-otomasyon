# sil.json: [{eski, yeni, yayin}] - eski ancak yenisi ayni saate zamanliysa ve islenmisse silinir
import os, json, time
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
c = Credentials(token=None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token", client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
y = build("youtube", "v3", credentials=c, cache_discovery=False)
bak = lambda i: (y.videos().list(part="snippet,status,contentDetails,processingDetails", id=i).execute()["items"] or [None])[0]
for m in json.load(open("sil.json")):
    for _ in range(20):
        n = bak(m["yeni"])
        if n and n["status"]["uploadStatus"] == "processed": break
        time.sleep(30)
    e = bak(m["eski"])
    if not e: print("SIL zaten yok", m["eski"]); continue
    print("YENI", m["yeni"], n and (n["snippet"]["title"], n["status"]["uploadStatus"], n["status"]["privacyStatus"], n["status"].get("publishAt"), n["contentDetails"]["duration"]))
    print("ESKI", m["eski"], e["snippet"]["title"], e["status"]["privacyStatus"], e["status"].get("publishAt"), e["contentDetails"]["duration"])
    ok = n and n["status"]["uploadStatus"] == "processed" and all(v["status"]["privacyStatus"] == "private" and v["status"].get("publishAt") == m["yayin"] for v in (n, e)) and m["yeni"] != m["eski"] and n["snippet"]["title"] == e["snippet"]["title"] and n["contentDetails"]["duration"] != e["contentDetails"]["duration"]
    if not ok: print("SILMEDIM, kosul tutmadi", m["eski"]); continue
    y.videos().delete(id=m["eski"]).execute(); time.sleep(5); print("SILINDI" if not bak(m["eski"]) else "SILME DOGRULANAMADI", m["eski"], flush=True)
