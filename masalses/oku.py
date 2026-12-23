"""masalses/is.json içindeki metinleri Gemini TTS ile okur -> cikti/<ad>.wav. Kanala hiçbir şey yüklemez."""
import base64, json, os, re, time, wave, requests
B = 'https://generativelanguage.googleapis.com/v1beta/models'
H = {'x-goog-api-key': os.environ['GEMINI_API_KEY']}
r = requests.get(B + '?pageSize=1000', headers=H, timeout=60)
var = [m['name'].split('/')[-1] for m in r.json().get('models', [])]
print('modeller', [m for m in var if 'tts' in m])
isl = json.load(open('masalses/is.json')); os.makedirs('cikti', exist_ok=True)
# Kanalın günlük Shorts'unun kullandığı iki model listede en sonda: kotası ona kalsın
MODEL = [m for m in isl['model'] if m in var]
for i in isl['is']:
    for m in list(MODEL):
        for d in range(3):
            r = requests.post(f'{B}/{m}:generateContent', headers=H, timeout=400, json={'contents': [{'parts': [{'text': i['yon'] + i['metin']}]}], 'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': i['ses']}}}}})
            if r.status_code not in (429, 500, 503) or 'PerDay' in r.text: break
            print('bekle', i['ad'], m, r.status_code); time.sleep(35)
        if not r.ok:
            print('olmadı', i['ad'], m, r.status_code, re.sub(r'\s+', ' ', r.text)[:260])
            if 'PerDay' in r.text or r.status_code in (400, 404): MODEL.remove(m)
            continue
        try: p = r.json()['candidates'][0]['content']['parts'][0]['inlineData']
        except Exception: print('boş', i['ad'], m); continue
        b = base64.b64decode(p['data']); f = f"cikti/{i['ad']}.wav"
        if b[:4] == b'RIFF': open(f, 'wb').write(b)
        else:
            q = re.search(r'rate=(\d+)', p.get('mimeType') or ''); w = wave.open(f, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(q[1]) if q else 24000); w.writeframes(b); w.close()
        print('tamam', i['ad'], i['ses'], m, len(b)); break
    time.sleep(8)
