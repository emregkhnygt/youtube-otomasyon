import os,json,base64,wave,re,time,requests
K=os.environ['GEMINI_API_KEY'];U='https://generativelanguage.googleapis.com/v1beta/';H={'x-goog-api-key':K}
ms=[m['name'] for m in requests.get(U+'models?pageSize=1000',headers=H,timeout=60).json().get('models',[]) if 'tts' in m['name']]
print('modeller',ms); os.makedirs('cikti',exist_ok=True)
metin=' '.join(t for _,t in json.load(open('sesdeneme/metin.json')))
yon='Sen mahallede çay içerken arkadaşına ilginç bir olay anlatan, sıcak, esprili bir Türk abisin. İstanbul Türkçesiyle, doğal, canlı ve meraklı anlat; soruları merakla sor, "Domates!" ve "Sebze!" kelimelerini komik bir sürpriz gibi patlat. Haber spikeri gibi okuma. Tempolu konuş. Sadece şu metni seslendir: '
ms.sort(key=lambda m:('flash' not in m,m),reverse=False)
for v in ['Puck','Charon','Fenrir','Achird','Sadaltager']:
    for m in ms:
        ok=False
        for d in range(2):
            r=requests.post(U+m+':generateContent',headers=H,timeout=180,json={'contents':[{'parts':[{'text':yon+metin}]}],'generationConfig':{'responseModalities':['AUDIO'],'speechConfig':{'voiceConfig':{'prebuiltVoiceConfig':{'voiceName':v}}}}})
            if r.ok:
                try:p=r.json()['candidates'][0]['content']['parts'][0]['inlineData']
                except Exception: print(v,m,'bos cevap'); continue
                sr=int((re.search(r'rate=(\d+)',p['mimeType']) or [0,24000])[1]);b=base64.b64decode(p['data'])
                w=wave.open(f'cikti/{v}.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(sr);w.writeframes(b);w.close();print(v,m,'tamam',len(b)/2/sr);ok=True;break
            print(v,m,r.status_code,r.json().get('error',{}).get('message','')[:160]); 
            if r.status_code==429: time.sleep(25)
            else: break
        if ok: break
    time.sleep(21)
