"""Gemini ile anlatıcı sesi (varsayılan: Fenrir) + faster-whisper ile sözcük zamanlaması.

Ücretsiz günlük istek kotası düşüktür; sahneler birleştirilip az sayıda istekle okutulur,
sonra sözcük zamanlarına göre yeniden sahnelere bölünür. Herhangi bir parça başarısızsa
None döner ve videonun tamamı edge-tts ile okunur (bir videoda iki farklı ses olmaz).
"""

from __future__ import annotations

import base64
import difflib
import logging
import re
import subprocess
import time
from pathlib import Path
from typing import Any

import requests

from .config import env

log = logging.getLogger(__name__)

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
MODELS = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
STYLE = (
    "Sen sevilen bir Türk belgesel anlatıcısısın; ama kravatlı spiker değil, akşam çayında hayret verici bir şey "
    "anlatan bilge ve esprili bir abi. İstanbul Türkçesi, sıcak, merak uyandıran, doğal bir anlatım. "
    "Tempo canlı, gereksiz uzun duraklama yok. Sadece şu metni seslendir: "
)
MAX_WORDS = 190  # istek başına; uzun metinde model sona doğru bozuluyor
MIN_MATCH = 0.75
QUOTA_WAIT = 65

Word = tuple[float, float, str]


def _norm(text: str) -> str:
    return re.sub(r"[^\w]|_", "", text.replace("İ", "i").replace("I", "ı").lower())


def group_scenes(texts: list[str], limit: int = MAX_WORDS) -> list[list[int]]:
    """Ardışık sahneleri istek başına en çok `limit` sözcük olacak şekilde grupla."""
    groups: list[list[int]] = []
    count = 0
    for index, text in enumerate(texts):
        words = len(text.split())
        if not groups or count + words > limit:
            groups.append([])
            count = 0
        groups[-1].append(index)
        count += words
    return groups


def align(text_words: list[str], heard: list[Word], duration: float) -> tuple[list[Word], float]:
    """Senaryo sözcüklerine duyulan sözcüklerin zamanını ver; (sözcükler, eşleşme oranı)."""
    if not heard:
        return [], 0.0
    matcher = difflib.SequenceMatcher(None, [_norm(w) for w in text_words], [_norm(w[2]) for w in heard], autojunk=False)
    times: list[tuple[float, float] | None] = [None] * len(text_words)
    for i, j, size in matcher.get_matching_blocks():
        for k in range(size):
            times[i + k] = (heard[j + k][0], heard[j + k][1])
    # Fazladan söylenen sözler (ör. modelin yönergeyi okuması) oranı düşürür
    score = sum(t is not None for t in times) / len(times) - max(0.0, len(heard) / len(times) - 1.12)

    i = 0
    while i < len(times):
        if times[i] is not None:
            i += 1
            continue
        j = i
        while j < len(times) and times[j] is None:
            j += 1
        start = times[i - 1][1] if i else heard[0][0]  # type: ignore[index]
        end = times[j][0] if j < len(times) else min(duration, heard[-1][1])  # type: ignore[index]
        end = max(start, end)
        sizes = [max(1, len(w)) for w in text_words[i:j]]
        cursor = start
        for k, size in zip(range(i, j), sizes):
            step = (end - start) * size / sum(sizes)
            times[k] = (cursor, cursor + step)
            cursor += step
        i = j
    return [(t[0], t[1], w) for t, w in zip(times, text_words)], score  # type: ignore[index]


def scene_cuts(scene_sizes: list[int], words: list[Word], duration: float) -> list[tuple[float, float]]:
    """Sahnelerin ses içindeki (başlangıç, bitiş) aralığı; kesim iki sahne arasındaki sessizliğin ortasında."""
    cuts = [0.0]
    position = 0
    for size in scene_sizes[:-1]:
        position += size
        cuts.append((words[position - 1][1] + words[position][0]) / 2)
    cuts.append(duration)
    return list(zip(cuts, cuts[1:]))


def _request(text: str, voice: str, model: str) -> tuple[bytes, int] | None:
    resp = requests.post(
        API.format(model=model),
        headers={"x-goog-api-key": env("GEMINI_API_KEY", required=True)},
        json={
            "contents": [{"parts": [{"text": STYLE + text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
            },
        },
        timeout=300,
    )
    if not resp.ok:
        log.warning("Gemini sesi alınamadı (%s): HTTP %s", model, resp.status_code)
        return None
    try:
        data = resp.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
    except (KeyError, IndexError, TypeError):
        log.warning("Gemini sesi boş döndü (%s)", model)
        return None
    rate = re.search(r"rate=(\d+)", data.get("mimeType") or "")
    return base64.b64decode(data["data"]), int(rate.group(1)) if rate else 24000


def _ffmpeg(*args: str) -> bytes:
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *args], capture_output=True, check=True).stdout


def _transcribe(model: Any, wav: Path) -> list[Word]:
    import numpy as np

    audio = np.frombuffer(_ffmpeg("-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"), np.float32)
    segments, _info = model.transcribe(
        audio, language="tr", word_timestamps=True, beam_size=5, condition_on_previous_text=False
    )
    return [(w.start, w.end, w.word.strip()) for segment in segments for w in segment.words]


def synthesize_scenes(texts: list[str], voice: str, workdir: Path) -> list[tuple[Path, list[Word]]] | None:
    """Her sahne için (wav yolu, sözcük zamanları); olmazsa None."""
    try:
        from faster_whisper import WhisperModel

        listener = WhisperModel("medium", device="cpu", compute_type="int8")
        results: list[tuple[Path, list[Word]]] = []
        for number, group in enumerate(group_scenes(texts)):
            scenes = [texts[i].split() for i in group]
            flat = [w for scene in scenes for w in scene]
            accepted: tuple[Path, list[Word], float] | None = None
            for turn, model in enumerate(MODELS * 3):
                if turn and turn % len(MODELS) == 0:
                    time.sleep(QUOTA_WAIT)  # kota dakikalık da olabilir; bütün modeller dolduysa bekle
                got = _request(" ".join(flat), voice, model)
                if not got:
                    time.sleep(5)
                    continue
                pcm, rate = got
                raw, wav = workdir / f"gemini-{number}.pcm", workdir / f"gemini-{number}.wav"
                raw.write_bytes(pcm)
                _ffmpeg("-f", "s16le", "-ar", str(rate), "-ac", "1", "-i", str(raw), "-ar", "44100", "-ac", "2", str(wav))
                duration = len(pcm) / 2 / rate
                words, score = align(flat, _transcribe(listener, wav), duration)
                log.info("Anlatıcı %s (%s): %.0f sn, metinle eşleşme %%%d", voice, model, duration, score * 100)
                if score >= MIN_MATCH:
                    accepted = (wav, words, duration)
                    break
            if not accepted:
                log.warning("Anlatıcı sesi kullanılamadı, video yedek sesle okunacak")
                return None
            wav, words, duration = accepted
            position = 0
            for index, scene, (start, end) in zip(group, scenes, scene_cuts([len(s) for s in scenes], words, duration)):
                out = workdir / f"gemini-sahne-{index:02d}.wav"
                _ffmpeg("-i", str(wav), "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-c:a", "pcm_s16le", str(out))
                part = words[position:position + len(scene)]
                results.append((out, [(max(0.0, s - start), max(0.0, e - start), w) for s, e, w in part]))
                position += len(scene)
        return results
    except Exception as exc:  # noqa: BLE001
        log.warning("Anlatıcı sesi hatası, video yedek sesle okunacak: %s", exc)
        return None
