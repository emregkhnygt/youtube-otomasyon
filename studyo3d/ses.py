import sys,json,os,certifi; sys.path.insert(0,'/home/claude/youtube-otomasyon')
ca=os.path.expanduser('~/.ccr/ca-bundle.crt'); certifi.where=lambda:ca
import ssl; o=ssl.create_default_context
ssl.create_default_context=lambda *a,**k:o(cafile=ca)
from src import tts,audiofx; from src.config import load_config; from pathlib import Path
cfg=load_config(); cfg['humanize']['enabled']=False
import wave,numpy as np
def sik(src,dst,w,bos=.20):
    f=wave.open(str(src)); sr,ch=f.getframerate(),f.getnchannels(); a=np.frombuffer(f.readframes(f.getnframes()),np.int16).reshape(-1,ch); n=len(a)
    env=np.convolve(np.abs(a[:,0].astype(float)),np.ones(int(sr*.02))/int(sr*.02),'same'); ses=env>90
    keep=np.ones(n,bool); i=0; lim=int(sr*bos)
    idx=np.flatnonzero(ses); keep[:max(0,idx[0]-int(.03*sr))]=False; keep[min(n,idx[-1]+int(.12*sr)):]=False
    g=np.flatnonzero(np.diff(idx)>lim)
    for k in g: keep[idx[k]+lim//2:idx[k+1]-lim//2]=False
    c=np.cumsum(keep)/sr; m=lambda t:float(c[min(n-1,max(0,int(t*sr)))])
    o=wave.open(str(dst),'wb'); o.setnchannels(ch); o.setsampwidth(2); o.setframerate(sr); o.writeframes(a[keep].tobytes()); return [(m(x),m(y),z) for x,y,z in w]
V=sys.argv[1]; D=Path(sys.argv[2]); D.mkdir(exist_ok=True); R=sys.argv[3]; out={}
for k,t in json.load(open('metin.json')):
    w=tts.synthesize(t,V,R,D/f'{k}h.wav',cfg=cfg,pitch='+0Hz'); audiofx.apply_voice_fx(D/f'{k}h.wav',D/f'{k}f.wav',cfg); w=sik(D/f'{k}f.wav',D/f'{k}.wav',w); out[k]={'sure':tts.probe_duration(D/f'{k}.wav'),'soz':w}
json.dump(out,open(D/'zaman.json','w'),ensure_ascii=False); print({k:round(v['sure'],1) for k,v in out.items()},sum(v['sure'] for v in out.values()),out['s1']['soz'][:4])
