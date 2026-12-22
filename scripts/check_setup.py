"""Kurulumu doğrula: araçlar, ortam değişkenleri ve bağlantılar.

Kullanım:
    python scripts/check_setup.py
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def check_tool(name: str) -> bool:
    path = shutil.which(name)
    ok = path is not None
    print(f"  [{'OK' if ok else 'YOK'}] {name}" + (f" -> {path}" if ok else ""))
    return ok


def check_env(name: str, required: bool = True) -> bool:
    value = os.environ.get(name, "")
    ok = bool(value)
    mark = "OK" if ok else ("EKSIK" if required else "opsiyonel, yok")
    print(f"  [{'OK' if ok else '!!'}] {name}: {mark}")
    return ok or not required


def main() -> int:
    print("\n1) Araçlar")
    tools_ok = all([check_tool("ffmpeg"), check_tool("ffprobe"), check_tool("python")])

    print("\n2) Ortam değişkenleri")
    gemini = check_env("GEMINI_API_KEY", required=False)
    openrouter = check_env("OPENROUTER_API_KEY", required=False)
    if not gemini and not openrouter:
        print("     -> UYARI: En az bir LLM anahtarı gerekli (GEMINI_API_KEY önerilir)")
    check_env("PEXELS_API_KEY", required=False)
    if not check_env("POLLINATIONS_API_KEY", required=False):
        print("     -> AI görseller anonim 45 sn kotasıyla sıraya girer; ücretsiz anahtar eklersen hızlanır")
    check_env("GDRIVE_FOLDER_ID", required=False)
    if not os.environ.get("GDRIVE_FOLDER_ID"):
        print("     -> Drive yedeği varsayılan klasöre gider (değiştirmek için GDRIVE_FOLDER_ID değişkeni)")
    yt_ok = all(
        [
            check_env("YOUTUBE_CLIENT_ID"),
            check_env("YOUTUBE_CLIENT_SECRET"),
            check_env("YOUTUBE_REFRESH_TOKEN"),
        ]
    )

    print("\n3) Dosyalar")
    for rel in [
        "config.yaml",
        "topics.yaml",
        "state/history.json",
        "state/trends.json",
        "state/stories.json",
        "docs/index.html",
    ]:
        p = ROOT / rel
        print(f"  [{'OK' if p.exists() else 'yok'}] {rel}")

    print("\n4) Yapılandırma")
    try:
        import json

        import yaml

        cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
        content = cfg.get("content") or {}
        story_cfg = cfg.get("story") or {}
        storage = cfg.get("storage") or {}
        trends = cfg.get("trends") or {}
        print(f"  Kanal: {cfg['channel']['name']}")
        print(f"  Ses:   {cfg['channel']['voice']} ({cfg['channel'].get('pitch', '+0Hz')})")
        print(
            f"  İçerik türü: {content.get('type', 'auto')} "
            f"(gerçekçi modda min {content.get('min_sources', 2)} – maks {content.get('max_sources', 5)} kaynak)"
        )
        print(f"  Trend motoru: önce trendler={trends.get('prefer_over_queue', True)}, bilim kurgu şansı={trends.get('scifi_chance', 0.25)}")
        print(f"  Shorts: {cfg['schedule']['shorts']['days']} @ {cfg['schedule']['shorts']['publish_at']}")
        print(f"  Uzun:   {cfg['schedule']['long']['days']} @ {cfg['schedule']['long']['publish_at']}")
        print(f"  Aktif hikâye serisi: {story_cfg.get('active_series') or '(en son seri otomatik)'}")
        print(f"  Bulut: Drive yedeği={'açık' if storage.get('drive_backup', True) else 'kapalı'} · durum dosyaları repoda (state/)")

        stories_path = ROOT / "state" / "stories.json"
        if stories_path.exists():
            try:
                stories = json.loads(stories_path.read_text(encoding="utf-8")).get("stories", [])
                print(f"  Kayıtlı hikâye serisi: {len(stories)}")
            except Exception:  # noqa: BLE001
                print("  [UYARI] state/stories.json okunamadı (yeni dosya gibi davranılacak)")
        trends_path = ROOT / "state" / "trends.json"
        if trends_path.exists():
            try:
                tdata = json.loads(trends_path.read_text(encoding="utf-8"))
                print(f"  Trend önbelleği: {len(tdata.get('signals', []))} sinyal · {tdata.get('fetched_at', '?')}")
            except Exception:  # noqa: BLE001
                pass
    except Exception as exc:  # noqa: BLE001
        print(f"  [HATA] config.yaml okunamadı: {exc}")
        return 1

    print("\nSonuç:")
    if tools_ok and yt_ok and (gemini or openrouter):
        print("  Her şey hazır görünüyor.")
        return 0
    print("  Eksikler var — README'deki kurulum adımlarına bak.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
