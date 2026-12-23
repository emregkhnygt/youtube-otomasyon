import os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
c = Credentials(token=None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token", client_id=os.environ["YOUTUBE_CLIENT_ID"], client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
y = build("youtube", "v3", credentials=c, cache_discovery=False)
aciklama = """1933'te Amerika, halkın elindeki altını neden topladı? Başkan Roosevelt'in kararını, 20 dolarlık altının nasıl 35 dolar olduğunu ve altınların Fort Knox'a yolculuğunu 3D animasyonla anlattık.

Her videoda bir soru, bir cevap: Acabası Var.

Kaynaklar:
Executive Order 6102 (Wikipedia): https://en.wikipedia.org/wiki/Executive_Order_6102
ABD Darphanesi, Fort Knox: https://usmint.gov/?p=18798

Seslendirme yapay zekâ ile üretilmiştir. Bilgi amaçlıdır, yatırım tavsiyesi değildir.

#altın #tarih #shorts #ekonomi #gramaltın #ilginçbilgiler #animasyon"""
r = y.videos().insert(part="snippet,status", body={
    "snippet": {"title": "Evinde Altın Saklayana 10 Yıl Hapis! (1933) #Shorts", "description": aciklama, "categoryId": "27", "defaultLanguage": "tr", "defaultAudioLanguage": "tr",
                "tags": ["altın", "gram altın", "altın neden değerli", "1933 altın yasağı", "Roosevelt", "Fort Knox", "altın standardı", "ekonomi tarihi", "ilginç bilgiler", "3d animasyon", "acabası var"]},
    "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False}}, media_body=MediaFileUpload("film.mp4", mimetype="video/mp4", resumable=True))
s = None
while s is None: _, s = r.next_chunk()
print("VIDEO_ID", s["id"], s["snippet"]["channelId"])
try: y.thumbnails().set(videoId=s["id"], media_body=MediaFileUpload("kapak.jpg", mimetype="image/jpeg")).execute(); print("kapak tamam")
except Exception as e: print("kapak yuklenemedi:", str(e)[:200])
