"""Builds next/game/assets/world/hdri/<theme>.hdr + <theme>.json from the Poly Haven 2k HDRIs (CC0) in assets-src/world_dl/hdri_2k.
Run:  python3 -I tools/world/pack_hdri.py            (all)   |   python3 -I tools/world/pack_hdri.py forest_fire canyon
Fetch first:  python3 -I tools/world/fetch_world.py hdri 2k <ids>
A recipe without "grade" copies the Poly Haven file byte for byte. A grade ("tint", "amount", "veil", "gain") re-writes the file:
  out = gain * ( img*(1-amount) + lum(img)*tint_n*amount + veil*median_sky*tint_n )     tint_n = tint / lum(tint)
It tints the sky toward a colour while keeping the cloud structure and the sun strength (smoke, dust, warm haze)."""
import json, os, shutil, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hdri_tools as H

ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SRC = f"{ROOT}/assets-src/world_dl/hdri_2k"
OUT = os.environ.get("HDRI_OUT") or f"{ROOT}/next/game/assets/world/hdri"   # HDRI_OUT=/tmp/x to try without touching the game

RECIPES = {  # theme: (Poly Haven id, grade or None)
    "fortress": ("citrus_orchard_puresky", {"tint": (1.0, 0.80, 0.55), "amount": 0.38, "veil": 0.06, "gain": 1.0}),
    "river_night": ("kloppenheim_02_puresky", None),
    "forest_fire": ("scythian_tombs_puresky", {"tint": (1.0, 0.36, 0.09), "amount": 0.88, "veil": 0.20, "gain": 0.90}),
    "mountain": ("kloofendal_38d_partly_cloudy_puresky", None),
    "snow": ("snow_field_2_puresky", None),
    "castle_town": ("kloofendal_48d_partly_cloudy_puresky", None),
    "marsh": ("overcast_soil_puresky", None),
    "canyon": ("qwantani_late_afternoon_puresky", {"tint": (1.0, 0.68, 0.34), "amount": 0.62, "veil": 0.26, "gain": 1.0}),
    "autumn_plateau": ("table_mountain_1_puresky", None),
    "plains": ("belfast_sunset_puresky", None),   # file already in place (renamed from belfast_sunset_puresky_2k.hdr): only the json is made
}


def grade(img, g):
    tint = np.array(g["tint"], np.float32)
    tint_n = tint / float(H.lum(tint))
    L = H.lum(img)[..., None]
    up = img[: img.shape[0] // 2]
    med = float(np.median(H.lum(up)))
    out = img * (1 - g["amount"]) + L * tint_n * g["amount"] + g["veil"] * med * tint_n
    return (out * g["gain"]).astype(np.float32)


def build(theme):
    pid, g = RECIPES[theme]
    src = f"{SRC}/{pid}/{pid}_2k.hdr"
    dst = f"{OUT}/{theme}.hdr"
    if theme == "plains":
        img = H.read_hdr(dst)
    elif g is None:
        shutil.copyfile(src, dst)
        img = H.read_hdr(dst)
    else:
        img = grade(H.read_hdr(src), g)
        H.write_hdr(dst, img)
        img = H.read_hdr(dst)   # analyse what is really in the file
    a = H.analyse(img)
    keys = ["sun_dir", "sun_color", "sun_irradiance", "ambient_color", "has_sun", "ambient_luminance", "sun_peak_radiance", "sun_elev_deg", "sun_azim_deg", "cone_half_angle_deg"]
    a = {k: a[k] for k in keys}
    a["source"] = pid
    json.dump(a, open(f"{OUT}/{theme}.json", "w"), indent=1)
    print(theme, pid, "graded" if g else "copy", os.path.getsize(dst) // 1024, "KB", "sun" if a["has_sun"] else "no sun", "el", a["sun_elev_deg"])


if __name__ == "__main__":
    for t in (sys.argv[1:] or list(RECIPES)):
        build(t)
