"""Real macOS fonts for the preview: face lookup by SystemFont name, exact cmap / metrics from the sfnt tables
(no fontTools needed), per glyph fallback to CJK fonts, and Pillow fonts for rendering."""
import json
import mmap
import os
import struct

import numpy as np
from PIL import ImageFont

FONT_DIRS = ["/System/Library/Fonts", "/System/Library/Fonts/Supplemental", "/Library/Fonts",
             os.path.expanduser("~/Library/Fonts")]
CACHE = "/tmp/ui_preview/fontindex.json"
BOLD_STYLES = ("bold", "w6", "semibold", "demi bold", "heavy", "black", "extrabold")
REGULAR_STYLES = ("regular", "roman", "book", "w3", "normal", "medium", "text")


def _u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def _i16(d, o):
    return struct.unpack_from(">h", d, o)[0]


def _u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


class Face:
    """One font face (file + index): glyph coverage, advances and vertical metrics straight from the sfnt tables."""

    def __init__(self, path, index):
        self.path, self.index = path, index
        with open(path, "rb") as f:
            self.d = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        d = self.d
        off = 0
        if d[0:4] == b"ttcf":
            off = _u32(d, 12 + 4 * index)
        n = _u16(d, off + 4)
        self.tables = {}
        for t in range(n):
            rec = off + 12 + 16 * t
            self.tables[bytes(d[rec:rec + 4])] = (_u32(d, rec + 8), _u32(d, rec + 12))
        head = self.tables[b"head"][0]
        self.upem = _u16(d, head + 18) or 1000
        hhea = self.tables[b"hhea"][0]
        self.asc, self.desc, self.gap = _i16(d, hhea + 4), _i16(d, hhea + 6), _i16(d, hhea + 8)
        self.nhm = _u16(d, hhea + 34)
        if self.asc == 0 and self.desc == 0 and b"OS/2" in self.tables:
            os2 = self.tables[b"OS/2"][0]
            self.asc, self.desc, self.gap = _i16(d, os2 + 68), _i16(d, os2 + 70), _i16(d, os2 + 72)
        self.hmtx = self.tables[b"hmtx"][0]
        self._cmap()
        self._pil = {}
        self._adv = {}
        self._has = {}

    def _cmap(self):
        d = self.d
        self.fmt = 0
        if b"cmap" not in self.tables:
            return
        base = self.tables[b"cmap"][0]
        n = _u16(d, base + 2)
        best = None
        for i in range(n):
            p, e, o = _u16(d, base + 4 + 8 * i), _u16(d, base + 6 + 8 * i), _u32(d, base + 8 + 8 * i)
            fmt = _u16(d, base + o)
            rank = {(3, 10): 0, (0, 4): 1, (0, 6): 1, (3, 1): 2, (0, 3): 3, (0, 2): 4, (0, 1): 5, (0, 0): 5}.get((p, e), 9)
            if fmt in (4, 12) and (best is None or rank < best[0]):
                best = (rank, base + o, fmt)
        if best is None:
            return
        _, off, self.fmt = best
        if self.fmt == 12:
            ng = _u32(d, off + 12)
            arr = np.frombuffer(d, dtype=">u4", count=ng * 3, offset=off + 16).reshape(-1, 3)
            self.g_start, self.g_end, self.g_gid = arr[:, 0], arr[:, 1], arr[:, 2]
        else:
            segx2 = _u16(d, off + 6)
            sc = segx2 // 2
            self.sc = sc
            self.end = np.frombuffer(d, dtype=">u2", count=sc, offset=off + 14)
            self.start = np.frombuffer(d, dtype=">u2", count=sc, offset=off + 16 + segx2)
            self.delta = np.frombuffer(d, dtype=">u2", count=sc, offset=off + 16 + 2 * segx2)
            self.ro_off = off + 16 + 3 * segx2
            self.ro = np.frombuffer(d, dtype=">u2", count=sc, offset=self.ro_off)

    def gid(self, cp):
        if self.fmt == 12:
            i = int(np.searchsorted(self.g_end, cp, side="left"))
            if i >= len(self.g_end) or cp < self.g_start[i]:
                return 0
            return int(self.g_gid[i]) + cp - int(self.g_start[i])
        if self.fmt == 4:
            if cp > 0xFFFF:
                return 0
            i = int(np.searchsorted(self.end, cp, side="left"))
            if i >= self.sc or cp < self.start[i]:
                return 0
            ro = int(self.ro[i])
            if ro == 0:
                return (cp + int(self.delta[i])) & 0xFFFF
            pos = self.ro_off + 2 * i + ro + 2 * (cp - int(self.start[i]))
            g = _u16(self.d, pos)
            return (g + int(self.delta[i])) & 0xFFFF if g else 0
        return 1 if cp < 0x2E80 else 0

    def has(self, cp):
        h = self._has.get(cp)
        if h is None:
            h = self._has[cp] = self.gid(cp) != 0
        return h

    def advance(self, cp, size):
        u = self._adv.get(cp)
        if u is None:
            i = min(self.gid(cp), self.nhm - 1)
            u = self._adv[cp] = _u16(self.d, self.hmtx + 4 * i)
        return u * size / self.upem

    def ascent(self, size):
        return self.asc * size / self.upem

    def descent(self, size):
        return -self.desc * size / self.upem

    def pil(self, px):
        k = round(px * 4) / 4.0
        f = self._pil.get(k)
        if f is None:
            f = ImageFont.truetype(self.path, k, index=self.index, layout_engine=ImageFont.Layout.BASIC)
            self._pil[k] = f
        return f


# ------------------------------------------------------------------ index of installed fonts

_index = None
_faces = {}


def _build_index():
    rows = []
    for dd in FONT_DIRS:
        if not os.path.isdir(dd):
            continue
        for fn in sorted(os.listdir(dd)):
            if not fn.lower().endswith((".ttf", ".otf", ".ttc")):
                continue
            p = os.path.join(dd, fn)
            i = 0
            while True:
                try:
                    nm = ImageFont.truetype(p, 10, index=i).getname()
                except Exception:
                    break
                rows.append([nm[0], nm[1], p, i])
                i += 1
                if not fn.lower().endswith(".ttc"):
                    break
    return rows


def font_index():
    global _index
    if _index is not None:
        return _index
    key = [[d, os.path.getmtime(d) if os.path.isdir(d) else 0] for d in FONT_DIRS]
    try:
        with open(CACHE) as f:
            c = json.load(f)
        if c.get("key") == key:
            _index = c["rows"]
            return _index
    except Exception:
        pass
    _index = _build_index()
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w") as f:
            json.dump({"key": key, "rows": _index}, f)
    except Exception:
        pass
    return _index


def find_face(name, weight):
    """Face (path, index) of installed font family `name` for a weight, or None."""
    n = name.strip().lower()
    cands = [r for r in font_index() if r[0].lower() == n and not r[0].startswith(".")]
    if not cands:
        return None
    want_bold = weight >= 600

    def score(r):
        st = r[1].lower()
        ital = 1 if ("italic" in st or "oblique" in st) else 0
        if want_bold:
            pri = 0 if st == "bold" else (1 if any(s == st for s in BOLD_STYLES) else (2 if any(s in st for s in BOLD_STYLES) else 3))
        else:
            pri = 0 if st == "regular" else (1 if st in REGULAR_STYLES else (2 if st in ("w3", "text") else 3))
        return (ital, pri)

    r = min(cands, key=score)
    return r[2], r[3]


def face(path, index):
    k = (path, index)
    f = _faces.get(k)
    if f is None:
        f = Face(path, index)
        _faces[k] = f
    return f


FALLBACK_NAMES = ["Songti SC", "Hiragino Sans GB", "Arial Unicode MS", "Apple Symbols", "Helvetica Neue"]
DEFAULT_NAMES = ["Helvetica Neue", "Arial"]


class Chain:
    """The face a SystemFont resolves to, plus the system fallback faces."""

    def __init__(self, names, weight, allow_fallback=True):
        self.names = list(names)
        self.weight = weight
        self.primary = None
        self.primary_name = ""
        for nm in self.names:
            r = find_face(nm, weight)
            if r:
                self.primary, self.primary_name = face(*r), nm
                break
        if self.primary is None:
            for nm in DEFAULT_NAMES:
                r = find_face(nm, weight)
                if r:
                    self.primary, self.primary_name = face(*r), nm
                    break
        self.fallbacks = []
        if allow_fallback:
            for nm in FALLBACK_NAMES:
                r = find_face(nm, weight)
                if r:
                    fc = face(*r)
                    if fc is not self.primary:
                        self.fallbacks.append(fc)
        self._cache = {}

    def face_for(self, cp):
        f = self._cache.get(cp)
        if f is None:
            f = self.primary
            if not f.has(cp):
                for fb in self.fallbacks:
                    if fb.has(cp):
                        f = fb
                        break
            self._cache[cp] = f
        return f

    def has_char(self, cp):
        return self.primary.has(cp) or any(f.has(cp) for f in self.fallbacks)

    def width(self, text, size):
        w = 0.0
        for ch in text:
            if ch == "\n":
                continue
            w += self.face_for(ord(ch)).advance(ord(ch), size)
        return w

    def ascent(self, size):
        return self.primary.ascent(size)

    def descent(self, size):
        return self.primary.descent(size)

    def height(self, size):
        return self.ascent(size) + self.descent(size)


_chains = {}


def chain_for(names, weight, allow_fallback=True):
    k = (tuple(names), int(weight), bool(allow_fallback))
    c = _chains.get(k)
    if c is None:
        c = Chain(names, weight, allow_fallback)
        _chains[k] = c
    return c
