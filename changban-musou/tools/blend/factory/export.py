"""Bakes ambient occlusion into vertex colors and writes the mesh in the game's binary layout (format "cbm2").
Runs inside Blender.  See docs/factory/FORMAT.md for the layout.  The file can be turned into Godot arrays without any
per-vertex loop (scripts/core/mesh_bin.gd), and tangents are computed here.

Disk layout, one block per surface (little endian, tightly packed, in this order):
  pos   f32 x3   normal f32 x3   tangent f32 x4   uv1 f32 x2   uv2 f32 x2   color f32 x4 (r=AO, g=height/2, b=aux, a=1)
  [skinned]  bones i32 x4  (f32 x4 for crowd meshes)   weights f32 x4
  index i32 x3 per triangle (Godot winding)
Axes in the file are Godot's:  (x, z, -y) of the Blender coordinates.
"""
import json
import math
import os
import numpy as np

STRIDE_NOTE = "pos3 nrm3 tan4 uv1 2 uv2 2 col4 [bones4 weights4] idx"


def bake_ao(ob, samples=48, distance=.35, others_hidden=True):
    """Per-vertex ambient occlusion into color attribute 'ao' (float color, point domain)."""
    import bpy
    if others_hidden:
        for o in bpy.data.objects:
            o.select_set(False); o.hide_render = True
    ob.hide_render = False
    bpy.context.view_layer.objects.active = ob; ob.select_set(True)
    if hasattr(bpy.ops.object, "shade_smooth_by_angle"):
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(48))
    else:
        bpy.ops.object.shade_smooth()
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.samples = samples; sc.cycles.device = "CPU"
    sc.world = bpy.data.worlds.new("w"); sc.world.light_settings.distance = distance
    ob.data.color_attributes.new("ao", "FLOAT_COLOR", "POINT"); ob.data.color_attributes.active_color_index = 0
    sc.render.bake.target = "VERTEX_COLORS"
    bpy.ops.object.bake(type="AO")


def tangents(pos, nrm, uv, idx):
    """Per-vertex tangents (x,y,z,w) in Godot convention: normal maps are OpenGL (green = up in the image), UV origin top left.
    w = +1 when the UV map is not mirrored.  pos, nrm: [n,3]; uv: [n,2]; idx: [m,3] triangles."""
    p0, p1, p2 = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
    u0, u1, u2 = uv[idx[:, 0]], uv[idx[:, 1]], uv[idx[:, 2]]
    e1, e2 = p1 - p0, p2 - p0
    d1, d2 = u1 - u0, u2 - u0
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-12, 1e-12, det)
    r = 1.0 / det
    T = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) * r[:, None]        # dP/du
    Bd = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) * r[:, None]       # dP/dv, v pointing down in the image
    area = np.linalg.norm(np.cross(e1, e2), axis=1)[:, None] + 1e-12
    Ta = np.zeros_like(pos); Ba = np.zeros_like(pos)
    for k in range(3):
        np.add.at(Ta, idx[:, k], T * area)
        np.add.at(Ba, idx[:, k], Bd * area)
    Tn = Ta - nrm * (Ta * nrm).sum(1, keepdims=True)
    ln = np.linalg.norm(Tn, axis=1, keepdims=True)
    bad = ln[:, 0] < 1e-9
    alt = np.cross(nrm, np.array([0, 1, 0.]) + 0 * nrm); alt2 = np.cross(nrm, np.array([1, 0, 0.]) + 0 * nrm)
    alt = np.where((np.linalg.norm(alt, axis=1) > 1e-6)[:, None], alt, alt2)
    Tn = np.where(bad[:, None], alt, Tn); ln = np.linalg.norm(Tn, axis=1, keepdims=True)
    Tn = Tn / np.maximum(ln, 1e-12)
    w = np.where((np.cross(nrm, Tn) * (-Ba)).sum(1) >= 0, 1.0, -1.0)
    return np.concatenate([Tn, w[:, None]], 1).astype(np.float32)


def write_mesh(ob, path, builder=None, header=None, uv_set=None, crowd=False, skinned=None, aux=None, scale=1.0):
    """Writes path.bin and path.json.  ob: Blender object with UV layers a,b, material slots in builder.MATS order and a
    color attribute 'ao' (call bake_ao first).  builder: geo.Builder (weights come from builder.WS).
    header: dict merged into the json (bones, materials, body, sockets...).  uv_set: function(mat_name)->1|2 telling which
    UV the material's textures use (tangents are computed from that one); default 2."""
    m = ob.data; m.calc_loop_triangles()
    nl = len(m.loops); vi = np.zeros(nl, int); m.loops.foreach_get("vertex_index", vi)
    co = np.zeros(len(m.vertices) * 3); m.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    cn = np.zeros(nl * 3); m.corner_normals.foreach_get("vector", cn); cn = cn.reshape(-1, 3)
    a = np.zeros(nl * 2); m.uv_layers[0].data.foreach_get("uv", a); a = a.reshape(-1, 2)
    b = np.zeros(nl * 2); m.uv_layers[1].data.foreach_get("uv", b); b = b.reshape(-1, 2)
    ao = np.zeros(len(m.vertices) * 4)
    if "ao" in m.color_attributes: m.color_attributes["ao"].data.foreach_get("color", ao)
    else: ao[:] = 1.0
    ao = ao.reshape(-1, 4)[:, 0]
    nv = len(m.vertices)
    if skinned is None: skinned = builder is not None and builder.nb > 0
    if skinned:
        w = np.array(builder.WS, float).reshape(nv, -1)
        top = np.argsort(-w, 1)[:, :4]; tw = np.take_along_axis(w, top, 1); tw /= np.maximum(tw.sum(1, keepdims=True), 1e-9)
    auxv = np.array(builder.AUX if builder is not None and len(builder.AUX) == nv else np.zeros(nv), float)
    tri = np.array([t.loops for t in m.loop_triangles]); tm = np.array([t.material_index for t in m.loop_triangles])
    buf = bytearray(); surf = []
    mats = [x.name for x in m.materials]
    amin = np.full(3, 1e9); amax = np.full(3, -1e9)
    for k, n in enumerate(mats):
        T = tri[tm == k]
        if not len(T): continue
        L = T.ravel()
        pos = co[vi[L]][:, [0, 2, 1]] * [1, 1, -1] * scale
        nr = cn[L][:, [0, 2, 1]] * [1, 1, -1]
        u1 = np.stack([a[L][:, 0], 1 - a[L][:, 1]], 1)
        u2 = np.stack([b[L][:, 0], -b[L][:, 1]], 1) * scale
        col = np.stack([ao[vi[L]], np.clip(pos[:, 1] * .5, 0, 1), auxv[vi[L]], np.ones(len(L))], 1)
        parts = [pos, nr, u1, u2, col]
        if skinned: parts += [top[vi[L]], tw[vi[L]]]
        rec = np.concatenate(parts, 1).astype(np.float32)
        q, inv = np.unique(np.round(rec, 5), axis=0, return_inverse=True)
        inv = inv.ravel().reshape(-1, 3)[:, ::-1]            # Godot uses clockwise front faces
        good = (inv[:, 0] != inv[:, 1]) & (inv[:, 1] != inv[:, 2]) & (inv[:, 0] != inv[:, 2])
        inv = inv[good]
        if not len(inv): continue
        P_ = q[:, 0:3]; N_ = q[:, 3:6]
        nrm_len = np.linalg.norm(N_, axis=1, keepdims=True)
        bad = nrm_len[:, 0] < 0.5                                  # degenerate corners: use the geometric normal of their triangles
        if bad.any():
            e1 = P_[inv[:, 1]] - P_[inv[:, 0]]; e2 = P_[inv[:, 2]] - P_[inv[:, 0]]; fn = -np.cross(e1, e2); gn = np.zeros_like(N_)
            for k in range(3): np.add.at(gn, inv[:, k], fn)
            gl = np.linalg.norm(gn, axis=1, keepdims=True); gn = np.where(gl > 1e-12, gn / np.maximum(gl, 1e-12), np.array([0, 1., 0]))
            N_ = np.where(bad[:, None], gn, N_); nrm_len = np.linalg.norm(N_, axis=1, keepdims=True)
        N_ = N_ / np.maximum(nrm_len, 1e-9)
        uvk = (uv_set(n) if uv_set else 2)
        UVm = q[:, 6:8] if uvk == 1 else q[:, 8:10]
        tan = tangents(P_.astype(np.float64), N_.astype(np.float64), UVm.astype(np.float64), inv.astype(np.int64))
        amin = np.minimum(amin, P_.min(0)); amax = np.maximum(amax, P_.max(0))
        blk = bytearray()
        blk += np.ascontiguousarray(P_, "<f4").tobytes() + np.ascontiguousarray(N_, "<f4").tobytes() + np.ascontiguousarray(tan, "<f4").tobytes()
        blk += np.ascontiguousarray(q[:, 6:8], "<f4").tobytes() + np.ascontiguousarray(q[:, 8:10], "<f4").tobytes() + np.ascontiguousarray(q[:, 10:14], "<f4").tobytes()
        if skinned:
            bi = q[:, 14:18]; ww = q[:, 18:22]
            blk += (np.ascontiguousarray(bi, "<f4") if crowd else np.ascontiguousarray(bi.astype(np.int32), "<i4")).tobytes() + np.ascontiguousarray(ww, "<f4").tobytes()
        blk += np.ascontiguousarray(inv, "<i4").tobytes()
        surf.append({"name": n, "mat": n, "verts": int(len(q)), "tris": int(len(inv)), "off": len(buf), "uv": uvk})
        buf += blk
    open(path + ".bin", "wb").write(buf)
    head = {"format": "cbm2", "name": os.path.basename(path), "skinned": bool(skinned), "crowd": bool(crowd), "surfaces": surf,
            "tris": int(sum(s["tris"] for s in surf)), "aabb": [round(float(x), 4) for x in list(amin) + list(amax)]}
    if header: head.update(header)
    json.dump(head, open(path + ".json", "w"), separators=(",", ":"))
    print("EXPORT", os.path.basename(path), "tris", head["tris"], [(s["mat"], s["tris"]) for s in surf])
    return head
