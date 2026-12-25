"""Weapon type registry.  Each entry builds one weapon into a Ctx (see core.py).  Types are imported lazily."""


def registry():
    from . import sword
    R = {k: (lambda c, k=k: sword.build(c, k)) for k in ("jian", "dao", "dagger", "sickle")}
    import os
    names = ["pole", "blunt", "ranged", "fans", "misc"]
    # hero modules: any hero_<id>.py next to this file with a TYPES dict is picked up (one file per hero author, no shared edits)
    names += sorted(f[:-3] for f in os.listdir(os.path.dirname(__file__)) if f.startswith("hero_") and f.endswith(".py"))
    for name in names:
        try:
            mod = __import__(f"{__name__}.{name}", fromlist=["TYPES"])
        except ModuleNotFoundError:
            continue
        R.update(mod.TYPES)
    return R
