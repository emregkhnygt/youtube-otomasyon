"""Eşya ve mekânlar."""
import math, random
from dunya import *
ALTIN = lambda: mat('altin', '#FFB52E', .20, 1)
AHSAP = lambda: mat('ahsap', '#A8683A', .5, bump=('wood', 2.2, .15), coat=.25)

def kulce(parent=None, loc=(0, 0, 0), s=1.0, rot=0, m=None):
    a, b, h = .30*s, .125*s, .13*s; k = .76
    v = [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0), (-a*.9, -b*k, h), (a*.9, -b*k, h), (a*.9, b*k, h), (-a*.9, b*k, h)]
    me = bpy.data.meshes.new('kulce'); me.from_pydata(v, [], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    o = bpy.data.objects.new('kulce', me); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o
    bv = o.modifiers.new('b', 'BEVEL'); bv.width = .018*s; bv.segments = 4; link(o, parent, m or ALTIN()); o.modifiers.new('w', 'WEIGHTED_NORMAL'); o.location = loc; o.rotation_euler = (0, 0, rot); return o

def yigin(n, parent=None, loc=(0, 0, 0), s=1.0, taban=4):
    g = empty('yigin', parent, loc); out = []; kat = 0; k = 0
    while k < n:
        adet = max(1, taban-kat//1) if taban-kat > 0 else 1
        for i in range(adet):
            if k >= n: break
            out.append(kulce(g, ((i-(adet-1)/2)*.29*s, 0, kat*.135*s), s, math.pi/2 + random.Random(k).uniform(-.05, .05))); k += 1
        kat += 1
    return g, out

def para(parent=None, loc=(0, 0, 0), r=.16, rot=(0, 0, 0)):
    g = empty('para', parent, loc); g.rotation_euler = rot
    lathe([(0, -.018), (r*.95, -.018), (r, -.012), (r, .012), (r*.95, .018), (r*.86, .018), (r*.83, .010), (0, .010)], ALTIN(), g); text3d('$', r*1.25, .008, ALTIN(), g, (0, 0, .012), (0, 0, 0), .004); return g

def deste(yaz, parent=None, loc=(0, 0, 0), n=8):
    g = empty('deste', parent, loc); ym = mat('dolar', '#7FB08A', .75, bump=('n', 40, .1))
    for i in range(n):
        o = box((.95, .46, .045), (random.Random(i).uniform(-.02, .02), random.Random(i+9).uniform(-.02, .02), .03+i*.052), ym, g, .012); o.rotation_euler[2] = random.Random(i+3).uniform(-.04, .04)
    box((.20, .475, .053*n), (0, 0, .027*n), mat('bant', '#F6E7C4', .6), g, .01); return g

def banka(ad='BANKA', parent=None, loc=(0, 0, 0), renk='#EADFC8'):
    g = empty('banka', parent, loc); t = mat('tas'+renk, renk, .75, bump=('n', 25, .15)); k = mat('koyutas', '#B9A98A', .8)
    for i in range(3): box((4.4-.3*i, 1.5-.18*i, .14), (0, -.1+.07*i, .07+.14*i), k if i % 2 else t, g, .02)
    box((3.6, .9, 2.1), (0, .25, 1.45), t, g, .03)
    for x in (-1.5, -.75, .75, 1.5):
        cyl(.17, 1.85, (x, -.38, 1.42), t, g, .01, .145); box((.44, .44, .12), (x, -.38, .50), t, g, .03); box((.44, .44, .12), (x, -.38, 2.38), t, g, .03)
    box((4.0, 1.25, .36), (0, .02, 2.62), t, g, .03)
    v = [(-2.05, -.62, 2.8), (2.05, -.62, 2.8), (0, -.62, 3.55), (-2.05, .6, 2.8), (2.05, .6, 2.8), (0, .6, 3.55)]
    me = bpy.data.meshes.new('cati'); me.from_pydata(v, [], [(0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (1, 4, 5, 2), (0, 3, 4, 1)]); o = bpy.data.objects.new('cati', me); link(o, g, k, False)
    text3d(ad, .36, .012, mat('koyuyazi', '#2A1C12', .5), g, (0, -.66, 2.62))
    kapi = box((.82, .12, 1.45), (0, -.22, 1.12), mat('kapi', '#5B3620', .45, bump=('wood', 3, .2), coat=.4), g, .03); ball(.045, (.26, -.32, 1.1), m=ALTIN(), parent=g); g['kapi'] = 1; return g

def yatak(parent=None, loc=(0, 0, 0)):
    g = empty('yatak', parent, loc); w = AHSAP()
    box((2.5, 1.5, .26), (0, 0, .34), w, g, .06); box((.16, 1.6, 1.25), (-1.28, 0, .66), w, g, .07); box((.16, 1.6, .75), (1.28, 0, .42), w, g, .07)
    d = box((2.38, 1.42, .34), (0, 0, .60), mat('carsaf', '#F7F0E2', .85), g, .13); 
    y = box((1.45, 1.52, .20), (.48, 0, .74), mat('yorgan', '#C4473A', .9, sheen=.6, bump=('n', 14, .4)), g, .09)
    for i in range(3):
        for j in range(3): box((.40, .42, .03), (.02+i*.45, -.48+j*.48, .845), mat('yama%d' % ((i+j) % 3), ['#E9A23B', '#2F7F86', '#EBDDBF'][(i+j) % 3], .9, sheen=.4), g, .014)
    ys = ball(1, (-.88, 0, .88), (.34, .60, .15), mat('yastik', '#FFFFFF', .85, sheen=.4, bump=('n', 9, .35)), g); return g, ys

def kasa(parent=None, loc=(0, 0, 0)):
    """Açık yuvarlak kapılı dev kasa; kapağı ayrı döner."""
    g = empty('kasa', parent, loc); c = mat('celik', '#8E9AA6', .32, 1); k = mat('koyucelik', '#46525E', .4, 1)
    ic = lathe([(0, 0), (1.25, 0), (1.25, .02), (1.25, 1.3), (1.62, 1.3), (1.62, 1.18), (1.34, 1.16)], k, g, (0, 1.3, 1.62)); ic.rotation_euler = (math.pi/2, 0, 0)
    me = bpy.data.meshes.new('duvar'); v, f = [], []; n = 64
    for i in range(n):
        a = 2*math.pi*i/n; v.append((1.6*math.cos(a), 0, 1.62+1.6*math.sin(a))); q = 7/max(abs(math.cos(a)), abs(math.sin(a))); v.append((q*math.cos(a), 0, 1.62+q*math.sin(a)))
    for i in range(n): j = (i+1) % n; f.append((2*i, 2*i+1, 2*j+1, 2*j))
    me.from_pydata(v, [], f); link(bpy.data.objects.new('duvar', me), g, mat('kasaduvar', '#33566B', .6, bump=('n', 6, .1)), False)
    for i in range(20):
        a = 2*math.pi*i/20; ball(.05, (1.48*math.cos(a), -.06, 1.62+1.48*math.sin(a)), m=c, parent=g, seg=16)
    box((2.3, 1.2, .06), (0, .65, .62), k, g, .01)
    kp = empty('kapak', g, (-1.55, -.1, 1.62)); d = cyl(1.36, .30, (1.5, 0, 0), c, kp, .06); d.rotation_euler = (math.pi/2, 0, 0)
    d2 = cyl(1.0, .12, (1.5, -.18, 0), k, kp, .04); d2.rotation_euler = (math.pi/2, 0, 0)
    for i in range(6):
        a = math.pi*i/3; tube([(1.5, -.30, 0), (1.5+.55*math.cos(a), -.30, .55*math.sin(a))], .035, c, kp); ball(.075, (1.5+.55*math.cos(a), -.30, .55*math.sin(a)), m=ALTIN(), parent=kp, seg=20)
    cyl(.15, .12, (1.5, -.30, 0), ALTIN(), kp, .03, rot=(math.pi/2, 0, 0)); return g, kp

def parmaklik(parent=None, loc=(0, 0, 0), w=2.0, d=1.6, h=2.4):
    g = empty('parm', parent, loc); m = mat('demir', '#2E3640', .35, 1)
    for x in [i*w/6-w/2 for i in range(7)]: cyl(.05, h, (x, -d/2, h/2), m, g, .01, verts=20)
    for z in (.06, h): box((w+.2, .16, .12), (0, -d/2, z), m, g, .03)
    return g

def masa(parent=None, loc=(0, 0, 0)):
    g = empty('masa', parent, loc); w = mat('maun', '#7A3B22', .35, bump=('wood', 2, .1), coat=.6)
    box((2.7, 1.1, .12), (0, 0, .92), w, g, .04); box((2.45, .85, .86), (0, .05, .45), w, g, .03)
    for x in (-.8, 0, .8): box((.66, .04, .60), (x, -.38, .46), mat('maun2', '#8E4A2C', .35, coat=.5), g, .03)
    return g

def tezgah(parent=None, loc=(0, 0, 0)):
    g = empty('tezgah', parent, loc); w = AHSAP(); box((.9, 1.5, .98), (0, 0, .49), w, g, .04); box((1.1, 1.7, .09), (0, 0, 1.02), mat('mermer', '#EFE9DD', .2, coat=.6), g, .03)
    for y in [i*.24-.72 for i in range(7)]: cyl(.022, 1.0, (.30, y, 1.56), ALTIN(), g, .005, verts=16)
    box((.10, 1.6, .10), (.30, 0, 2.08), w, g, .03); return g

def takvim(yaz, alt='', parent=None, loc=(0, 0, 0), renk='#C8372D'):
    g = empty('takvim', parent, loc); box((1.5, .16, 1.55), (0, 0, .78), mat('kagit', '#FFF9EC', .7), g, .05); box((1.52, .19, .42), (0, 0, 1.40), mat('tk'+renk, renk, .4, coat=.4), g, .05)
    for x in (-.45, .45): tube([(x, -.12, 1.52), (x, -.16, 1.72), (x, .10, 1.72), (x, .10, 1.50)], .035, mat('celik', '#8E9AA6', .32, 1), g)
    return g, text3d(yaz, .62, .03, mat('murekkep', '#22262E', .4), g, (0, -.10, .62), bevel=.008), text3d(alt, .27, .02, mat('kagit', '#FFF9EC', .7), g, (0, -.115, 1.38), bevel=.004)

def tren(parent=None, loc=(0, 0, 0), vagon=3):
    g = empty('tren', parent, loc); r = mat('trenk', '#B5342B', .3, coat=.8); s = mat('trens', '#1F2A33', .35, coat=.5); tek = []
    def teker(x, y, rr, p=g):
        q = empty('teker', p, (x, y, rr)); c = cyl(rr, .10, (0, 0, 0), s, q, .02, rot=(math.pi/2, 0, 0)); cyl(rr*.35, .13, (0, 0, 0), ALTIN(), q, .02, rot=(math.pi/2, 0, 0))
        for i in range(3): b = box((rr*1.7, .05, .04), (0, -.055, 0), ALTIN(), q, .01); b.rotation_euler = (0, i*math.pi/3, 0)
        tek.append((q, rr))
    box((2.3, .8, .14), (0, 0, .42), s, g, .04); k = cyl(.40, 1.5, (.28, 0, .92), r, g, .05); k.rotation_euler = (0, math.pi/2, 0)
    for x in (-.25, .3, .85): b = cyl(.415, .06, (x, 0, .92), ALTIN(), g, .01); b.rotation_euler = (0, math.pi/2, 0)
    cyl(.42, .10, (1.05, 0, .92), s, g, .03, rot=(0, math.pi/2, 0)); ball(.11, (1.12, 0, 1.0), m=mat('far', '#FFF2B8', .2, emit=6), parent=g)
    lathe([(.10, 0), (.11, .30), (.20, .46), (.17, .47), (.08, .3)], s, g, (.80, 0, 1.28)); ball(.13, (.25, 0, 1.33), m=ALTIN(), parent=g)
    box((.72, .82, 1.0), (-.78, 0, .98), r, g, .06); box((.92, 1.0, .10), (-.78, 0, 1.53), s, g, .04); box((.40, .84, .36), (-.78, 0, 1.16), mat('cam', '#FFE9A8', .1, emit=.8), g, .03)
    for x in (.75, .15, -.45, -.95):
        for y in (-.42, .42): teker(x, y, .23)
    for v in range(vagon):
        x0 = -2.55-v*1.95; box((1.65, .82, .50), (x0, 0, .62), mat('vagon', '#2C6E63', .4, coat=.5), g, .05); box((1.75, .10, .07), (x0, -.40, .88), ALTIN(), g, .02); box((.4, .1, .08), (x0+.95, 0, .42), s, g, .02)
        for i in range(4):
            for j in range(2): kulce(g, (x0-.55+i*.37, -.16+.32*j, .86), 1.05, math.pi/2)
        for i in range(3): kulce(g, (x0-.37+i*.37, 0, 1.0), 1.05, math.pi/2)
        for x in (-.5, .5):
            for y in (-.42, .42): teker(x0+x, y, .19)
    return g, tek

def ray(parent=None, uz=26):
    g = empty('ray', parent)
    for y in (-.42, .42): box((uz, .07, .07), (0, y, .035), mat('celik', '#8E9AA6', .32, 1), g, .01)
    for i in range(int(uz/.55)): box((.2, 1.25, .05), (-uz/2+i*.55, 0, .012), mat('traves', '#5E4230', .8), g, .015, 2)
    return g

def kale(parent=None, loc=(0, 0, 0)):
    g = empty('kale', parent, loc); t = mat('granit', '#CFCBC0', .7, bump=('n', 30, .2)); k = mat('koyutas', '#B9A98A', .8)
    box((4.6, 2.6, 1.7), (0, 0, .85), t, g, .06); box((3.6, 2.0, .7), (0, 0, 2.05), t, g, .06); box((3.8, 2.2, .12), (0, 0, 2.45), k, g, .03)
    for x in (-2.35, 2.35): box((.8, .8, 2.1), (x, -1.2, 1.05), t, g, .06); box((.95, .95, .14), (x, -1.2, 2.15), k, g, .03)
    for x in (-1.6, -1.05, 1.05, 1.6): box((.28, .06, .62), (x, -1.31, 1.0), mat('pencere', '#22303C', .15, coat=1), g, .02)
    box((1.2, .16, 1.35), (0, -1.33, .68), mat('koyucelik', '#46525E', .4, 1), g, .04); text3d('FORT KNOX', .42, .012, mat('koyuyazi', '#2A1C12', .5), g, (0, -1.04, 2.06)); return g

def nine_gozluk(k):
    for x in (-1, 1):
        r = lathe([(.092, 0), (.10, .008), (.108, 0), (.10, -.008), (.092, 0)], mat('gozluk', '#C9A14A', .2, 1), k.K, (x*.142, -.46, .39)); r.rotation_euler = (math.pi/2, 0, 0); r.scale = (1.35,)*3

def kitaplik(parent=None, loc=(0, 0, 0)):
    g = empty('kitap', parent, loc); w = AHSAP(); r = random.Random(int(loc[0]*10)+50); box((1.15, .35, 3.0), (0, .1, 1.5), w, g, .03)
    for k in range(5):
        x = -.48; box((1.05, .30, .05), (0, -.10, .16+k*.56), w, g, .01)
        while x < .42: b = r.uniform(.07, .13); h = r.uniform(.30, .44); box((b, .24, h), (x+b/2, -.12, .19+k*.56+h/2), mat('kt%d' % r.randrange(5), ['#1C5A66', '#E9B23C', '#F1E4C8', '#7B2D3B', '#3F7A55'][r.randrange(5)], .6), g, .012, 2); x += b+.008
    return g
