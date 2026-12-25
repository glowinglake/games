"""Blender (run as: tools/slot.sh blender --background --factory-startup <file.blend or none> --python <your build script>) helper.
Import it from your build script:  sys.path.insert(0, "<repo>/tools/world"); import wkm_export; wkm_export.export("hall_a", "<repo>/next/game/assets/world/kits")

What is exported: every MESH object in the scene whose name is  <part>__<material id>  (double underscore), e.g. roof__roof_tile, leaf_l__wood_red.
 - Object origin = pivot of that part (used for animated parts such as gate leaves). Geometry is exported in KIT space (object matrix applied).
 - Empties named anchor_<name> become anchors (positions in kit space).
 - Blender is Z-up, Godot is Y-up: (x, y, z) -> (x, z, -y). UV v is flipped (v' = 1 - v). Units: 1 Blender unit = 1 metre.
 - UVs must be in METRES (1 unit = 1 m of surface) so that every trim texture tiles with the same texel density. Use world-aligned box projection.
 - The color attribute named "Col" (optional) is baked ambient occlusion and dirt: it multiplies the albedo in the shader (white = none).
Files: <name>.wkm.json (parts, anchors, aabb) and <name>.wkm.bin (float32 pos, normal, uv, rgba, then uint32 indices, per part, 4-byte aligned)."""
import bpy, json, struct, os, bmesh
from mathutils import Vector

def _g(v):
    return (v.x, v.z, -v.y)

def export(name, outdir, scale=1.0):
    os.makedirs(outdir, exist_ok=True)
    dg = bpy.context.evaluated_depsgraph_get()
    parts, blob, anchors = [], bytearray(), {}
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for ob in bpy.context.scene.objects:
        if ob.type == "EMPTY" and ob.name.startswith("anchor_"):
            p = _g(ob.matrix_world.translation * scale)
            anchors[ob.name[7:].split(".")[0]] = list(p)
    for ob in sorted(bpy.context.scene.objects, key=lambda o: o.name):
        if ob.type != "MESH" or "__" not in ob.name:
            continue
        pname, mat = ob.name.split("__", 1)
        mat = mat.split(".")[0]
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(me)
        bm.free()
        uvl = me.uv_layers.active
        col = me.color_attributes.get("Col")
        mw = ev.matrix_world
        nm = mw.to_3x3().inverted().transposed()
        verts, idx, seen = [], [], {}
        for poly in me.polygons:
            for li in poly.loop_indices:
                lp = me.loops[li]
                p = mw @ me.vertices[lp.vertex_index].co * scale
                n = (nm @ (lp.normal if hasattr(lp, "normal") else me.vertices[lp.vertex_index].normal)).normalized()
                uv = uvl.data[li].uv if uvl else (0, 0)
                c = tuple(col.data[li].color) if col is not None and col.domain == "CORNER" else (1, 1, 1, 1)
                key = (round(p.x, 5), round(p.y, 5), round(p.z, 5), round(n.x, 3), round(n.y, 3), round(n.z, 3), round(uv[0], 5), round(uv[1], 5), tuple(round(x, 3) for x in c))
                if key not in seen:
                    seen[key] = len(verts)
                    verts.append((_g(p), _g(n), (uv[0], 1.0 - uv[1]), c))
                idx.append(seen[key])
        # flip winding: handedness changes with the axis swap
        idx = [i for t in range(0, len(idx), 3) for i in (idx[t], idx[t + 2], idx[t + 1])]
        off = len(blob)
        for v in verts:
            blob += struct.pack("<3f", *v[0])
        for v in verts:
            blob += struct.pack("<3f", *v[1])
        for v in verts:
            blob += struct.pack("<2f", *v[2])
        for v in verts:
            c = v[3]
            blob += struct.pack("<4f", c[0], c[1], c[2], c[3] if len(c) > 3 else 1.0)
        blob += struct.pack("<%dI" % len(idx), *idx)
        for v in verts:
            for k in range(3):
                lo[k] = min(lo[k], v[0][k]); hi[k] = max(hi[k], v[0][k])
        parts.append({"name": pname, "mat": mat, "nv": len(verts), "ni": len(idx), "off": off, "pivot": list(_g(ob.matrix_world.translation * scale))})
        ev.to_mesh_clear()
    head = {"parts": parts, "anchors": anchors, "aabb": [lo[0], lo[1], lo[2], hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]]}
    json.dump(head, open(os.path.join(outdir, name + ".wkm.json"), "w"))
    open(os.path.join(outdir, name + ".wkm.bin"), "wb").write(bytes(blob))
    print("WKM", name, "parts", len(parts), "verts", sum(p["nv"] for p in parts), "tris", sum(p["ni"] for p in parts) // 3)
