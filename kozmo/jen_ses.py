# Jenerik sesi. kullanim: jen_ses.py  -> jen/kisa.wav, jen/tam.wav
import json,wave,subprocess,numpy as np
SR=48000;A=44100;rng=np.random.default_rng(3);b='jen'
src=open('muzik.py').read();exec(src[src.index('f=lambda m'):src.index('be=60/92')]);exec(src[src.index('kopf=lambda'):src.index('for k in Ks[:-1]')])
u=open('uzun_ses.py').read();exec(u[u.index('def sesler(b)'):u.index("U=yukle('u')")])
def yukselis(d):t=T(d);x=gur(d);return (lp(x,900)*(1-t/d)+lp(x,5200)*t/d)*(t/d)**2.2
def pirinc(m,d):t=T(d);ph=2*np.pi*np.cumsum(f(m)*(1+.004*np.sin(2*np.pi*5.4*t)*np.minimum(1,t/.4)))/SR;p=1.5-.55*np.minimum(1,t/.12);return sum(np.sin(k*ph)/k**p for k in range(1,9))*uc(t,d,.025,.35)
VO=sesler('jen')
def yap(ad,DUR,pat,har,adim,sl,V0):
    global N;N=int(DUR*SR);M=np.zeros((N,2));V=np.zeros(N);exec(u[u.index('def koy('):u.index("US=sesler('u')")],globals());k=globals()['koy']
    k(M,yukselis(max(.12,pat+.05)),0,.5);k(M,kopf(),pat,.85);k(M,vus(.6,300,4500),pat-.05,.5)
    for i,m in enumerate((69,72,76,79,84)):  # Kozmo imzasi: 5 harf, 5 nota
        t=har+i*adim+.16;k(M,vib(m,1.5),t,.26,-.5+.25*i);k(M,can(m+12,.9),t,.055,-.5+.25*i);k(M,tik(),t,.12)
    for m in(45,57,64,69,73,76):k(M,pirinc(m,DUR-sl+.05),sl-.02,.040,(m%5-2)*.2)
    k(M,bas(45,1.4),sl-.02,.5);k(M,kopf(),sl-.02,.5)
    [k(M,can(m,1.2),sl+.9+i*.07,.05,.3) for i,m in enumerate((88,93,97)) if DUR-sl>1.6]
    for kk,t0 in V0.items():
        for o,x in VO[kk]:k(V,rs(x),t0+o)
    V=V/np.sqrt(np.mean(V[np.abs(V)>.01]**2))*.16;e=np.clip(np.convolve(np.abs(V),np.ones(9600)/9600,'same')/.06,0,1);M=M/np.abs(M).max()*.62*(1-.5*e)[:,None];r=int(.35*SR);M[-r:]*=np.cos(np.linspace(0,np.pi/2,r))[:,None]**2
    np.save(f'jen/{ad}_m.npy',M.astype(np.float32));np.save(f'jen/{ad}_v.npy',V.astype(np.float32));x=np.tanh((M+V[:,None])*.9);w=wave.open(f'jen/{ad}.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((x/np.abs(x).max()*.9*32767).astype(np.int16).tobytes());print(ad,DUR)
z=json.load(open('jen/zaman.json'));print({k:v['sure'] for k,v in z.items()})
KS=round(1.0+z['b']['sure']+.35,2);yap('kisa',KS,.12,.42,.07,1.05,{'b':1.0});TA=2.0;TB=TA+z['a']['sure']+.12;TS=round(TB+z['b']['sure']+1.0,2);yap('tam',TS,1.0,1.9,.13,3.0,{'a':TA,'b':TB});json.dump({'kisa':KS,'tam':TS,'a':TA,'b':TB},open('jen/sure.json','w'))
