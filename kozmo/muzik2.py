# Okyanus dizisi sesi: yumusak ekli anlatim + kesintisiz su alti muzigi + efekt
import json,wave,sys,subprocess,importlib.util,numpy as np
b=sys.argv[1];SR=48000;A=44100;rng=np.random.default_rng(7)
src=open('muzik.py').read();exec(src[src.index('f=lambda m'):src.index('be=60/92')]);exec(src[src.index('kopf=lambda'):src.index('for k in Ks[:-1]')])
u=open('uzun_ses.py').read();exec(u[u.index('def sesler(b)'):u.index("U=yukle('u')")])
sp=importlib.util.spec_from_file_location('e',b+'/efekt.py');E=importlib.util.module_from_spec(sp);sp.loader.exec_module(E)
kuc=lambda s:s.replace('İ','i').replace('I','ı').lower();z=json.load(open(b+'/zaman.json'));K=[k for k,_ in json.load(open(b+'/metin.json'))];B={};S={};q=.3
for k in K:B[k]=q;q+=z[k]['sure']+E.PAY.get(k,.15);S[k]=q
DUR=q+E.KUYRUK;N=int(DUR*SR);M=np.zeros((N,2));V=np.zeros(N);F=np.zeros((N,2));duck=np.ones(N)
ne=lambda k,s,n=0:B[k]+[w[0] for w in z[k]['soz'] if kuc(w[2]).startswith(s)][n]
exec(u[u.index('def koy('):u.index("US=sesler('u')")]);exec(u[u.index('def kis('):u.index("S={'kopf'")])
def kopuk(d=1.6):
    x=np.zeros(int(d*SR))
    for i in range(22):
        t0=rng.random()*(d-.2);L=.05+.09*rng.random();t=T(L);h=300+900*rng.random();y=np.sin(2*np.pi*(h*t+h*2.2*t*t/L/2))*np.sin(np.pi*t/L)**2*(.3+.7*rng.random());i0=int(t0*SR);x[i0:i0+len(y)]+=y[:len(x)-i0]
    return x*.35
def sonar(d=2.2):t=T(d);h=f(86);s=lambda q:np.where(t>q,np.sin(2*np.pi*h*(t-q))*np.exp(-np.maximum(0,t-q)*3.2)*np.minimum(1,np.maximum(0,t-q)/.006),0);return s(0)+.35*s(.38)+.15*s(.76)
def dalis(d=1.8):t=T(d);x=gur(d);return (lp(x,2600)*np.exp(-t*2.6)+lp(x,300)*2.2*np.minimum(1,t/.3)*np.exp(-t*1.2))*uc(t,d,.03,.5)*.6
be=60/84;bar=4*be;n=0;ak=[(38,[57,60,65,72]),(34,[57,62,65,69]),(41,[57,60,64,69]),(36,[55,60,64,67])];mel=[[(0,77,2),(2.5,76,1.2)],[(0,74,1.5),(2,72,1.6)],[(.5,72,1),(2,76,1.8)],[(0,74,1.2),(1.5,72,2)]]
while n*bar<DUR-1.6:
    t=n*bar;r,c=ak[n%4];[koy(M,yay(m,bar+1.2),t,.055,-.5+.33*i) for i,m in enumerate(c)]
    for o,m,d in((0,r,1.9),(2,r+7,1.6)):koy(M,bas(m,d*be+.2),t+o*be,.36)
    for i in range(8):koy(M,vib(c[(i*3+n)%4]+12,2.0),t+i*be/2,.036 if i%2 else .052,.6*np.sin(i*1.7+n))
    for i in (1,3):h=gur(.05);koy(M,(h-lp(h,6500))*np.exp(-T(.05)*70),t+i*be,.06,.3)
    if n%8>=4 or n==0:[koy(M,flut(m,d*be),t+o*be,.05,-.15) for o,m,d in mel[n%4]]
    n+=1
r=int(1.6*SR);M[-r:]*=np.cos(np.linspace(0,np.pi/2,r))[:,None]**2;[koy(M,vib(m,1.6),DUR-1.8,.08) for m in(57,65,69,72,77)]
for a,c in E.sus(ne,B,S):kis(a,c)
J=getattr(E,'JD',0)
if J:
    j0=int((S['k']-J)*SR);jm=np.load('jen/kisa_m.npy');jv=np.load('jen/kisa_v.npy');r1=int(.45*SR);r2=int(.8*SR);w=np.ones(N);w[j0:j0+r1]=np.cos(np.linspace(0,np.pi/2,r1))**2;j1=j0+len(jm);w[j0+r1:j1-r2+int(.15*SR)]=0;w[j1-r2+int(.15*SR):j1+int(.15*SR)]=np.sin(np.linspace(0,np.pi/2,r2))**2;duck*=w
for k in K[:-1]:koy(F,vus(),S[k]-.15,.34)
FX={'kopf':kopf,'vus':vus,'can':can,'tik':tik,'kopuk':kopuk,'sonar':sonar,'dalis':dalis}
for t,ad,g,*ar in E.efekt(ne,B,S):koy(F,FX[ad](*ar),t,g)
for k,P in sesler(b).items():
    for o,x in P:koy(V,rs(x),B[k]+o)
JS=np.zeros((N,2))
if J:JS[j0:j0+len(jm)]+=jm*.62;
V/=np.sqrt(np.mean(V[np.abs(V)>.01]**2))/.16;e=np.clip(np.convolve(np.abs(V),np.ones(9600)/9600,'same')/.06,0,1);k=int(.25*SR);cs=np.cumsum(np.r_[0,e]);e=(cs[np.minimum(N,np.arange(N)+k)]-cs[np.maximum(0,np.arange(N)-k)])/(2*k);M/=np.abs(M).max()
if J:JS[j0:j0+len(jv)]+=jv[:,None]
x=np.tanh((V[:,None]+M*(duck*(.48-.27*e))[:,None]+F*.4+JS)*.9);w=wave.open(b+'/mix.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((x/np.abs(x).max()*.9*32767).astype(np.int16).tobytes())
print('sure',round(DUR,2),'| seste ani sicrama',int((np.abs(np.diff(V))>.45).sum()))
D=np.abs(np.diff(V));mx=[]
for k,P in sesler(b).items():
    for o,xx in P:
        for tt in(B[k]+o,B[k]+o+len(xx)/A):
            i=int(tt*SR);mx.append(D[max(0,i-240):i+240].max())
print('ek yerlerinde en buyuk adim',round(float(max(mx)),3),'| konusmanin kendi en buyuk adimi',round(float(D.max()),3))
g=np.sqrt(np.convolve((x**2).mean(1),np.ones(4800)/4800,'same'));print('en sessiz 0.1 sn (ilk/son 1.5 sn haric) dB',round(20*np.log10(g[int(1*SR):-int(1.5*SR)].min()),1))
gg=20*np.log10(g+1e-6);ix=[i/10 for i in range(5,int(DUR*10)-15) if gg[int(i/10*SR)]<-34];print('-34 dB alti anlar:',ix)
