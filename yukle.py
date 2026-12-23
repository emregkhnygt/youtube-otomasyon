import os, json
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
c = Credentials(token=None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token", client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
y = build("youtube", "v3", credentials=c, cache_discovery=False)
m = json.load(open("yayin.json", encoding="utf-8"))
r = y.videos().insert(part="snippet,status", body={
    "snippet": {"title": m["baslik"], "description": m["aciklama"], "categoryId": "27", "defaultLanguage": "tr", "defaultAudioLanguage": "tr",
                "tags": ["domates", "domates meyve mi sebze mi", "ilginç bilgiler", "Nix v. Hedden", "tarih", "1893", "yüksek mahkeme", "art deco animasyon", "acabası var"]},
    "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}, media_body=MediaFileUpload("film.mp4", mimetype="video/mp4", resumable=True))
s = None
while s is None: _, s = r.next_chunk()
print("VIDEO_ID", s["id"], s["snippet"]["channelId"], s["status"]["privacyStatus"])
try: y.thumbnails().set(videoId=s["id"], media_body=MediaFileUpload("kapak.jpg", mimetype="image/jpeg")).execute(); print("kapak tamam")
except Exception as e: print("kapak yuklenemedi:", str(e)[:200])
