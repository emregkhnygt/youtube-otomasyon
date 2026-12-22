"""YouTube + Google Drive OAuth2 yenileme belirteci (refresh token) üretir.

Bu betiği BİR KEZ kendi bilgisayarında çalıştırırsın. Tarayıcı açılır,
Google hesabınla giriş yaparsın, ardından GitHub'a eklenecek 3 değer
(`YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`)
`gh` CLI ile depoya otomatik yüklenir. `gh` kurulu değilse ya da giriş
yapılmamışsa değerler ekrana basılır ve elle ekleyebilirsin.

İzinler:
  * youtube.upload  -> videoyu YouTube'a yükleyip publishAt ile zamanlamak için
  * drive.file      -> üretilen videoyu/kapağı/senaryoyu Google Drive'a yedeklemek için
                       (Google Cloud projesinde Drive API etkin olmalı; değilse yedek sessizce atlanır)

Kullanım:
    python scripts/setup_youtube_auth.py --client-secret client_secret.json
    python scripts/setup_youtube_auth.py --client-secret client_secret.json --repo KULLANICI/youtube-otomasyon
    python scripts/setup_youtube_auth.py --client-secret client_secret.json --no-github
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/drive.file",
]

SECRET_NAMES = [
    "YOUTUBE_CLIENT_ID",
    "YOUTUBE_CLIENT_SECRET",
    "YOUTUBE_REFRESH_TOKEN",
]


def _parse_repo_from_url(url: str) -> str | None:
    """git remote URL'sinden 'owner/repo' çıkarır."""
    match = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", url.strip())
    if not match:
        return None
    return f"{match.group(1)}/{match.group(2)}"


def detect_repo(explicit: str | None = None) -> str | None:
    """Hedef GitHub deposunu belirler: --repo > git origin > gh repo view."""
    if explicit:
        return explicit.strip().strip("/")
    try:
        result = subprocess.run(
            ["git", "config", "--get", "remote.origin.url"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        repo = _parse_repo_from_url(result.stdout)
        if repo:
            return repo
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        result = subprocess.run(
            ["gh", "repo", "view", "--json", "nameWithOwner", "-q", ".nameWithOwner"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        candidate = result.stdout.strip()
        if result.returncode == 0 and "/" in candidate:
            return candidate
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def upload_secrets_gh(repo: str, values: dict[str, str]) -> tuple[bool, str]:
    """3 değeri `gh secret set` ile depoya yükler. Değerler stdin'den gider, komut satırına yazılmaz."""
    if not shutil.which("gh"):
        return False, "gh CLI bulunamadı"
    try:
        auth = subprocess.run(
            ["gh", "auth", "status"],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"gh çalıştırılamadı: {exc}"
    if auth.returncode != 0:
        return False, "gh CLI giriş yapılmamış (önce: gh auth login)"

    for name in SECRET_NAMES:
        value = values.get(name, "")
        if not value:
            return False, f"{name} boş"
        try:
            proc = subprocess.run(
                ["gh", "secret", "set", name, "--repo", repo],
                input=value,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return False, f"{name} yüklenemedi: {exc}"
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip().splitlines()
            reason = detail[-1] if detail else f"çıkış kodu {proc.returncode}"
            return False, f"{name} yüklenemedi: {reason}"
    return True, repo


def mask(value: str) -> str:
    """Değeri ekrana basmadan önce son 4 karakterini gösterir."""
    if len(value) <= 6:
        return "****"
    return "…" + value[-4:]


def main() -> int:
    parser = argparse.ArgumentParser(description="YouTube OAuth2 kurulumu")
    parser.add_argument(
        "--client-secret",
        default="client_secret.json",
        help="Google Cloud'dan indirdiğin OAuth istemci dosyası",
    )
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--repo",
        default=None,
        help="GitHub deposu (owner/repo). Verilmezse git origin'den otomatik bulunur.",
    )
    parser.add_argument(
        "--no-github",
        action="store_true",
        help="Secret'ları GitHub'a otomatik yükleme; sadece ekrana bas.",
    )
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
    values = {
        "YOUTUBE_CLIENT_ID": client_id,
        "YOUTUBE_CLIENT_SECRET": client_secret,
        "YOUTUBE_REFRESH_TOKEN": creds.refresh_token,
    }

    out_path = Path(".env.youtube")
    out_path.write_text(
        "".join(f"{name}={values[name]}\n" for name in SECRET_NAMES),
        encoding="utf-8",
    )

    uploaded = False
    repo = None
    reason = "GitHub'a otomatik yükleme kapalı (--no-github)"
    if not args.no_github:
        repo = detect_repo(args.repo)
        if not repo:
            reason = "GitHub deposu belirlenemedi (--repo owner/repo ile belirt)"
        else:
            uploaded, detail = upload_secrets_gh(repo, values)
            if not uploaded:
                reason = detail

    print()
    print("=" * 66)
    if uploaded:
        print(f" BASARILI! 3 secret GitHub deposuna yüklendi: {repo}")
        print("=" * 66)
        for name in SECRET_NAMES:
            print(f"{name:22s} = {mask(values[name])}  (yüklendi)")
        print("=" * 66)
        print("\nDeğerler güvenlik için ekrana tam basılmadı.")
        print(f"Bir yedek dosyası da burada: {out_path.resolve()} (gitignore'da, commit edilmez).")
        print("Kontrol: gh secret list --repo " + repo)
    else:
        print(" BASARILI! GitHub Secret olarak eklenecek 3 değer:")
        print("=" * 66)
        for name in SECRET_NAMES:
            print(f"{name:22s} = {values[name]}")
        print("=" * 66)
        print(f"\nOtomatik yükleme yapılamadı: {reason}")
        target = repo or "KULLANICI/youtube-otomasyon"
        print("Elle eklemek için: GitHub > Settings > Secrets and variables > Actions > New repository secret")
        print("ya da terminalde:")
        print(f"  gh secret set YOUTUBE_CLIENT_ID --repo {target} < client_id.txt   (değeri yapıştır)")
        print(f"Değerler '{out_path}' dosyasına da yazıldı (gitignore'da, commit edilmez). KİMSEYLE PAYLAŞMA.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
