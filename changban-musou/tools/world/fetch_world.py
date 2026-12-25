"""Polite downloader for CC0 world assets (Poly Haven, ambientCG). No account needed. Never executes anything it downloads.
Every asset goes into its own NEW folder below assets-src/world_dl/.   Run with python3 -I.
  fetch_world.py hdri  <res: 1k|2k> <id> [<id> ...]      -> assets-src/world_dl/hdri_<res>/<id>/<id>_<res>.hdr
  fetch_world.py ph    <res: 1k|2k> <id> [<id> ...]      -> assets-src/world_dl/ph_tex/<id>/<id>_<Map>.jpg (2k) or ph_tex_1k/ (1k)   (Diffuse, nor_gl, arm, Displacement)
  fetch_world.py acg   <res: 1K|2K> <AssetId> [...]      -> assets-src/world_dl/acg/<AssetId>/...            (zip, extracted with path checks)
At most 6 connections at a time."""
import io, json, os, sys, zipfile, urllib.request as U
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets-src", "world_dl")
ROOT = os.path.realpath(ROOT)
H = {"User-Agent": "asset-fetch/1.0"}


def get(u):
    return U.urlopen(U.Request(u, headers=H), timeout=120).read()


def save(u, p):
    if os.path.exists(p):
        return p
    os.makedirs(os.path.dirname(p), exist_ok=True)
    d = get(u)
    open(p + ".part", "wb").write(d)
    os.replace(p + ".part", p)
    return p


def ph_files(a):
    return json.loads(get("https://api.polyhaven.com/files/" + a))


def job_hdri(res, a):
    f = ph_files(a)["hdri"][res]["hdr"]
    return save(f["url"], f"{ROOT}/hdri_{res}/{a}/{a}_{res}.hdr")


def job_ph(res, a):
    f = ph_files(a)
    out = []
    folder = "ph_tex" if res == "2k" else f"ph_tex_{res}"   # 2k -> ph_tex (ground layers), other sizes get their own folder
    for k in ("Diffuse", "nor_gl", "arm", "Displacement"):
        if k in f:
            out.append(save(f[k][res]["jpg"]["url"], f"{ROOT}/{folder}/{a}/{a}_{k}.jpg"))
        else:
            print("no map", a, k)
    return out


def job_acg(res, a):
    base = f"{ROOT}/acg/{a}"
    if os.path.isdir(base) and os.listdir(base):
        return base
    d = get(f"https://ambientcg.com/get?file={a}_{res}-JPG.zip")
    os.makedirs(base, exist_ok=True)
    z = zipfile.ZipFile(io.BytesIO(d))
    for n in z.namelist():
        if n.endswith("/"):
            continue
        p = os.path.realpath(os.path.join(base, n))
        assert p.startswith(os.path.realpath(base) + os.sep), n
        ext = n.lower().rsplit(".", 1)[-1]
        if ext not in ("jpg", "png", "txt"):   # keep images only; skip .blend .usdc .mtlx .tres
            continue
        open(p, "wb").write(z.read(n))
    return base


if __name__ == "__main__":
    kind, res, ids = sys.argv[1], sys.argv[2], sys.argv[3:]
    fn = {"hdri": job_hdri, "ph": job_ph, "acg": job_acg}[kind]
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(lambda a: fn(res, a), ids):
            print("ok", r)
