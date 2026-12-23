"""ASS altyazı üretimi — kelime zamanlamalarından okunaklı öbekler.

edge-tts her kelime için başlangıç/bitiş verir; biz bunları 3-7 kelimelik
öbeklere bölüp ekran boyutuna göre biçimlendiriyoruz.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from .config import ASSETS_DIR
from .fonts import font_family_name

log = logging.getLogger(__name__)


BRAND_FONT = ASSETS_DIR / "brand" / "baslik.ttf"
ACCENT = "&H2EB5FF&"  # marka turuncusu (ASS sırası: BGR)


def _ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours}:{minutes:02d}:{secs:05.2f}"


def _escape(text: str) -> str:
    return text.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def _group(words: list[tuple[float, float, str]], chunk: int) -> list[tuple[float, float, str]]:
    groups: list[tuple[float, float, str]] = []
    for i in range(0, len(words), chunk):
        part = words[i : i + chunk]
        if not part:
            continue
        start = part[0][0]
        end = max(part[-1][1], start + 0.35)
        text = " ".join(w[2].strip() for w in part if w[2].strip())
        if text:
            groups.append((start, end, text))
    return groups


def _karaoke(words: list[tuple[float, float, str]], chunk: int) -> list[tuple[float, float, str]]:
    """Öbek ekranda dururken okunan sözcüğü turuncu göster (her sözcük için bir olay)."""
    events: list[tuple[float, float, str]] = []
    clean = [(s, e, _escape(t.strip())) for s, e, t in words if t.strip()]
    i = 0
    while i < len(clean):
        part = [clean[i]]
        # Öbek cümle sonunda biter; iki cümle aynı kartta karışmaz
        while len(part) < chunk and i + len(part) < len(clean) and not part[-1][2].endswith((".", "?", "!")):
            nxt = clean[i + len(part)]
            if nxt[0] - part[-1][1] > 0.25:
                break
            part.append(nxt)
        for k, (start, end, _text) in enumerate(part):
            stop = part[k + 1][0] if k + 1 < len(part) else max(end, start + 0.3)
            line = " ".join(
                f"{{\\c{ACCENT}}}{t}{{\\c&HFFFFFF&}}" if n == k else t for n, (_s, _e, t) in enumerate(part)
            )
            events.append((start, stop, line))
        i += len(part)
    return events


def build_ass(
    scene_words: list[list[tuple[float, float, str]]],
    scene_starts: list[float],
    cfg: dict[str, Any],
    kind: str,
    width: int,
    height: int,
    out_path: Path,
    scene_notes: list[str] | None = None,
    scene_ends: list[float] | None = None,
) -> Path:
    """Sahne bazlı kelime zamanlamalarını tek bir ASS dosyasına yaz.

    scene_notes verilirse her sahnenin sol üstünde küçük bir etiket gösterilir
    (gerçekçi modda kaynak etiketi, kurgu modunda "Hayal ürünü — kurgu",
    hikâye modunda seri adı + bölüm numarası).
    """
    sub_cfg = cfg.get("subtitles", {})
    chunk = int(sub_cfg.get("short_chunk_words" if kind == "short" else "long_chunk_words", 3))
    font_size = int(sub_cfg.get("short_font_size" if kind == "short" else "long_font_size", 72))
    # Marka yazı tipi ffmpeg'e fontsdir ile verilir (assemble.finalize)
    family = "Bricolage Grotesque ExtraBold" if BRAND_FONT.exists() else font_family_name()

    if kind == "short":
        margin_v = int(height * 0.21)   # Shorts arayüzünün alt kısmını boş bırak
        outline, shadow = 5, 3
        note_size = 40
        note_margin_v = int(height * 0.12)
    else:
        margin_v = int(height * 0.075)
        outline, shadow = 3, 2
        note_size = 32
        note_margin_v = int(height * 0.05)
    note_margin_lr = int(width * 0.055)

    cues: list[tuple[float, float, str]] = []
    for words, start_offset in zip(scene_words, scene_starts):
        for start, end, text in (_karaoke(words, chunk) if kind == "short" else _group(words, chunk)):
            cues.append((start_offset + start, start_offset + end, text))

    cues.sort(key=lambda c: c[0])
    # Üst üste binmeyi engelle
    cleaned: list[tuple[float, float, str]] = []
    for index, (start, end, text) in enumerate(cues):
        if index + 1 < len(cues):
            end = min(end, cues[index + 1][0] - 0.02)
        if end - start < 0.15 and kind != "short":
            end = start + 0.35
        cleaned.append((start, end, text))

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{family},{font_size},&H00FFFFFF,&H000000FF,&H00000000,&H64000000,"
        f"-1,0,0,0,100,100,0,0,1,{outline},{shadow},2,{int(width * 0.08)},{int(width * 0.08)},"
        f"{margin_v},1",
        # Sol üst etiket: yarı saydam koyu kutu içinde küçük beyaz yazı
        f"Style: Note,{family},{note_size},&H00FFFFFF,&H000000FF,&H66000000,&H80000000,"
        f"0,0,0,0,100,100,0,0,3,12,0,7,{note_margin_lr},{note_margin_lr},{note_margin_v},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for start, end, text in cleaned:
        lines.append(
            f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},Default,,0,0,0,,{text if kind == 'short' else _escape(text)}"
        )

    note_events = 0
    if scene_notes:
        for index, note in enumerate(scene_notes):
            if index >= len(scene_starts):
                break
            text = " ".join(str(note or "").split())
            if not text:
                continue
            text = text[:60]
            start = scene_starts[index] + 0.10
            if scene_ends and index < len(scene_ends):
                end = float(scene_ends[index])
            elif index + 1 < len(scene_starts):
                end = scene_starts[index + 1]
            elif index < len(scene_words) and scene_words[index]:
                end = scene_starts[index] + max(w[1] for w in scene_words[index]) + 0.5
            else:
                end = start + 2.0
            if end <= start + 0.4:
                end = start + 0.8
            lines.append(
                f"Dialogue: 1,{_ass_time(start)},{_ass_time(end)},Note,,0,0,0,,{_escape(text)}"
            )
            note_events += 1

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log.info("Altyazı hazır: %d öbek, %d kaynak/etiket", len(cleaned), note_events)
    return out_path
