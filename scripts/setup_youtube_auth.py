"""YouTube + Google Drive OAuth2 yenileme belirteci (refresh token) üretir.

Bu betiği BİR KEZ kendi bilgisayarında çalıştırırsın. Tarayıcı açılır,
Google hesabınla giriş yaparsın, ardından GitHub'a ekleyeceğin 3 değer
ekrana basılır.

İzinler:
  * youtube.upload  -> videoyu YouTube'a yükleyip publishAt ile zamanlamak için
  * drive.file      -> üretilen videoyu/kapağı/senaryoyu Google Drive'a yedeklemek için
                       (Google Cloud projesinde Drive API etkin olmalı; değilse yedek sessizce atlanır)

Kullanım:
    python scripts/setup_youtube_auth.py --client-secret client_secret.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/drive.file",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="YouTube OAuth2 kurulumu")
    parser.add_argument(
        "--client-secret",
        default="client_secret.json",
        help="Google Cloud'dan indirdiğin OAuth istemci dosyası",
    )
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    secret_path = Path(args.client_secret)
    if not secret_path.exists():
        print(f"HATA: '{secret_path}' bulunamadı.")
        print("Google Cloud Console > APIs & Services > Credentials >")
        print("Create Credentials > OAuth client ID > Desktop app > JSON indir.")
        return 1

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("Önce şunu çalıştır: pip install -r requirements.txt")
        return 1

    flow = InstalledAppFlow.from_client_secrets_file(str(secret_path), SCOPES)
    try:
        creds = flow.run_local_server(
            port=args.port,
            access_type="offline",
            prompt="consent",
            open_browser=True,
        )
    except Exception as exc:  # noqa: BLE001
        message = str(exc)
        if "invalid_scope" in message.lower() or "drive" in message.lower():
            print("HATA: Google izin ekranı Drive iznini reddetti.")
            print("Google Cloud Console > APIs & Services > Library bölümünden")
            print("'Google Drive API'yi etkinleştirip tekrar dene.")
        else:
            print(f"HATA: OAuth akışı tamamlanamadı: {message}")
        return 1

    if not creds.refresh_token:
        print("HATA: refresh token alınamadı. Google hesabında izin ekranını onayladığından emin ol.")
        return 1

    # client_secret.json içinden client_id / client_secret çıkar
    raw = json.loads(secret_path.read_text(encoding="utf-8"))
    info = raw.get("installed") or raw.get("web") or {}
    client_id = info.get("client_id", "")
    client_secret = info.get("client_secret", "")

    print("\n" + "=" * 66)
    print(" BASARILI! GitHub Secret olarak eklenecek 3 değer:")
    print("=" * 66)
    print(f"YOUTUBE_CLIENT_ID      = {client_id}")
    print(f"YOUTUBE_CLIENT_SECRET  = {client_secret}")
    print(f"YOUTUBE_REFRESH_TOKEN  = {creds.refresh_token}")
    print("=" * 66)
    print("\nBu değerleri GitHub deposunda:")
    print("  Settings > Secrets and variables > Actions > New repository secret")
    print("bölümüne ekle. KİMSEYLE PAYLAŞMA.\n")

    out_path = Path(".env.youtube")
    out_path.write_text(
        f"YOUTUBE_CLIENT_ID={client_id}\n"
        f"YOUTUBE_CLIENT_SECRET={client_secret}\n"
        f"YOUTUBE_REFRESH_TOKEN={creds.refresh_token}\n",
        encoding="utf-8",
    )
    print(f"Değerler '{out_path}' dosyasına da yazıldı (gitignore'da, commit edilmez).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
