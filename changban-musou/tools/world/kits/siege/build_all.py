"""Builds the siege kit files and previews.
  tools/slot.sh blender --background --factory-startup --python tools/world/kits/siege/build_all.py -- [kit ...] [--nopreview] [--noexport]
Kits: props warship warship_small boat boat_bridge pier engines camp (see KITS below). No argument builds all."""
import sys, os, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common
from common import Kit, reset, xf
import props


GROUPS = [("a", ["barrel", "crate", "sack", "stump", "log"]), ("b", ["brazier", "lantern_post", "arrow", "helmet", "bow"]),
          ("c", ["spear", "spear_broken", "dao", "ji", "shield", "shield_tall"]), ("d", ["armor_heap"]), ("e", ["banner_pole"])]


def run_props(layout, group=None):
    name = "sg_props" if group is None else "sg_props_" + group[0]
    k = Kit(name, ref=None)
    k.layout = layout
    for nm, fn in props.PROP_ITEMS:
        if group is not None and nm not in group[1]:
            continue
        it = props.Items(k, nm)
        k.push(k.item_slot(2.3))
        fn(it)
        k.pop()
    if layout:
        k.ref = (k.cursor + 0.6, 0, 0.0)
        k.tight = True
        k.views = [("a", 22, 14), ("b", 0, 6), ("c", 165, 32)]
    return k


PREVIEWS = {"props": [(lambda g=g: run_props(True, g)) for g in GROUPS]}


PREVIEW_ONLY = {"camp_layout"}   # composed from the builders for LOOKING at a camp layout; never exported
KITS = {"props": run_props}
for mod in ("ships", "engines", "camp", "decks"):
    try:
        m = __import__(mod)
        KITS.update(m.KITS)
        PREVIEWS.update(getattr(m, "PREVIEWS", {}))
    except ImportError as e:
        if mod not in str(e):
            raise


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    flags = [a for a in argv if a.startswith("--")]
    names = [a for a in argv if not a.startswith("--")] or [n for n in KITS if n not in PREVIEW_ONLY]
    for n in names:
        fn = KITS[n]
        t0 = time.time()
        reset()
        try:
            kit = fn(False)
            info = kit.finish(preview=False, export=("--noexport" not in flags and n not in PREVIEW_ONLY))
            print("BUILT", info, "%.1fs" % (time.time() - t0))
            if "--nopreview" not in flags:
                import preview
                makers = [lambda: fn(True)]
                if n in PREVIEWS:
                    makers = PREVIEWS[n]
                for mk in makers:
                    reset()
                    preview._mats.clear()
                    mk().finish(preview=True, export=False)
        except Exception:
            traceback.print_exc()
            print("FAILED", n)


main()
