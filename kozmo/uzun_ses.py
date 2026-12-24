# Uzun video sesi: yumuşak ekli anlatım + tek parça müzik + efekt
import json,re,wave,subprocess,importlib.util,types,numpy as np
SR=48000;A=44100
src=open('muzik.py').read();ust=src[src.index('f=lambda m'):src.index('be=60/92')];ef=src[src.index('kopf=lambda'):src.index('for k in Ks[:-1]')]
rng=np.random.default_rng(5);exec(ust);exec(ef)
kuc=lambda s:s.replace('İ','i').replace('I','ı').lower()
def yukle(b):
    E=types.SimpleNamespace(PAY={},KUYRUK=0,sus=lambda *a:[],efekt=lambda *a:[])
    if b!='u': sp=importlib.util.spec_from_file_location('e'+b,b+'/efekt.py');E=importlib.util.module_from_spec(sp);sp.loader.exec_module(E)
    z=json.load(open(b+'/zaman.json'));K=[k for k,_ in json.load(open(b+'/metin.json'))];B={};S={};q=.3
    for k in K:B[k]=q;q+=z[k]['sure']+E.PAY.get(k,.15);S[k]=q
    ne=lambda k,s,n=0:B[k]+[w[0] for w in z[k]['soz'] if kuc(w[2]).startswith(s)][n]
    return E,z,K,B,S,ne
def sesler(b):  # ses_isle.py ile ayni kesim haritasi, ama yumusak gecisli
    a=np.frombuffer(subprocess.run(['ffmpeg','-nostdin','-v','error','-i',f'{b}/{b}.wav','-af','highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=1.5','-ac','1','-ar',str(A),'-f','f32le','-'],capture_output=True,check=True).stdout,np.float32)
    W=json.load(open(f'{b}/{b}.json'));M=json.load(open(f'{b}/metin.json'));h=441;rms=lambda x:np.sqrt(np.convolve(x**2,np.ones(2*h)/(2*h),'same'));ses=rms(a)>.012;a=a*(.11/np.sqrt(np.mean(a[ses]**2)));esik=.012*(.11/np.sqrt(np.mean((a[ses])**2))) if 0 else None
    ham=a;seg=[];i=0;son=0;out={}
    for n,(k,t) in enumerate(M):
        w=W[i:i+len(t.split())];i+=len(w);s=max(0,w[0][0]-.15) if n else 0
        if n and s<son:s=(son+w[0][0])/2 if w[0][0]>son else son
        e=(W[i][0]-.05) if i<len(W) else len(a)/A;ix=np.flatnonzero(ses[int(s*A):int(e*A)]);s0=s+max(0,ix[0]/A-.04);e0=min(e,s+ix[-1]/A+.10);son=e0;seg.append((k,int(s0*A),int(e0*A)))
    orj=np.frombuffer(b'',np.float32)
    for j,(k,i0,i1) in enumerate(seg):
        sx=ses[i0:i1];jx=np.flatnonzero(sx);keep=np.ones(i1-i0,bool);L=int(.42*A)
        for g in np.flatnonzero(np.diff(jx)>L):keep[jx[g]+L//2:jx[g+1]-L//2]=False
        d=np.flatnonzero(np.diff(np.r_[0,keep.astype(int),0]));R=[(d[q],d[q+1]) for q in range(0,len(d),2)];T0=0;P=[]
        for r,(p,q) in enumerate(R):
            on=int(.05*A) if r==0 else int(.03*A);ark=int(.03*A)
            if r==len(R)-1:
                sinir=seg[j+1][1] if j+1<len(seg) else len(a);ark=max(int(.03*A),min(int(.28*A),sinir-(i0+q)-int(.05*A)))
            u0=max(0,i0+p-on);u1=min(len(a),i0+q+ark);x=a[u0:u1].copy();o=(i0+p)-u0;ar=u1-(i0+q)
            if o>0:x[:2*o if r else o]*=np.sin(np.linspace(0,np.pi/2,2*o if r else o))**2
            if ar>0:
                L2=ar if r==len(R)-1 else 2*ar;x[-L2:]*=np.cos(np.linspace(0,np.pi/2,L2))**2
            P.append(((T0-o)/A,x));T0+=q-p
        out[k]=P
    return out
U=yukle('u');EP={n:yukle(f'b{n}') for n in range(1,10)};plan=[];q=0;ON=.45;son={'g':1.0,'z':11}
def ek(tip,n,s,k):
    global q;plan.append((tip,n,q,q+s,k));q+=s
us=lambda k:U[4][k]-U[3][k]+son.get(k,.45)
ek('u',1,ON+us('g'),'g')
for n in range(1,10):
    ek('b',n,EP[n][4]['d'] if n in(2,9) else EP[n][5]('e','sıradaki')-.1,None)
    if n<9:ek('u',n+1,ON+us(f't{n}'),f't{n}')
ek('u',10,ON+us('z'),'z');DUR=q;N=int(DUR*SR);print('sure',round(DUR,2));json.dump(plan,open('u/plan.json','w'))
M=np.zeros((N,2),np.float32);V=np.zeros(N,np.float32);F=np.zeros((N,2),np.float32)
def koy(b,x,t,g=1,p=0):
    i=int(t*SR)
    if i<0:x=x[-i:];i=0
    x=x[:max(0,N-i)]
    if b.ndim==1:b[i:i+len(x)]+=x*g
    else:b[i:i+len(x),0]+=x*g*np.sqrt((1-p)/2)*1.41;b[i:i+len(x),1]+=x*g*np.sqrt((1+p)/2)*1.41
rs=lambda x:np.interp(np.arange(int(len(x)*SR/A))*A/SR,np.arange(len(x)),x)
US=sesler('u');duck=np.ones(N,np.float32);KOY=[]
def kis(a,c):
    i,j=max(0,int(a*SR)),min(N,int(c*SR));r=int(.22*SR)
    if j-i<2*r:r=max(1,(j-i)//2)
    w=np.ones(j-i);w[:r]=np.sin(np.linspace(0,np.pi/2,r))**2;w[-r:]=np.cos(np.linspace(0,np.pi/2,r))**2;duck[i:j]=np.minimum(duck[i:j],1-.6*w)
S={'kopf':kopf,'vus':vus,'can':can,'tik':tik,'mamut':mamut}
def korna(m,d=.17):t=T(d);return sum(np.sin(2*np.pi*f(m+k)*h*t)/h for k in(0,4) for h in range(1,6))*uc(t,d,.012,.05)*.4
def motor(d):
    t=T(d);x=sum(np.sin(2*np.pi*(46*h+.6*np.sin(2*np.pi*1.3*t))*t+h)/h for h in range(1,6))+lp(gur(d),240)*3;return x*(1+.25*np.sin(2*np.pi*11*t))*uc(t,d,.7,.8)*.25
def zil():return sum(can(m,.9)*.5 for m in(91,96))
for tip,n,a,c,k in plan:
    koy(F,vus(.7),a-.2,.4)
    if tip=='b':
        E,z,K,B,Sn,ne=EP[n]
        for kk,P in sesler(f'b{n}').items():
            if B[kk]>=c-a:continue
            for o,x in P:
                x=rs(x)
                if kk=='e':x=x[:max(0,int((c-a-B[kk]-o)*SR))];r=min(len(x),int(.08*SR));x[-r:]*=np.linspace(1,0,r)
                koy(V,x,a+B[kk]+o)
        for i,j in E.sus(ne,B,Sn):
            if j<c-a:kis(a+i,a+j)
        for kk in K[:-1]:
            if Sn[kk]<c-a-.3:koy(F,vus(),a+Sn[kk]-.15,.32)
        for t,ad,g,*ar in E.efekt(ne,B,Sn):
            if t<c-a-.2:koy(F,S[ad](*ar),a+t,g*.85)
        if n in(2,6):
            t0=a+{2:14,6:12}[n];koy(F,tik(),t0+1.6,.8);[koy(F,can(m,.8),t0+1.72+i*.09,.10) for i,m in enumerate((84,88,91))];[koy(F,zil(),t0+x,.09) for x in(1.9,3.4)]
    else:
        t0=a+ON-U[3][k]
        for o,x in US[k]:koy(V,rs(x),a+ON+o)
        koy(F,motor(min(c-a,40)),a,.10);[koy(F,korna(64),x,.10) for x in((c-1.2,c-.95) if k!='z' else ())]
        if k!='z':
            KOY.append((a,c));w={'g':'ilk'}.get(k);sr={'t1':'ikinci','t2':'üçüncü','t3':'dördüncü','t4':'beşinci','t5':'altıncı','t6':'yedinci','t7':'sekizinci'}.get(k)
            t1=t0+(U[5](k,w) if w else U[5](k,sr) if sr else U[5](k,'son',1));koy(F,kopf(),t1,.5);koy(F,can(84),t1,.12)
        else:
            ab=t0+U[5]('z','abone');koy(F,tik(),ab+1.2,.8);[koy(F,can(m,.8),ab+1.32+i*.09,.10) for i,m in enumerate((84,88,91))];[koy(F,zil(),ab+x,.09) for x in(1.5,3.1)]
be=60/92;ak=[(45,[57,60,64,71]),(41,[57,60,64,65]),(38,[57,60,62,65]),(40,[56,59,62,64])];ak2=[(48,[55,60,64,67]),(45,[57,60,64,67]),(41,[57,60,65,69]),(43,[55,59,62,65])];bar=4*be;n=0
mel=[[(0,76,1.5),(2,74,.5),(2.5,72,1.3)],[(.5,71,1),(2,69,1.8)],[(0,74,1.5),(2,72,.5),(2.5,69,1.3)],[(1,71,2.6)]];mel2=[[(0,72,.9),(1,76,.9),(2,79,1.8)],[(0,76,.9),(1,72,.9),(2,69,1.8)],[(0,77,.9),(1,76,.9),(2,72,1.8)],[(0,74,1.4),(2,71,1.6)]]
while n*bar<DUR-3:
    t=n*bar;yo=any(a-.5<=t+bar/2<c for a,c in KOY) or t>plan[-1][2];r,c=(ak2 if yo else ak)[n%4];[koy(M,yay(m,bar+.8),t,.045,-.5+.33*i) for i,m in enumerate(c)]
    for o,m,d in((0,r,1.6),(1.67,r,.4),(2,r+7,1.4),(3.67,r+12 if n%2 else r+4,.35)):koy(M,bas(m-12,d*be+.1),t+o*be,.42)
    if yo:[koy(M,bas(r+x-12,.3),t+o*be,.25) for o,x in((1,12),(3,7))]
    for i in range(4):
        x=lp(gur(.26),3800)*np.sin(np.pi*T(.26)/.26)**1.6;koy(M,x,t+i*be,.07,.2 if i%2 else -.2)
        if i%2 or yo:h=gur(.05);koy(M,(h-lp(h,6500))*np.exp(-T(.05)*70),t+i*be+(0 if i%2 else be*.67),.12,.3)
    for i,o in enumerate((.67,1.67,2.67,3.33)):koy(M,vib(c[(i+n)%4]+12),t+o*be,.055,.4-.25*i)
    if yo or n%8>=4:
        for o,m,d in (mel2 if yo else mel)[n%4]:koy(M,flut(m,d*be),t+o*be,.05,-.15)
    n+=1
r=int(3*SR);M[-r:]*=np.cos(np.linspace(0,np.pi/2,r))[:,None]**2;[koy(M,vib(m,1.6),DUR-2.6,.09) for m in(60,64,67,72,76)]
V/=np.sqrt(np.mean(V[np.abs(V)>.01]**2))/.16;e=np.clip(np.convolve(np.abs(V),np.ones(9600)/9600,'same')/.06,0,1);k=int(.25*SR);cs=np.cumsum(np.r_[0,e]);e=(cs[np.minimum(N,np.arange(N)+k)]-cs[np.maximum(0,np.arange(N)-k)])/(2*k);M/=np.abs(M).max()
x=np.tanh((V[:,None]+M*(duck*(.48-.26*e))[:,None]+F*.4)*.9);w=wave.open('u/mix.wav','wb');w.setnchannels(2);w.setsampwidth(2);w.setframerate(SR);w.writeframes((x/np.abs(x).max()*.9*32767).astype(np.int16).tobytes())
d=np.abs(np.diff(V));print('ses ici ani sicrama:',int((d>.45).sum()),'| tum karisim:',int((np.abs(np.diff(x[:,0]))>.5).sum()))
