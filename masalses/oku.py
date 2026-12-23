"""masalses/is.json içindeki metinleri Gemini TTS ile okur -> cikti/<ad>.wav. Kanala hiçbir şey yüklemez."""
import json, os, time
import seslendir as S
os.makedirs('cikti', exist_ok=True)
for i in json.load(open('masalses/is.json'))['is']:
    try: b = S.istek(i['metin'], i['yon'], i['ses'], i['tarz'])
    except S.Kota as e: print('olmadı', i['ad'], e); break
    open(f"cikti/{i['ad']}.wav", 'wb').write(b); print('tamam', i['ad'], i['ses'], len(b), flush=True); time.sleep(8)
