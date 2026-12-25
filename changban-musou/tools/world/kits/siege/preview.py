"""Preview renders for the siege kit: three angles, with a 1.8 m reference figure. Uses real trim textures when
next/game/assets/world/trim/<id>.jpg (or .png) exist, otherwise flat colours that match the trim names."""
import bpy, math, os
from mathutils import Vector
from common import G, PREVIEW_DIR, TRIM_DIR

FLAT = {
    "roof_tile": (0.30, 0.32, 0.33), "roof_tile_dark": (0.13, 0.14, 0.15), "wall_rammed": (0.55, 0.42, 0.28), "wall_brick": (0.42, 0.42, 0.40),
    "wall_plaster": (0.75, 0.72, 0.65), "stone": (0.50, 0.50, 0.48), "stone_dark": (0.25, 0.25, 0.26), "stone_paving": (0.45, 0.44, 0.42),
    "wood_dark": (0.16, 0.10, 0.06), "wood_red": (0.50, 0.10, 0.07), "wood_plank": (0.55, 0.40, 0.25), "wood_bark": (0.30, 0.22, 0.15),
    "wood_weathered": (0.45, 0.40, 0.35), "cloth_canvas": (0.75, 0.68, 0.55), "cloth_red": (0.55, 0.10, 0.08), "cloth_blue": (0.10, 0.18, 0.45),
    "cloth_black": (0.05, 0.05, 0.06), "iron": (0.25, 0.25, 0.27), "bronze": (0.60, 0.40, 0.15), "gold": (0.85, 0.65, 0.20), "rope": (0.55, 0.45, 0.30),
    "thatch": (0.60, 0.50, 0.25), "charred": (0.04, 0.035, 0.03), "leather": (0.35, 0.22, 0.12), "sail": (0.70, 0.60, 0.42), "hull": (0.13, 0.09, 0.06),
    "bamboo": (0.60, 0.55, 0.25), "lantern_paper": (1.0, 0.55, 0.18), "ember": (1.0, 0.30, 0.05),
}
METAL = {"iron": 0.8, "bronze": 0.8, "gold": 0.9}
EMIT = {"lantern_paper": 2.5, "ember": 4.0}
_mats = {}


def trim_image(tid):
    for ext in (".jpg", ".png", ".jpeg"):
        for name in (tid + ext, tid + "_d" + ext, tid + "_albedo" + ext):
            p = os.path.join(TRIM_DIR, name)
            if os.path.exists(p):
                return p
    return None


def material(tid):
    if tid in _mats:
        return _mats[tid]
    m = bpy.data.materials.new("trim_" + tid)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    base = FLAT.get(tid, (0.5, 0.5, 0.5))
    src = None
    img = trim_image(tid)
    if img and tid not in EMIT:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(img)
        tex.extension = "REPEAT"
        src = tex.outputs["Color"]
    else:
        rgb = nt.nodes.new("ShaderNodeRGB")
        rgb.outputs[0].default_value = (*base, 1.0)
        src = rgb.outputs[0]
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    nt.links.new(src, mix.inputs[6])
    nt.links.new(ca.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    if tid in METAL:
        bsdf.inputs["Metallic"].default_value = METAL[tid]
        bsdf.inputs["Roughness"].default_value = 0.45
    if tid in EMIT:
        bsdf.inputs["Emission Color"].default_value = (*base, 1.0)
        bsdf.inputs["Emission Strength"].default_value = EMIT[tid]
    m.use_backface_culling = tid not in ("sail", "cloth_canvas", "cloth_red", "cloth_blue", "cloth_black")
    _mats[tid] = m
    return m


def flat_material(name, rgb, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    return m


def _bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                lo[i] = min(lo[i], w[i])
                hi[i] = max(hi[i], w[i])
    return lo, hi


def _add_figure(p):
    """1.8 m reference figure at Godot position p (feet)."""
    import bmesh
    parts = []
    def cyl(a, b, r, col):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=(b[1] - a[1]), location=G((a[0], (a[1] + b[1]) / 2, a[2])))
        o = bpy.context.object
        parts.append((o, col))
    cyl((p[0] - 0.09, p[1], p[2]), (p[0] - 0.09, p[1] + 0.85, p[2]), 0.075, (0.2, 0.2, 0.25))
    cyl((p[0] + 0.09, p[1], p[2]), (p[0] + 0.09, p[1] + 0.85, p[2]), 0.075, (0.2, 0.2, 0.25))
    cyl((p[0], p[1] + 0.85, p[2]), (p[0], p[1] + 1.5, p[2]), 0.2, (0.8, 0.8, 0.75))
    cyl((p[0] - 0.29, p[1] + 1.0, p[2]), (p[0] - 0.29, p[1] + 1.45, p[2]), 0.05, (0.8, 0.8, 0.75))
    cyl((p[0] + 0.29, p[1] + 1.0, p[2]), (p[0] + 0.29, p[1] + 1.45, p[2]), 0.05, (0.8, 0.8, 0.75))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.14, location=G((p[0], p[1] + 1.66, p[2])))
    parts.append((bpy.context.object, (0.9, 0.75, 0.6)))
    for o, col in parts:
        o.name = "REF_figure"
        o.data.materials.append(flat_material("ref", col))
        o.hide_render = False
    return [o for o, _ in parts]


def render_kit(kit, views=None, size=(1100, 760)):
    scn = bpy.context.scene
    objs = [m.obj for m in kit.mbs]
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(material(o.name.split("__", 1)[1].split(".")[0]))
    figs = _add_figure(kit.ref) if kit.ref is not None else []
    lo, hi = _bounds(objs + figs)
    ctr = (lo + hi) * 0.5
    rad = max((hi - lo).length * 0.5 * 0.78, (hi - lo).z * 0.5 * 1.12, 1.0)
    # ground
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
    gr = bpy.context.object
    gr.name = "REF_ground"
    if kit.ground == "water":
        gm = flat_material("ground", (0.05, 0.12, 0.17), 0.75)
        gr.location.z = -0.35
    else:
        gm = flat_material("ground", (0.30, 0.25, 0.15))
    gr.data.materials.append(gm)
    # light and world
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.65, 0.80, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scn.world = w
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 2.6
    sun.angle = math.radians(4)
    so = bpy.data.objects.new("sun", sun)
    scn.collection.objects.link(so)
    so.rotation_euler = (math.radians(52), 0, math.radians(35))
    # render settings
    scn.render.engine = "BLENDER_EEVEE"
    scn.render.resolution_x, scn.render.resolution_y = size
    scn.render.image_settings.file_format = "PNG"
    scn.view_settings.view_transform = "Standard"
    cam = bpy.data.cameras.new("cam")
    cam.lens = 42
    co = bpy.data.objects.new("cam", cam)
    scn.collection.objects.link(co)
    scn.camera = co
    views = views or getattr(kit, "views", None) or [("a", 38, 16), ("b", 90, 5), ("c", 215, 30)]
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    fov = 2 * math.atan(18 / cam.lens)
    vfov = 2 * math.atan(math.tan(fov * 0.5) * size[1] / size[0])
    dist = rad / math.sin(vfov * 0.5) * 1.05
    if getattr(kit, "tight", False):
        ex = hi - lo
        wid = max(ex.x, ex.y)  # blender x and y are both horizontal
        dist = max(wid * 0.5 / math.tan(fov * 0.5) * 1.12, ex.z * 0.5 / math.tan(fov * 0.5 * size[1] / size[0]) * 1.15)
        ctr = Vector((ctr.x, ctr.y, lo.z + ex.z * 0.45))
    for view in views:
        name, az, el = view[0], view[1], view[2]
        vdist = dist
        a, e = math.radians(az), math.radians(el)
        pg = Vector((ctr.x, ctr.z, -ctr.y))  # blender centre -> godot
        if len(view) > 3:
            pg = Vector(view[3])
            vdist = view[4] / math.sin(vfov * 0.5) * 1.05
        pos = pg + Vector((math.sin(a) * math.cos(e), math.sin(e), math.cos(a) * math.cos(e))) * vdist
        co.location = G(pos)
        d = (G(pg) - co.location).normalized()
        co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        scn.render.filepath = os.path.join(PREVIEW_DIR, "%s_%s.png" % (kit.name, name))
        bpy.ops.render.render(write_still=True)
    print("PREVIEW", kit.name)
