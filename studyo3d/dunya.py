"""3D dünya: ışık, malzeme, temel şekil yardımcıları (Blender / Cycles)."""
import math, random
import bpy
from mathutils import Vector

FONT = None
MATS = {}

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16)/255 for i in (0, 2, 4)]
    return tuple(x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4 for x in c) + (1,)

def mat(name, color, rough=.45, metal=0, sss=0, coat=0, emit=0, bump=None, sheen=0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    n = m.node_tree.nodes; l = m.node_tree.links
    b = next(x for x in n if x.type == 'BSDF_PRINCIPLED'); I = b.inputs
    col = srgb(color) if isinstance(color, str) else color
    I['Base Color'].default_value = col; I['Roughness'].default_value = rough; I['Metallic'].default_value = metal
    if sss:
        I['Subsurface Weight'].default_value = sss; I['Subsurface Radius'].default_value = (.35, .14, .08); I['Subsurface Scale'].default_value = .12
    if coat: I['Coat Weight'].default_value = coat; I['Coat Roughness'].default_value = .12
    if sheen: I['Sheen Weight'].default_value = sheen; I['Sheen Roughness'].default_value = .4
    if emit: I['Emission Color'].default_value = col; I['Emission Strength'].default_value = emit
    if bump:
        kind, scale, strength = bump
        tc = n.new('ShaderNodeTexCoord'); mp = n.new('ShaderNodeMapping'); bp = n.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = strength; bp.inputs['Distance'].default_value = .03
        l.new(tc.outputs['Object'], mp.inputs['Vector'])
        if kind == 'wood':
            mp.inputs['Scale'].default_value = (scale, scale*.12, scale)
            t = n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = 4; t.inputs['Detail'].default_value = 8; out = t.outputs[0]
            r = n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = .35; r.color_ramp.elements[1].position = .68
            r.color_ramp.elements[0].color = tuple(c*.45 for c in col[:3]) + (1,); r.color_ramp.elements[1].color = col
            l.new(out, r.inputs['Fac']); l.new(r.outputs['Color'], I['Base Color'])
        elif kind == 'fabric':
            t = n.new('ShaderNodeTexWave'); t.inputs['Scale'].default_value = scale; t.inputs['Distortion'].default_value = 1.5; out = t.outputs[1]
        else:
            t = n.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = scale; t.inputs['Detail'].default_value = 6; out = t.outputs[0]
        l.new(mp.outputs['Vector'], t.inputs['Vector']); l.new(out, bp.inputs['Height']); l.new(bp.outputs['Normal'], I['Normal'])
    MATS[name] = m; return m

def link(o, parent=None, m=None, smooth=True):
    if o.name not in bpy.context.scene.collection.objects and not o.users_collection: bpy.context.scene.collection.objects.link(o)
    if parent: o.parent = parent
    if m: o.data.materials.clear(); o.data.materials.append(m)
    if smooth and o.type == 'MESH':
        for p in o.data.polygons: p.use_smooth = True
    return o

def empty(name='grup', parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(o); o.parent = parent; o.location = loc; return o

def ball(r=1, loc=(0, 0, 0), scale=(1, 1, 1), m=None, parent=None, seg=40):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, segments=seg, ring_count=seg//2); o = bpy.context.object
    link(o, parent, m); o.location = loc; o.scale = scale; return o

def box(size=(1, 1, 1), loc=(0, 0, 0), m=None, parent=None, bevel=.05, seg=4):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object; o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL'); b.width = min(bevel, min(size)*.48); b.segments = seg
        bpy.ops.object.modifier_apply(modifier='b')
    link(o, parent, m, True); o.location = loc
    w = o.modifiers.new('w', 'WEIGHTED_NORMAL'); w.keep_sharp = False
    return o

def cyl(r=1, h=1, loc=(0, 0, 0), m=None, parent=None, bevel=.04, r2=None, verts=56, rot=(0, 0, 0)):
    if r2 is None: bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, vertices=verts)
    else: bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=h, vertices=verts)
    o = bpy.context.object
    if bevel:
        b = o.modifiers.new('b', 'BEVEL'); b.width = min(bevel, h*.45); b.segments = 4; b.limit_method = 'ANGLE'
        bpy.ops.object.modifier_apply(modifier='b')
    link(o, parent, m, True); o.location = loc; o.rotation_euler = rot
    o.modifiers.new('w', 'WEIGHTED_NORMAL'); return o

def lathe(profile, m=None, parent=None, loc=(0, 0, 0), seg=64):
    """(yarıçap, yükseklik) noktalarından dönel yüzey."""
    v, f = [], []
    for r, z in profile:
        for i in range(seg):
            a = 2*math.pi*i/seg; v.append((r*math.cos(a), r*math.sin(a), z))
    for k in range(len(profile)-1):
        for i in range(seg):
            j = (i+1) % seg; f.append((k*seg+i, k*seg+j, (k+1)*seg+j, (k+1)*seg+i))
    me = bpy.data.meshes.new('lathe'); me.from_pydata(v, [], f); o = bpy.data.objects.new('lathe', me); link(o, parent, m); o.location = loc; return o

def text3d(s, size=1, depth=.12, m=None, parent=None, loc=(0, 0, 0), rot=(math.pi/2, 0, 0), bevel=.02):
    global FONT
    if FONT is None: FONT = bpy.data.fonts.load(__file__.rsplit('/', 1)[0] + '/baslik.ttf')
    c = bpy.data.curves.new('yazi', 'FONT'); c.body = s; c.font = FONT; c.size = size; c.extrude = depth; c.bevel_depth = bevel; c.bevel_resolution = 3
    c.space_character = 1.12; c.align_x = 'CENTER'; c.align_y = 'CENTER'; o = bpy.data.objects.new('yazi', c); link(o, parent, m); o.location = loc; o.rotation_euler = rot; return o

def tube(pts, r, m=None, parent=None, res=8):
    c = bpy.data.curves.new('tube', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = r; c.bevel_resolution = res; c.use_fill_caps = True; c.resolution_u = 16
    s = c.splines.new('BEZIER'); s.bezier_points.add(len(pts)-1)
    for p, q in zip(s.bezier_points, pts): p.co = q; p.handle_left_type = p.handle_right_type = 'AUTO'
    o = bpy.data.objects.new('tube', c); link(o, parent, m); return o

def set_tube(o, pts):
    for p, q in zip(o.data.splines[0].bezier_points, pts): p.co = q

def fur(o, count, length, m_index=1, children=8, seed=1, rough=.05, group=None, root=.9, tip=.15, radius=.012):
    ps = o.modifiers.new('tuy', 'PARTICLE_SYSTEM').particle_system; s = ps.settings; ps.seed = seed
    s.type = 'HAIR'; s.count = count; s.hair_length = length; s.hair_step = 4; s.render_step = 3
    s.child_type = 'INTERPOLATED'; s.rendered_child_count = children; s.child_length = 1; s.clump_factor = .25
    s.roughness_1 = rough; s.roughness_2 = rough; s.roughness_endpoint = rough
    s.root_radius = root; s.tip_radius = tip; s.radius_scale = radius; s.material = m_index
    s.use_advanced_hair = True; s.brownian_factor = .02
    if group: ps.vertex_group_density = group
    return ps

def hair_mat(name, color, color2):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree.nodes; l = m.node_tree.links; n.clear()
    out = n.new('ShaderNodeOutputMaterial'); b = n.new('ShaderNodeBsdfPrincipled'); hi = n.new('ShaderNodeHairInfo'); r = n.new('ShaderNodeValToRGB')
    r.color_ramp.elements[0].color = srgb(color); r.color_ramp.elements[1].color = srgb(color2)
    l.new(hi.outputs['Intercept'], r.inputs['Fac']); l.new(r.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .55
    b.inputs['Sheen Weight'].default_value = .4
    l.new(b.outputs[0], out.inputs['Surface']); MATS[name] = m; return m

def kur(w, h, fps=24, samples=32):
    bpy.ops.wm.read_factory_settings(use_empty=True); MATS.clear()
    global FONT; FONT = None
    s = bpy.context.scene; s.render.engine = 'CYCLES'; s.render.resolution_x = w; s.render.resolution_y = h; s.render.fps = fps
    c = s.cycles; c.device = 'CPU'; c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = .04
    c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.max_bounces = 6; c.diffuse_bounces = 3; c.glossy_bounces = 3; c.transmission_bounces = 4
    c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4
    s.render.use_persistent_data = True
    s.view_settings.view_transform = 'AgX'
    for ad in ('AgX - Punchy', 'Punchy', 'AgX - High Contrast', 'High Contrast'):
        try: s.view_settings.look = ad; break
        except TypeError: pass
    s.view_settings.exposure = .95
    s.render.image_settings.file_format = 'JPEG'; s.render.image_settings.quality = 95
    return s

def isik(renk='#FFF1DC', guc=1.0, gok='#BFE3EE', gokguc=.55, taraf=-1):
    w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; w.use_nodes = True
    n = w.node_tree.nodes; bg = next(x for x in n if x.type == 'BACKGROUND'); bg.inputs[0].default_value = srgb(gok); bg.inputs[1].default_value = gokguc
    def area(loc, size, power, color, target=(0, 0, 1)):
        d = bpy.data.lights.new('isik', 'AREA'); d.shape = 'DISK'; d.size = size; d.energy = power*guc; d.color = srgb(color)[:3]
        o = bpy.data.objects.new('isik', d); bpy.context.scene.collection.objects.link(o); o.location = loc; o.visible_camera = False
        o.rotation_euler = (Vector(target)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
    area((taraf*5, -5, 7.5), 2.6, 900, renk)          # ana ışık
    area((-taraf*4.5, -7, 3.2), 5, 330, '#E3EEFF')        # dolgu
    area((-taraf*3.6, 2.6, 6.2), 2.0, 520, '#FFD9A0')   # arka kenar ışığı

def fon(renk, duvar=None, y=5.5):
    """Kıvrımlı stüdyo zemini."""
    v, f = [], []; n = 24; W = 30
    prof = [(-14, 0), (y-2.5, 0)] + [(y-2.5+2.5*math.sin(a), 2.5-2.5*math.cos(a)) for a in [math.pi/2*i/n for i in range(1, n+1)]] + [(y, 22)]
    for yy, z in prof: v += [(-W, yy, z), (W, yy, z)]
    for i in range(len(prof)-1): f.append((2*i, 2*i+1, 2*i+3, 2*i+2))
    me = bpy.data.meshes.new('fon'); me.from_pydata(v, [], f); o = bpy.data.objects.new('fon', me)
    return link(o, None, mat('fon'+renk, renk, .7))

def kamera(lens=41):
    d = bpy.data.cameras.new('kam'); d.lens = lens; d.sensor_fit = 'VERTICAL'; d.sensor_height = 36; o = bpy.data.objects.new('kam', d)
    bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera = o; d.dof.use_dof = True; d.dof.aperture_fstop = 1.4; return o

def bak(cam, loc, hedef, odak=None):
    cam.location = loc; v = Vector(hedef)-Vector(loc); cam.rotation_euler = v.to_track_quat('-Z', 'Y').to_euler()
    cam.data.dof.focus_distance = (Vector(odak or hedef)-Vector(loc)).length
