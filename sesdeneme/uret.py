import os,json,base64,re,time,requests,subprocess,difflib,sys
import numpy as np
from faster_whisper import WhisperModel
K=os.environ['GEMINI_API_KEY'];U='https://generativelanguage.googleapis.com/v1beta/models/';H={'x-goog-api-key':K}
nrm=lambda s:re.sub(r'[^\wçğıöşüâ]','',s.replace('İ','i').replace('I','ı').lower())
W=WhisperModel('medium',compute_type='int8');os.makedirs('cikti',exist_ok=True)
yon=open('sesdeneme/yonerge.txt',encoding='utf-8').read().strip()+' Sadece şu metni seslendir: '
for b in sys.argv[1:]:
    M=json.load(open(f'sesdeneme/{b}.json'));T=[w for _,t in M for w in t.split()];tam=' '.join(t for _,t in M);eniyi=None
    for m in ['gemini-3.1-flash-tts-preview','gemini-3.1-flash-tts-preview','gemini-2.5-flash-preview-tts']:
        hazir=f'sesdeneme/{b}.mp3'
        r=None if os.path.exists(hazir) and eniyi is None else requests.post(U+m+':generateContent',headers=H,timeout=240,json={'contents':[{'parts':[{'text':yon+tam}]}],'generationConfig':{'responseModalities':['AUDIO'],'speechConfig':{'voiceConfig':{'prebuiltVoiceConfig':{'voiceName':'Fenrir'}}}}})
        if r is None: subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-i',hazir,'h.wav'],check=True)
        elif not r.ok: print(b,m,r.status_code,r.text[:200].replace('\n',' '));time.sleep(25);continue
        if r is not None:
            try:p=r.json()['candidates'][0]['content']['parts'][0]['inlineData']
            except Exception: print(b,m,'bos');continue
            sr=int((re.search(r'rate=(\d+)',p['mimeType']) or [0,24000])[1]);open('h.pcm','wb').write(base64.b64decode(p['data']))
            subprocess.run(['ffmpeg','-nostdin','-v','error','-y','-f','s16le','-ar',str(sr),'-ac','1','-i','h.pcm','h.wav'],check=True)
        a=np.frombuffer(subprocess.run(['ffmpeg','-nostdin','-v','error','-i','h.wav','-ar','16000','-f','f32le','-'],capture_output=True,check=True).stdout,np.float32)
        s,_=W.transcribe(a,language='tr',word_timestamps=True,beam_size=5,condition_on_previous_text=False,vad_filter=False);d=[(x.start,x.end,x.word.strip()) for q in s for x in q.words]
        sm=difflib.SequenceMatcher(None,[nrm(x) for x in T],[nrm(x[2]) for x in d],autojunk=False);Z=[None]*len(T)
        for i,j,n in sm.get_matching_blocks():
            for q in range(n): Z[i+q]=[d[j+q][0],d[j+q][1]]
        oran=sum(z is not None for z in Z)/len(T)-max(0,len(d)/len(T)-1.12);i=0
        while i<len(Z):
            if Z[i] is None:
                j=i
                while j<len(Z) and Z[j] is None:j+=1
                s0=Z[i-1][1] if i else d[0][0];s1=Z[j][0] if j<len(Z) else d[-1][1];L=[max(1,len(x)) for x in T[i:j]];c=s0
                for q,l in zip(range(i,j),L): Z[q]=[c,c+(s1-s0)*l/sum(L)];c=Z[q][1]
                i=j
            else:i+=1
        print('SONUC',b,m,'eslesme',round(oran,2),'sure',round(len(a)/16000,1),'|',' '.join(x[2] for x in d))
        if eniyi is None or oran>eniyi: eniyi=oran;os.replace('h.wav',f'cikti/{b}.wav');json.dump([[*z,w] for z,w in zip(Z,T)],open(f'cikti/{b}.json','w'),ensure_ascii=False)
        if oran>.78: break
