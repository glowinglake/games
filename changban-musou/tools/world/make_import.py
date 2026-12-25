"""Writes the missing .import file for png / jpg / hdr textures, in the format Godot 4.8 writes for VRAM compressed textures,
so that the game imports them by itself on the next start. Nobody runs Godot for this. python3 -I only.

  make_import.py <dir> [--match GLOB ...] [--dry]
    <dir>        folder below next/game (searched recursively)
    --match GLOB only files whose name matches (e.g. 'ground_*_[an].png'); can be given more than once
    --dry        print what would be written

Settings (same as the existing world textures): importer=texture, type=CompressedTexture2D, compress/mode=2 (VRAM), mipmaps on,
detect_3d/compress_to=0, hdr_compression=1.  compress/normal_map=1 only for pure normal maps: *_n.jpg and *nor_gl*.
Packed normal+rough+AO files (*_n.png) are NOT normal maps for the importer (normal_map=0).
Existing .import files are never touched. The uid is new and unique in next/game. path= and dest_files= use
res://.godot/imported/<file>-<md5 of the res:// source path>.<s3tc|bptc>.ctex  (Godot makes the ctex on first import).
Only run it over images that the game loads with load()/preload(); never over files read by Image.load / FileAccess."""
import fnmatch, hashlib, os, random, re, sys

ALPHA = "abcdefghijklmnopqrstuvwxy012345678"   # a-y + 0-8 (Godot's uid alphabet; subset of a-z0-9)


def project_root(p):
    p = os.path.realpath(p)
    while p != "/":
        if os.path.exists(os.path.join(p, "project.godot")):
            return p
        p = os.path.dirname(p)
    raise SystemExit("project.godot not found above " + p)


def used_uids(root):
    s = set()
    for d, _, fs in os.walk(root):
        if ".godot" in d.split(os.sep):
            continue
        for f in fs:
            if f.endswith((".import", ".tscn", ".tres", ".uid", ".res", ".gd", ".godot", ".remap", ".cfg")):
                try:
                    s.update(re.findall(r"uid://([a-z0-9]{8,16})", open(os.path.join(d, f), errors="ignore").read()))
                except OSError:
                    pass
    return s


def new_uid(used, rnd):
    # Godot keeps ids in 63 bits: 13 digits in base 34 only fit when the first digit is a, b, c or d (as in all ids Godot wrote itself)
    while True:
        u = rnd.choice("abc") + "".join(rnd.choice(ALPHA) for _ in range(12))
        if u not in used:
            used.add(u)
            return "uid://" + u


TEMPLATE = """[remap]

importer="texture"
type="CompressedTexture2D"
uid="{uid}"
path.{fmt}="{dest}"
metadata={{
"imported_formats": ["s3tc_bptc"],
"vram_texture": true
}}

[deps]

source_file="{res}"
dest_files=["{dest}"]

[params]

compress/mode=2
compress/high_quality=false
compress/high_quality_mode=0
compress/lossy_quality=0.7
compress/uastc_level=0
compress/rdo_quality_loss=0.0
compress/hdr_compression=1
compress/normal_map={nm}
compress/channel_pack=0
mipmaps/generate=true
mipmaps/limit=-1
mipmaps/preserve_alpha_test_coverage=false
mipmaps/alpha_test_threshold=0.5
roughness/mode=0
roughness/src_normal=""
process/channel_remap/red=0
process/channel_remap/green=1
process/channel_remap/blue=2
process/channel_remap/alpha=3
process/fix_alpha_border=true
process/premult_alpha=false
process/normal_map_invert_y=false
process/hdr_as_srgb=false
process/hdr_clamp_exposure=false
process/size_limit=0
detect_3d/compress_to=0
"""


def make(root, path, uid):
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    res = "res://" + rel
    name = os.path.basename(path)
    md5 = hashlib.md5(res.encode()).hexdigest()
    fmt = "bptc" if name.lower().endswith(".hdr") else "s3tc"
    dest = f"res://.godot/imported/{name}-{md5}.{fmt}.ctex"
    low = name.lower()
    nm = 1 if (low.endswith("_n.jpg") or "nor_gl" in low) else 0
    return TEMPLATE.format(uid=uid, fmt=fmt, dest=dest, res=res, nm=nm)


if __name__ == "__main__":
    args = sys.argv[1:]
    dry = "--dry" in args
    matches = []
    if "--match" in args:
        i = 0
        while i < len(args):
            if args[i] == "--match":
                matches.append(args[i + 1]); i += 2
            else:
                i += 1
    target = [a for a in args if not a.startswith("--") and a not in matches][0]
    root = project_root(target)
    used = used_uids(root)
    rnd = random.Random()
    n = 0
    for d, _, fs in sorted(os.walk(target)):
        for f in sorted(fs):
            if not f.lower().endswith((".png", ".jpg", ".hdr")):
                continue
            if matches and not any(fnmatch.fnmatch(f, m) for m in matches):
                continue
            p = os.path.join(d, f)
            if os.path.exists(p + ".import"):
                continue
            txt = make(root, p, new_uid(used, rnd))
            if dry:
                print("would write", p + ".import")
            else:
                open(p + ".import", "w").write(txt)
                print("wrote", p + ".import")
            n += 1
    print(n, "import files" + (" (dry)" if dry else ""))
