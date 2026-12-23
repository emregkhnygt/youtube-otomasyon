import json,sys,subprocess,wave,numpy as np
d=sys.argv[1]+'/';b=d[:-1];SR=44100
a=np.frombuffer(subprocess.run(['ffmpeg','-nostdin','-v','error','-i',f'{d}{b}.wav','-af','highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=1.5','-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout,np.float32)
W=json.load(open(f'{d}{b}.json'));M=json.load(open(d+'metin.json'));h=int(.01*SR);en=np.sqrt(np.convolve(a**2,np.ones(h*2)/(h*2),'same'));ses=en>.012;z={};i=0
def cut(x,w,lim=.42):  # uzun sessizlikleri kisalt
    s=np.sqrt(np.convolve(x**2,np.ones(h*2)/(h*2),'same'))>.012;ix=np.flatnonzero(s);keep=np.ones(len(x),bool);L=int(lim*SR)
    for g in np.flatnonzero(np.diff(ix)>L): keep[ix[g]+L//2:ix[g+1]-L//2]=False
    c=np.cumsum(keep)/SR;m=lambda t:float(c[min(len(x)-1,max(0,int(t*SR)))]);return x[keep],[[m(p),m(q),r] for p,q,r in w]
for n,(k,t) in enumerate(M):
    T=t.split();w=W[i:i+len(T)];i+=len(T);s=max(0,w[0][0]-.15) if n else 0
    if n and s<sonu: s=(sonu+w[0][0])/2 if w[0][0]>sonu else sonu
    e=(W[i][0]-.05) if i<len(W) else len(a)/SR;ix=np.flatnonzero(ses[int(s*SR):int(e*SR)]);s0=s+max(0,ix[0]/SR-.04);e0=min(e,s+ix[-1]/SR+.10);sonu=e0
    x,ww=cut(a[int(s0*SR):int(e0*SR)].copy(),[[max(0,p-s0),q-s0,r] for p,q,r in w]);f=int(.012*SR);x[:f]*=np.linspace(0,1,f);x[-f:]*=np.linspace(1,0,f);x*=.6/np.abs(x).max()
    o=wave.open(f'{d}{k}.wav','wb');o.setnchannels(1);o.setsampwidth(2);o.setframerate(SR);o.writeframes((x*32767).astype(np.int16).tobytes());o.close()
    q=SR//24;ev=np.array([np.sqrt(np.mean(x[j:j+q]**2)) for j in range(0,len(x),q)]);z[k]={'sure':len(x)/SR,'soz':ww,'zarf':[round(float(c),2) for c in np.clip(ev/np.percentile(ev,92),0,1)]};print(k,round(len(x)/SR,2))
json.dump(z,open(d+'zaman.json','w'),ensure_ascii=False)
