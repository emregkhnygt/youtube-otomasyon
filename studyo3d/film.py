"""Film: 'Altını neden topladılar?' — sahneler, oyunculuk, kamera. Kullanım: film.py SAHNE BAS SON W H ORNEK KLASOR [ADIM]"""
import sys, os, json, math, wave, time
import numpy as np
D0 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D0)
from dunya import *; from karakter import *; from esya import *
FPS = 24; Z = json.load(open(D0+'/ses/zaman.json'))
SIRA = ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9', 's10']; KUYRUK = {'s1': .10, 's10': .5}
def sure(k): return Z[k]['sure'] + KUYRUK.get(k, .12)
def kare(k): return int(round(sure(k)*FPS))
def ne(k, soz, n=0):
    h = [w[0] for w in Z[k]['soz'] if w[2].lower().startswith(soz.lower())]; return h[min(n, len(h)-1)]
_env = {}
def ses(k, t):
    if k not in _env:
        f = wave.open(f'{D0}/ses/{k}.wav'); a = np.frombuffer(f.readframes(f.getnframes()), np.int16).reshape(-1, f.getnchannels())[:, 0].astype(float); sr = f.getframerate(); n = sr//FPS
        e = np.array([np.sqrt(np.mean(a[i:i+n]**2)) for i in range(0, len(a), n)]); _env[k] = np.clip(e/np.percentile(e, 92), 0, 1.15)
    i = int(t*FPS); e = _env[k]; return float(e[i]) if 0 <= i < len(e) else 0.
def sm(a, b, t):
    x = max(0, min(1, (t-a)/max(1e-6, b-a))); return x*x*(3-2*x)
def yay(t, t0, d=.5):
    """0->1, hafif taşarak."""
    x = (t-t0)/d
    if x <= 0: return 0.
    return 1-math.exp(-5.5*x)*math.cos(x*7.5)
def dus(t, t0, h=5, d=.38):
    """Yukarıdan düşüp seken yükseklik."""
    x = t-t0
    if x < 0: return h+40
    if x < d: return h*(1-(x/d)**2)
    x -= d; b = .30
    for amp in (.10, .03):
        if x < b: return h*amp*4*(x/b)*(1-x/b)
        x -= b; b *= .6
    return 0.
def kar(*k): return lambda t: sum(k)
def lerp(a, b, x): return tuple(p+(q-p)*x for p, q in zip(a, b))
def titre(t, t0, g=.06, d=.35):
    x = t-t0; return g*math.exp(-x/d*3)*math.sin(x*70) if 0 <= x < d else 0

def konus(m, k, t, vurgu=()):
    """Anlatıcı maskot: ağız sesle açılır, vurguda kaş ve gövde zıplar."""
    a = ses(k, t); m.agiz_ac = a; m.mutlu = .8; m.egil = .03*math.sin(t*3.1); m.yanegil = .05*math.sin(t*2.2); m.kas = (.15+.3*a*math.sin(t*2), .55+.4*math.sin(t*1.6)); m.ez = .035*a
    for v in vurgu:
        x = t-v
        if 0 <= x < .5: q = math.sin(x/.5*math.pi); m.kas = (1*q, 1); m.z = .16*q; m.ez = .10*math.sin(x/.5*2*math.pi)
        elif x >= .5 and x < .6: m.z = 0

def s1():
    k = 's1'; fon('#2C4A78'); isik(gokguc=.45); c = kamera(); c.data.dof.aperture_fstop = 1.8
    a = Insan('adam', '#D0573B', 0, sapka='fotr', biyik=True, x=0, y=0); g, ku = yigin(6, None, (-.95, -.25, 0), 1.35, 3); g2, k2 = yigin(3, None, (.98, -.35, 0), 1.35, 2)
    el = kulce(None, (0, 0, 0), 1.5); pz = [para(None, (x, y, .02), .15) for x, y in ((-.4, -.95), (.35, -1.05), (.75, -1.0), (-1.3, -.9))]
    po = Insan('adam', '#24365C', 1, sapka='polis', biyik=True, x=3, y=-1.62, boy=1.0); pr = parmaklik(None, (0, -.55, 0), 3.3, 1.5, 2.55); yz = text3d('1933', .95, .10, ALTIN(), None, (0, 1.2, 2.75))
    ev, ce, ha = ne(k, 'Evinde'), ne(k, 'Cezası'), ne(k, 'hapis')
    def f(t):
        kork = sm(ce-.25, ce+.1, t); a.bakis = (lerp((.0,), (.8,), sm(ev+.5, ev+.8, t)-0*kork)[0]*(1-0*kork), -.35*(1-kork)); a.kafa = (.35*sm(ev+.5, ev+.9, t), .10*(1-kork)); a.kas = (.6+1.2*kork, .6+1.2*kork)
        a.agiz_ac = .15+.85*kork*(1 if t < ha+.8 else .7); a.mutlu = 1-1.4*kork; s = .12*math.sin(t*5)*(1-kork)
        a.el[-1] = (-.20, -.50, .50+s*.3); a.el[1] = (.20, -.50, .50+s*.3); a.yanegil = s*.4+titre(t, ha+.25, .08, .6)
        el.location = Vector((0, -.50, .47+s*.3)); el.rotation_euler = (.25, 0, .1*math.sin(t*2)); el.parent = a.govde
        gx = yay(t, ce-.35, .55); po.x = 3.4-2.32*min(1.05, gx); po.yuru = (t*4.5 if 0 < t-ce+.35 < .5 else 0); po.yon = -.75; po.kafa = (.15, 0); po.kas = (-1.2, -1.2); po.mutlu = -.9; po.el[-1] = (-.60, -.42, .80+.10*math.sin(t*9)); po.bakis = (-.6, 0); po.agiz_ac = .5*ses(k, t) if t > ce else 0
        pr.location.z = dus(t, ha-.10, 4, .30) if t < ha+2 else 0
        yz.scale = (max(.001, yay(t, .02, .5)),)*3; yz.rotation_euler = (math.pi/2, 0, .12*math.sin(t*1.8)); yz.location.z = 2.72
        for i, p in enumerate(pz): p.location.z = .02
        q = sm(ce-.4, ha, t); tt = titre(t, ha+.18, .10, .5)
        bak(c, lerp(lerp((-.4, -6.1, 1.15), (.1, -5.4, 1.2), sm(0, ce, t)), (.35, -7.3, 1.55), q)+0*Vector() if False else tuple(v+(tt if i == 2 else 0) for i, v in enumerate(lerp(lerp((-.5, -6.6, 1.2), (.0, -5.7, 1.25), sm(0, ce, t)), (.30, -7.6, 1.6), q))), lerp((0, 0, 1.45), (.25, 0, 1.40), q), (0, -.2, 1.3))
        return [a, po]
    return f

def s2():
    k = 's2'; fon('#6FA9CF', y=7); isik(); c = kamera(); b = banka('BANKA', None, (0, 2.2, 0)); bt = [Insan('adam', '#4E7A5B', 1, sapka='kasket', x=-1.25, y=-.2), Insan('kadin', '#B5543F', 0, '#7A4424', x=1.25, y=-.1), Insan('adam', '#7A5A9A', 3, sapka='fotr', biyik=True, x=0, y=.25)]
    m = Maskot(x=0, y=-1.5, boy=.85); lv = empty('levha', None, (0, 1.3, 1.98)); box((1.5, .09, .55), (0, 0, 0), mat('levha', '#C8372D', .4, coat=.5), lv, .05); text3d('KAPALI', .36, .02, mat('kagit', '#FFF9EC', .7), lv, (0, -.06, 0), bevel=.005); tube([(-.6, 0, .26), (0, 0, .62), (.6, 0, .26)], .015, mat('demir', '#2E3640', .35, 1), lv)
    b2 = [banka('BANKA', None, (x, 4.6, 0), r) for x, r in ((-3.3, '#DDB9A0'), (3.3, '#B9CBB4'))]
    ba, mi = ne(k, 'Bankalar'), ne(k, 'millet')
    def f(t):
        konus(m, k, t, (.02, ne(k, 'fena'))); q = sm(ba-.35, ba+.35, t); m.y = -1.5-1.2*q; m.x = -3.2*q; m.bakis = (.5*q, 0); m.el[1] = (.74, -.35, 1.0+.25*math.sin(t*6)) if t < 1.6 else None
        lv.location.z = 1.98+min(9, dus(t, ba+.05, 4, .3)); lv.rotation_euler = (0, .22*math.exp(-max(0, t-ba)*1.5)*math.sin((t-ba)*9) if t > ba else 0, 0)
        for i, z in enumerate(b2): e = sm(ba+.55+.3*i, ba+1.2+.3*i, t); z.rotation_euler = (0, (.30 if i else -.30)*e, 0); z.location.z = -1.4*e
        b.rotation_euler = (0, titre(t, ba+.35, .02, .4), 0)
        for i, p in enumerate(bt):
            u = sm(mi-.1, mi+.3, t); p.kas = (1.1-2*u*(i == 0), 1.1-2*u*(i == 0)); p.mutlu = -.8; p.kafa = ((-.5, .5, .55*math.sin(t*4))[i]*u*(1 if i < 2 else 1), 0); p.bakis = ((-.7, .7, math.sin(t*4))[i]*u, .4*(1-u)*(t > ba)); p.el[-1] = (-.22, -.42, .62) if u > .5 else None; p.el[1] = (.22, -.44, .58) if u > .5 else None; p.z = .10*abs(math.sin((t-ba)*8+i))*(ba < t < ba+.8)
        bak(c, lerp((0, -6.2, 1.35), (.0, -8.0, 1.75), sm(ba-.5, ba+.9, t)), lerp((0, -1, 1.05), (0, 0, 1.75), sm(ba-.5, ba+.7, t)), lerp((0, -1.9, 1), (0, .2, 1.2), q))
        return [m]+bt
    return f

def s3():
    k = 's3'; fon('#7D5BA6'); isik('#FFE3B8', 1.0, '#C9B8E8', .5, taraf=1); c = kamera(); g, ys = yatak(None, (.15, .7, 0)); n = Insan('kadin', '#2F8F86', 3, '#DCDAD6', x=-1.15, y=-.72, yon=.45); nine_gozluk(n); ku = [kulce(None, (0, 0, 0), 1.15, .1) for _ in range(3)]
    m = Maskot(x=.42, y=-1.35, yon=-.45, boy=.70); ko, al = ne(k, 'yastığın'), ne(k, 'koyuyor')
    for i, z in enumerate(ku[:2]): z.location = (-.80+.1*i, .45+.38*i, .80); z.rotation_euler[2] = .3+i
    lm = lathe([(.0, 0), (.16, .0), (.16, .03), (.03, .05), (.03, .42)], ALTIN(), None, (-1.55, 1.35, 1.0)); lathe([(.16, .40), (.27, .40), (.17, .72), (.16, .72)], mat('abajur', '#FFDFA0', .6, emit=2.2), None, (-1.55, 1.35, 1.0)); box((.55, .55, 1.0), (-1.62, 1.35, .5), AHSAP(), None, .05)
    def f(t):
        konus(m, k, t); m.bakis = (-.8, 0); ac = sm(.55, .95, t)*(1-sm(al+.35, al+.65, t)); ys.location = (-.88, -.02+.25*ac, .90+.42*ac); ys.rotation_euler = (.95*ac, 0, 0); ys.scale = (.34, .60, .15*(1+.25*yay(t, al+.6, .4)*(1-sm(al+.7, al+1, t))))
        q = sm(ne(k, 'altını'), ko+.35, t); p = lerp((-.72, -.92, .92), (-.72, .05, .86), q); ku[2].location = p; ku[2].location.z += .22*math.sin(q*math.pi)
        n.el[1] = tuple(n.kok.matrix_world.inverted() @ Vector((p[0]-.05, min(p[1]-.02, -.30), p[2]-.02))) if t < al+.3 else (.35, -.40, .85); n.el[-1] = (-.25, -.42, .70)
        n.egil = .22*q*(1-sm(al+.3, al+.6, t)); so = sm(al+.45, al+.7, t); n.yon = .45-.45*so-.35*0; n.kafa = (.5*(1-so)-.45*math.sin((t-al)*3)*so, .1); n.bakis = (.4*(1-so)-.9*math.sin((t-al)*3)*so, -.3*(1-so)); n.kas = (.3+.7*so,)*2; n.mutlu = .9
        bak(c, lerp((-.9, -6.6, 2.2), (-.75, -5.6, 2.05), sm(0, al, t)), (-.42, -.1, 1.12), (-.8, -.4, 1.1)); return [m, n]
    return f

def s4():
    k = 's4'; fon('#1C5A66', y=9); isik(gokguc=.75); c = kamera(); g, kp = kasa(None, (0, 1.5, 0)); kp.rotation_euler = (0, 0, -2.0)
    pl = bpy.data.lights.new('ic', 'POINT'); pl.energy = 130; pl.color = (1, .82, .5); pl.shadow_soft_size = .5; lo = bpy.data.objects.new('ic', pl); bpy.context.scene.collection.objects.link(lo); lo.location = (0, 1.3, 2.7)
    gg, ku = yigin(9, g, (0, .55, .65), 1.45, 4); m = Maskot(x=-1.05, y=-1.1, yon=.2, boy=.95)
    t1 = empty('tahta', None, (-.42, -.1, 0)); d = deste('', t1, (0, 0, .5), 10); d.scale = (1.15,)*3; cyl(.75, .5, (0, 0, .25), mat('kaide', '#F2B134', .4, coat=.4), t1, .06); y1 = text3d('100 $', .52, .06, mat('beyazyazi', '#FFF7E6', .35, coat=.4), t1, (0, -.1, 1.62))
    t2 = empty('tahta2', None, (.98, -.1, 0)); gy, _ = yigin(6, t2, (0, 0, .5), 1.15, 3); cyl(.75, .5, (0, 0, .25), mat('kaide', '#F2B134', .4, coat=.4), t2, .06); y2 = text3d('40 $', .52, .06, ALTIN(), t2, (0, -.1, 1.62))
    ba, yu, kr, yk, bi = ne(k, 'Bastığın'), ne(k, '100'), ne(k, '40'), ne(k, 'yoksa'), ne(k, 'yok', 1)
    bi = ne(k, 'yeni')+.1
    ca = text3d('YENİ PARA YOK!', .36, .06, mat('kirmizi', '#E23B2E', .35, coat=.5), None, (0, -.6, 2.9))
    def f(t):
        konus(m, k, t, (ne(k, 'altına'), bi)); q = sm(ba-.4, ba+.2, t); r = sm(yk-.75, yk-.25, t); m.x = -.95-.27*q+.45*r; m.y = -1.1-.55*q+.3*r; m.yon = .2+.15*q-.35*r; m.bakis = (.7*q*(1-r)+.3*(1-q), .1); m.boy = .95; m.kok.scale = (.95-.30*q+.25*r,)*3
        m.el[1] = (.78, -.40, 1.0+.1*math.sin(t*7)) if t < yk-.6 else (.80, -.35, .95); m.el[-1] = (-.80, -.35, .95) if t > yk-.6 else None
        for o, z0, s in ((t1, yu-.35, -1), (t2, kr-.35, 1)): o.scale = (.82,)*3; o.location.z = -2.6+2.6*yay(t, z0, .5)-3*sm(yk-.8, yk-.35, t)
        for y, z0 in ((y1, yu-.05), (y2, kr-.05)): e = yay(t, z0, .45); y.scale = (max(.001, e),)*3; y.rotation_euler = (math.pi/2, 0, .15*math.sin(t*2.5))
        for i, o in enumerate(ku): o.location.x += 0; o.hide_render = t > yk-.45+.05*(len(ku)-i); o.location.z = o['z0']+ (sm(yk-.55+.05*(len(ku)-i)-.12, yk-.45+.05*(len(ku)-i), t))*1.2 if 'z0' in o else o.location.z
        lo.data.energy = 130*(1-.75*sm(yk-.3, yk+.2, t)); ca.location.z = 2.95+min(9, dus(t, bi-.35, 3, .28)); kp.rotation_euler = (0, 0, -2.0+.06*math.sin(t))
        bak(c, lerp(lerp((-.5, -7.6, 1.6), (.1, -7.9, 1.75), q), (.0, -7.0, 1.7), r), lerp(lerp((-.1, 0, 1.45), (.05, 0, 1.25), q), (0, 0, 1.75), r), lerp((-.6, -.8, 1), (0, -.5, 1.1), q)); return [m]
    for o in ku: o['z0'] = o.location.z
    return f

def s5():
    k = 's5'; fon('#D9573F'); isik(); c = kamera(); masa(None, (0, 0, 0)); p = Insan('baskan', '#26324A', 0, '#8C8780', x=0, y=.80, boy=1.22); im, he, ma, se = ne(k, 'imzayı'), ne(k, 'Herkes'), ne(k, '1'), ne(k, 'Sende')
    kg = box((.80, .56, .02), (0, -.12, 1.0), mat('kagit', '#FFF9EC', .7), None, .004); im_ = [box((.5-.1*(i == 2), .02, .004), (-.08, .02-.09*i-.12+.12, 1.013), mat('murekkep', '#22262E', .4), None, .001, 1) for i in range(3)]
    dm = empty('damga', None, (.3, -.2, 1.6)); cyl(.17, .10, (0, 0, .05), mat('kirmizi', '#E23B2E', .35, coat=.5), dm, .02); cyl(.05, .22, (0, 0, .2), AHSAP(), dm, .01); ball(.10, (0, 0, .36), m=AHSAP(), parent=dm); iz = cyl(.17, .006, (.22, -.2, 1.013), mat('kirmizi', '#E23B2E', .35, coat=.5), None, 0)
    tg, _, _ = takvim('1', 'MAYIS', None, (.80, -.85, 0), '#1C5A66'); tg.scale = (.95,)*3; m = Maskot(x=-1.05, y=-1.35, yon=.3, boy=.8); kc = empty('kucuk', None, (0, -1.0, 0)); pp = [para(kc, (0, 0, 0), .20, (math.pi/2, 0, 0))]
    kitaplik(None, (-1.45, 2.3, 0)); kitaplik(None, (1.45, 2.3, 0)); cr = box((1.05, .06, 1.25), (0, 2.3, 2.55), ALTIN(), None, .03); box((.90, .07, 1.10), (0, 2.28, 2.55), mat('tablo', '#2F5D73', .6), None, .01); yigin(6, None, (0, 2.2, 2.15), .75, 3)
    def f(t):
        v = im+.05; u = sm(v-.45, v-.15, t); z = 1.62-.0*u if t < v-.15 else (1.62-.60*min(1, ((t-v+.15)/.12)**2) if t < v-.03 else 1.02+.55*sm(v+.3, v+.7, t)); dm.location = (.22+.35*sm(v+.35, v+.7, t), -.2, z); iz.hide_render = t < v-.03
        p.el[1] = tuple((Vector((dm.location.x, -.22, z+.33))-Vector((0, .80, 0)))/1.22); p.el[-1] = (-.42, -.72, .84); p.egil = .10*u*(1-sm(v+.3, v+.7, t)); p.kas = (-.8, -.8) if t < he else (.5, .5); p.mutlu = -.2; p.agiz_ac = 0; p.kafa = (.18*math.sin(t*2), .12); p.bakis = (0, -.3)
        konus(m, k, t, (he, se)); e = yay(t, he-.3, .5); m.x = -3.3+2.35*e; m.bakis = (.5*(ma < t < se), .0); m.el[1] = (.80, -.4, 1.1) if ma-.1 < t < se else ((.62, -.62, .85) if t >= se else None)
        tg.location.z = min(9, dus(t, ma-.25, 4, .3)) if t < se-.1 else -3.2*sm(se-.2, se+.15, t); tg.rotation_euler = (0, 0, -.15+titre(t, ma+.05, .1, .5))
        kc.location = (-.20, -2.05, -.4+1.25*yay(t, ne(k, 'ufak')-.1, .5)); pp[0].rotation_euler = (math.pi/2, 0, t*4)
        tt = titre(t, v-.03, .07, .4); q = sm(he-.4, he+.3, t); a, b = lerp((.35, -5.2, 2.35), (0, -8.2, 1.9), q), lerp((.05, .2, 1.45), (0, 0, 1.25), q); bak(c, (a[0], a[1], a[2]+tt), b, lerp((0, .3, 1.5), (-.3, -.7, 1.1), q)); return [p, m]
    return f

def s6():
    k = 's6'; fon('#E9B23C'); isik(); c = kamera(); tz = tezgah(None, (1.55, 0, 0)); bn = Insan('adam', '#33475E', 0, '#2B1B12', biyik=True, x=2.45, y=.1, yon=-1.1); R = [('adam', '#C8553D', 0, 'fotr'), ('kadin', '#4C78B0', 3, None), ('adam', '#5E7F4F', 2, 'kasket'), ('kadin', '#8E4F8E', 4, None), ('adam', '#A5653A', 1, 'fotr')]
    bt = [Insan(a, b, t, ['#3A2418', '#8A4B22', '#1E1512'][i % 3], sapka=s, biyik=i in (0, 4), x=0, y=.0, yon=1.1) for i, (a, b, t, s) in enumerate(R)]; al = [kulce(None, (0, 0, 0), 1.1) for _ in bt]; y = text3d('20 $', .85, .09, mat('yesilp', '#1C7A5C', .3, coat=.6), None, (.95, 1.0, 2.85)); dl = [box((.42, .21, .018), (0, 0, 0), mat('dolar', '#7FB08A', .75, bump=('n', 40, .1)), None, .004) for _ in range(3)]
    yi, sa, ha = ne(k, '20'), ne(k, 'sayıyorlar'), ne(k, 'Hadi'); D = 1.25
    def f(t):
        ad = t/D*1.0
        for i, p in enumerate(bt):
            u = ad-.0; s = i; fr = u % 1; ilk = math.floor(u); h = sm(.55, .95, fr); pos = s-ilk-h; p.x = .72-pos*1.12; p.yuru = (fr-.55)/.4*2 if .55 < fr < .95 else 0; p.yon = 1.0; p.kafa = (-.55, 0); p.kas = (.5, .5); p.mutlu = -.3; p.bakis = (-.2, 0)
            if pos < -.02:                                    # verdi, çekiliyor
                g = -pos; p.x = .72-.1*g; p.y = -1.55*min(1, g*1.4) ; p.x -= 3.4*max(0, g-.6); p.yon = 1.0-2.5*min(1, g*1.3); p.mutlu = -1; p.kas = (1, 1); p.yuru = g*4 if g > .02 else 0; p.kafa = (0, .15)
            else: p.y = 0
            p.el[1] = (.24, -.45, .62); p.el[-1] = (-.24, -.45, .62); o = al[i]; o.parent = p.govde; o.location = (0, -.50, .60); o.rotation_euler = (.2, 0, 0); o.hide_render = pos < -.05
        bn.el[-1] = (-.30+.0, -.55-.12*math.sin(t*9), .92); bn.el[1] = (.25, -.5, .95); bn.mutlu = 1; bn.kafa = (.15*math.sin(t*3), .1); bn.agiz_ac = .4*ses(k, t); bn.bakis = (0, -.2)
        e = yay(t, yi-.1, .5); y.scale = (max(.001, e),)*3; y.rotation_euler = (math.pi/2, 0, .12*math.sin(t*3)); 
        for i, o in enumerate(dl): x = (t*1.7+i*.33) % 1; o.location = (1.75-.85*x, -.35, 1.15+.45*math.sin(x*math.pi)); o.rotation_euler = (x*4, .3, x*2); o.hide_render = not (sa-.2 < t < ha+.8)
        bak(c, lerp((-.3, -7.4, 1.9), (.75, -6.9, 1.8), sm(0, sure(k), t)), lerp((.35, 0, 1.35), (.95, 0, 1.35), sm(0, sure(k), t)), (.6, -.3, 1.1)); return bt+[bn]
    return f

def s7():
    k = 's7'; fon('#0F6F66'); isik(gokguc=.7); c = kamera(); m = Maskot(x=0, y=-.6); a = Insan('adam', '#D0573B', 0, sapka='fotr', biyik=True, x=4, y=-.35, yon=-.3); po = kulce(None, (0, 0, 0), 2.0)
    tb = empty('tb', None, (0, .9, 2.35)); box((2.15, .16, 1.10), (0, 0, 0), mat('pano', '#FFF4DE', .5, coat=.3), tb, .07); box((2.0, .18, .95), (0, 0, 0), mat('pano2', '#E23B2E', .4, coat=.4), tb, .06); on = text3d('20 $', .82, .05, mat('beyazyazi', '#FFF7E6', .35, coat=.4), tb, (0, -.12, 0)); ar = text3d('35 $', .88, .07, ALTIN(), tb, (0, .12, 0), (math.pi/2, 0, math.pi)); kl = empty('kl', None, (1.0, -.1, 0)); g, ku = yigin(10, None, (.75, .3, 0), 1.1, 4)
    to, er, de, ob, se, am, ar2 = ne(k, 'toplanıyor'), ne(k, 'ertesi'), ne(k, 'değiştiriyor'), ne(k, '35'), ne(k, 'Senin'), ne(k, 'Ama'), ne(k, '35', 1); pz = [para(None, (0, 0, 0), .17) for _ in range(12)]; rs = random.Random(4); pv = [(rs.uniform(-1.9, 1.9), rs.uniform(-.2, .9), rs.uniform(2.6, 4.6), rs.uniform(-6, 6)) for _ in pz]
    for i, o in enumerate(ku): o['z0'] = o.location.z
    def f(t):
        konus(m, k, t, (ne(k, 'numara'), ob, ar2)); q = sm(se-.35, se+.2, t); m.x = -.72*max(q, sm(to-.5, to-.1, t)); m.y = -.6-.35*q; m.yon = .35*sm(to-.4, to, t); m.bakis = (.6*sm(to-.3, to, t), .35*(t > er)*(t < se)); m.mutlu = .8 if t < am else -.5; m.el[1] = (.80, -.35, 1.15) if t > er and t < se else ((.8, -.45, .9+.1*math.sin(t*8)) if t < 1.5 else None); 
        if ob-.05 < t < ob+1: m.kas = (1.3, 1.3); 
        for i, o in enumerate(ku): o.location.z = o['z0']+min(9, dus(t, to-.55+.05*i, 3.5, .28)) if t < se-.3 else o['z0']-2.4*sm(se-.4, se, t)
        e = yay(t, er-.15, .5); don = sm(ob-.32, ob+.02, t); tb.rotation_euler = (0, 0, math.pi*don*3+.08*math.sin(t*2)); w = 1+.35*math.exp(-max(0, t-ob)*5)*(t > ob); tb.scale = (max(.001, e*w*(1-.12*q)),)*3; tb.location.z = 2.55+.15*q
        for i, (o, v) in enumerate(zip(pz, pv)):
            x = t-ob; o.hide_render = not 0 < x < 1.5; o.location = (v[0]*x*1.3, .4-v[1]*x*1.6, 1.8+v[2]*x-4.9*x*x); o.rotation_euler = (v[3]*x, v[3]*.7*x, x)
        gir = yay(t, se-.3, .5); a.x = 4-3.22*gir; cek = sm(am-.05, am+.45, t); a.el[-1] = (-.34, -.50, .50); a.el[1] = (.34, -.50, .50); po.parent = None; po.location = (a.x-.06, -.98, .50+.04*math.sin(t*5)+3.6*cek*cek); po.rotation_euler = (.15, 0, .1); a.kas = (1.3, 1.3) if t < am else (1.5, 1.5); a.mutlu = .9 if ar2-.2 < t < am else -1; a.agiz_ac = .75 if ar2 < t < am else (.5 if t > am+.2 else 0); a.bakis = (0, -.3+1.3*cek); a.kafa = (0, .1-.35*cek)
        if cek > .3: a.el[-1] = (-.42, -.35, 1.0); a.el[1] = (.42, -.35, 1.0)
        a.z = .12*abs(math.sin((t-ar2)*8))*(ar2 < t < ar2+.8); tt = titre(t, ob, .06, .4)
        bak(c, (.05*math.sin(t), lerp((-6.2,), (-7.8,), sm(to-.6, er, t))[0]+.9*sm(am, am+1.2, t), 1.5+tt), lerp((0, 0, 1.15), (0, 0, 1.55), sm(to-.6, er, t)), (0, -.8, 1.1)); return [m, a]
    return f

def s8():
    k = 's8'; fon('#77B0D0', y=12); isik(); c = kamera(); z = kale(None, (.0, 3.6, 0)); ray(); tr, tk = tren(None, (0, 0, 0), 3); m = Maskot(x=0, y=0, boy=.62); bl = [ball(.2, (0, 0, 0), m=mat('duman', '#FFFFFF', .9), seg=24) for _ in range(9)]; cm = mat('cim', '#5E9E57', .95, bump=('n', 30, .4)); 
    for i in range(7): x = -6+i*2.0; o = lathe([(0, 1.5), (.18, 1.1), (.36, .75), (.26, .75), (.48, .35), (.30, .35), (.55, .0)], cm, None, (x+(.7 if abs(x-.6) < 3 else 0)+(3.2 if -2 < x < 3 else 0), 5.6, 0), 24); cyl(.09, .3, (0, 0, -.1), AHSAP(), o)
    ff = ne(k, 'Fort')
    def f(t):
        T = sure(k); x = -1.9+4.6*(t/T); tr.location = (x, 0, .02*abs(math.sin(t*11))); 
        for q, rr in tk: q.rotation_euler = (0, x/rr, 0)
        m.x = x-.78; m.z = 1.60; m.y = -.0; konus(m, k, t, (ff,)); m.z += 1.60 if m.z < 1 else 0; m.el[1] = (.8, -.3, 1.15+.15*math.sin(t*8)); m.yon = .15
        for i, o in enumerate(bl): u = (t*1.4+i/9) % 1; o.location = (x+.80-1.9*u*.9, 0, 1.85+1.5*u); s = .35+1.5*u; o.scale = (s*(1-u**3),)*3
        z.location.z = -2.9+2.9*yay(t, ff-.35, .6)
        bak(c, (lerp((-1.3,), (.7,), sm(0, T*.9, t))[0], -8.6, 2.2), (lerp((-1.2,), (.6,), sm(0, T*.9, t))[0], 0, 1.75), (x, 0, 1.2)); return [m]
    return f

def s9():
    k = 's9'; fon('#F0A53A'); isik(); c = kamera(); T, a1, _ = takvim('1933', 'YIL', None, (0, .75, 1.35), '#0F7F70'); T.scale = (1.35,)*3; box((.10, .10, 1.5), (0, .85, .70), AHSAP(), None, .03); box((1.0, .5, .08), (0, .85, .04), AHSAP(), None, .03); yl = [text3d(str(y), .62, .03, mat('murekkep', '#22262E', .4), T, (0, -.10, .62), bevel=.008) for y in range(1934, 1975)]; d = Insan('adam', '#D0573B', 0, '#EDEBE6', sapka='fotr', biyik=True, x=-.78, y=-.75, yon=.2); sk = [ball(.17-.02*abs(i), (i*.12, -.33+.03*abs(i), .06-.0*abs(i)), (1, .8, 1.3), mat('sac#EDEBE6', '#EDEBE6', .5), d.K) for i in (-2, -1, 0, 1, 2)]
    m = Maskot(x=.82, y=-.85, yon=-.25, boy=.78); pr = para(None, (0, 0, 0), .24); on, ta, kb = ne(k, '1974'), ne(k, 'Tam'), ne(k, '41'); yz = text3d('41 YIL', .75, .10, mat('kirmizi', '#E23B2E', .35, coat=.5), None, (0, .2, 2.15)); rs = random.Random(2); kf = [(box((.09, .012, .06), (0, 0, 0), mat('kf%d' % (i % 4), ['#E23B2E', '#0F7F70', '#FFF7E6', '#3F6FC0'][i % 4], .5), None, 0), rs.uniform(-1.8, 1.8), rs.uniform(-1.5, .6), rs.uniform(0, 2), rs.uniform(-8, 8)) for i in range(46)]
    def f(t):
        u = sm(.5, on+.5, t); i = int(round(u*41)); 
        for j, o in enumerate([a1]+yl): o.hide_render = j != i or t > kb-.05
        T.rotation_euler = (-.05*abs(math.sin(u*41*math.pi))*(0 < u < 1), 0, 0); yas = sm(.6, on+.3, t)
        for o in sk: o.scale = tuple(max(.001, yas)*v for v in (1, .8, 1.3))
        d.egil = .16*yas*(1-sm(ta-.2, ta+.2, t)); se = sm(ta-.3, ta+.1, t); d.kas = (.2-.6*yas+1.4*se,)*2; d.mutlu = -.6+1.6*se; d.agiz_ac = .7*se; d.kafa = (.5*(1-se), .1); d.bakis = (.6*(1-se), .3*(1-se)); d.z = .16*abs(math.sin((t-ta)*7))*se; d.el[1] = (.45, -.45, .55+.65*se); d.el[-1] = (-.42, -.35, .5+.45*se)
        pr.location = (d.x+.50, -1.22, d.z+1.32); pr.rotation_euler = (math.pi/2, 0, t*5); pr.scale = (max(.001, yay(t, ta-.2, .4)),)*3
        konus(m, k, t, (ta, kb)); m.bakis = (-.6*(1-se), .3*(1-se)); m.el[-1] = (-.80, -.35, 1.1) if t < ta else (-.75, -.35, 1.2); m.el[1] = None if t < ta else (.75, -.35, 1.2)
        e = yay(t, kb-.08, .45); yz.scale = (max(.001, e),)*3; yz.rotation_euler = (math.pi/2, 0, .1*math.sin(t*4))
        for o, x, y, h, r in kf: v = t-ta; o.hide_render = v < 0; o.location = (x+.15*math.sin(v*3+h), y, 4.2+h-2.3*v); o.rotation_euler = (r*v, r*.6*v, 0)
        bak(c, lerp((0, -7.0, 1.7), (0, -7.4, 1.8), se), (0, 0, 1.6), (0, -.8, 1.1)); return [d, m]
    return f

def s10():
    k = 's10'; fon('#2C4A78'); isik('#FFE8C4', 1.0, '#A9C4F0', .55); c = kamera(); m = Maskot(x=0, y=-.4); kg = empty('kg', None, (1.35, -.55, 1.45)); box((1.15, .03, .62), (0, 0, 0), mat('dolar', '#7FB08A', .75, bump=('n', 40, .1)), kg, .012); box((.98, .035, .46), (0, 0, 0), mat('dolar2', '#A9CDAE', .75), kg, .01); text3d('100', .30, .012, mat('dolar3', '#2E6B49', .5), kg, (0, -.02, 0), bevel=.003); ar = text3d('SÖZ', .34, .02, mat('kirmizi', '#E23B2E', .35, coat=.5), kg, (0, .03, 0), (math.pi/2, 0, math.pi), bevel=.004)
    n = Insan('kadin', '#2F8F86', 3, '#DCDAD6', x=4, y=-.5, yon=-.3, boy=.98); nine_gozluk(n); ys = ball(1, (0, 0, 0), (.46, .20, .34), mat('yastik', '#FFFFFF', .85, sheen=.4, bump=('n', 9, .35))); ku = kulce(None, (0, 0, 0), 1.3); pa, so, sv, ni, si = ne(k, 'Para'), ne(k, 'söz'), ne(k, 'Sözü'), ne(k, 'Ninen'), ne(k, 'şimdi')
    def f(t):
        konus(m, k, t, (.1, so, ni, si)); q = sm(pa-.35, pa+.1, t); r = sm(ni-.4, ni+.1, t); m.x = -.55*q-.20*r; m.yon = .18*q; m.bakis = (.6*q*(1-sm(si-.2, si, t)), .1*q); m.el[1] = (.80, -.42, 1.12+.05*math.sin(t*7)) if pa < t < ni else ((.72, -.50, 1.0) if t > si else None); m.el[-1] = (-.74, -.35, .95+.08*math.sin(t*6)) if t < pa or sv < t < ni else None
        e = yay(t, pa-.2, .5)*(1-sm(ni-.35, ni-.05, t)); kg.scale = (max(.001, e*1.15),)*3; kg.location = (.50, -.75, 2.18+.05*math.sin(t*2)); kg.rotation_euler = (0, .08*math.sin(t*2), math.pi*sm(ne(k, 'arkasında')-.1, so, t)+.12*math.sin(t*1.7)+math.pi*2*sm(ne(k, 'kuralı')-.1, ne(k, 'kuralı')+.5, t))
        g = yay(t, ni-.3, .5); n.x = 4-3.22*g; n.el[-1] = (-.32, -.42, .62); n.el[1] = (.32, -.42, .62); n.mutlu = 1; n.kas = (.6+.6*(t > si), .2); n.kirp = 0; n.kafa = (-.15, 0); n.bakis = (-.3+.3*(t > si), 0); ys.location = (n.x-.08, -1.05, .50+n.z); ys.rotation_euler = (.1, 0, -.1); y = sm(ne(k, 'yastık')-.1, ne(k, 'altında'), t); ku.location = (n.x-.08+.12*y, -1.12, .36+.20*y); ku.rotation_euler = (.3, .2*y, .15); n.z = .05*abs(math.sin(t*5))*(t > ni+.4)
        bak(c, lerp((0, -6.0, 1.5), (.05, -6.9, 1.5), q), lerp((0, 0, 1.2), (.1, 0, 1.30), q), (0, -.9, 1.1)); 
        if t > si-.1: v = sm(si-.1, si+.5, t); m.egil = .10*v
        return [m, n]
    return f

def kur_sahne(sahne, w, h, orn):
    s = kur(w, h, FPS, orn); c = s.cycles; c.max_bounces = 4; c.diffuse_bounces = 2; c.adaptive_threshold = .08
    return s, globals()[sahne]()

def ciz(s, f, sahne, i, kl):
    t = i/FPS; t0 = time.time()
    for k in f(t): k.uygula(t)
    s.cycles.seed = i; s.render.filepath = f'{kl}/{sahne}_{i:05d}.jpg'; bpy.ops.render.render(write_still=True); print('KARE', sahne, i, round(time.time()-t0, 1), flush=True)

def main():
    a = sys.argv
    if a[1] == 'parca':            # film.py parca IS TOPLAM W H ORNEK KLASOR
        n, m, w, h, orn, kl = int(a[2]), int(a[3]), int(a[4]), int(a[5]), int(a[6]), a[7]; os.makedirs(kl, exist_ok=True); g = 0
        for sahne in SIRA:
            hep = [i for i in range(kare(sahne)) if (g+i) % m == n]; g += kare(sahne); hep = [i for i in hep if not os.path.exists(f'{kl}/{sahne}_{i:05d}.jpg')]
            if hep:
                s, f = kur_sahne(sahne, w, h, orn)
                for i in hep: ciz(s, f, sahne, i, kl)
        return
    sahne, bas, son, w, h, orn, kl = a[1], int(a[2]), int(a[3]), int(a[4]), int(a[5]), int(a[6]), a[7]; os.makedirs(kl, exist_ok=True); s, f = kur_sahne(sahne, w, h, orn)
    for i in range(bas, min(son, kare(sahne)), int(a[8]) if len(a) > 8 else 1): ciz(s, f, sahne, i, kl)
if __name__ == '__main__': main()
