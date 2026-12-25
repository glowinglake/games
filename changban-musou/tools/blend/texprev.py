"""Renders lit previews of texture sets on a plane (Blender).  The material is built the way shaders/char.gdshaderinc builds it
(col, nrm, orm, tint, gray, cord mask, cut-out), so previews show a set with its preset tint.

  tools/slot.sh blender --background --factory-startup --python tools/blend/texprev.py -- <spec.json> <out folder> [size]

spec.json: list of {"name", "col", "nrm", "orm", "tile": 2, "tint": [r,g,b], "gray": 0, "metal_mul": 1, "rough_mul": 1, "nrm_depth": 1,
                    "has_cord": 0, "cord_tint": [r,g,b], "cut": 0, "alpha": "none"|"cord"|"cut", "flat": false}
Writes <out>/<name>.png (RGBA, transparent where cut).  tools/texsheet.py composes the labeled sheets.
"""
import bpy, sys, os, json, math
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
SPEC = json.load(open(argv[0])); OUT = argv[1]; SIZE = int(argv[2]) if len(argv) > 2 else 512
os.makedirs(OUT, exist_ok=True)
TEX = "/Users/yinyi/changban-musou/next/game/assets/"

sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
sc.render.resolution_x = sc.render.resolution_y = SIZE
sc.render.film_transparent = True
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
try:
    sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.use_denoising = False; sc.cycles.device = "CPU"
except Exception:
    sc.render.engine = "BLENDER_EEVEE"
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"

# camera (orthographic, straight down)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
cam.data.type = "ORTHO"; cam.data.ortho_scale = 2.0; cam.location = (0, 0, 4); sc.camera = cam

# sun from the upper left, 40 degrees above the plane
L = Vector((-0.62, 0.50, 0.62)).normalized()
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun)
sun.data.energy = 2.4; sun.data.angle = 0.05
sun.rotation_euler = L.to_track_quat("Z", "Y").to_euler()

# environment: soft sky with a few bright panels, so metals have something to reflect
W, H = 256, 128
yy, xx = np.mgrid[0:H, 0:W]
th = (yy + 0.5) / H * math.pi; ph = (xx + 0.5) / W * 2 * math.pi
d = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)], -1)
env = 0.18 + 0.30 * np.clip(d[..., 2], 0, 1)[..., None] * np.array([0.9, 1.0, 1.15])
for c, k, s in [((0.0, 0.3, 0.95), 2.6, 5.0), ((-0.8, 0.5, 0.35), 3.0, 9.0), ((0.7, -0.4, 0.6), 1.0, 7.0)]:
    c = np.array(c) / np.linalg.norm(c)
    env = env + k * np.exp(-(1 - (d * c).sum(-1)) * s * 6)[..., None] * np.array([1.0, 0.97, 0.9])
img = bpy.data.images.new("env", W, H, float_buffer=True)
px = np.ones((H, W, 4), np.float32); px[..., :3] = env[::-1]
img.pixels.foreach_set(px.ravel())
wn = bpy.data.worlds.new("w"); wn.use_nodes = True; sc.world = wn
nt = wn.node_tree; nt.nodes.clear()
et = nt.nodes.new("ShaderNodeTexEnvironment"); et.image = img
bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 0.5
out = nt.nodes.new("ShaderNodeOutputWorld")
nt.links.new(et.outputs[0], bg.inputs[0]); nt.links.new(bg.outputs[0], out.inputs[0])

bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0, 0, 0))
plane = bpy.context.object


def img_node(nt, path, srgb):
    n = nt.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(path, check_existing=True)
    n.image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    n.image.alpha_mode = "CHANNEL_PACKED"          # alpha is data (cord mask / cut-out): keep colour unpremultiplied
    n.interpolation = "Cubic"; n.extension = "REPEAT"
    return n


def math_(nt, op, a=None, b=None, clamp=False):
    n = nt.nodes.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
    return n


def lin(c):
    """descriptor colours are sRGB encoded (Godot source_color converts them): convert for Blender's linear socket"""
    return [max(float(x), 0.0) ** 2.2 for x in c]


def build(spec):
    m = bpy.data.materials.new(spec["name"]); m.use_nodes = True
    try: m.surface_render_method = "DITHERED"
    except Exception: pass
    nt = m.node_tree; nt.nodes.clear()
    outn = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs[0], outn.inputs[0])
    uv = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    t = spec.get("tile", 2)
    iw, ih = bpy.data.images.load(TEX + spec["col"], check_existing=True).size
    if spec.get("tile", 2) == 1:       # non-tiling card or atlas: plane takes the image aspect
        mp.inputs["Scale"].default_value = (1, 1, 1)
        plane.scale = (iw / max(iw, ih), ih / max(iw, ih), 1)
    else:                              # tiling set: 2 repeats across, repeats down keep the pixel aspect
        mp.inputs["Scale"].default_value = (t, t * iw / ih, 1)
        plane.scale = (1, 1, 1)
    nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
    col = img_node(nt, TEX + spec["col"], True); nrm = img_node(nt, TEX + spec["nrm"], False); orm = img_node(nt, TEX + spec["orm"], False)
    for n in (col, nrm, orm): nt.links.new(mp.outputs[0], n.inputs["Vector"])
    # albedo = mix(col, luminance, gray) * tint
    bw = nt.nodes.new("ShaderNodeRGBToBW"); nt.links.new(col.outputs["Color"], bw.inputs[0])
    gmix = nt.nodes.new("ShaderNodeMix"); gmix.data_type = "RGBA"; gmix.inputs[0].default_value = float(spec.get("gray", 0.0))
    nt.links.new(col.outputs["Color"], gmix.inputs[6]); nt.links.new(bw.outputs[0], gmix.inputs[7])
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs[0].default_value = 1.0
    nt.links.new(gmix.outputs[2], mul.inputs[6]); mul.inputs[7].default_value = lin(spec.get("tint", [1, 1, 1])) + [1]
    last = mul.outputs[2]
    cord = None
    if spec.get("has_cord") and spec.get("alpha") == "cord":
        mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.3; mr.inputs[2].default_value = 0.7; mr.interpolation_type = "SMOOTHSTEP"
        nt.links.new(col.outputs["Alpha"], mr.inputs[0]); cord = mr.outputs[0]
        lum = nt.nodes.new("ShaderNodeMath"); lum.operation = "ADD"; lum.inputs[1].default_value = 0.6
        nt.links.new(bw.outputs[0], lum.inputs[0])
        cc = nt.nodes.new("ShaderNodeMix"); cc.data_type = "RGBA"; cc.blend_type = "MULTIPLY"; cc.inputs[0].default_value = 1.0
        cc.inputs[6].default_value = lin(spec.get("cord_tint", [0.3, 0.05, 0.05])) + [1]
        lm = nt.nodes.new("ShaderNodeCombineColor"); nt.links.new(lum.outputs[0], lm.inputs[0]); nt.links.new(lum.outputs[0], lm.inputs[1]); nt.links.new(lum.outputs[0], lm.inputs[2])
        nt.links.new(lm.outputs[0], cc.inputs[7])
        cm = nt.nodes.new("ShaderNodeMix"); cm.data_type = "RGBA"; nt.links.new(cord, cm.inputs[0]); nt.links.new(last, cm.inputs[6]); nt.links.new(cc.outputs[2], cm.inputs[7])
        last = cm.outputs[2]
    sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(orm.outputs["Color"], sep.inputs[0])
    aom = nt.nodes.new("ShaderNodeMix"); aom.data_type = "RGBA"; aom.blend_type = "MULTIPLY"; aom.inputs[0].default_value = 1.0
    nt.links.new(last, aom.inputs[6])
    ao3 = nt.nodes.new("ShaderNodeCombineColor")
    for i in range(3): nt.links.new(sep.outputs[0], ao3.inputs[i])
    nt.links.new(ao3.outputs[0], aom.inputs[7])
    nt.links.new(aom.outputs[2], bsdf.inputs["Base Color"])
    rm = nt.nodes.new("ShaderNodeMath"); rm.operation = "MULTIPLY"; rm.use_clamp = True; rm.inputs[1].default_value = float(spec.get("rough_mul", 1.0))
    nt.links.new(sep.outputs[1], rm.inputs[0]); nt.links.new(rm.outputs[0], bsdf.inputs["Roughness"])
    mm = nt.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.use_clamp = True; mm.inputs[1].default_value = float(spec.get("metal_mul", 1.0))
    nt.links.new(sep.outputs[2], mm.inputs[0])
    if cord is not None:
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0; nt.links.new(cord, inv.inputs[1])
        m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; nt.links.new(mm.outputs[0], m2.inputs[0]); nt.links.new(inv.outputs[0], m2.inputs[1])
        nt.links.new(m2.outputs[0], bsdf.inputs["Metallic"])
    else:
        nt.links.new(mm.outputs[0], bsdf.inputs["Metallic"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.space = "TANGENT"; nm.inputs["Strength"].default_value = float(spec.get("nrm_depth", 1.0))
    nt.links.new(nrm.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    if spec.get("alpha") == "cut" or spec.get("cut", 0) > 0:
        st = nt.nodes.new("ShaderNodeMath"); st.operation = "GREATER_THAN"; st.inputs[1].default_value = float(spec.get("cut", 0.5)) or 0.5
        nt.links.new(col.outputs["Alpha"], st.inputs[0]); nt.links.new(st.outputs[0], bsdf.inputs["Alpha"])
    for k in ("Specular IOR Level",):
        if k in bsdf.inputs: bsdf.inputs[k].default_value = 0.5
    return m


for spec in SPEC:
    mat = build(spec)
    plane.data.materials.clear(); plane.data.materials.append(mat)
    sc.render.filepath = os.path.join(OUT, spec["name"] + ".png")
    bpy.ops.render.render(write_still=True)
    print("rendered", spec["name"], flush=True)
