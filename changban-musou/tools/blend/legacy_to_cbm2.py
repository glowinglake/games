"""Converts the old build_char.py output (build/char/*.bin/.json, 19 floats per vertex) to the cbm2 format.
Plain python3 + numpy (no Blender).  python3 -I tools/blend/legacy_to_cbm2.py <old folder> <out folder> [hero|soldier_a|...]
Used as test data for the preview tools and for mesh_bin.gd until the new factory writes real files."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from factory import materials as M
from factory.export import tangents

SKIN = {"face", "skin", "hair"}


def convert(src, dst, name, out_name=None):
    head = json.load(open(f"{src}/{name}.json")); raw = open(f"{src}/{name}.bin", "rb").read()
    out = bytearray(); surf = []; amin = np.full(3, 1e9); amax = np.full(3, -1e9)
    for s in head["surfaces"]:
        n, m, off = s["verts"], s["tris"], s["off"]
        fl = np.frombuffer(raw, "<f4", n * 19, off).reshape(n, 19); idx = np.frombuffer(raw, "<i4", m * 3, off + n * 19 * 4).reshape(m, 3)
        pos, nrm = fl[:, 0:3].astype(np.float64), fl[:, 3:6].astype(np.float64)
        uvk = 1 if s["mat"] in SKIN else 2
        uv = fl[:, 6:8] if uvk == 1 else fl[:, 8:10]
        tan = tangents(pos, nrm, uv.astype(np.float64), idx.astype(np.int64))
        col = np.stack([fl[:, 10], np.clip(fl[:, 1] * .5, 0, 1), np.zeros(n), np.ones(n)], 1)
        amin = np.minimum(amin, pos.min(0)); amax = np.maximum(amax, pos.max(0))
        blk = b"".join(np.ascontiguousarray(a, "<f4").tobytes() for a in (pos, nrm, tan, fl[:, 6:8], fl[:, 8:10], col))
        blk += np.ascontiguousarray(fl[:, 11:15].astype(np.int32), "<i4").tobytes() + np.ascontiguousarray(fl[:, 15:19], "<f4").tobytes() + np.ascontiguousarray(idx, "<i4").tobytes()
        surf.append({"name": s["mat"], "mat": s["mat"], "verts": n, "tris": m, "off": len(out), "uv": uvk}); out += blk
    mats = {}
    for s in surf:
        k = s["mat"]
        mats[k] = M.make(k if k in M.PRESETS else "linen") if k not in SKIN else M.skin_descriptor(out_name or name)["skin" if k != "face" else "face"] if k != "hair" else {"shader": "hair"}
    h = {"format": "cbm2", "name": out_name or name, "skinned": True, "crowd": False, "tris": sum(s["tris"] for s in surf), "aabb": [float(x) for x in list(amin) + list(amax)],
         "surfaces": surf, "materials": mats, "bones": head["bones"], "body": {"scale": 1.0, "height": float(amax[1]), "ankle": 0.102, "hands": {"r": "grip", "l": "grip"}}}
    os.makedirs(dst, exist_ok=True)
    open(f"{dst}/{out_name or name}.bin", "wb").write(out); json.dump(h, open(f"{dst}/{out_name or name}.json", "w"), separators=(",", ":"))
    print("converted", name, h["tris"], "tris")


if __name__ == "__main__":
    src, dst = sys.argv[1:3]
    for n in (sys.argv[3:] or ["hero"]):
        convert(src, dst, n, "legacy_" + n)
