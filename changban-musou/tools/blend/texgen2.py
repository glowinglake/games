"""Tiling texture sets for the hero factory (armor, misc) plus the entry point for all texgen2_* modules.

  python3 tools/blend/texgen2.py --list                 # names, groups
  python3 tools/blend/texgen2.py [-j 6] [names...]      # generate (all when no names), writes next/game/assets/char/tex/<name>_{col,nrm,orm}.png
  python3 tools/blend/texgen2.py --group armor
  python3 tools/blend/texgen2.py --sheet armor --names a,b,c      # quick numpy contact sheet in /tmp (final sheets: texsheet.py)

System python3 with numpy + Pillow; no Blender needed.  Existing files of other authors are never overwritten (texlib.RESERVED).
Modules: texgen2.py (entry point), texgen2_armor.py (armor, jade, lacquer, gems), texgen2_cloth.py (brocades, borders, ribbons), texgen2_fur.py (cloth basics, fur, leathers),
texgen2_art.py (hair and beard strands, feather cards, beast relief atlas, face decals).
"""
import os, sys, importlib, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import texlib as T
from texlib import *

# ======================================================================= ARMOR / OTHER (this file)
# (generators are added below this line)

# ======================================================================= other modules
for _m in ("texgen2_armor", "texgen2_cloth", "texgen2_fur", "texgen2_art"):
    try: importlib.import_module(_m)
    except ModuleNotFoundError as e:
        if e.name != _m: raise
    except Exception as e:      # a sibling module being edited must not break the others
        print(f"WARNING: {_m} failed to import: {type(e).__name__}: {e}", file=sys.stderr)


def _job(name):
    t = time.time()
    e = T.REG[name]
    e["fn"](name)
    v = T.verify(name) if e["kind"] in ("set", "atlas") else {}
    kb = sum(v.get(k + "_bytes", 0) for k in ("col", "nrm", "orm")) // 1024
    return name, time.time() - t, v, kb


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*"); ap.add_argument("--list", action="store_true"); ap.add_argument("--group", default="")
    ap.add_argument("-j", type=int, default=6); ap.add_argument("--sheet", default=""); ap.add_argument("--names2", default="")
    a = ap.parse_args()
    if a.list:
        for n, e in T.REG.items(): print(f"{n:<22} {e['group']:<8} {e['kind']}")
        print(len(T.REG), "registered"); sys.exit()
    names = a.names or [n for n, e in T.REG.items() if not a.group or e["group"] == a.group]
    if a.group and a.names: names = [n for n in names if T.REG[n]["group"] == a.group]
    if a.sheet:
        T.quick_sheet(names, f"/tmp/{a.sheet}.jpg"); print(f"/tmp/{a.sheet}.jpg"); sys.exit()
    import multiprocessing as mp
    with mp.get_context("fork").Pool(a.j) as pool:
        for name, dt, v, kb in pool.imap_unordered(_job, names):
            flag = "" if all((v.get(k) or 0) < 1.3 for k in ("col", "nrm", "orm")) or T.REG[name]["kind"] == "atlas" else "   <-- SEAM?"
            print(f"{name:<22} {dt:5.1f}s  seam {v.get('col')}/{v.get('nrm')}/{v.get('orm')}  {kb} KB{flag}", flush=True)
