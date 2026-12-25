# Noel jenerigi ve sunucu kadrosu sesi
import json,wave,numpy as np
s=open('jen_ses.py').read();b='noel';exec(s[:s.index("VO=sesler('jen')")])
def zil(d=.16):t=T(d);return sum(np.sin(2*np.pi*q*t+i) for i,q in enumerate((4180,5230,6320,7410)))*np.exp(-t*26)*.25
def yaz(ad,DUR,M,V):
    V=V/np.sqrt(np.mean(V[np.abs(V)>.01]**2))*.16;e=np.clip(np.convolve(np.abs(V),np.ones(9600)/9600,'same')/.06,0,1);M=M/np.abs(M).max()*.6*(1-.55*e)[:,None];r=int(.3*SR);M[-r:]*=np.cos(np.linspace(0,np.pi/2,r))[:,None]**2;x=np.tanh((M+V[:,None])*.9);w=wave.open(ad,'wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((x/np.abs(x).max()*.9*32767).astype(np.int16).tobytes());print(ad,round(DUR,2))
def ac(D):
    global N,M,V;N=int(D*SR);M=np.zeros((N,2));V=np.zeros(N);exec(u[u.index('def koy('):u.index("US=sesler('u')")],globals())
z=json.load(open('noel/zaman.json'));VO=sesler('noel');na=1.3;nb=na+z['a']['sure']+.1;DUR=round(nb+z['b']['sure']+.55,2);json.dump({'noel':DUR,'na':na,'nb':nb},open('noel/sure.json','w'));ac(DUR)
for i in range(int(DUR/.14)):koy(M,zil(),i*.14,.20 if i%2==0 else .11,.7*np.sin(i*.5))
koy(M,vus(1.4,300,3500),.1,.5);koy(M,kopf(),1.3,.7)
for i,m in enumerate((69,72,76,79,84)):t=1.95+i*.10+.16;koy(M,vib(m,1.5),t,.26,-.5+.25*i);koy(M,can(m+12,.9),t,.055)
for t0,c in((0,(57,60,64,69)),(1.95,(62,65,69,74)),(3.1,(55,59,62,67)),(na+z['a']['sure'],(60,64,67,72))):
    for i,m in enumerate(c):koy(M,yay(m,1.7),t0,.06,-.4+.27*i)
for m in(45,57,64,69,73,76):koy(M,pirinc(m,max(.8,DUR-nb-.2)),nb+.1,.028)
for k,t0 in(('a',na),('b',nb)):
    for o,x in VO[k]:koy(V,rs(x),t0+o)
yaz('noel/mix.wav',DUR,M,V)
b='kadro';z=json.load(open('kadro/zaman.json'));VO=sesler('kadro');q=0;B=[]
for k in 'abcde':B.append(round(q,3));q+=z[k]['sure']+.85
DUR=round(q+.3,2);json.dump({'bas':B,'dur':DUR},open('kadro/sure.json','w'));ac(DUR);be=60/104;n=0
while n*be<DUR-.4:
    c=[(57,60,64,69),(53,57,60,65),(60,64,67,72),(55,59,62,67)][(n//4)%4];koy(M,bas(c[0]-(12 if c[0]>54 else 0) if n%2==0 else c[2]-12,.5),n*be,.4)
    for i in(0,.5):koy(M,vib(c[(n+int(i*2))%4]+12,.8),(n+i)*be,.05,.4*np.sin(n))
    h=gur(.05);koy(M,(h-lp(h,6500))*np.exp(-T(.05)*70),(n+.5)*be,.08,.3);n+=1
for i,k in enumerate('abcde'):
    if i:koy(M,vus(.6,300,4500),B[i]-.1,.5)
    koy(M,kopf(),B[i]+.25,.45);koy(M,can(76+i*2,1.0),B[i]+.5,.08)
    for o,x in VO[k]:koy(V,rs(x),B[i]+.35+o)
yaz('kadro/mix.wav',DUR,M,V)
