import os, json, sys, glob, hashlib
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
c = Credentials(token=None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token", client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
y = build("youtube", "v3", credentials=c, cache_discovery=False)
for m in json.load(open("liste.json", encoding="utf-8")):
    n = m["no"]
    parca = sorted(glob.glob(f"{n}.mp4.p*"))
    if parca:
        with open(f"{n}.mp4", "wb") as o:
            for p in parca: o.write(open(p, "rb").read())
        assert hashlib.sha256(open(f"{n}.mp4", "rb").read()).hexdigest() == open(f"{n}.sha").read().strip(), "dosya bozuk"
    try:
        r = y.videos().insert(part="snippet,status", body={
            "snippet": {"title": m["baslik"], "description": m["aciklama"], "categoryId": "27", "defaultLanguage": "tr", "defaultAudioLanguage": "tr", "tags": m["etiketler"]},
            "status": {"privacyStatus": "private", "publishAt": m["yayin"], "selfDeclaredMadeForKids": False}}, media_body=MediaFileUpload(f"{n}.mp4", mimetype="video/mp4", resumable=True))
        s = None
        while s is None: _, s = r.next_chunk()
    except HttpError as e:
        print("DURDU bolum", n, str(e)[:400]); sys.exit(0)
    print("VIDEO_ID", n, s["id"], s["snippet"]["channelId"], s["status"]["privacyStatus"], s["status"].get("publishAt"), flush=True)
    try: y.thumbnails().set(videoId=s["id"], media_body=MediaFileUpload(f"{n}.jpg", mimetype="image/jpeg")).execute(); print("kapak tamam", n, flush=True)
    except Exception as e: print("kapak yuklenemedi", n, str(e)[:200], flush=True)
