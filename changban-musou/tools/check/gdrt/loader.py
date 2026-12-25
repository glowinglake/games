"""gdrt.loader: `load()` / `preload()` for the simulator.

`obj.loader.script_loader(path) -> python class` (installed by gdsim) resolves `.gd` files. Everything else is read from the
project folder (`config.res_root`) and turned into a stub resource:
  .gdshader .gdshaderinc -> Shader (code)         .tscn -> PackedScene (instantiate() builds the node tree)
  .png .jpg .webp .svg .exr .hdr -> CompressedTexture2D (size read from the header when known)
  .wav -> AudioStreamWAV (header parsed)          .ogg .mp3 -> AudioStreamOggVorbis / AudioStreamMP3 (length unknown = 1.0)
  .json -> JSON resource with `data`              .tres/.res -> best effort: Resource of the declared type with `[resource]` properties
Missing files raise `GDError("Cannot open file 'res://x'.")` in strict mode (default) or return null and record the error.
"""
import os
import struct

from . import config
from .errors import GDError
from . import obj as _obj
from . import engine as E
from .engine import cls, API

cache = {}


def _fs(path):
    p = str(path)
    if p.startswith("res://"):
        return os.path.join(config.res_root, p[6:])
    if p.startswith("user://"):
        from . import misc
        root = config.user_root or "/tmp/gdrt_user"
        return os.path.join(root, p[7:])
    return p


def _fail(path, why=None):
    msg = why or ("Cannot open file '%s'." % path)
    _obj.loader.errors.append(msg)
    if config.strict:
        raise GDError(msg)
    E.warnings.append(msg)
    return None


def load(path, type_hint=""):
    p = str(path)
    if p in cache:
        return cache[p]
    fs = _fs(p)
    ext = os.path.splitext(p)[1].lower()
    if ext == ".gd":
        sl = _obj.loader.script_loader
        if sl is None:
            return _fail(p, "No script loader installed: cannot load '%s' (gdsim installs one)." % p)
        r = sl(p)
        if r is not None:
            cache[p] = r
        return r
    if not os.path.exists(fs):
        return _fail(p)
    res = _make(p, fs, ext)
    if res is not None:
        try:
            res.__dict__["resource_path"] = p
        except Exception:
            pass
        cache[p] = res
    return res


def _read_text(fs):
    with open(fs, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def _make(p, fs, ext):
    if ext in (".gdshader", ".gdshaderinc"):
        sh = cls("Shader")()
        sh.__dict__["code"] = _read_text(fs)
        return sh
    if ext in (".tscn", ".scn"):
        ps = cls("PackedScene")()
        ps.__dict__["_text"] = _read_text(fs)
        return ps
    if ext in (".png", ".jpg", ".jpeg", ".webp", ".svg", ".exr", ".hdr", ".bmp", ".tga"):
        t = cls("CompressedTexture2D")()
        w, h = _image_size(fs, ext)
        t.__dict__["_tw"], t.__dict__["_th"] = w, h
        return t
    if ext == ".wav":
        return _make_wav(fs)
    if ext == ".ogg":
        s = cls("AudioStreamOggVorbis")()
        s.__dict__["_len"] = 1.0
        return s
    if ext == ".mp3":
        return cls("AudioStreamMP3")()
    if ext == ".json":
        from . import misc
        j = misc.JSON()
        j.parse(_read_text(fs))
        return j
    if ext in (".tres", ".res"):
        return _make_tres(fs)
    if ext in (".ttf", ".otf", ".woff", ".woff2"):
        return cls("FontFile")()
    if ext in (".obj", ".gltf", ".glb"):
        return cls("ArrayMesh")()
    return _fail(p, "Failed loading resource: %s (no importer for '%s' in the simulator)." % (p, ext))


def load_image(path):
    """Image.load_from_file: returns an Image of the right size filled with mid grey (the pixels are not decoded) for png/jpg,
    or None (with an error) when the file is missing."""
    from . import engine_res
    fs = _fs(path)
    if not os.path.exists(fs):
        return _fail(str(path), "Cannot open file '%s'." % path)
    ext = os.path.splitext(fs)[1].lower()
    w, h = _image_size(fs, ext)
    im = engine_res.Image.create(max(w, 1), max(h, 1), False, 5)
    try:
        # Decoding a PNG is pure Python (seconds for a 2k texture). Large images keep mid grey pixels unless GDRT_DECODE_PNG=1
        # (the project's big PNGs are albedo/normal textures that no script reads back).
        if ext == ".png" and (w * h <= 256 * 256 or os.environ.get("GDRT_DECODE_PNG") == "1"):
            _decode_png(fs, im)
    except Exception:
        pass
    return im


def _image_size(fs, ext):
    try:
        with open(fs, "rb") as fh:
            head = fh.read(64)
            if ext == ".png" and head[:8] == b"\x89PNG\r\n\x1a\n":
                w, h = struct.unpack(">II", head[16:24])
                return w, h
            if ext in (".jpg", ".jpeg"):
                fh.seek(2)
                while True:
                    b = fh.read(1)
                    if not b:
                        break
                    if b != b"\xff":
                        continue
                    m = fh.read(1)
                    if m in (b"\xc0", b"\xc1", b"\xc2"):
                        fh.read(3)
                        h, w = struct.unpack(">HH", fh.read(4))
                        return w, h
                    ln = struct.unpack(">H", fh.read(2))[0]
                    fh.seek(ln - 2, 1)
            if ext == ".webp" and head[:4] == b"RIFF":
                pass
    except Exception:
        pass
    return 1024, 1024


def _decode_png(fs, im):
    import zlib
    np = __import__("numpy")
    with open(fs, "rb") as fh:
        data = fh.read()
    pos = 8
    chunks = []
    ihdr = None
    while pos < len(data):
        ln, typ = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", body)
        elif typ == b"IDAT":
            chunks.append(body)
        elif typ == b"IEND":
            break
    w, h, depth, ctype, _, _, interlace = ihdr
    if depth != 8 or interlace or ctype not in (0, 2, 4, 6):
        return
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(b"".join(chunks))
    stride = w * ch
    out = np.zeros((h, stride), dtype=np.uint8)
    prev = np.zeros(stride, dtype=np.int32)
    p = 0
    for y in range(h):
        f = raw[p]
        line = np.frombuffer(raw[p + 1:p + 1 + stride], dtype=np.uint8).astype(np.int32)
        p += 1 + stride
        if f == 0:
            cur = line
        elif f == 1:
            cur = line.copy()
            for i in range(ch, stride):
                cur[i] = (cur[i] + cur[i - ch]) & 255
        elif f == 2:
            cur = (line + prev) & 255
        elif f == 3:
            cur = line.copy()
            for i in range(stride):
                left = cur[i - ch] if i >= ch else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 255
        else:
            cur = line.copy()
            for i in range(stride):
                a = cur[i - ch] if i >= ch else 0
                b = prev[i]
                c = prev[i - ch] if i >= ch else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[i] = (cur[i] + pr) & 255
        out[y] = cur
        prev = cur
    arr = out.reshape(h, w, ch).astype(np.float32) / 255.0
    px = im.__dict__["_px"]
    if ch == 1:
        px[..., 0] = px[..., 1] = px[..., 2] = arr[..., 0]
    elif ch == 2:
        px[..., 0] = px[..., 1] = px[..., 2] = arr[..., 0]
        px[..., 3] = arr[..., 1]
    else:
        px[..., :ch] = arr


def _make_wav(fs):
    s = cls("AudioStreamWAV")()
    with open(fs, "rb") as fh:
        b = fh.read()
    d = s.__dict__
    try:
        if b[:4] == b"RIFF" and b[8:12] == b"WAVE":
            pos = 12
            while pos + 8 <= len(b):
                cid = b[pos:pos + 4]
                ln = struct.unpack("<I", b[pos + 4:pos + 8])[0]
                body = b[pos + 8:pos + 8 + ln]
                if cid == b"fmt ":
                    fmt, chn, rate, _, _, bits = struct.unpack("<HHIIHH", body[:16])
                    d["mix_rate"] = rate
                    d["stereo"] = chn == 2
                    d["format"] = 0 if bits == 8 else 1
                elif cid == b"data":
                    from .containers import PackedByteArray
                    d["data"] = PackedByteArray(body)
                pos += 8 + ln + (ln & 1)
    except Exception:
        pass
    return s


def _make_tres(fs):
    with open(fs, "rb") as fh:
        head = fh.read(4)
    if head in (b"RSRC", b"RSCC"):
        # binary resource (the simulator does not decode it): the class is read from an uncompressed header, else
        # treated as a mesh (every binary .res of this project is a baked mesh); the mesh has no surfaces.
        tname = "ArrayMesh"
        if head == b"RSRC":
            try:
                with open(fs, "rb") as fh:
                    data = fh.read(64)
                ln = struct.unpack_from("<I", data, 24)[0]
                tname = data[28:28 + ln - 1].decode("ascii", "replace")
            except Exception:
                tname = "ArrayMesh"
        try:
            return cls(tname)()
        except GDError:
            return cls("Resource")()
    text = _read_text(fs)
    import re
    m = re.search(r'\[gd_resource\s+type="(\w+)"', text)
    tname = m.group(1) if m else "Resource"
    try:
        r = cls(tname)()
    except GDError:
        r = cls("Resource")()
    sec = text.split("[resource]", 1)
    if len(sec) == 2:
        from . import core
        for line in sec[1].split("\n"):
            if "=" in line:
                k, v = line.split("=", 1)
                try:
                    setattr(r, k.strip(), core.str_to_var(v.strip()))
                except Exception:
                    pass
    return r


def instantiate_tscn(text, path=""):
    """Build a node tree from the text of a .tscn (types, names, parents, simple properties, scripts)."""
    import re
    from . import core
    ext = {}
    for m in re.finditer(r'\[ext_resource\s+([^\]]*)\]', text):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        if "id" in attrs:
            ext[attrs["id"]] = attrs
    nodes = []
    cur = None
    for line in text.split("\n"):
        line = line.rstrip()
        if line.startswith("[node "):
            attrs = dict(re.findall(r'(\w+)="([^"]*)"', line))
            cur = {"attrs": attrs, "props": {}}
            nodes.append(cur)
        elif line.startswith("["):
            cur = None
        elif cur is not None and "=" in line:
            k, v = line.split("=", 1)
            cur["props"][k.strip()] = v.strip()
    root = None
    by_path = {}
    for n in nodes:
        a = n["attrs"]
        tname = a.get("type", "Node")
        script = None
        sv = n["props"].get("script", "")
        mm = re.match(r'ExtResource\("([^"]+)"\)', sv)
        if mm and mm.group(1) in ext:
            script = ext[mm.group(1)].get("path")
        if script:
            c = load(script)
            node = c()
        else:
            node = cls(tname)()
        node.name = a.get("name", tname)
        for k, v in n["props"].items():
            if k == "script":
                continue
            try:
                val = core.str_to_var(v)
                if isinstance(val, int) and not isinstance(val, bool):
                    pass
                setattr(node, k, val)
            except Exception:
                pass
        parent = a.get("parent")
        if parent is None:
            root = node
            by_path["."] = node
        else:
            par = by_path.get(parent)
            if par is None:
                par = root
            par.add_child(node)
            if root is not None:
                node.owner = root
            by_path[("" if parent == "." else parent + "/") + a.get("name", tname)] = node
    return root
