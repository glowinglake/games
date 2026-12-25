"""Preview sheets for the buildings kit (Eevee, run inside Blender after Kit.finalize()). One PNG per kit: 2 rows x 3 panels
row 1: front 3/4 | front elevation | rear 3/4      row 2: plan with footprint overlay (red) | ruined roof 3/4 | rubble (after break) 3/4
A 1.8 m reference figure (blue) stands at the front."""
import bpy, bmesh, math, os, glob
import numpy as np
from mathutils import Vector, Matrix
from lib import *

_mat = {}

def find_texture(trim):
    for pat in (trim + ".jpg", trim + "_albedo.jpg", trim + "_diff.jpg", trim + "_col.jpg", trim + "*.jpg", trim + "*.png"):
        for f in sorted(glob.glob(os.path.join(TRIMDIR, pat))):
            low = os.path.basename(f).lower()
            if any(x in low for x in ("_nor", "_rough", "_arm", "_ao", "_disp", "_normal")):
                continue
            return f
    return None

def trim_material(trim, textured=True):
    key = (trim, textured)
    if key in _mat: return _mat[key]
    mat = bpy.data.materials.new("pv_" + trim)
    mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    att = nt.nodes.new("ShaderNodeAttribute"); att.attribute_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = 1.0
    base = TRIM_COLOR.get(trim, (0.5, 0.5, 0.5))
    tf = find_texture(trim) if textured else None
    if tf:
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(tf); tex.interpolation = "Smart"
        nt.links.new(tex.outputs["Color"], mix.inputs[6])
    else:
        mix.inputs[6].default_value = (base[0], base[1], base[2], 1.0)
    nt.links.new(att.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    if trim in ("gold", "bronze", "iron"):
        bsdf.inputs["Metallic"].default_value = 0.8; bsdf.inputs["Roughness"].default_value = 0.4
    if trim in ("lantern_paper", "ember"):
        nt.links.new(mix.outputs[2], bsdf.inputs["Emission Color"]); bsdf.inputs["Emission Strength"].default_value = 1.5
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    _mat[key] = mat
    return mat

def _solid(name, color, emit=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = color + (1,); em.inputs[1].default_value = 1.0
    if alpha < 1.0:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mx = nt.nodes.new("ShaderNodeMixShader"); mx.inputs[0].default_value = alpha
        nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(em.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], out.inputs[0])
        mat.surface_render_method = "BLENDED"
    else:
        nt.links.new(em.outputs[0], out.inputs[0])
    return mat

def _obj_from_bm(bm, name, mat, loc=(0, 0, 0)):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); ob.location = loc
    ob.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(ob)
    return ob

def make_figure(x, y):
    bm = bmesh.new()
    def cyl(z0, z1, r, ox=0.0):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=r, radius2=r, depth=z1 - z0, matrix=Matrix.Translation((ox, 0, (z0 + z1) / 2)))
    cyl(0.0, 0.85, 0.075, -0.09); cyl(0.0, 0.85, 0.075, 0.09); cyl(0.8, 1.5, 0.2); cyl(0.95, 1.5, 0.28)
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=7, radius=0.11, matrix=Matrix.Translation((0, 0, 1.69)))
    return _obj_from_bm(bm, "ref_figure", _solid("fig", (0.08, 0.2, 0.75)), (x, y, 0))

def make_overlay(dims, ztop):
    objs = []
    red = _solid("ov_seg", (1.0, 0.05, 0.05), alpha=0.45); line = _solid("ov_line", (1.0, 0.0, 0.8))
    bm = bmesh.new(); bl = bmesh.new()
    for sgm in dims.get("segs", []):
        x0, z0, x1, z1, ht = sgm
        a = Vector((x0, -z0, 0)); b = Vector((x1, -z1, 0))
        d = (b - a)
        d = d.normalized() if d.length > 1e-6 else Vector((1, 0, 0))
        n = Vector((-d.y, d.x, 0))
        for bmx, w in ((bm, ht), (bl, 0.07)):
            ext = d * (ht if bmx is bm else 0.0)
            vs = [bmx.verts.new(a - ext + n * w), bmx.verts.new(b + ext + n * w), bmx.verts.new(b + ext - n * w), bmx.verts.new(a - ext - n * w)]
            bmx.faces.new(vs)
    for cx, cz, r in dims.get("circles", []):
        for bmx, rr in ((bm, r),):
            ret = bmesh.ops.create_circle(bmx, cap_ends=True, segments=28, radius=rr, matrix=Matrix.Translation((cx, -cz, 0)))
    objs.append(_obj_from_bm(bm, "ov_a", red, (0, 0, ztop)))
    objs.append(_obj_from_bm(bl, "ov_b", line, (0, 0, ztop + 0.02)))
    return objs

def _bounds(objs):
    lo = Vector((1e9, 1e9, 1e9)); hi = Vector((-1e9, -1e9, -1e9))
    for ob in objs:
        for c in ob.bound_box:
            v = ob.matrix_world @ Vector(c)
            lo = Vector((min(lo.x, v.x), min(lo.y, v.y), min(lo.z, v.z))); hi = Vector((max(hi.x, v.x), max(hi.y, v.y), max(hi.z, v.z)))
    return lo, hi

def _render(path, w, h):
    sc = bpy.context.scene
    sc.render.resolution_x = w; sc.render.resolution_y = h; sc.render.resolution_percentage = 100
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)

def _cam(sc, pos, target, lens=45, ortho=None):
    cam = sc.camera
    cam.data.type = "ORTHO" if ortho else "PERSP"
    if ortho: cam.data.ortho_scale = ortho
    cam.data.lens = lens; cam.data.clip_end = 2000; cam.data.clip_start = 0.1
    cam.location = pos
    if ortho:
        cam.rotation_euler = (0, 0, 0)
    else:
        cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()

def setup_scene():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 24
    sc.view_settings.view_transform = "Standard"
    for ob in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA") or o.name.startswith("pv_")]:
        bpy.data.objects.remove(ob, do_unlink=True)
    cam = bpy.data.objects.new("pv_cam", bpy.data.cameras.new("pv_cam")); sc.collection.objects.link(cam); sc.camera = cam
    sun = bpy.data.objects.new("pv_sun", bpy.data.lights.new("pv_sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 3.6; sun.data.angle = 0.12; sun.data.color = (1.0, 0.95, 0.86)
    sun.rotation_euler = (math.radians(50), math.radians(8), math.radians(32))
    fill = bpy.data.objects.new("pv_fill", bpy.data.lights.new("pv_fill", "SUN")); sc.collection.objects.link(fill)
    fill.data.energy = 0.8; fill.data.color = (0.7, 0.8, 1.0); fill.rotation_euler = (math.radians(60), 0, math.radians(215))
    w = bpy.data.worlds.get("pv_world") or bpy.data.worlds.new("pv_world")
    w.use_nodes = True; sc.world = w
    bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (0.62, 0.72, 0.88, 1); bg.inputs[1].default_value = 0.9
    return sc

def _ground(size, z=-0.02):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size)
    return _obj_from_bm(bm, "pv_ground", _solid("ground", (0.17, 0.19, 0.13)), (0, 0, z))

def render_sheet(kit, dims, fig=None, name=None, ruin=True, pw=640, ph=420, textured=True):
    sc = setup_scene()
    objs = list(kit.objs.items())
    for key, ob in objs:
        ob.data.materials.clear(); ob.data.materials.append(trim_material(key[1], textured))
    def show(groups):
        for key, ob in objs:
            ob.hide_render = key[0] not in groups
    show("bsi")
    vis = [ob for key, ob in objs if key[0] in "bsi"]
    lo, hi = _bounds(vis)
    c = (lo + hi) / 2; ext = hi - lo
    R = max(ext.x, ext.y, ext.z * 1.2) * 0.5
    figpos = fig or (min(c.x + ext.x * 0.18, lo.x + ext.x * 0.9), lo.y - min(2.2, 0.25 * ext.y + 0.6))
    f = make_figure(*figpos); f.name = "ref_figure"
    gr = _ground(400)
    ov = make_overlay(dims, hi.z + 3.0)
    for o in ov: o.hide_render = True
    D = R * 3.1 + 3.0
    tgt = Vector((c.x, c.y, lo.z + ext.z * 0.42))
    tmp = os.path.join(PREVDIR, "_tmp_%s_%d.png")
    shots = []
    def shot(idx, pos, target, lens=42, ortho=None):
        _cam(sc, pos, target, lens, ortho)
        p = tmp % (kit.name, idx); _render(p, pw, ph); shots.append(p)
    def campos(az, el, dist):
        a = math.radians(az); e = math.radians(el)
        return tgt + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
    shot(0, campos(38, 20, D), tgt)
    shot(1, campos(0, 5, D * 1.12), Vector((c.x, c.y, lo.z + ext.z * 0.45)), lens=50)
    shot(2, campos(215, 24, D), tgt)
    for o in ov: o.hide_render = False
    f.hide_render = False
    for key, ob in objs: ob.hide_render = key[0] not in "bsi"
    pos = Vector((c.x, c.y, hi.z + 60)); shot(3, pos, c, ortho=max(ext.x, ext.y) * 1.25 + 4)
    for o in ov: o.hide_render = True
    if ruin and any(k[0] == "r" for k, _ in objs):
        show("bsr"); shot(4, campos(38, 24, D), tgt)
    else:
        show("bsi"); shot(4, campos(120, 30, D), tgt)
    if any(k[0] == "k" for k, _ in objs):
        show("bk"); shot(5, campos(38, 26, D * 0.9), Vector((c.x, c.y, lo.z + ext.z * 0.2)))
    else:
        show("bsi"); shot(5, campos(300, 30, D), tgt)
    imgs = []
    for p in shots:
        im = bpy.data.images.load(p)
        a = np.empty(pw * ph * 4, dtype=np.float32); im.pixels.foreach_get(a); imgs.append(a.reshape(ph, pw, 4)); bpy.data.images.remove(im)
    row1 = np.concatenate(imgs[0:3], axis=1); row2 = np.concatenate(imgs[3:6], axis=1)
    sheet = np.concatenate([row2, row1], axis=0)   # image rows are bottom-up: row2 first = bottom
    out = os.path.join(PREVDIR, (name or kit.name) + ".png")
    img = bpy.data.images.new("sheet", pw * 3, ph * 2, alpha=False)
    img.pixels.foreach_set(sheet.reshape(-1)); img.filepath_raw = out; img.file_format = "PNG"; img.save()
    bpy.data.images.remove(img)
    for p in shots: os.remove(p)
    for o in [f, gr] + ov: bpy.data.objects.remove(o, do_unlink=True)
    for key, ob in objs: ob.hide_render = False
    print("PREVIEW", out)
