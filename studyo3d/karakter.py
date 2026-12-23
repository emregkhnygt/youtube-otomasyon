"""Karakterler: tüylü maskot Acaba ve 1930'ların mahalle insanları."""
import math, random
from mathutils import Vector
from dunya import *

class Karakter:
    def __init__(s, x=0, y=0, boy=1.0, yon=0, faz=0.0):
        s.kok = empty('kar', None, (x, y, 0)); s.govde = empty('gvd', s.kok); s.boy = boy; s.x, s.y, s.z = x, y, 0; s.yon = yon; s.faz = faz
        s.kok.scale = (boy,)*3; s.agiz_ac = 0; s.kas = (0, 0); s.bakis = (0, 0); s.kirp = 0; s.mutlu = .5; s.ez = 0; s.egil = 0; s.yanegil = 0
        s.el = {-1: None, 1: None}; s.yuru = 0; s.kafa = (0, 0)
    def goz(s, parent, r, dx, z, y, iris='#6B3E1E', beyaz='#FFF8EC'):
        s.gozler = []; s.gr = r
        for k in (-1, 1):
            g = empty('goz', parent, (k*dx, y, z))
            ball(r, m=mat('beyaz'+beyaz, beyaz, .12, coat=1), parent=g)
            p = empty('p', g)
            ball(r*.60, (0, -r*.66, 0), (1, .62, 1), mat('iris'+iris, iris, .15, coat=1), p)
            ball(r*.37, (0, -r*.875, 0), (1, .48, 1), mat('bebek', '#0B0A0A', .05, coat=1), p)
            ball(r*.13, (-r*.17, -r*1.03, r*.19), (1, .4, 1), mat('parilti', '#FFFFFF', .2, emit=2.5), p)
            s.gozler.append((g, p))
    def kapak(s, m):
        """Göz kapağı: gözden büyük yarım küre, kırpınca döner."""
        s.kapaklar = []
        for g, _p in s.gozler:
            bpy.ops.mesh.primitive_uv_sphere_add(radius=s.gr*1.10, segments=32, ring_count=24); o = bpy.context.object
            import bmesh
            bm = bmesh.new(); bm.from_mesh(o.data)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context='VERTS'); bm.to_mesh(o.data); bm.free()
            sm = o.modifiers.new('s', 'SOLIDIFY'); sm.thickness = s.gr*.06
            link(o, g, m); s.kapaklar.append(o)
    def uygula(s, t):
        nefes = math.sin(t*2.6+s.faz)*.012
        hop = abs(math.sin(s.yuru*math.pi)) if s.yuru else 0
        s.kok.location = (s.x, s.y, s.z + hop*.10*s.boy)
        s.kok.rotation_euler = (0, 0, s.yon)
        ez = s.ez + (-.05*(1-hop) + .04*hop if s.yuru else 0)
        s.govde.scale = (1-ez*.55-nefes*.5, 1-ez*.55-nefes*.5, 1+ez+nefes)
        s.govde.rotation_euler = (s.egil, s.yanegil + (math.sin(s.yuru*math.pi)*.07 if s.yuru else 0), 0)
        kirp = s.kirp
        ct = (t+s.faz*1.7) % 3.4
        if ct < .16: kirp = max(kirp, math.sin(ct/.16*math.pi))
        for (g, p), kp in zip(s.gozler, s.kapaklar):
            p.rotation_euler = (s.bakis[1]*.55, 0, s.bakis[0]*.65)
            kp.rotation_euler = (math.radians(-62 + 125*kirp), 0, 0)
        s.poz(t)

def kol(s, k, omuz, el, r, tube_o, el_o):
    o, e = Vector(omuz), Vector(el); d = (e-o); orta = (o+e)/2 + Vector((k*.10, .04, -.09*(1.2-min(1, d.length))))
    set_tube(tube_o, [o, orta, e]); el_o.location = e

class Maskot(Karakter):
    """Acaba: kanal logosundaki gözlerin sahibi."""
    H = 1.5
    def __init__(s, **k):
        super().__init__(**k); G = s.govde
        prof = []
        for i in range(41):
            a = math.pi*i/40; z = -math.cos(a); r = math.sin(a)**.86*(.60 + .07*math.cos(a*1.0) - .05*z)
            prof.append((max(.0005, r), .82+z*.70))
        deri = mat('mdleri', '#E9CFA6', .7); s.b = lathe(prof, deri, G, seg=72)
        s.b.data.materials.append(hair_mat('tuy', '#D9A867', '#FFF6E3'))
        # Yüz ve göbek tüysüz kalmasın ama kısa olsun: yoğunluk grubu
        vg = s.b.vertex_groups.new(name='yog')
        for v in s.b.data.vertices:
            x, y, z = v.co; yuz = y < -.2 and ((x/.46)**2 + ((z-.93)/.36)**2) < 1
            vg.add([v.index], .05 if yuz else 1.0, 'REPLACE')
        fur(s.b, 3600, .13, 2, 12, group='yog', rough=.035, radius=.010)
        s.yuz = empty('yuz', G, (0, 0, 0))
        s.goz(s.yuz, .215, .205, 1.06, -.47, '#1E8A7A'); s.kapak(mat('mkapak', '#E3B878', .6))
        s.kaslar = [tube([(-.17, 0, 0), (0, -.03, .06), (.17, 0, 0)], .042, mat('mkas', '#F07A1A', .55, sheen=.5), s.yuz) for _ in (0, 1)]
        s.agiz = ball(1, (0, -.575, .70), (.12, .05, .03), mat('agiz', '#4A1020', .35), s.yuz)
        s.dil = ball(1, (0, -.63, .66), (.07, .03, .02), mat('dil', '#F0626B', .3, sss=.3, coat=.6), s.yuz)
        s.gul = tube([(-.15, 0, 0), (0, 0, -.05), (.15, 0, 0)], .013, mat('agizc', '#5A2A18', .4), s.yuz)
        am = mat('atki', '#0F7F70', .85, sheen=.6, bump=('fabric', 26, .5))
        at = lathe([(.585+.075*math.cos(a), .46+.085*math.sin(a)) for a in [2*math.pi*i/16 for i in range(17)]], am, G); at.scale = (1.04, 1.04, 1)
        uc = box((.17, .07, .34), (.20, -.665, .28), am, G, .03); uc.rotation_euler = (-.10, .16, 0); s.atki_uc = uc
        tm = mat('mayak', '#F58A1F', .5, sss=.15)
        s.ayak = [ball(.19, (k*.24, -.10, .09), (1, 1.35, .55), tm, s.kok) for k in (-1, 1)]
        km = mat('mkol', '#EFD3A4', .65, sheen=.8); s.kollar = {}
        for k in (-1, 1): s.kollar[k] = (tube([(0, 0, 0)]*3, .072, km, G), ball(.125, m=tm, parent=G)); ball(.10, (k*.50, -.10, .84), m=km, parent=G)
    def poz(s, t):
        for i, k in enumerate((-1, 1)):
            h = s.kas[i]; o = s.kaslar[i]; o.location = (k*.215, -.60, 1.335+h*.11); o.rotation_euler = (0, k*(-.12)+h*k*.14, 0)
            set_tube(o, [(-.16, .02, -h*.03), (0, -.03, .045+h*.05), (.16, .02, -h*.03)])
            el = s.el[k] or (k*(.74+.02*math.sin(t*2.6+k)), -.14, .55+.02*math.sin(t*2.6+s.faz))
            kol(s, k, (k*.50, -.10, .84), el, .07, *s.kollar[k])
            a = s.ayak[i]; f = max(0, math.sin(s.yuru*math.pi*1 + (0 if k < 0 else math.pi))) if s.yuru else 0
            a.location.z = .09+f*.14; a.location.y = -.10-f*.08
        ac = s.agiz_ac; s.agiz.scale = (.13+.03*ac*s.mutlu, .045, .012+.105*ac); s.agiz.location = (0, -.60, .73-.05*ac)
        s.dil.scale = (.075, .03, .001+.035*ac); s.dil.location.z = .72-.05*ac-.06*ac; s.dil.hide_render = ac < .25; s.agiz.hide_render = ac < .06
        s.gul.location = (0, -.625, .74); m = s.mutlu
        set_tube(s.gul, [(-.16, .03, .06*m), (0, -.01, -.035*m), (.16, .03, .06*m)]); s.gul.hide_render = ac >= .06

TEN = ['#F1B58E', '#E8A27A', '#D98F63', '#F6C6A3', '#B9744C']
class Insan(Karakter):
    """Tombul, iri başlı 30'lar mahallelisi. tur: adam | kadin | baskan | polis | bankaci"""
    def __init__(s, tur='adam', renk='#C8553D', ten=0, sac='#3A2418', sapka=None, biyik=None, **k):
        super().__init__(**k); G = s.govde; s.tur = tur; rnd = random.Random(renk+tur)
        tenm = mat('ten'+TEN[ten], TEN[ten], .42, sss=.35); sm = mat('sac'+sac, sac, .5, bump=('n', 18, .5)); km = mat('kumas'+renk, renk, .85, sheen=.5, bump=('n', 90, .25))
        if tur == 'kadin': prof = [(.0, .16), (.40, .16), (.44, .20), (.37, .42), (.27, .66), (.25, .78), (.17, .90), (.10, .95), (0, .96)]
        else: prof = [(0, .20), (.26, .20), (.33, .26), (.355, .42), (.34, .60), (.29, .78), (.19, .90), (.10, .95), (0, .96)]
        o = lathe(prof, km, G); u = o.modifiers.new('s', 'SUBSURF'); u.render_levels = 2
        pm = mat('pant'+('#2B2B38'), '#2B2B38', .8); ay = mat('ayakkabi', '#3B2217', .3, coat=.6)
        s.bacak = [(tube([(0, 0, 0)]*3, .095, tenm if tur == 'kadin' else pm, s.kok), ball(.13, m=ay, parent=s.kok, scale=(.85, 1.4, .6))) for _ in (0, 1)]
        K = s.kafa_o = empty('kafa', G, (0, 0, .93)); s.K = K
        ball(.40, (0, 0, .36), (1.0, .93, 1.02), tenm, K, 56)
        ball(.17, (0, -.10, .14), (1.5, 1.35, .9), tenm, K)                       # çene / yanak
        for k_ in (-1, 1):
            ball(.085, (k_*.395, .02, .33), (.55, .9, 1.1), tenm, K)
            ball(.075, (k_*.235, -.315, .225), (1.1, .4, .8), mat('yanak', '#F08A78', .5, sss=.4), K)
        ball(.078, (0, -.40, .295), (1.05, 1, .92), mat('burun'+TEN[ten], tuple(min(1, c*f) for c, f in zip(srgb(TEN[ten])[:3], (1.02, .86, .82)))+(1,), .35, sss=.45, coat=.3), K)
        s.goz(K, .125, .142, .405, -.305, rnd.choice(['#5A3416', '#3E5F7A', '#4C6B3A'])); s.kapak(tenm)
        s.kaslar = [tube([(0, 0, 0)]*3, .024, sm, K) for _ in (0, 1)]
        s.agiz = ball(1, (0, -.375, .15), (.08, .04, .02), mat('agiz', '#4A1020', .35), K)
        s.gul = tube([(0, 0, 0)]*3, .012, mat('dudak', '#9C3B38', .4), K)
        # saç
        if tur == 'kadin':
            ball(.43, (0, .07, .43), (1.02, .95, .98), sm, K)
            for a in range(-3, 4): ball(.13, (.40*math.sin(a*.62), .17*math.cos(a*.62)+.10, .17+.03*abs(a)), (1, 1, 1.1), sm, K, 24)
            ball(.20, (-.17, -.22, .66), (1.3, .8, .5), sm, K); ball(.16, (.17, -.23, .66), (1.2, .7, .5), sm, K)
        elif not (tur == 'adam' and sapka is None and rnd.random() < .0):
            ball(.415, (0, .06, .43), (1.0, .95, .93), sm, K)
        if biyik: 
            for k_ in (-1, 1): tube([(0, -.43, .205), (k_*.07, -.42, .215), (k_*.155, -.365, .175)], .032, sm, K)
        sp = sapka
        if sp in ('fotr', 'kasket', 'polis'):
            c = {'fotr': '#5A4632', 'kasket': '#6E6A5E', 'polis': '#1C2C4C'}[sp]; hm = mat('sapka'+c+renk, c, .8, sheen=.6, bump=('n', 70, .25)); H = empty('sapka', K, (0, .02, .58)); H.rotation_euler = (-.10, 0, .05)
            if sp == 'fotr':
                lathe([(0, .30), (.10, .285), (.22, .30), (.30, .24), (.355, .06), (.375, .02), (.52, .03), (.56, .07), (.55, .035), (.52, -.01), (.36, -.02), (.33, -.03)], hm, H).modifiers.new('s', 'SUBSURF').render_levels = 2
                lathe([(.372, .015), (.378, .03), (.366, .10), (.355, .105)], mat('serit', '#1E1712', .5), H)
            elif sp == 'kasket':
                ball(.44, (0, .02, .02), (1, 1, .48), hm, H); ball(.26, (0, -.36, -.03), (1.1, .9, .16), hm, H); ball(.03, (0, 0, .225), m=hm, parent=H)
            else:
                lathe([(0, .26), (.36, .27), (.47, .20), (.44, .12), (.37, .05), (.37, -.03)], hm, H).modifiers.new('s', 'SUBSURF').render_levels = 2
                ball(.27, (0, -.34, -.03), (1.1, .8, .13), mat('siper', '#0A0A0D', .12, coat=1), H); ball(.06, (0, -.415, .10), (1, .35, 1.2), mat('altin', '#FFC04A', .2, 1), H)
        # kıyafet ayrıntısı
        if tur != 'kadin':
            box((.16, .05, .20), (0, -.262, .80), mat('gomlek', '#F4EEE2', .7), G, .02); a_ = {'baskan': '#8E1F2B', 'polis': '#141B2C'}.get(tur, '#2E4A6B')
            kr = box((.075, .035, .26), (0, -.315, .72), mat('kravat'+a_, a_, .5), G, .02); kr.rotation_euler = (-.20, 0, 0)
            for i in range(2): ball(.02, (0, -.362+.0*i, .50-.12*i), m=mat('dugme', '#E8D9B0', .3), parent=G, seg=16)
        else:
            for a in range(-2, 3): ball(.05, (.18*math.sin(a*.5), -.20*math.cos(a*.5)-.02, .90), m=mat('inci', '#F7F1E6', .15, coat=1), parent=G, seg=20)
        if tur == 'baskan':
            for k_ in (-1, 1):
                r = lathe([(.092, 0), (.10, .008), (.108, 0), (.10, -.008), (.092, 0)], mat('gozluk', '#C9A14A', .2, 1), K, (k_*.142, -.44, .40)); r.rotation_euler = (math.pi/2, 0, 0); r.scale = (1.25,)*3
        s.kollar = {k_: (tube([(0, 0, 0)]*3, .082, km, G), ball(.095, m=tenm, parent=G)) for k_ in (-1, 1)}
        for k_ in (-1, 1): ball(.098, (k_*.262, -.01, .765), m=km, parent=G)
    def poz(s, t):
        s.kafa_o.rotation_euler = (s.kafa[1]+math.sin(t*1.7+s.faz)*.02, math.sin(t*1.3+s.faz)*.03, s.kafa[0])
        for i, k in enumerate((-1, 1)):
            h = s.kas[i]; set_tube(s.kaslar[i], [(k*.07, -.408, .545+h*.05-.0), (k*.15, -.405, .585+h*.07), (k*.235, -.345, .555+h*.03)])
            el = s.el[k] or (k*(.44+.01*math.sin(t*2.4+s.faz)), -.10, .36)
            kol(s, k, (k*.27, -.01, .76), el, .08, *s.kollar[k])
            f = math.sin(s.yuru*math.pi+(0 if k < 0 else math.pi)) if s.yuru else 0; up = max(0, f)
            b, a = s.bacak[i]; a.location = (k*.15, -.06-f*.13, .08+up*.10); set_tube(b, [(k*.14, 0, .30), (k*.15, -.02-f*.07, .20+up*.06), (k*.15, -.0-f*.13, .10+up*.10)])
        ac = s.agiz_ac; m = s.mutlu
        s.agiz.scale = (.075+.02*m, .035, .010+.065*ac); s.agiz.location = (0, -.385, .125-.02*ac); s.agiz.hide_render = ac < .08; s.gul.hide_render = ac >= .08
        set_tube(s.gul, [(-.10, -.352, .125+.05*m), (0, -.402, .125-.02*m), (.10, -.352, .125+.05*m)])
