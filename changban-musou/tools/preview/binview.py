"""binview: read cbm2 meshes (docs/factory/FORMAT.md) and look at them in Blender.  Library for the other preview tools.

USAGE (inside Blender, e.g. from a script run with `tools/slot.sh blender --background --factory-startup --python my.py`):
    import sys; sys.path.insert(0, "tools/preview"); import binview as bv
    d  = bv.load_cbm2("tools/preview/testdata/legacy_hero")          # header + numpy arrays (also works in plain python3)
    ob = bv.build_object("hero", d)                                  # one material slot per surface, UV1 + UV2, split normals
    bv.setup_studio(target=(0, 0, 0.9), size=1.8, ground=True)       # soft key + rim + fill, light grey gradient world
    cam = bv.make_camera("front", target=(0, 0, 0.9), size=1.8)      # views: front side back three_quarter top
    bv.render("/tmp/hero.png", 1024, 1024, samples=48)
Run this file itself for a self test:
    tools/slot.sh blender --background --factory-startup --python tools/preview/binview.py -- <path_no_ext> [out.png] [--view V] [--engine cycles|eevee] [--samples N]

API
    load_cbm2(path_no_ext) -> dict           header keys (name skinned crowd aabb surfaces materials bones body sockets cloth tips) plus
        pos normal tangent uv1 uv2 color (N,.) float32, bone_idx (N,4) int32, weights (N,4) float32 (None when not skinned): all surfaces
        concatenated in file order; voff[i] = first vertex of surface i; data["surfaces"][i] has the same arrays per surface plus index (T,3) int32.
        data["index"] = all triangles (T,3) with the vertex offsets already added, data["tri_surf"] = surface number of every triangle.
    build_object(name, data, positions=None, collection=None, root=None, normals=None) -> bpy Object
        positions / normals: replacement (N,3) arrays in Godot axes (skinned poses, see rigpy.skin_positions).  root = assets folder
        for textures (default next/game/assets).  Godot axes -> Blender axes (x, -z, y) are converted here.
    material_from(desc, assets_root=None, name="mat") -> bpy Material   (imitates shaders/char.gdshaderinc and hair.gdshader)
    setup_studio(target, size, ground=False, mood="studio"|"card"|"flat", transparent=False, ambient=0.5, shadow_catcher=False, ...) -> dict of lights
    make_camera(view, target, size, lens=..., aspect=1.0, yaw=None, pitch=..., fit=...) -> camera object (becomes the scene camera)
    render(path, w, h, samples, engine=None, transparent=False) -> seconds.  EEVEE by default (2 s for a 1024 hero); engine="cycles" = denoised path tracing.
    g2b / b2g: axis conversion helpers.  reset_scene(): empty scene.

Notes: tint values are sRGB-encoded like Godot Color() and are linearized here.  Missing texture files give a flat tint colour (a warning is printed once).
Engine measurement (Mac M3 Max, background mode, 1024x1024, 45k triangle hero with textures, 48 samples, denoise on for Cycles):
    EEVEE 2.0 s (default)   Cycles Metal GPU 4.8-6.0 s   Cycles CPU 9.4-12.5 s.   EEVEE gives the stronger contrast and metals; Cycles is used for the hero card.
"""
import json
import math
import os
import sys
import time
import warnings
import numpy as np

warnings.filterwarnings("ignore", category=DeprecationWarning)   # Blender 5.x: use_nodes is deprecated but still needed

try:
    import bpy
    import mathutils
    from mathutils import Vector, Matrix
except ImportError:          # plain python: load_cbm2 and the helpers without bpy still work
    bpy = None

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
DEFAULT_ASSETS = os.path.join(REPO, "next", "game", "assets")
_WARNED = set()


# --------------------------------------------------------------------------------------------- axes
def g2b(a):
    """Godot (x, y up, z forward) -> Blender (x, -z, y).  Works on (...,3) arrays."""
    a = np.asarray(a, dtype=np.float64)
    return np.stack([a[..., 0], -a[..., 2], a[..., 1]], axis=-1)


def b2g(a):
    a = np.asarray(a, dtype=np.float64)
    return np.stack([a[..., 0], a[..., 2], -a[..., 1]], axis=-1)


# --------------------------------------------------------------------------------------------- reading
def load_cbm2(path):
    """Reads <path>.json + <path>.bin (a trailing .json/.bin is accepted)."""
    for ext in (".json", ".bin"):
        if path.endswith(ext):
            path = path[:-len(ext)]
    head = json.load(open(path + ".json"))
    if head.get("format") != "cbm2":
        raise ValueError(f"{path}: not a cbm2 file (format={head.get('format')})")
    raw = open(path + ".bin", "rb").read()
    skinned = bool(head.get("skinned"))
    crowd = bool(head.get("crowd"))
    surfs = []
    for s in head["surfaces"]:
        n, m, o = int(s["verts"]), int(s["tris"]), int(s["off"])
        out = dict(s)

        def take(dtype, cols):
            nonlocal o
            a = np.frombuffer(raw, dtype, n * cols, o).reshape(n, cols)
            o += n * cols * 4
            return a.copy()

        out["pos"] = take("<f4", 3)
        out["normal"] = take("<f4", 3)
        out["tangent"] = take("<f4", 4)
        out["uv1"] = take("<f4", 2)
        out["uv2"] = take("<f4", 2)
        out["color"] = take("<f4", 4)
        if skinned:
            b = take("<f4" if crowd else "<i4", 4)
            out["bone_idx"] = b.astype(np.int32)
            out["weights"] = take("<f4", 4)
        out["index"] = np.frombuffer(raw, "<i4", m * 3, o).reshape(m, 3).copy()
        surfs.append(out)
    d = dict(head)
    d["path"] = path
    d["surfaces"] = surfs
    d["voff"] = np.cumsum([0] + [len(s["pos"]) for s in surfs])[:-1].tolist()
    for k in ("pos", "normal", "tangent", "uv1", "uv2", "color"):
        d[k] = np.concatenate([s[k] for s in surfs]) if surfs else np.zeros((0, 3), np.float32)
    d["bone_idx"] = np.concatenate([s["bone_idx"] for s in surfs]) if skinned and surfs else None
    d["weights"] = np.concatenate([s["weights"] for s in surfs]) if skinned and surfs else None
    d["index"] = np.concatenate([s["index"] + off for s, off in zip(surfs, d["voff"])]) if surfs else np.zeros((0, 3), np.int32)
    d["tri_surf"] = np.concatenate([np.full(len(s["index"]), i, np.int32) for i, s in enumerate(surfs)]) if surfs else np.zeros(0, np.int32)
    return d


def bounds(positions):
    p = np.asarray(positions)
    return p.min(0), p.max(0)


# --------------------------------------------------------------------------------------------- colours
def srgb_to_linear(c):
    """Godot Color() values are sRGB-encoded; the shader receives linear values.  Works for values above 1 as well."""
    c = float(c)
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lin3(rgb):
    return [srgb_to_linear(c) for c in list(rgb)[:3]]


# --------------------------------------------------------------------------------------------- materials
_IMG = {}
_MATS = {}


def _warn_once(msg):
    if msg not in _WARNED:
        _WARNED.add(msg)
        print("binview: " + msg, file=sys.stderr)


def _roots(assets_root):
    if assets_root is None:
        return [DEFAULT_ASSETS]
    r = [assets_root] if isinstance(assets_root, str) else list(assets_root)
    return r + ([DEFAULT_ASSETS] if DEFAULT_ASSETS not in r else [])


def _image(rel, assets_root, data):
    """Loads assets/<rel> (assets_root: folder or list of folders, the first that has the file wins, then next/game/assets).
    Returns None when the file is missing (a flat colour is used then)."""
    if not rel:
        return None
    path = None
    for r in _roots(assets_root):
        if os.path.isfile(os.path.join(r, rel)):
            path = os.path.join(r, rel)
            break
    if path is None:
        _warn_once(f"texture missing, flat colour used: {rel}")
        return None
    key = (path, data)
    if key in _IMG:
        return _IMG[key]
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    img.alpha_mode = "CHANNEL_PACKED"
    _IMG[key] = img
    return img


def _desc_key(desc, assets_root):
    return "|".join(_roots(assets_root)) + "|" + json.dumps(desc, sort_keys=True)


class _G:
    """Tiny helper to build a node tree."""

    def __init__(self, mat):
        self.t = mat.node_tree
        self.t.nodes.clear()
        self.n = self.t.nodes
        self.y = 0

    def node(self, kind, x=0, y=0, **props):
        nd = self.n.new(kind)
        nd.location = (x * 220, y * 180)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, b):
        self.t.links.new(a, b)

    def val(self, v, x=0, y=0):
        nd = self.node("ShaderNodeValue", x, y)
        nd.outputs[0].default_value = float(v)
        return nd.outputs[0]

    def math(self, op, a, b=None, c=None, x=0, y=0, clamp=False):
        nd = self.node("ShaderNodeMath", x, y, operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                nd.inputs[i].default_value = float(v)
            else:
                self.link(v, nd.inputs[i])
        return nd.outputs[0]

    def mix(self, fac, a, b, blend="MIX", x=0, y=0):
        """RGBA mix.  fac / a / b: float or colour list or socket."""
        nd = self.node("ShaderNodeMix", x, y, data_type="RGBA", blend_type=blend)
        for idx, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, (int, float)):
                nd.inputs[idx].default_value = float(v) if idx == 0 else (v, v, v, 1.0)
            elif isinstance(v, (list, tuple)):
                nd.inputs[idx].default_value = list(v)[:3] + [1.0]
            else:
                self.link(v, nd.inputs[idx])
        return nd.outputs[2]

    def mixf(self, fac, a, b, x=0, y=0):
        """Float mix: a * (1 - fac) + b * fac."""
        nd = self.node("ShaderNodeMix", x, y, data_type="FLOAT")
        for idx, v in ((0, fac), (2, a), (3, b)):
            if isinstance(v, (int, float)):
                nd.inputs[idx].default_value = float(v)
            else:
                self.link(v, nd.inputs[idx])
        return nd.outputs[0]

    def grey(self, f, x=0, y=0):
        """Float socket -> grey colour socket."""
        c = self.node("ShaderNodeCombineColor", x, y)
        for i in range(3):
            self.link(f, c.inputs[i])
        return c.outputs[0]

    def map_range(self, v, fmin, fmax, tmin=0.0, tmax=1.0, kind="LINEAR", x=0, y=0):
        nd = self.node("ShaderNodeMapRange", x, y, interpolation_type=kind, clamp=True)
        self.link(v, nd.inputs[0])
        nd.inputs[1].default_value = fmin
        nd.inputs[2].default_value = fmax
        nd.inputs[3].default_value = tmin
        nd.inputs[4].default_value = tmax
        return nd.outputs[0]


def _setp(sock_owner, name, value):
    """Sets a Principled input if it exists in this Blender version."""
    if name in sock_owner.inputs:
        sock_owner.inputs[name].default_value = value
        return True
    return False


def material_from(desc, assets_root=None, name="mat"):
    """Principled-BSDF look that imitates shaders/char.gdshaderinc (and hair.gdshader for {"shader":"hair"}).
    desc: material descriptor of FORMAT.md.  Texture paths are relative to assets_root (a folder or a list of folders; default next/game/assets)."""
    key = _desc_key(desc, assets_root)
    if key in _MATS:
        return _MATS[key]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    g = _G(mat)
    out = g.node("ShaderNodeOutputMaterial", 9, 0)
    bsdf = g.node("ShaderNodeBsdfPrincipled", 7, 0)
    g.link(bsdf.outputs[0], out.inputs[0])
    hair = desc.get("shader") == "hair"
    uv1 = bool(desc.get("use_uv1", False)) or (hair and not desc.get("solid"))
    uvs = desc.get("uv", [1, 1])
    tint = desc.get("tint")
    if tint is None:
        tint = [0.6, 0.55, 0.55] if hair else [1, 1, 1]
    tint_l = lin3(tint)
    gray = float(desc.get("gray", 0.0))
    dirt = float(desc.get("dirt", 0.0 if hair else 0.5))
    skin = float(desc.get("skin", 0.0))
    cloth = float(desc.get("cloth", 0.0))
    cut = float(desc.get("cut", 0.42 if hair else 0.0))
    metal_mul = float(desc.get("metal_mul", 1.0))
    rough_mul = float(desc.get("rough_mul", 1.0))

    # --- coordinates
    uvnode = g.node("ShaderNodeUVMap", 0, 0, uv_map="UV1" if uv1 else "UV2")
    coord = uvnode.outputs[0]
    uv2node = g.node("ShaderNodeUVMap", 0, 2, uv_map="UV2")
    if not uv1 and (uvs[0] != 1 or uvs[1] != 1):
        mp = g.node("ShaderNodeMapping", 1, 0, vector_type="POINT")
        mp.inputs["Scale"].default_value = (uvs[0], uvs[1], 1.0)
        g.link(coord, mp.inputs["Vector"])
        coord = mp.outputs[0]

    def tex(rel, data, x, y):
        img = _image(rel, assets_root, data)
        if img is None:
            return None
        nd = g.node("ShaderNodeTexImage", x, y, image=img, interpolation="Linear", extension="REPEAT")
        g.link(coord, nd.inputs["Vector"])
        return nd

    colt = tex(desc.get("col"), False, 3, 0)
    ormt = tex(desc.get("orm"), True, 3, -1)
    nrmt = tex(desc.get("nrm"), True, 3, -2)

    # --- vertex data: colour attribute "cbm" r = AO, g = height * 0.5
    att = g.node("ShaderNodeAttribute", 1, -3, attribute_name="cbm", attribute_type="GEOMETRY")
    vsep = g.node("ShaderNodeSeparateColor", 2, -3)
    g.link(att.outputs["Color"], vsep.inputs[0])
    vc_ao, vc_h = vsep.outputs[0], vsep.outputs[1]

    # --- albedo
    cord = None
    if colt is not None:
        base = colt.outputs["Color"]
        if gray > 0.001:
            bw = g.node("ShaderNodeRGBToBW", 4, 0)
            g.link(base, bw.inputs[0])
            base = g.mix(gray, base, g.grey(bw.outputs[0]), x=5, y=0)
        base = g.mix(1.0, base, tint_l, "MULTIPLY", x=5, y=0)
        if desc.get("has_cord", 0) and "cord_tint" in desc:
            lum = g.node("ShaderNodeRGBToBW", 4, 1)
            g.link(colt.outputs["Color"], lum.inputs[0])
            cord = g.map_range(colt.outputs["Alpha"], 0.3, 0.7, 0, 1, "SMOOTHSTEP", x=4, y=2)
            cc = g.mix(1.0, lin3(desc["cord_tint"]), g.grey(g.math("ADD", lum.outputs[0], 0.6)), "MULTIPLY")
            base = g.mix(cord, base, cc, x=6, y=1)
    else:
        base = tint_l + [1.0]
        if hair and "tint" not in desc:
            base = [0.012, 0.010, 0.009, 1.0]

    # --- AO (vertex AO x orm.R) darkens the albedo like ALBEDO * mix(1, ao, 0.45)
    ao = vc_ao
    osep = None
    if ormt is not None:
        osep = g.node("ShaderNodeSeparateColor", 4, -1)
        g.link(ormt.outputs["Color"], osep.inputs[0])
        ao = g.math("MULTIPLY", osep.outputs[0], vc_ao, x=5, y=-1)
    if not hair:
        ao_k = g.math("SUBTRACT", 1.0, g.math("MULTIPLY", g.math("SUBTRACT", 1.0, ao), 0.45), x=6, y=-1)
        base = g.mix(1.0, base, g.grey(ao_k), "MULTIPLY", x=6, y=0)

    # --- roughness / metal
    if osep is not None:
        rough = g.math("MULTIPLY", osep.outputs[1], rough_mul, x=5, y=-2)
        metal = g.math("MULTIPLY", osep.outputs[2], metal_mul, x=5, y=-3)
    else:
        rough = g.val(0.48 if hair else (0.52 if skin else 0.6 * rough_mul))
        metal = g.val(0.0)

    # --- dirt ("mud") of the char shader: low parts, crevices and noisy patches get darker and rougher
    if dirt > 0.01 and not hair:
        noise = g.node("ShaderNodeTexNoise", 2, -4)
        noise.noise_dimensions = "3D"
        noise.inputs["Scale"].default_value = 22.0
        noise.inputs["Detail"].default_value = 5.0
        g.link(uv2node.outputs[0], noise.inputs["Vector"])
        nz = noise.outputs["Fac"]
        hh = g.math("ADD", g.math("MULTIPLY", vc_h, 2.0), g.math("MULTIPLY", g.math("SUBTRACT", nz, 0.5), 0.5))
        s1 = g.map_range(hh, 0.75, 0.05, 0, 1, "SMOOTHSTEP")
        s2 = g.math("MULTIPLY", g.map_range(nz, 0.62, 0.9, 0, 1, "SMOOTHSTEP"), 0.35)
        s3 = g.math("MULTIPLY", g.math("SUBTRACT", 1.0, vc_ao), 0.35)
        mud = g.math("MULTIPLY", g.math("ADD", g.math("ADD", s1, s2), s3, clamp=True), dirt)
        dcol = g.mix(1.0, lin3(desc.get("dirt_col", [0.10, 0.07, 0.045])), g.grey(g.math("ADD", g.math("MULTIPLY", nz, 0.6), 0.7)), "MULTIPLY")
        base = g.mix(g.math("MULTIPLY", mud, 0.8), base, dcol, x=7, y=1)
        rough = g.mixf(mud, rough, 0.92)
        metal = g.math("MULTIPLY", metal, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", mud, 0.85)))
    if cord is not None:
        metal = g.math("MULTIPLY", metal, g.math("SUBTRACT", 1.0, cord))
    rough = g.math("MAXIMUM", g.math("MINIMUM", rough, 1.0), 0.05)

    if isinstance(base, list):
        bsdf.inputs["Base Color"].default_value = base
    else:
        g.link(base, bsdf.inputs["Base Color"])
    g.link(rough, bsdf.inputs["Roughness"])
    g.link(metal, bsdf.inputs["Metallic"])

    # --- normals: normal map (+ fold map added on top)
    nmap = None
    if nrmt is not None:
        nmap = g.node("ShaderNodeNormalMap", 5, -2, space="TANGENT", uv_map="UV1" if uv1 else "UV2")
        nmap.inputs["Strength"].default_value = float(desc.get("nrm_depth", 1.0))
        g.link(nrmt.outputs["Color"], nmap.inputs["Color"])
        nrm_sock = nmap.outputs[0]
        fold_t = None
        if desc.get("fold") and float(desc.get("fold_depth", 1.3)) > 0:
            fimg = _image(desc["fold"] if "/" in desc["fold"] else "char/tex/" + desc["fold"], assets_root, True)
            if fimg is not None:
                fnode = g.node("ShaderNodeTexImage", 3, -4, image=fimg, interpolation="Linear", extension="REPEAT")
                g.link(uvnode.outputs[0] if uv1 else g.node("ShaderNodeUVMap", 0, 4, uv_map="UV1").outputs[0], fnode.inputs["Vector"])
                fmap = g.node("ShaderNodeNormalMap", 5, -4, space="TANGENT", uv_map="UV1")
                fmap.inputs["Strength"].default_value = min(float(desc.get("fold_depth", 1.3)), 2.0)
                g.link(fnode.outputs["Color"], fmap.inputs["Color"])
                geo = g.node("ShaderNodeNewGeometry", 5, -5)
                a = g.node("ShaderNodeVectorMath", 6, -4, operation="ADD")
                g.link(nrm_sock, a.inputs[0])
                g.link(fmap.outputs[0], a.inputs[1])
                s = g.node("ShaderNodeVectorMath", 7, -4, operation="SUBTRACT")
                g.link(a.outputs[0], s.inputs[0])
                g.link(geo.outputs["Normal"], s.inputs[1])
                nn = g.node("ShaderNodeVectorMath", 8, -4, operation="NORMALIZE")
                g.link(s.outputs[0], nn.inputs[0])
                nrm_sock = nn.outputs[0]
        g.link(nrm_sock, bsdf.inputs["Normal"])

    # --- misc surface params
    spec = 0.35 if hair else (0.35 if skin else 0.5)
    _setp(bsdf, "Specular IOR Level", spec)
    if cloth > 0:
        _setp(bsdf, "Sheen Weight", 0.35 * cloth)
        _setp(bsdf, "Sheen Roughness", 0.5)
        try:
            _setp(bsdf, "Sheen Tint", [min(1.0, 1.6 * float(x)) for x in tint_l[:3]] + [1.0])        # art: coloured sheen, a white sheen washed red cloth to pink
        except Exception:
            pass
    if skin > 0:
        _setp(bsdf, "Subsurface Weight", 0.1 * skin)
        _setp(bsdf, "Subsurface Radius", (1.0, 0.35, 0.2))
        _setp(bsdf, "Subsurface Scale", 0.03)
    if hair:
        _setp(bsdf, "Anisotropic", 0.0)
    em = desc.get("emission")
    if em:
        _setp(bsdf, "Emission Color", lin3(em) + [1.0])
        _setp(bsdf, "Emission Strength", float(em[3]) if len(em) > 3 else 1.0)
    if cut > 0 and colt is not None:
        gt = g.math("GREATER_THAN", colt.outputs["Alpha"], cut, x=6, y=2)
        g.link(gt, bsdf.inputs["Alpha"])
    _MATS[key] = mat
    return mat


# --------------------------------------------------------------------------------------------- objects
def reset_scene():
    """Empty scene with default settings (factory startup has a cube, a light and a camera)."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.lights, bpy.data.cameras, bpy.data.curves):
        for b in list(coll):
            coll.remove(b)
    _MATS.clear()
    _IMG.clear()


def build_object(name, data, positions=None, collection=None, root=None, normals=None, blender_space=False):
    """Mesh object from a load_cbm2 dict.  One material slot per surface.  UV maps "UV1" and "UV2"; colour attribute "cbm"
    (r = AO, g = height * 0.5).  positions / normals replace the vertex positions / normals (Godot axes, (N,3) in file order)."""
    pos = np.asarray(data["pos"] if positions is None else positions, dtype=np.float64)
    nrm = np.asarray(data["normal"] if normals is None else normals, dtype=np.float64)
    if pos.shape != data["pos"].shape:
        raise ValueError(f"positions shape {pos.shape} != mesh {data['pos'].shape}")
    tri = np.ascontiguousarray(data["index"][:, [0, 2, 1]])         # Godot clockwise front -> Blender counter-clockwise front
    me = bpy.data.meshes.new(name)
    me.from_pydata(pos if blender_space else g2b(pos), [], tri.tolist(), shade_flat=False)
    flat = tri.ravel()
    for nm, key in (("UV1", "uv1"), ("UV2", "uv2")):
        uv = np.asarray(data[key], dtype=np.float64)[flat].copy()
        uv[:, 1] = 1.0 - uv[:, 1]                                  # Godot V points down, Blender V up
        lay = me.uv_layers.new(name=nm)
        lay.data.foreach_set("uv", uv.ravel())
    me.polygons.foreach_set("material_index", data["tri_surf"].astype(np.int32))
    col = me.color_attributes.new("cbm", "FLOAT_COLOR", "POINT")
    col.data.foreach_set("color", np.asarray(data["color"], dtype=np.float32).ravel())
    me.update()
    try:
        me.normals_split_custom_set_from_vertices((nrm if blender_space else g2b(nrm)).astype(np.float32))
    except Exception as e:                                          # keep going with computed normals
        _warn_once(f"custom normals failed: {e}")
    for s in data["surfaces"]:
        me.materials.append(material_from(data["materials"].get(s["mat"], {"shader": "char"}), root, f"{data['name']}:{s['mat']}"))
    ob = bpy.data.objects.new(name, me)
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def clear_objects(prefix=None):
    for o in list(bpy.data.objects):
        if o.type == "MESH" and (prefix is None or o.name.startswith(prefix)):
            m = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if m.users == 0:
                bpy.data.meshes.remove(m)


# --------------------------------------------------------------------------------------------- world, lights, camera
def _world(mood, transparent, ambient=0.5):
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("studio")
    sc.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    N = nt.nodes
    out = N.new("ShaderNodeOutputWorld")
    bg = N.new("ShaderNodeBackground")
    lp = N.new("ShaderNodeLightPath")
    mixs = N.new("ShaderNodeMixShader")
    # camera rays see a vertical grey gradient (window space), lighting rays see a soft environment gradient (direction)
    tc = N.new("ShaderNodeTexCoord")
    sep_w = N.new("ShaderNodeSeparateXYZ")
    sep_g = N.new("ShaderNodeSeparateXYZ")
    ramp_v = N.new("ShaderNodeValToRGB")
    ramp_e = N.new("ShaderNodeValToRGB")
    bg_cam = N.new("ShaderNodeBackground")
    bg_env = N.new("ShaderNodeBackground")
    bg_env.name = "env"
    w["cbm_ambient"] = ambient
    nt.links.new(tc.outputs["Window"], sep_w.inputs[0])
    nt.links.new(tc.outputs["Generated"], sep_g.inputs[0])
    nt.links.new(sep_w.outputs[1], ramp_v.inputs[0])
    nt.links.new(sep_g.outputs[2], ramp_e.inputs[0])
    nt.links.new(ramp_v.outputs[0], bg_cam.inputs[0])
    nt.links.new(ramp_e.outputs[0], bg_env.inputs[0])
    nt.links.new(lp.outputs["Is Camera Ray"], mixs.inputs[0])
    nt.links.new(bg_env.outputs[0], mixs.inputs[1])
    nt.links.new(bg_cam.outputs[0], mixs.inputs[2])
    nt.links.new(mixs.outputs[0], out.inputs[0])
    N.remove(bg)
    if mood == "card":          # dusk-blue studio with a warm floor glow (cinematic)
        top, mid, low = (0.030, 0.045, 0.085), (0.075, 0.085, 0.12), (0.17, 0.13, 0.11)
        env = ((0.10, 0.13, 0.20), (0.07, 0.075, 0.09), (0.035, 0.03, 0.03))
    elif mood == "flat":        # neutral, bright, for diagnostic sheets
        top, mid, low = (0.80, 0.80, 0.80), (0.72, 0.72, 0.72), (0.62, 0.62, 0.62)
        env = ((0.9, 0.9, 0.9), (0.75, 0.75, 0.75), (0.45, 0.45, 0.45))
    else:                       # light grey gradient studio
        top, mid, low = (0.82, 0.83, 0.85), (0.58, 0.59, 0.61), (0.38, 0.38, 0.40)
        env = ((0.95, 0.96, 1.0), (0.70, 0.71, 0.72), (0.38, 0.37, 0.36))
    cr = ramp_v.color_ramp           # window y: 0 = bottom, 1 = top
    cr.elements[0].position, cr.elements[0].color = 0.0, list(low) + [1]
    cr.elements[1].position, cr.elements[1].color = 1.0, list(top) + [1]
    e = cr.elements.new(0.5)
    e.color = list(mid) + [1]
    ce = ramp_e.color_ramp           # generated z: 0 = down, 0.5 = horizon, 1 = up
    ce.elements[0].position, ce.elements[0].color = 0.15, list(env[2]) + [1]
    ce.elements[1].position, ce.elements[1].color = 0.95, list(env[0]) + [1]
    e = ce.elements.new(0.5)
    e.color = list(env[1]) + [1]
    bg_env.inputs[1].default_value = ambient
    sc.render.film_transparent = bool(transparent)
    return w


def _area(name, loc, target, size, energy, color=(1, 1, 1), spread=1.0, shape="RECTANGLE", sy=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size
    if shape == "RECTANGLE":
        ld.size_y = sy or size
    ld.energy = energy
    ld.color = color
    ld.spread = spread
    ob = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


def setup_studio(target=(0, 0, 0.9), size=1.8, ground=False, mood="studio", transparent=False, key_deg=40.0, key_pitch=32.0,
                 intensity=1.0, ambient=0.5, ground_color=(0.52, 0.52, 0.54), ground_radius=None, shadow_catcher=False):
    """World + three area lights around `target` (Blender axes, metres); `size` = subject height (scales light distance and size).
    The subject faces Blender -Y (Godot +Z).  mood: "studio" (light grey, soft), "card" (dark cinematic, warm key, blue rim), "flat" (even, bright).
    Returns {"key","rim","fill","ground"} objects."""
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        if o.type == "LIGHT" or o.name == "studio_ground":
            bpy.data.objects.remove(o, do_unlink=True)
    _world(mood, transparent, ambient)
    t = Vector(target)
    d = max(size, 0.2) * 2.4
    k = (size / 1.8) ** 2          # area light energy scales with the square of the distance
    ka = math.radians(key_deg)
    kp = math.radians(key_pitch)

    def at(yaw_deg, pitch_deg, dist):
        yw, pt = math.radians(yaw_deg), math.radians(pitch_deg)
        # yaw 0 = in front of the subject (Blender -Y), positive yaw = toward the subject's left (+X)
        return Vector((t.x + math.sin(yw) * math.cos(pt) * dist, t.y - math.cos(yw) * math.cos(pt) * dist, t.z + math.sin(pt) * dist))

    L = {}
    if mood == "card":
        L["key"] = _area("key", at(-35, 28, d), t, size * 0.95, 1150 * k * intensity, (1.0, 0.82, 0.62), 0.9)
        L["rim"] = _area("rim", at(150, 24, d * 1.05), t + Vector((0, 0, size * 0.1)), size * 0.7, 1500 * k * intensity, (0.55, 0.72, 1.0), 0.6, sy=size * 1.5)
        L["fill"] = _area("fill", at(60, 8, d * 1.1), t, size * 1.2, 160 * k * intensity, (0.72, 0.8, 1.0), 1.0)
        L["rim2"] = _area("rim2", at(-150, 20, d), t + Vector((0, 0, size * 0.1)), size * 0.5, 650 * k * intensity, (1.0, 0.7, 0.45), 0.6, sy=size * 1.5)
    else:
        L["key"] = _area("key", at(key_deg, key_pitch, d), t, size * 1.1, 480 * k * intensity, (1.0, 0.97, 0.92), 1.0)
        L["rim"] = _area("rim", at(-145, 25, d * 1.1), t, size * 0.8, 300 * k * intensity, (0.9, 0.95, 1.0), 0.8, sy=size * 1.4)
        L["fill"] = _area("fill", at(-55, 10, d * 1.1), t, size * 1.4, 130 * k * intensity, (0.92, 0.95, 1.0), 1.0)
    if ground:
        R = ground_radius or size * 2.2
        bpy.ops.mesh.primitive_circle_add(vertices=96, radius=R, fill_type="NGON", location=(t.x, t.y, 0))
        gr = bpy.context.active_object
        gr.name = "studio_ground"
        m = bpy.data.materials.new("studio_ground")
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = list(lin3(ground_color)) + [1]
        b.inputs["Roughness"].default_value = 0.9
        tc = nt.nodes.new("ShaderNodeTexCoord")
        vl = nt.nodes.new("ShaderNodeVectorMath")
        vl.operation = "LENGTH"
        nt.links.new(tc.outputs["Object"], vl.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        mr.inputs[1].default_value, mr.inputs[2].default_value = R * 0.97, R * 0.30      # 1 near the subject, 0 at the rim
        mr.inputs[3].default_value, mr.inputs[4].default_value = 0.0, 1.0
        nt.links.new(vl.outputs["Value"], mr.inputs[0])
        nt.links.new(mr.outputs[0], b.inputs["Alpha"])
        gr.data.materials.append(m)
        gr.visible_glossy = False
        if shadow_catcher:
            gr.is_shadow_catcher = True              # Cycles: only the shadows show (use with transparent=True for cut-out art)
        L["ground"] = gr
    return L


VIEWS = {"front": 0.0, "side": -90.0, "back": 180.0, "three_quarter": -35.0, "three_quarter_l": 35.0}


def make_camera(view="front", target=(0, 0, 0.9), size=1.8, lens=70.0, aspect=1.0, yaw=None, pitch=4.0, fit=1.15, ortho=False,
                dist=None, sensor=36.0, name="cam"):
    """Camera that frames a subject of height `size` around `target` (Blender axes).  view: front (camera in front of a character that
    faces Blender -Y), side (character faces screen right), back, three_quarter, three_quarter_l, top.  yaw overrides (degrees, 0 = front,
    negative = the character's right side).  Becomes the scene camera."""
    sc = bpy.context.scene
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = sensor
    cd.sensor_height = sensor
    cd.sensor_fit = "VERTICAL" if aspect <= 1.0 else "HORIZONTAL"
    cd.clip_start, cd.clip_end = 0.05, 200.0
    ob = bpy.data.objects.new(name, cd)
    sc.collection.objects.link(ob)
    t = Vector(target)
    if view == "top":
        yw, pt = 0.0, 89.0
    else:
        yw, pt = (VIEWS.get(view, 0.0) if yaw is None else yaw), pitch
    # visible height at the subject = size * fit
    vis_h = size * fit
    if cd.sensor_fit == "VERTICAL":
        fov_len = sensor
        dist_fit = vis_h * lens / fov_len
    else:
        dist_fit = vis_h * lens / (sensor / aspect * 1.0)
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = vis_h if aspect <= 1.0 else vis_h * aspect
    dd = dist if dist is not None else dist_fit
    ywr, ptr = math.radians(yw), math.radians(pt)
    ob.location = (t.x + math.sin(ywr) * math.cos(ptr) * dd, t.y - math.cos(ywr) * math.cos(ptr) * dd, t.z + math.sin(ptr) * dd)   # yaw < 0: the character's right side
    ob.rotation_euler = (t - ob.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = ob
    return ob


def point_camera(cam, target):
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()


# --------------------------------------------------------------------------------------------- render
def render(path, w=1024, h=1024, samples=64, engine=None, transparent=None, denoise=True, device=None, exposure=0.0, look=None,
           view_transform="AgX", filter_size=1.0):
    """Renders the scene camera to path (.png or .jpg).  engine: "eevee" (default, fast) or "cycles" (CPU or Metal GPU + OpenImageDenoise; env BINVIEW_ENGINE / BINVIEW_DEVICE).
    Returns the seconds the render took.  Missing folders are created."""
    sc = bpy.context.scene
    engine = (engine or os.environ.get("BINVIEW_ENGINE") or "eevee").lower()
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = int(w), int(h), 100
    r.filter_size = filter_size
    if transparent is not None:
        r.film_transparent = bool(transparent)
    sc.view_settings.view_transform = view_transform
    if look:
        try:
            sc.view_settings.look = look
        except Exception as e:
            _warn_once(f"look {look!r} not available: {e}")
    sc.view_settings.exposure = exposure
    if engine.startswith("eevee"):
        r.engine = "BLENDER_EEVEE"
        wd = sc.world
        if wd is not None and wd.node_tree and "env" in wd.node_tree.nodes and "cbm_ambient" in wd:
            wd.node_tree.nodes["env"].inputs[1].default_value = wd["cbm_ambient"]
        try:
            sc.eevee.taa_render_samples = int(samples)
        except Exception:
            pass
        for k, v in (("use_gtao", True), ("use_raytracing", True), ("use_shadows", True)):
            if hasattr(sc.eevee, k):
                setattr(sc.eevee, k, v)
    else:
        r.engine = "CYCLES"
        wd = sc.world
        if wd is not None and wd.node_tree and "env" in wd.node_tree.nodes and "cbm_ambient" in wd:
            wd.node_tree.nodes["env"].inputs[1].default_value = wd["cbm_ambient"] * 0.6    # path tracing adds its own bounce light
        cy = sc.cycles
        cy.samples = int(samples)
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.02
        cy.max_bounces = 6
        cy.diffuse_bounces = 3
        cy.glossy_bounces = 3
        cy.transmission_bounces = 2
        cy.transparent_max_bounces = 4
        cy.sample_clamp_indirect = 8.0
        cy.use_denoising = bool(denoise)
        if denoise:
            cy.denoiser = "OPENIMAGEDENOISE"
        dev = (device or os.environ.get("BINVIEW_DEVICE") or "CPU").upper()
        if dev == "GPU":
            try:
                pref = bpy.context.preferences.addons["cycles"].preferences
                pref.compute_device_type = "METAL"
                pref.refresh_devices()
                for d in pref.devices:
                    d.use = d.type != "CPU"
                cy.device = "GPU"
            except Exception as e:
                _warn_once(f"GPU not available: {e}")
                cy.device = "CPU"
        else:
            cy.device = "CPU"
    ext = os.path.splitext(path)[1].lower()
    ims = r.image_settings
    if ext in (".jpg", ".jpeg"):
        ims.file_format, ims.quality, ims.color_mode = "JPEG", 93, "RGB"
    else:
        ims.file_format, ims.color_mode, ims.color_depth = "PNG", ("RGBA" if r.film_transparent else "RGB"), "8"
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    r.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t0
    print(f"binview: rendered {path} {w}x{h} {engine} {samples} spp in {dt:.1f}s")
    return dt


# --------------------------------------------------------------------------------------------- self test
def _args():
    a = sys.argv
    return a[a.index("--") + 1:] if "--" in a else []


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("mesh", nargs="?", default=os.path.join(HERE, "testdata", "legacy_hero"))
    ap.add_argument("out", nargs="?", default="/tmp/binview_test.png")
    ap.add_argument("--view", default="three_quarter")
    ap.add_argument("--engine", default=None)
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--size", type=int, default=1024)
    ap.add_argument("--device", default=None)
    a = ap.parse_args(_args())
    reset_scene()
    t0 = time.time()
    d = load_cbm2(a.mesh)
    ob = build_object("subject", d)
    print(f"binview: loaded {d['name']} {d['tris']} tris, {len(d['surfaces'])} surfaces in {time.time() - t0:.2f}s")
    lo, hi = bounds(d["pos"])
    ctr = g2b((lo + hi) / 2)
    hgt = float(max(hi - lo))
    setup_studio(target=tuple(ctr), size=hgt, ground=True)
    make_camera(a.view, target=tuple(ctr), size=hgt)
    render(a.out, a.size, a.size, a.samples, engine=a.engine, device=a.device)


if __name__ == "__main__" and bpy is not None:
    main()
