#!/usr/bin/env python3
"""Masal anlatım motoru: Gemini sesi. Fenrir'in kadın karşılığı anlatır, karakterlerin ayrı sesi vardır.

  export GEMINI_API_KEY=...            (anahtarı dosyaya ya da sohbete yazma)
  python3 scriptler/seslendir.py bolum-03-damlanin-yolculugu [--anlatici Leda] [--yenile N1 K1]
  python3 scriptler/seslendir.py bolum-03-damlanin-yolculugu --dene     # dört kadın sesi aynı kısa metni okur -> ses/deneme/

Nasıl çalışır: ses/anlatim.json'daki replikler karakterine göre birleştirilip az sayıda istekle okutulur (ücretsiz günlük
kota düşük). Kayıtlar ses/ham/ altında saklanır; tekrar çalıştırınca yalnız metni ya da sesi değişen bölüm yeniden istenir.
Sonra faster-whisper ile kelimelerin anı bulunur, replikler sessizlikten kesilir.
Çıktı: ses/satirlar/*.mp3, animasyon/narration.js, animasyon/zarf.js. Bir replik doğrulanamazsa hiçbir çıktı değişmez.
Gerekli: pip install requests numpy faster-whisper ; ffmpeg"""
import argparse, base64, difflib, hashlib, io, json, os, re, subprocess, sys, time, wave
import numpy as np

SR = 48000
KOK = 'https://generativelanguage.googleapis.com/v1beta'
# Son iki model diğer kanalın günlük Shorts'unda kullanılıyor; kotası ona kalsın diye en sonda.
MODELLER = ['gemini-3.8-flash-tts', 'gemini-3.8-flash-lite-tts', 'gemini-2.5-pro-preview-tts', 'gemini-2.5-flash-preview-tts', 'gemini-3.1-flash-tts-preview']
ANLATICI = 'Zephyr'   # Fenrir'in kadın karşılığı: dört aday içinde tonu en çok inip çıkan ses (2026-12-23 denemesi)
ADAYLAR = ['Laomedeia', 'Leda', 'Sulafat', 'Zephyr']
ORTAK = 'İstanbul Türkçesiyle, doğal ve canlı oku. Her satır ayrı bir replik: satır aralarında bir saniye sus. Satır ekleme, çıkarma. Sadece şu metni seslendir:\n\n'
# 3.8 modelleri metni harfi harfine okur; tarz ayrı alanda, kısa ve İngilizce verilir. ORTAK + uzun yönerge yalnız eski modellere gider.
TARZ = {'N': 'warm, animated bedtime storyteller; lively and full of wonder, very expressive pitch, gentle and unhurried', 'K': 'curious, brave and playful, bright energy',
        'D': 'tiny, giggly and bubbly, very cheerful', 'F': 'tender, warm and slow, softly smiling'}
KADIN = ('Sen çocukların bayıldığı, coşkulu ve sıcacık bir kadın masal anlatıcısısın. Yatağın kenarında 6 yaşındaki bir çocuğa anlatıyorsun: '
         'tonun inip çıksın, heyecanlı yerde gözlerin parlasın, sakin yerde fısıltıya yaklaş. Haber spikeri gibi düz okuma. Tempo rahat. ')
# grup: (ses, yönerge). Aynı gruptaki replikler tek istekte okunur.
def gruplar(anlatici):
    return {'N': (anlatici, KADIN),
            'K': ('Leda', 'Sen 6 yaşında, meraklı, cesur ve sevimli bir erkek çocuğu seslendiren çizgi film oyuncususun. '),
            'D': ('Laomedeia', 'Sen minicik, neşeli bir su damlasını ve küçük bir yıldızı seslendiren çizgi film oyuncususun. Sesin ince ve kıpır kıpır. '),
            'F': ('Fenrir', 'Sen masaldaki şefkatli, sıcak sesli erkek karakterleri seslendiren bir oyuncusun. Yavaş ve yumuşak konuş. ')}
# karakter: (grup, tını kaydırma). 1'den büyük = daha küçük karakter
KARAKTER = {'N': ('N', 1.0), 'A': ('N', 0.93), 'K': ('K', 1.08), 'D': ('D', 1.13), 'P': ('D', 1.24), 'G': ('F', 0.95), 'B': ('F', 1.0), 'T': ('F', 0.88),
            'O': ('K', 0.97), 'I': ('D', 1.19)}   # O: Gölge, I: Işıl (4. bölüm)
TEMPO = {'N': 0.94, 'A': 0.94, 'K': 0.96, 'D': 0.93, 'P': 0.97, 'G': 0.9, 'B': 0.88, 'T': 0.88, 'O': 0.93, 'I': 0.95}   # uyku masalı temposu; perde değişmez
SINIR = 150      # istek başına en çok kelime; uzun metinde model sona doğru bozuluyor
ESIK = 0.8       # duyulan kelimelerin en az bu kadarı metinle tutmalı
SAYI = {str(i): w for i, w in enumerate('sıfır bir iki üç dört beş altı yedi sekiz dokuz on'.split())}

def duz(w):
    w = re.sub(r'[\W_]', '', w.replace('İ', 'i').replace('I', 'ı').lower()); return SAYI.get(w, w)
def ff(*a, veri=None): return subprocess.run(['ffmpeg', '-v', 'error', '-y', *a], input=veri, capture_output=True, check=True).stdout
def coz(yol, sr=SR, af=None): return np.frombuffer(ff('-i', yol, *(['-af', af] if af else []), '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'), np.float32).copy()

class Kota(Exception): pass
def _ses_bul(o):
    """Cevabın neresinde olursa olsun ses verisini bul -> (baytlar, mime)."""
    if isinstance(o, dict):
        if isinstance(o.get('data'), str) and len(o['data']) > 2000: return base64.b64decode(o['data']), o.get('mime_type') or o.get('mimeType') or ''
        o = list(o.values())
    if isinstance(o, list):
        for x in o:
            y = _ses_bul(x)
            if y: return y
def istek(metin, yon, ses, tarz=TARZ['N']):
    """Gemini'den ses iste -> wav baytları. Kotası biten model atlanır."""
    import requests
    key = os.environ.get('GEMINI_API_KEY') or sys.exit('GEMINI_API_KEY tanımlı değil. Yedek ses için: scriptler/seslendir_edge.py')
    for m in list(MODELLER):
        if m.startswith('gemini-3.8'):
            url, veri = f'{KOK}/interactions', {'model': m, 'input': [{'type': 'user_input', 'content': [{'type': 'text', 'text': metin.replace('\n\n', ' <long pause>\n'), 'annotations': [{'type': 'speech_metadata', 'style': tarz}]}]}],
                         'response_format': {'type': 'audio'}, 'generation_config': {'speech_config': [{'voice': ses}]}}
        else:
            url, veri = f'{KOK}/models/{m}:generateContent', {'contents': [{'parts': [{'text': yon + ORTAK + metin}]}],
                         'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': ses}}}}}
        for d in range(3):
            r = requests.post(url, headers={'x-goog-api-key': key}, timeout=400, json=veri)
            if r.status_code not in (429, 500, 503) or re.search('PerDay|per day', r.text): break
            time.sleep(35)
        if not r.ok:
            print(f'  {m}: HTTP {r.status_code}, sıradaki model deneniyor', re.sub(r'\s+', ' ', r.text)[:200])
            if r.status_code in (401, 403): sys.exit('Anahtar kabul edilmedi.')
            if r.status_code in (400, 404) or re.search('PerDay|per day', r.text): MODELLER.remove(m)
            continue
        v = _ses_bul(r.json())
        if not v: print(f'  {m}: boş cevap'); continue
        print(f'  {m}: ses geldi'); b, mime = v
        if b[:4] == b'RIFF': return b
        hz = re.search(r'rate=(\d+)', mime); o = io.BytesIO(); w = wave.open(o, 'wb')
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(hz[1]) if hz else 24000); w.writeframes(b); w.close(); return o.getvalue()
    raise Kota('Hiçbir modelden ses alınamadı (büyük ihtimalle günlük kota). Alınan kayıtlar ses/ham/ içinde saklı; yarın aynı komut kaldığı yerden sürer.')

_kulak = None
def duy(yol):
    global _kulak
    if _kulak is None:
        from faster_whisper import WhisperModel
        _kulak = WhisperModel(os.environ.get('KULAK', 'medium'), device='cpu', compute_type='int8')
    s, _ = _kulak.transcribe(coz(yol, 16000), language='tr', word_timestamps=True, beam_size=5, condition_on_previous_text=False)
    return [(w.start, w.end, w.word.strip()) for q in s for w in q.words]

def hizala(kel, duyulan, sure):
    """Metindeki her kelimeye (başlangıç, bitiş); ikinci değer eşleşme oranı."""
    if not duyulan: return [], 0.0
    a, b = [duz(w) for w in kel], [duz(w[2]) for w in duyulan]; z = [None] * len(kel)
    for i, j, n in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(n): z[i + k] = duyulan[j + k][:2]
    oran = sum(x is not None for x in z) / len(z) - max(0, len(duyulan) / len(kel) - 1.15); i = 0   # fazladan okunan söz (ör. yönerge) oranı düşürür
    while i < len(z):
        if z[i] is not None: i += 1; continue
        j = i
        while j < len(z) and z[j] is None: j += 1
        s = z[i - 1][1] if i else duyulan[0][0]; e = max(s, z[j][0] if j < len(z) else min(sure, duyulan[-1][1])); boy = [max(1, len(w)) for w in kel[i:j]]; c = s
        for k, n in zip(range(i, j), boy): u = (e - s) * n / sum(boy); z[k] = (c, c + u); c += u
        i = j
    return z, oran

def sessiz_nokta(x, s, e):
    """İki replik arasındaki en uzun sessizliğin ortası (saniye); whisper kelime sonunu erken/geç verebildiği için ±0,35 sn bakar."""
    a, b = max(0, int((s - .35) * SR)), min(len(x), int((e + .35) * SR)); n = SR // 100
    if b - a < 4 * n: return (s + e) / 2
    g = np.array([np.sqrt(np.mean(x[i:i + n] ** 2)) for i in range(a, b - n, n)]); al = g < max(.004, np.percentile(np.abs(x), 95) * .06)
    en, i = (0, None), 0
    while i < len(al):
        j = i
        while j < len(al) and al[j]: j += 1
        if j - i > en[0]: en = (j - i, (i + j) / 2)
        i = max(j, i + 1)
    return (a + (en[1] if en[1] is not None else int(np.argmin(g))) * n) / SR

def main():
    p = argparse.ArgumentParser(); p.add_argument('bolum'); p.add_argument('--anlatici', default=ANLATICI); p.add_argument('--yenile', nargs='*', default=[]); p.add_argument('--dene', action='store_true'); p.add_argument('--yalniz-oku', action='store_true', help='yalnız Gemini kayıtlarını al, kesme işini sonraya bırak'); o = p.parse_args()
    B = o.bolum.rstrip('/'); satir = json.load(open(f'{B}/ses/anlatim.json')); G = gruplar(o.anlatici)
    if o.dene:
        os.makedirs(f'{B}/ses/deneme', exist_ok=True); N = [m for _, *s in satir for k, m in s if k == 'N']; m = '\n\n'.join([N[0], *N[5:8], N[-1]])
        for v in ADAYLAR: open(f'{B}/ses/deneme/{v}.wav', 'wb').write(istek(m, KADIN, v)); print(v, 'hazır')
        return
    # 1) replikleri gruplara ve isteklere böl
    par = {}
    for id_, *segs in satir:
        for i, (k, m) in enumerate(segs): par.setdefault(KARAKTER[k][0], []).append((id_, i, k, m))
    isler = []
    for g, L in par.items():
        kume, n = [], 0
        for x in L:
            w = len(x[3].split())
            if kume and n + w > SINIR: isler.append((g, kume)); kume, n = [], 0
            kume.append(x); n += w
        isler.append((g, kume))
    # 2) oku (kayıtlıysa istek atma), dinle, kes
    os.makedirs(f'{B}/ses/ham', exist_ok=True); cik, say = {}, {}
    print(f'{len(isler)} istek gerekiyor (kayıtlı olanlar hariç)')
    for g, kume in isler:
        say[g] = say.get(g, 0) + 1; ad = f'{g}{say[g]}'; ses, yon = G[g]; metin = '\n\n'.join(x[3] for x in kume)
        iz = hashlib.sha1((ses + yon + ORTAK + TARZ[g] + metin).encode()).hexdigest()[:10]; yol = f'{B}/ses/ham/{ad}-{iz}.wav'
        for deneme in range(2):
            if not os.path.exists(yol) or (ad in o.yenile and deneme == 0):
                b = istek(metin, yon, ses, TARZ[g]); open(yol, 'wb').write(b)
            if o.yalniz_oku: print(ad, ses, 'kaydedildi', flush=True); break
            x = coz(yol); kel = [w for q in kume for w in q[3].split()]; z, oran = hizala(kel, duy(yol), len(x) / SR)
            print(f'{ad} {ses}: {len(x)/SR:.0f} sn, metinle eşleşme %{oran*100:.0f}', flush=True)
            if oran >= ESIK: break
            os.replace(yol, yol + '.bozuk')
        else: sys.exit(f'{ad} iki kez de metni tutturamadı; çıktılar değiştirilmedi.')
        if o.yalniz_oku: continue
        kes, c = [max(0, z[0][0] - .25)], 0
        for q in kume[:-1]: c += len(q[3].split()); kes.append(sessiz_nokta(x, z[c - 1][1], z[c][0]))
        kes.append(len(x) / SR); c = 0
        for q, s, e in zip(kume, kes, kes[1:]): n = len(q[3].split()); cik[q[0], q[1]] = (q[2], x[int(s * SR):int(e * SR)], [[w, z[c + i][0] - s] for i, w in enumerate(q[3].split())]); c += n
    if o.yalniz_oku: return
    # 3) satırları kur
    bilgi, yaz = {}, {}
    for id_, *segs in satir:
        top, S, W, cur = [], [], [], 0.0
        for i in range(len(segs)):
            k, y, w = cik[id_, i]; t = KARAKTER[k][1]; h = TEMPO[k]
            if t != 1 or h != 1: y = np.frombuffer(ff('-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', f'asetrate={int(SR*t)},aresample={SR},atempo={h/t:.5f}', '-f', 'f32le', '-', veri=y.tobytes()), np.float32).copy()
            v = np.where(np.abs(y) > max(.008, np.percentile(np.abs(y), 99) * .05))[0]
            if len(v) < SR * .1: sys.exit(f'{id_} repliği boş çıktı; çıktılar değiştirilmedi.')
            a, b = max(0, v[0] - int(.05 * SR)), min(len(y), v[-1] + int(.14 * SR)); y = y[a:b].copy(); f = int(.02 * SR); y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
            y = np.clip(y * .085 / np.sqrt(np.mean(y[np.abs(y) > .01] ** 2)), -.97, .97); L = len(y) / SR
            if i: top.append(np.zeros(int(.38 * SR), np.float32)); cur += .38
            S.append([k, round(cur, 3), round(cur + L, 3)]); W += [[re.sub(r'^\W+|\W+$', '', q), round(cur + min(L, max(0, u / h - a / SR)), 3)] for q, u in w]; top.append(y); cur += L
        y = np.concatenate(top).astype(np.float32); n = SR // 25; e = np.array([np.sqrt(np.mean(y[i:i + n] ** 2)) for i in range(0, len(y), n)]); yaz[id_] = y
        bilgi[id_] = {'d': round(len(y) / SR, 3), 's': S, 'w': W, 'z': [int(v) for v in np.clip((e / np.percentile(e, 95) - .08) / .92, 0, 1) * 99]}
    os.makedirs(f'{B}/ses/satirlar', exist_ok=True)
    for id_, y in yaz.items(): ff('-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-b:a', '160k', f'{B}/ses/satirlar/{id_}.mp3', veri=y.tobytes())
    js = lambda ad, q: f'// otomatik: scriptler/seslendir.py\n(function(){{const X={json.dumps(q, ensure_ascii=False)};if(typeof module!=="undefined"&&module.exports)module.exports=X;else globalThis.{ad}=X;}})();\n'
    json.dump(bilgi, open(f'{B}/animasyon/narration.json', 'w'), ensure_ascii=False)
    open(f'{B}/animasyon/narration.js', 'w').write(js('NARR', {k: {a: v[a] for a in 'dsw'} for k, v in bilgi.items()})); open(f'{B}/animasyon/zarf.js', 'w').write(js('ZARF', {k: v['z'] for k, v in bilgi.items()}))
    print('tamam:', len(bilgi), 'satır,', round(sum(v['d'] for v in bilgi.values())), 'sn')
if __name__ == '__main__':
    try: main()
    except Kota as e: sys.exit(str(e))
