"""Soldier factory entry: crowd soldiers (5 armies x 4 types) from the hero factory.  Docs: docs/factory/SOLDIERS.md

  tools/slot.sh blender --background --factory-startup --python tools/blend/soldier_factory.py -- <army|all> <spear|sword|archer|captain|all> [options]

  army: wei shu wu yellow other        options: --variant a|b|ab (default ab: two faces per type)   --out DIR (default next/game/assets/soldiers)
                                                --lods 012 (default)   --fast (few AO samples)
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factory import slots                      # noqa: E402
slots.load_all()
from factory import soldiers as S              # noqa: E402

A = sys.argv[sys.argv.index("--") + 1:]
opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
armies = S.ARMIES if A[0] == "all" else [A[0]]
kinds = S.KINDS if A[1] == "all" else [A[1]]
variants = list(opt("--variant", "ab")); lods = tuple(int(x) for x in opt("--lods", "012"))
for a in armies:
    for k in kinds:
        for v in variants:
            S.run(a, k, v, out_dir=opt("--out", S.OUT), lods=lods, fast="--fast" in A)
