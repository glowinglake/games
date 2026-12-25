"""Writes docs/HERO_FACTORY.md from docs/factory/HERO_FACTORY_intro.md, the style registry and docs/factory/slots/*.md.
   tools/slot.sh blender --background --factory-startup --python tools/blend/gen_docs.py"""
import os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from factory import slots, core
slots.load_all()
R = core.ROOT; out = [open(f"{R}/docs/factory/HERO_FACTORY_intro.md").read(), "\n# Slots and styles\nOrder of building: " + ", ".join(slots.ORDER) + ".\n"]
for slot in slots.ORDER:
    reg = slots.REG.get(slot)
    if not reg: continue
    out.append(f"\n## {slot}\n")
    img = f"docs/factory/img/slot_{slot}.jpg"
    if os.path.exists(f"{R}/{img}"): out.append(f"Picture sheet: `{img}`\n")
    for extra in sorted(glob.glob(f"{R}/docs/factory/img/slot_{slot}_*.jpg")): out.append(f"Picture sheet: `docs/factory/img/{os.path.basename(extra)}`\n")
    note = f"{R}/docs/factory/slots/{slot}.md"
    if os.path.exists(note): out.append(open(note).read() + "\n")
    out.append("| style | what | options |\n|---|---|---|")
    dflt = reg.get("_default")
    for st, v in reg.items():
        if st == "_default": continue
        fn, doc, opts = v
        al = [a for a, v in slots.ALIAS.get(slot, {}).items() if v["style"] == st]
        o = "<br>".join(f"`{k}`: {v}" for k, v in opts.items())
        out.append(f"| `{st}`{' (default)' if st == dflt else ''}{'<br>also: ' + ', '.join(f'`{a}`' for a in al) if al else ''} | {doc} | {o} |")
    ex = f"{R}/docs/factory/examples/{slot}.md"
    if os.path.exists(ex): out.append("\n" + open(ex).read())
open(f"{R}/docs/HERO_FACTORY.md", "w").write("\n".join(out) + "\n")
print("wrote docs/HERO_FACTORY.md", sum(len(r) - int("_default" in r) for r in slots.REG.values()), "styles")
