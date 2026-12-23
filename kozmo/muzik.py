import json,wave,sys,importlib.util,numpy as np
b=sys.argv[1];sp=importlib.util.spec_from_file_location('e',b+'/efekt.py');E=importlib.util.module_from_spec(sp);sp.loader.exec_module(E)
SR=48000;z=json.load(open(b+'/zaman.json'));Ks=[k for k,_ in json.load(open(b+'/metin.json'))];B={};S={};q=.3
for k in Ks: B[k]=q;q+=z[k]['sure']+E.PAY.get(k,.15);S[k]=q
DUR=q+E.KUYRUK;N=int(DUR*SR);rng=np.random.default_rng(5);M=np.zeros((N,2));V=np.zeros(N);F=np.zeros((N,2))
kuc=lambda s:s.replace('İ','i').replace('I','ı').lower()
def ne(k,s,n=0): return B[k]+[w[0] for w in z[k]['soz'] if kuc(w[2]).startswith(s)][n]
def koy(b,x,t,g=1,p=0):
    i=max(0,int(t*SR));x=x[:max(0,N-i)]
    if b.ndim==1:b[i:i+len(x)]+=x*g
    else:b[i:i+len(x),0]+=x*g*np.sqrt((1-p)/2)*1.41;b[i:i+len(x),1]+=x*g*np.sqrt((1+p)/2)*1.41
f=lambda m:440*2**((m-69)/12);T=lambda d:np.arange(int(d*SR))/SR
def lp(x,c): X=np.fft.rfft(x);h=np.fft.rfftfreq(len(x),1/SR);return np.fft.irfft(X/(1+(h/c)**4),len(x))
gur=lambda d:rng.standard_normal(int(d*SR));uc=lambda t,d,a,r:np.minimum(1,t/a)*np.minimum(1,np.maximum(0,(d-t)/r))
def bas(m,d): t=T(d);h=f(m);return (np.sin(2*np.pi*h*t)+.45*np.sin(4*np.pi*h*t)*np.exp(-t*7))*np.exp(-t*2.6)*uc(t,d,.006,.04)
def vib(m,d=1.6): t=T(d);h=f(m);return (np.sin(2*np.pi*h*t)+.28*np.sin(2*np.pi*4*h*t)*np.exp(-t*9))*np.exp(-t*2.2)*(1+.25*np.sin(2*np.pi*5*t))*uc(t,d,.003,.05)
def yay(m,d):
    t=T(d);x=np.zeros(len(t))
    for c in(-.07,0,.08):
        ph=2*np.pi*np.cumsum(f(m+c)*(1+.003*np.sin(2*np.pi*5.1*t+c*40)))/SR
        x+=sum(np.sin(k*ph)/k**1.6 for k in range(1,7))
    return x*uc(t,d,.7,.8)/3
def flut(m,d): t=T(d);ph=2*np.pi*np.cumsum(f(m)*(1+.006*np.sin(2*np.pi*5.2*t)*np.minimum(1,t/.3)))/SR;return (np.sin(ph)+.18*np.sin(2*ph)+.06*np.sin(3*ph))*uc(t,d,.06,.12)
be=60/92;ak=[(45,[57,60,64,71]),(41,[57,60,64,65]),(38,[57,60,62,65]),(40,[56,59,62,64])];bar=4*be;n=0
mel=[[(0,76,1.5),(2,74,.5),(2.5,72,1.3)],[(.5,71,1),(2,69,1.8)],[(0,74,1.5),(2,72,.5),(2.5,69,1.3)],[(1,71,2.6)]]
while n*bar<DUR-1.4:
    r,c=ak[n%4];t=n*bar;[koy(M,yay(m,bar+.8),t,.045,-.5+.33*i) for i,m in enumerate(c)]
    for o,m,d in((0,r,1.6),(1.67,r,.4),(2,r+7,1.4),(3.67,r+12 if n%2 else r+4,.35)):koy(M,bas(m-12,d*be+.1),t+o*be,.42)
    for i in range(4):
        x=lp(gur(.26),3800)*np.sin(np.pi*T(.26)/.26)**1.6;koy(M,x,t+i*be,.07,.2 if i%2 else -.2)
        if i%2: h=gur(.05);koy(M,(h-lp(h,6500))*np.exp(-T(.05)*70),t+i*be,.12,.3)
    for i,o in enumerate((.67,1.67,2.67,3.33)):koy(M,vib(c[(i+n)%4]+12),t+o*be,.055,.4-.25*i)
    if n%8>=4 or n<1:
        for o,m,d in mel[n%4]:
            if t+o*be<DUR-2:koy(M,flut(m,d*be),t+o*be,.05,-.15)
    n+=1
son=DUR-1.3;M[int(son*SR):]*=np.exp(-np.arange(N-int(son*SR))/SR*5)[:,None];[koy(M,vib(m,1.3),son,.09) for m in(57,64,69,72,76)]
for a,c in E.sus(ne,B,S): i,j=int(a*SR),int(c*SR);M[i:j]*=.12
kopf=lambda:np.sin(2*np.pi*(55*T(.7)+3*(1-np.exp(-T(.7)*25))))*np.exp(-T(.7)*7)+lp(gur(.7),1800)*np.exp(-T(.7)*40)*.7
def vus(d=.6,a=500,c=3500):x=gur(d);t=T(d);return (lp(x,a)*(1-t/d)+lp(x,c)*t/d)*np.sin(np.pi*t/d)**2
can=lambda m,d=1.3:sum(np.sin(2*np.pi*f(m)*k*T(d))*np.exp(-T(d)*(3+k)) for k in(1,2.76,5.4))
tik=lambda:(lambda x:x-lp(x,2500))(gur(.02))*np.exp(-T(.02)*200)
def mamut(): t=T(1.2);h=230+170*np.sin(np.pi*np.minimum(1,t/.9))+30*np.sin(2*np.pi*23*t);ph=2*np.pi*np.cumsum(h)/SR;return sum(np.sin(k*ph)/k for k in range(1,10))*uc(t,1.2,.08,.5)*.4
for k in Ks[:-1]:koy(F,vus(),S[k]-.15,.45)
for t,ad,g,*a in E.efekt(ne,B,S):koy(F,{'kopf':kopf,'vus':vus,'can':can,'tik':tik,'mamut':mamut}[ad](*a),t,g)
for k in Ks:
    w=wave.open(f'{b}/{k}.wav');a=np.frombuffer(w.readframes(w.getnframes()),np.int16)/32768;sr=w.getframerate();koy(V,np.interp(np.arange(int(len(a)*SR/sr))*sr/SR,np.arange(len(a)),a),B[k])
V/=np.sqrt(np.mean(V[np.abs(V)>.01]**2))/.16;e=np.clip(np.convolve(np.abs(V),np.ones(9600)/9600,'same')/.06,0,1);M/=np.abs(M).max()
x=np.tanh((V[:,None]+M*(.50-.30*e)[:,None]+F*.4)*.9);w=wave.open(b+'/mix.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((x/np.abs(x).max()*.9*32767).astype(np.int16).tobytes());print(DUR)
