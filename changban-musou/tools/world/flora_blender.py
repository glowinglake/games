"""Blender side of flora_view.py: builds the meshes from the JSON dump, applies materials that imitate world_tree.gdshader (leaf cards coloured by
tint_dark/light_a, crown shade from vertex colour B, alpha cut at 0.5) and world_tree_bark.gdshader, and renders one Eevee image. Godot (x, y, z)
becomes Blender (x, -z, y); triangle order is reversed because Godot front faces are clockwise and Blender's are counter-clockwise."""
import bpy, json, math, os, sys
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
data = json.load(open(argv[0]))
out = argv[1]
TEX, TRIM = data["tex"], data["trim"]


def G(p):
    return (p[0], -p[2], p[1])


def hexcol(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


def srgb2lin(c):
    return [(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c]


_img = {}


def image(path, colorspace="sRGB"):
    if path not in _img:
        im = bpy.data.images.load(path)
        im.colorspace_settings.name = colorspace
        _img[path] = im
    return _img[path]


def tex_node(nt, path, mapping=None):
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = image(path)
    t.interpolation = "Linear"
    return t


def leaf_material(st, snow):
    m = bpy.data.materials.new("leaf")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    outp = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], outp.inputs["Surface"])
    tx = tex_node(nt, os.path.join(TEX, st["card"]))
    tx.extension = "CLIP"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tx.outputs["Color"], sep.inputs["Color"])
    lum = nt.nodes.new("ShaderNodeMath")
    lum.operation = "MULTIPLY"
    lum.use_clamp = True
    lum.inputs[1].default_value = 1.15
    nt.links.new(sep.outputs["Red"], lum.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*srgb2lin(hexcol(st["dark"])), 1)
    mix.inputs[7].default_value = (*srgb2lin(hexcol(st["a"])), 1)
    nt.links.new(lum.outputs[0], mix.inputs[0])
    # crown shade from the vertex colour (blue channel)
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    vs = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vc.outputs["Color"], vs.inputs["Color"])
    sh = nt.nodes.new("ShaderNodeMapRange")
    sh.inputs[3].default_value = 1.0 - float(st["shade"])
    sh.inputs[4].default_value = 1.0
    nt.links.new(vs.outputs["Blue"], sh.inputs[0])
    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = 1.0
    nt.links.new(mix.outputs[2], mul.inputs[6])
    shc = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sh.outputs[0], shc.inputs[0])
    nt.links.new(sh.outputs[0], shc.inputs[1])
    nt.links.new(sh.outputs[0], shc.inputs[2])
    nt.links.new(shc.outputs[0], mul.inputs[7])
    col = mul.outputs[2]
    if snow > 0.01:
        va = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vc.outputs["Color"], va.inputs["Color"])
        sn = nt.nodes.new("ShaderNodeMix")
        sn.data_type = "RGBA"
        sn.inputs[7].default_value = (0.75, 0.8, 0.9, 1)
        nt.links.new(vc.outputs["Alpha"], sn.inputs[0])
        nt.links.new(col, sn.inputs[6])
        col = sn.outputs[2]
    nt.links.new(col, bs.inputs["Base Color"])
    cut = nt.nodes.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = 0.5
    nt.links.new(tx.outputs["Alpha"], cut.inputs[0])
    nt.links.new(cut.outputs[0], bs.inputs["Alpha"])
    bs.inputs["Roughness"].default_value = 0.85
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    m.use_backface_culling = False
    return m


def bark_material(st, ember):
    m = bpy.data.materials.new("bark")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    outp = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], outp.inputs["Surface"])
    tint = srgb2lin(hexcol(st["bark_tint"]))
    if st["type"] == "bamboo":
        bs.inputs["Base Color"].default_value = (*tint, 1)
        bs.inputs["Roughness"].default_value = 0.5
    else:
        tx = tex_node(nt, os.path.join(TRIM, st["bark"] + "_d.jpg"))
        tx.extension = "REPEAT"
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        mx.inputs[0].default_value = 1.0
        mx.inputs[7].default_value = (*tint, 1)
        nt.links.new(tx.outputs["Color"], mx.inputs[6])
        gn = nt.nodes.new("ShaderNodeMix")
        gn.data_type = "RGBA"
        gn.blend_type = "MULTIPLY"
        gn.inputs[0].default_value = 1.0
        g = float(st.get("bark_gain", 1.0))
        gn.inputs[7].default_value = (g, g, g, 1)
        nt.links.new(mx.outputs[2], gn.inputs[6])
        nt.links.new(gn.outputs[2], bs.inputs["Base Color"])
        bs.inputs["Roughness"].default_value = 0.9
    if ember > 0:
        bs.inputs["Emission Color"].default_value = (1.0, 0.34, 0.06, 1)
        bs.inputs["Emission Strength"].default_value = 0.0
    return m


def stone_material():
    m = bpy.data.materials.new("stone")
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes["Principled BSDF"]
    tx = tex_node(nt, os.path.join(TRIM, "stone_d.jpg"))
    tx.extension = "REPEAT"
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    mx.inputs[0].default_value = 1.0
    nt.links.new(tx.outputs["Color"], mx.inputs[6])
    nt.links.new(vc.outputs["Color"], mx.inputs[7])
    nt.links.new(mx.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = 0.9
    return m


def flat_material(name, rgb, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    return m


def make_obj(name, s, ox):
    me = bpy.data.meshes.new(name)
    verts = [G(p) for p in s["v"]]
    faces = []
    idx = s["i"]
    for k in range(0, len(idx), 3):
        faces.append((idx[k], idx[k + 2], idx[k + 1]))
    me.from_pydata(verts, [], faces)
    me.update()
    # uv: Godot v runs down the image, Blender v up
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            u, v = s["uv"][vi]
            uvl.data[li].uv = (u, 1.0 - v)
    ca = me.color_attributes.new(name="Col", type="FLOAT_COLOR", domain="POINT")
    flat = []
    for c in s["c"]:
        flat += [c[0], c[1], c[2], c[3]]
    ca.data.foreach_set("color", flat)
    try:
        me.normals_split_custom_set_from_vertices([G(n) for n in s["n"]])
    except Exception as e:
        print("FLORA normals", e)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = (ox, 0, 0)
    return ob


scn = bpy.context.scene
for o in list(scn.objects):
    bpy.data.objects.remove(o)
for o in data["objs"]:
    for s in o["surfaces"]:
        ob = make_obj(o["type"], s, o["x"])
        if s["mat"] == "leaf":
            ob.data.materials.append(leaf_material(s["style"], s["snow"]))
        elif s["mat"] == "bark":
            ob.data.materials.append(bark_material(s["style"], s["ember"]))
        elif s["mat"] == "crop":
            m = bpy.data.materials.new("crop")
            m.use_nodes = True
            nt = m.node_tree
            for n in list(nt.nodes):
                nt.nodes.remove(n)
            outp = nt.nodes.new("ShaderNodeOutputMaterial")
            bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
            nt.links.new(bs.outputs["BSDF"], outp.inputs["Surface"])
            tx = tex_node(nt, os.path.join(TEX, "card_crops.png"))
            tx.extension = "CLIP"
            uvn = nt.nodes.new("ShaderNodeUVMap")
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (1.0 / 3.0, 1.0, 1.0)
            mp.inputs["Location"].default_value = (s["tile"] / 3.0, 0.0, 0.0)
            nt.links.new(uvn.outputs["UV"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
            nt.links.new(tx.outputs["Color"], bs.inputs["Base Color"])
            cut = nt.nodes.new("ShaderNodeMath")
            cut.operation = "GREATER_THAN"
            cut.inputs[1].default_value = 0.5
            nt.links.new(tx.outputs["Alpha"], cut.inputs[0])
            nt.links.new(cut.outputs[0], bs.inputs["Alpha"])
            bs.inputs["Roughness"].default_value = 0.8
            m.use_backface_culling = False
            ob.data.materials.append(m)
        elif s["mat"] == "stone":
            ob.data.materials.append(stone_material())
        else:
            ob.data.materials.append(flat_material("rock", (0.45, 0.42, 0.4)))

# reference figure 1.8 m
fx = data["objs"][0]["x"] - data["objs"][0]["w"] * 0.5 - 0.6
bpy.ops.mesh.primitive_cube_add(size=1, location=(fx, 0, 0.9))
fig = bpy.context.object
fig.scale = (0.45, 0.25, 1.8)
fig.data.materials.append(flat_material("fig", (0.9, 0.2, 0.15)))
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
gr = bpy.context.object
gr.data.materials.append(flat_material("ground", (0.20, 0.17, 0.10)))

w = bpy.data.worlds.new("w")
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.68, 0.85, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.7
scn.world = w
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 3.2
sun.angle = math.radians(3)
so = bpy.data.objects.new("sun", sun)
scn.collection.objects.link(so)
so.rotation_euler = (math.radians(90 - data["sun"]), 0, math.radians(35))

scn.render.engine = "BLENDER_EEVEE"
sx, sy = [int(v) for v in data["size"].split("x")]
scn.render.resolution_x, scn.render.resolution_y = sx, sy
scn.render.image_settings.file_format = "PNG"
scn.view_settings.view_transform = "Standard"
cam = bpy.data.cameras.new("cam")
cam.lens = 38
co = bpy.data.objects.new("cam", cam)
scn.collection.objects.link(co)
scn.camera = co
az, el = math.radians(data["az"]), math.radians(data["el"])
fov = 2 * math.atan(18 / cam.lens)
need_w = data["width"] * 0.62
need_h = data["height"] * 0.9
dist = data["dist"] or max(need_w / math.tan(fov * 0.5), need_h / math.tan(fov * 0.5 * sy / sx)) * 1.02
ctr = Vector((0, 0, data["height"] * 0.42))
pos = ctr + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
co.location = pos
co.rotation_euler = (ctr - pos).to_track_quat("-Z", "Y").to_euler()
scn.render.filepath = out
bpy.ops.render.render(write_still=True)
print("FLORA done", out)
