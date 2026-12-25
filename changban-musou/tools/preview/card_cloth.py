"""card_cloth: static hanging versions of the sim cloth (cape, ribbons, sash tails, hanging sleeves, tassels) for the hero card, the portraits and the
turntable.  The game moves this cloth with the cloth solver; the cards draw it once, hanging from the posed pins.  (art, 2026-12-23)

    sheets = cloth_sheets(P, mesh, rig_ids)        P = pose dict of hero_card.posed() with P["skin"] (n,4,4) and P["S"] (3x3 spin), mesh = load_cbm2 dict
    add_cloth(prefix, sheets, mesh, roots, rot, shift)     builds Blender objects (outer sheet and, for capes, a lining sheet)

Method: the top row is the posed pin row.  Row k (0 top .. 1 hem) hangs straight down by len*k, widens to the hem width (a cape as a cone around the body
axis, a strip along its pin row), swings back by a fraction of its length, gets soft folds, and is pushed out of the posed body (kd-tree of body vertices).
"""
import math
import numpy as np

UP = np.array([0.0, 1.0, 0.0])


def _unit(v, fb=(0.0, 0.0, 1.0)):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else np.array(fb, dtype=np.float64)


def _resample(pins, C):
    n = len(pins)
    if n == C:
        return pins
    t = np.linspace(0, 1, n)
    u = np.linspace(0, 1, C)
    return np.stack([np.interp(u, t, pins[:, a]) for a in range(3)], axis=1)


def _desc_for(mesh, name, lining=False):
    d = dict((mesh.get("materials") or {}).get(name) or {})
    if lining:
        return {"shader": "char", "col": "char/tex/rough_linen_Diffuse.jpg", "nrm": "char/tex/rough_linen_nor_gl.jpg", "uv": [4, 4],
                "tint": d.get("lining", [0.1, 0.2, 0.4]), "gray": 1.0, "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.15}
    if d.get("shader") == "cape":
        nd = {"shader": "char", "col": d.get("col"), "nrm": d.get("nrm"), "uv": [2.2, 2.2], "tint": [min(x * 1.2, 1.6) for x in d.get("tint", [0.8, 0.8, 0.8])], "gray": 0.9,
              "cloth": 1.0, "metal_mul": 0.0, "dirt": 0.25}
        for k in ("cord_tint", "has_cord"):
            if k in d:
                nd[k] = d[k]
        return nd
    if not d:
        d = {"shader": "char", "tint": [0.5, 0.5, 0.5]}
    d["shader"] = "char"
    d["cloth"] = 1.0
    d["metal_mul"] = 0.0
    return d


def cloth_sheets(P, mesh, ids, kd=None, R=16):
    """List of dicts {kind, rows (R+1,C,3) posed Godot axes, mat (desc), lining (desc|None), L, w}."""
    cl = mesh.get("cloth") or []
    if not cl:
        return []
    sm, S = P["skin"], P["S"]
    gch = P["g"][ids["chest"]]
    fwd = _unit(S @ (gch[:3, :3] @ np.array([0.0, 0.0, 1.0])) * np.array([1, 0, 1]))
    ax = (S @ gch[:3, 3])
    axis_xz = np.array([ax[0], 0.0, ax[2]])
    pos = P["pos"]
    out = []
    kdt = None
    try:
        from mathutils import kdtree, Vector
        sub = pos[::2]
        kdt = kdtree.KDTree(len(sub))
        for i, p in enumerate(sub):
            kdt.insert(Vector(p.tolist()), i)
        kdt.balance()
        subp = sub
    except Exception:
        kdt = None
    for c in cl:
        kind = c["kind"]
        if kind == "tassel" and False:
            continue
        T = sm[ids[c["bone"]]]
        rest = np.asarray(c["pins"], dtype=np.float64)
        pins = ((rest @ T[:3, :3].T + T[:3, 3]) @ S.T)
        L = float(c["len"])
        w0, w1 = [float(x) for x in c["width"]]
        right = _unit(np.cross(UP, fwd))
        if len(pins) == 1:
            pins = np.stack([pins[0] - right * w0 / 2, pins[0] + right * w0 / 2])
        lat = pins[-1] - pins[0]
        lat[1] = 0
        lat = _unit(lat, tuple(right))
        n = len(pins)
        is_cape = kind == "cape" and n >= 5 and c["bone"] in ("chest", "spine2", "neck")
        C = 15 if (is_cape or n >= 6) else (max(n, 4) if kind != "tassel" else 3)
        top = _resample(pins, C)
        span = max(float(np.ptp((top - top.mean(0)) @ lat)), 0.03)
        cn = top.mean(0)
        rows = np.zeros((R + 1, C, 3))
        # strips (sash tails, ribbons, tassels) have only a width; the cone widening of a cape starts at the real pin span
        sc = 1.7 if is_cape else 3.0
        swing = 0.10 if is_cape else (0.10 if kind in ("ribbon", "skirt_panel") and w0 < 0.1 else 0.03)
        amp = (0.022 * L) if is_cape else 0.006
        # slightly different phase for every sheet
        ph = (abs(hash((c["kind"], c["bone"], round(L, 3)))) % 628) / 100.0
        strip = (not is_cape) and w1 < 0.14
        side = 1.0 if float((pins.mean(0) - axis_xz) @ right) >= 0 else -1.0
        for ri in range(R + 1):
            k = ri / R
            s = min(1.0 + (max(w1, span) / span - 1.0) * k ** 0.85, sc)
            for j in range(C):
                p = top[j].copy()
                if is_cape:
                    h = p - np.array([axis_xz[0], p[1], axis_xz[2]])
                    h[1] = 0
                    p = p + h * (s - 1.0)
                    out_d = _unit(h, tuple(-fwd))
                else:
                    p = p + lat * float((p - cn) @ lat) * (s - 1.0)
                    out_d = -fwd
                p[1] -= L * k * 0.97
                u = j / max(C - 1, 1)
                p = p + out_d * (L * swing * k ** 1.4) + out_d * amp * k * math.sin(u * math.pi * (3.0 if is_cape else 1.0) + ph)
                if strip:                       # sash tails and ribbons: they fan sideways and wave, not a plank
                    sd = side * (L * 0.16 * k ** 1.5 + 0.03 * L * math.sin(k * 5.0 + ph) * k)
                    p = p + right * sd
                p[1] = max(p[1], 0.012 + 0.02 * (1 - k))
                rows[ri, j] = p
        if kdt is not None:                                  # push out of the body
            clear = 0.032 if is_cape else 0.02
            for _ in range(3):
                for ri in range(1, R + 1):
                    for j in range(C):
                        v = rows[ri, j]
                        hits = kdt.find_range(Vector(v.tolist()), clear)
                        if hits:
                            co, idx, dist = min(hits, key=lambda h: h[2])
                            d = v - np.array(co)
                            if np.linalg.norm(d) < 1e-6:
                                d = -fwd
                            rows[ri, j] = np.array(co) + _unit(d) * clear
        for _ in range(2):                                    # a little smoothing of the rows
            rows[1:-1] = 0.25 * rows[:-2] + 0.5 * rows[1:-1] + 0.25 * rows[2:]
        out.append({"kind": kind, "rows": rows, "mat": _desc_for(mesh, c["material"]),
                    "lining": _desc_for(mesh, c["material"], True) if is_cape else None, "L": L, "w": (w0, w1), "out": -fwd, "name": f"{kind}_{c['bone']}", "cape": is_cape})
    return out


def _mk(name, V, F, UV, mat):
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], F.tolist())
    uv = UV[F.ravel()].copy()
    for nm in ("UV1", "UV2"):
        lay = me.uv_layers.new(name=nm)
        lay.data.foreach_set("uv", uv.ravel())
    col = me.color_attributes.new("cbm", "FLOAT_COLOR", "POINT")
    arr = np.zeros((len(V), 4), dtype=np.float32)
    arr[:, 0] = 1.0
    arr[:, 3] = 1.0
    col.data.foreach_set("color", arr.ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def add_cloth(prefix, sheets, roots, rot, shift, to_scene, material_from):
    """Blender objects for the sheets.  to_scene(points_godot, rot_deg) -> Blender axes (hero_card.ps.to_scene)."""
    pts_all = []
    for si, sh in enumerate(sheets):
        rows = sh["rows"]
        R1, C, _ = rows.shape
        V = to_scene(rows.reshape(-1, 3), rot) + np.asarray(shift)
        pts_all.append(V)
        idx = np.arange(R1 * C).reshape(R1, C)
        quads = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], axis=-1).reshape(-1, 4)
        # u: metres along the sheet width at that row, v: metres down
        wd = np.linalg.norm(np.diff(rows, axis=1), axis=2).sum(axis=1)
        u = (np.linspace(0, 1, C)[None, :] * wd[:, None])
        v = np.linspace(0, sh["L"], R1)[:, None] * np.ones((1, C))
        UV = np.stack([u, v], axis=-1).reshape(-1, 2)
        # winding: faces should look away from the body (`out`) ; Blender front = counter clockwise
        cen = V[quads].mean(1)
        n = np.cross(V[quads[:, 1]] - V[quads[:, 0]], V[quads[:, 3]] - V[quads[:, 0]]).mean(0)
        outb = to_scene(np.asarray(sh["out"])[None, :], rot)[0] - to_scene(np.zeros((1, 3)), rot)[0]
        F = quads if float(n @ outb) > 0 else quads[:, ::-1]
        _mk(f"{prefix}_cl{si}", V, np.ascontiguousarray(F), UV, material_from(sh["mat"], roots, f"{prefix}_cl{si}"))
        if sh["lining"] is not None:
            nrm = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 0]]).mean(0)
            nrm = nrm / (np.linalg.norm(nrm) + 1e-9)
            V2 = V - nrm * 0.006
            _mk(f"{prefix}_cl{si}_in", V2, np.ascontiguousarray(F[:, ::-1]), UV, material_from(sh["lining"], roots, f"{prefix}_cl{si}_in"))
    return np.concatenate(pts_all) if pts_all else np.zeros((0, 3))
