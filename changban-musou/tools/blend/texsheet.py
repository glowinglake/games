"""Preview sheets for the tiling texture sets: renders each registered set on a lit plane in Blender (tools/blend/texprev.py), then composes
labeled sheets of 12 into docs/factory/img/textures_<n>.jpg.

  python3 tools/blend/texsheet.py [--names a,b,c] [--group G] [--out docs/factory/img] [--prefix textures] [--size 512] [--jobs 3]
Run it with the system python3 (it starts Blender itself through tools/slot.sh, at most --jobs processes at once).
"""
import os, sys, json, subprocess, argparse, glob, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import texlib as T
import texgen2          # registers every generator module

ROOT = T.ROOT


def spec_for(e):
    """render spec for a registry entry, from its own preset values"""
    p = dict(e["preset"]); name = e["name"]
    tint = e["tint"]
    t = [float(x) for x in (T.rgb(tint) if isinstance(tint, str) else tint)]
    alpha = "none"
    if p.get("has_cord"): alpha = "cord"
    if p.get("cut", 0) > 0 or e.get("alpha_cut"): alpha = "cut"
    s = {"name": name, "col": f"char/tex/{name}_col.png", "nrm": f"char/tex/{name}_nrm.png", "orm": f"char/tex/{name}_orm.png",
         "tile": 2, "tint": t, "gray": p.get("gray", 0.0), "metal_mul": p.get("metal_mul", 1.0), "rough_mul": p.get("rough_mul", 1.0),
         "nrm_depth": p.get("nrm_depth", 1.0), "has_cord": p.get("has_cord", 0), "cord_tint": p.get("cord_tint", [0.9, 0.62, 0.15]), "cut": p.get("cut", 0.0), "alpha": alpha}
    if e["kind"] == "atlas": s["tile"] = 1
    return s


def render(names, outdir, size, jobs):
    specs = [spec_for(T.REG[n]) for n in names]
    os.makedirs(outdir, exist_ok=True)
    for f in glob.glob(os.path.join(outdir, "*.png")): os.remove(f)
    chunks = [specs[i::jobs] for i in range(jobs) if specs[i::jobs]]
    procs = []
    for k, ch in enumerate(chunks):
        jf = os.path.join(outdir, f"_spec{k}.json"); json.dump(ch, open(jf, "w"))
        cmd = [os.path.join(ROOT, "tools", "slot.sh"), "blender", "--background", "--factory-startup", "--python",
               os.path.join(ROOT, "tools", "blend", "texprev.py"), "--", jf, outdir, str(size)]
        procs.append(subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
    for p in procs:
        out = p.communicate()[0]
        if p.returncode != 0 or "Error" in out or "Traceback" in out: print(out[-1500:])


def compose(names, outdir, path, size, cols=4, per=12, title=""):
    try: font = ImageFont.load_default(size=int(size * 0.045))
    except Exception: font = ImageFont.load_default()
    sheets = []
    for s0 in range(0, len(names), per):
        part = names[s0:s0 + per]; rows = math.ceil(len(part) / cols); lab = int(size * 0.075); gap = 6
        W = cols * (size + gap) + gap; H = rows * (size + lab + gap) + gap
        sheet = Image.new("RGB", (W, H), (28, 28, 32)); d = ImageDraw.Draw(sheet)
        for k, nm in enumerate(part):
            x = gap + (k % cols) * (size + gap); y = gap + (k // cols) * (size + lab + gap)
            f = os.path.join(outdir, nm + ".png")
            if os.path.exists(f):
                im = Image.open(f).convert("RGBA")
                ii = np.indices((size, size)); chk = ((ii[0] // 24 + ii[1] // 24) % 2) * 14 + 70
                bgi = Image.fromarray(np.stack([chk] * 3, -1).astype(np.uint8)).convert("RGBA")
                sheet.paste(Image.alpha_composite(bgi, im.resize((size, size))).convert("RGB"), (x, y + lab))
            d.text((x + 3, y + 2), nm, fill=(235, 235, 235), font=font)
        n = len(sheets) + 1
        p = path.format(n=n) if "{n}" in path else path
        sheet.save(p, quality=88); sheets.append(p)
    return sheets


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--names", default=""); ap.add_argument("--group", default="")
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "factory", "img")); ap.add_argument("--prefix", default="textures")
    ap.add_argument("--size", type=int, default=512); ap.add_argument("--jobs", type=int, default=3); ap.add_argument("--per", type=int, default=12)
    ap.add_argument("--norender", action="store_true"); ap.add_argument("--start", type=int, default=1)
    a = ap.parse_args()
    names = [n for n in (a.names.split(",") if a.names else T.ordered_names()) if T.REG[n]["kind"] in ("set", "atlas") and (not a.group or T.REG[n]["group"] == a.group)]
    tmp = "/tmp/texprev_" + a.prefix + "_" + str(os.getpid())
    os.makedirs(a.out, exist_ok=True)
    if not a.norender: render(names, tmp, a.size, a.jobs)
    sheets = []
    for k, s0 in enumerate(range(0, len(names), a.per)):
        part = names[s0:s0 + a.per]
        sheets += compose(part, tmp, os.path.join(a.out, f"{a.prefix}_{a.start + k}.jpg"), a.size, per=a.per)
    print("\n".join(sheets))
