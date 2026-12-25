"""PIL / numpy renderer for recorded CanvasItem draw calls.

Float32 RGBA canvas at `ss` times supersampling, straight alpha blending like Godot's default canvas item mode
(rgb = src.rgb * a + dst.rgb * (1 - a), a = src.a + dst.a * (1 - a)), one scanline polygon rasterizer for everything
(pixel centers, top-left rule, so shared triangle edges are never blended twice), then a box filter down to the target size.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from . import fonts


def triangulate(pts):
    """Ear clipping. pts: list of (x, y). Returns a list of index triples (consistent orientation)."""
    n = len(pts)
    if n < 3:
        return []
    if n == 3:
        return [(0, 1, 2)]
    area = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        area += x0 * y1 - x1 * y0
    idx = list(range(n))
    if area < 0:
        idx.reverse()
    tris = []
    k = 0
    guard = 0
    while len(idx) > 3 and guard < 6 * n * n:
        guard += 1
        m = len(idx)
        k %= m
        found = False
        for step in range(m):
            kk = (k + step) % m
            i0, i1, i2 = idx[kk - 1], idx[kk], idx[(kk + 1) % m]
            ax, ay = pts[i0]
            bx, by = pts[i1]
            cx, cy = pts[i2]
            cr = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if cr <= 1e-12:
                continue
            ok = True
            for j in idx:
                if j == i0 or j == i1 or j == i2:
                    continue
                px, py = pts[j]
                if (px, py) in ((ax, ay), (bx, by), (cx, cy)):
                    continue
                d1 = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
                d2 = (cx - bx) * (py - by) - (cy - by) * (px - bx)
                d3 = (ax - cx) * (py - cy) - (ay - cy) * (px - cx)
                if d1 >= 0 and d2 >= 0 and d3 >= 0:
                    ok = False
                    break
            if ok:
                tris.append((i0, i1, i2))
                idx.pop(kk)
                k = kk
                found = True
                break
        if not found:
            # remove a degenerate (collinear) vertex, else fall back to a fan
            removed = False
            for kk in range(m):
                i0, i1, i2 = idx[kk - 1], idx[kk], idx[(kk + 1) % m]
                ax, ay = pts[i0]
                bx, by = pts[i1]
                cx, cy = pts[i2]
                if abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) <= 1e-9:
                    idx.pop(kk)
                    removed = True
                    break
            if not removed:
                for q in range(1, len(idx) - 1):
                    tris.append((idx[0], idx[q], idx[q + 1]))
                return tris
    if len(idx) == 3:
        tris.append((idx[0], idx[1], idx[2]))
    return tris


class Canvas:
    def __init__(self, w, h, scale=1.0, ss=2, bg=(0.07, 0.06, 0.06, 1.0)):
        self.vw, self.vh = float(w), float(h)
        self.fw = max(1, int(round(w * scale)))
        self.fh = max(1, int(round(h * scale)))
        self.ss = max(1, int(ss))
        self.W, self.H = self.fw * self.ss, self.fh * self.ss
        self.kx, self.ky = self.W / self.vw, self.H / self.vh
        self.buf = np.empty((self.H, self.W, 4), np.float32)
        self.buf[:] = bg

    # ------------------------------------------------------------- transforms
    def mat(self, xf):
        a, b, c, d, e, f = xf
        return (a * self.kx, b * self.ky, c * self.kx, d * self.ky, e * self.kx, f * self.ky)

    @staticmethod
    def apply(M, pts):
        a, b, c, d, e, f = M
        p = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
        out = np.empty_like(p)
        out[:, 0] = a * p[:, 0] + c * p[:, 1] + e
        out[:, 1] = b * p[:, 0] + d * p[:, 1] + f
        return out

    # ------------------------------------------------------------- core rasterization
    def mask_poly(self, P):
        """Even-odd scanline coverage of polygon P (N x 2 pixel coords). Returns (y0, x0, bool mask) or None."""
        W, H = self.W, self.H
        ys, xs = P[:, 1], P[:, 0]
        ymin = max(0, int(math.ceil(ys.min() - 0.5)))
        ymax = min(H - 1, int(math.ceil(ys.max() - 0.5)) - 1)
        if ymax < ymin:
            return None
        xmin = max(0, int(math.floor(xs.min())))
        xmax = min(W, int(math.ceil(xs.max())) + 1)
        if xmax <= xmin:
            return None
        nr, nc = ymax - ymin + 1, xmax - xmin
        diff = np.zeros((nr, nc + 1), np.int16)
        n = len(P)
        for i in range(n):
            x0, y0 = P[i]
            x1, y1 = P[(i + 1) % n]
            if y0 == y1:
                continue
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            r0 = max(ymin, int(math.ceil(y0 - 0.5)))
            r1 = min(ymax, int(math.ceil(y1 - 0.5)) - 1)
            if r1 < r0:
                continue
            rows = np.arange(r0, r1 + 1)
            xc = x0 + (rows + 0.5 - y0) * ((x1 - x0) / (y1 - y0))
            col = np.clip(np.ceil(xc - 0.5) - xmin, 0, nc).astype(np.int64)
            diff[rows - ymin, col] += 1
        mask = (np.cumsum(diff[:, :nc], axis=1, dtype=np.int16) & 1).astype(bool)
        return ymin, xmin, mask

    def blend_mask(self, y0, x0, mask, rgba):
        h, w = mask.shape
        reg = self.buf[y0:y0 + h, x0:x0 + w]
        a = mask.astype(np.float32) * np.float32(rgba[3])
        self._mix(reg, a, np.asarray(rgba[:3], np.float32))

    @staticmethod
    def _mix(reg, a, rgb):
        ia = (1.0 - a)[..., None]
        reg[..., :3] = reg[..., :3] * ia + rgb * a[..., None]
        reg[..., 3] = a + reg[..., 3] * ia[..., 0]

    def blend_mask_rows(self, y0, x0, mask, rows_rgba):
        """Mask with a color that changes by row (rows_rgba: h x 4)."""
        h, w = mask.shape
        reg = self.buf[y0:y0 + h, x0:x0 + w]
        a = mask.astype(np.float32) * rows_rgba[:, 3:4]
        self._mix(reg, a, rows_rgba[:, None, :3])

    def blend_mask_cols(self, y0, x0, mask, cols_rgba):
        h, w = mask.shape
        reg = self.buf[y0:y0 + h, x0:x0 + w]
        a = mask.astype(np.float32) * cols_rgba[None, :, 3]
        self._mix(reg, a, cols_rgba[None, :, :3])

    def fill_rect_px(self, x0, y0, x1, y1, rgba):
        """Axis aligned fill, pixel centers inside [x0, x1) x [y0, y1)."""
        xa, xb = max(0, int(math.ceil(x0 - 0.5))), min(self.W, int(math.ceil(x1 - 0.5)))
        ya, yb = max(0, int(math.ceil(y0 - 0.5))), min(self.H, int(math.ceil(y1 - 0.5)))
        if xb <= xa or yb <= ya:
            return
        reg = self.buf[ya:yb, xa:xb]
        a = rgba[3]
        if a >= 1.0:
            reg[...] = (rgba[0], rgba[1], rgba[2], 1.0)
            return
        ia = 1.0 - a
        reg[..., :3] = reg[..., :3] * ia + np.asarray(rgba[:3], np.float32) * a
        reg[..., 3] = a + reg[..., 3] * ia

    def fill_poly(self, P, rgba):
        if rgba[3] <= 0.0 or len(P) < 3:
            return
        m = self.mask_poly(P)
        if m is not None:
            self.blend_mask(m[0], m[1], m[2], rgba)

    def fill_polys(self, polys, rgba):
        """Union of several polygons drawn with one blend (no double blending where they overlap)."""
        if rgba[3] <= 0.0 or not polys:
            return
        allp = np.concatenate(polys)
        ymin = max(0, int(math.ceil(allp[:, 1].min() - 0.5)))
        ymax = min(self.H, int(math.ceil(allp[:, 1].max() - 0.5)))
        xmin = max(0, int(math.floor(allp[:, 0].min())))
        xmax = min(self.W, int(math.ceil(allp[:, 0].max())) + 1)
        if ymax <= ymin or xmax <= xmin:
            return
        big = np.zeros((ymax - ymin, xmax - xmin), bool)
        for P in polys:
            m = self.mask_poly(P)
            if m is None:
                continue
            y0, x0, mk = m
            big[y0 - ymin:y0 - ymin + mk.shape[0], x0 - xmin:x0 - xmin + mk.shape[1]] |= mk
        self.blend_mask(ymin, xmin, big, rgba)

    def fill_gradient(self, P, cols):
        """Polygon with one color per vertex: triangulated, Gouraud shaded, straight RGBA interpolation."""
        n = len(P)
        cols = np.asarray(cols, np.float64)
        if n < 3:
            return
        if len(cols) == 1:
            return self.fill_poly(P, tuple(cols[0]))
        if self._fast_gradient(P, cols):
            return
        for (i, j, k) in triangulate([tuple(p) for p in P]):
            self._tri(P[[i, j, k]], cols[[i, j, k]])

    def _fast_gradient(self, P, cols):
        """Colors that depend only on y (or only on x): one mask, one color ramp."""
        if len(P) > 6:
            return False
        for axis in (1, 0):
            vals = np.round(P[:, axis], 6)
            levels = sorted(set(vals.tolist()))
            if len(levels) != 2:
                continue
            c0 = cols[vals == levels[0]]
            c1 = cols[vals == levels[1]]
            if not (np.allclose(c0, c0[0]) and np.allclose(c1, c1[0])):
                continue
            m = self.mask_poly(P)
            if m is None:
                return True
            y0, x0, mk = m
            lo, hi = levels
            if axis == 1:
                yc = (np.arange(mk.shape[0]) + y0 + 0.5)
                t = np.clip((yc - lo) / (hi - lo), 0.0, 1.0)[:, None]
                ramp = (c0[0][None, :] * (1 - t) + c1[0][None, :] * t).astype(np.float32)
                self.blend_mask_rows(y0, x0, mk, ramp)
            else:
                xc = (np.arange(mk.shape[1]) + x0 + 0.5)
                t = np.clip((xc - lo) / (hi - lo), 0.0, 1.0)[:, None]
                ramp = (c0[0][None, :] * (1 - t) + c1[0][None, :] * t).astype(np.float32)
                self.blend_mask_cols(y0, x0, mk, ramp)
            return True
        return False

    def _tri(self, T, C):
        (ax, ay), (bx, by), (cx, cy) = T
        det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(det) < 1e-12:
            return
        m = self.mask_poly(T)
        if m is None:
            return
        y0, x0, mk = m
        yy, xx = np.nonzero(mk)
        if len(yy) == 0:
            return
        px = xx + (x0 + 0.5)
        py = yy + (y0 + 0.5)
        w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / det
        w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / det
        w2 = 1.0 - w0 - w1
        col = w0[:, None] * C[0] + w1[:, None] * C[1] + w2[:, None] * C[2]
        a = np.clip(col[:, 3], 0.0, 1.0).astype(np.float32)[:, None]
        rgb = np.clip(col[:, :3], 0.0, 1.0).astype(np.float32)
        Y, X = yy + y0, xx + x0
        dst = self.buf[Y, X]
        dst[:, :3] = dst[:, :3] * (1.0 - a) + rgb * a
        dst[:, 3:4] = a + dst[:, 3:4] * (1.0 - a)
        self.buf[Y, X] = dst

    # ------------------------------------------------------------- draw call dispatch
    def draw(self, call):
        op = call[0]
        M = self.mat(call[1])
        if op == "rect":
            self._rect(M, call)
        elif op == "poly":
            _, _, pts, cols = call
            P = self.apply(M, pts)
            if len(cols) == 1:
                self.fill_poly(P, cols[0])
            else:
                self.fill_gradient(P, cols)
        elif op == "circle":
            _, _, cx, cy, r, col = call
            self.fill_poly(self.apply(M, self._circle_pts(M, cx, cy, r)), col)
        elif op == "arc":
            self._arc(M, call)
        elif op == "line":
            _, _, x0, y0, x1, y1, col, w = call
            self.fill_poly(self.apply(M, self._line_quad(M, x0, y0, x1, y1, w)), col)
        elif op == "polyline":
            self._polyline(M, call[2], call[3], call[4])
        elif op == "text":
            self._text(M, call)
        elif op == "tex":
            self._tex(M, call)
        elif op == "stylebox":
            self._stylebox(M, call)

    @staticmethod
    def _scale_of(M):
        return math.hypot(M[0], M[1]), math.hypot(M[2], M[3])

    def _circle_pts(self, M, cx, cy, r):
        sx, sy = self._scale_of(M)
        rr = max(r * sx, r * sy)
        n = 64 if rr > 24 else max(12, int(rr * 2.5))
        t = np.linspace(0, 2 * math.pi, n, endpoint=False)
        return np.stack([cx + r * np.cos(t), cy + r * np.sin(t)], axis=1)

    def _line_quad(self, M, x0, y0, x1, y1, w):
        w = 1.0 if w is None or w < 0 else w
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln == 0:
            return [(x0, y0)] * 3
        nx, ny = -dy / ln * w * 0.5, dx / ln * w * 0.5
        return [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny), (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]

    def _rect(self, M, call):
        _, _, x, y, w, h, col, filled, width = call
        if w < 0:
            x, w = x + w, -w
        if h < 0:
            y, h = y + h, -h
        axis = abs(M[1]) < 1e-9 and abs(M[2]) < 1e-9
        if filled:
            if axis:
                X0, Y0 = M[0] * x + M[4], M[3] * y + M[5]
                X1, Y1 = M[0] * (x + w) + M[4], M[3] * (y + h) + M[5]
                self.fill_rect_px(min(X0, X1), min(Y0, Y1), max(X0, X1), max(Y0, Y1), col)
            else:
                self.fill_poly(self.apply(M, [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]), col)
            return
        lw = 1.0 if width is None or width < 0 else width
        hw = lw * 0.5
        quads = [[(x - hw, y - hw), (x + w + hw, y - hw), (x + w + hw, y + hw), (x - hw, y + hw)],
                 [(x - hw, y + h - hw), (x + w + hw, y + h - hw), (x + w + hw, y + h + hw), (x - hw, y + h + hw)],
                 [(x - hw, y + hw), (x + hw, y + hw), (x + hw, y + h - hw), (x - hw, y + h - hw)],
                 [(x + w - hw, y + hw), (x + w + hw, y + hw), (x + w + hw, y + h - hw), (x + w - hw, y + h - hw)]]
        self.fill_polys([self.apply(M, q) for q in quads], col)

    def _arc(self, M, call):
        _, _, cx, cy, r, a0, a1, npts, col, width = call
        lw = 1.0 if width is None or width < 0 else width
        n = max(2, int(npts))
        t = np.linspace(a0, a1, n + 1)
        ro, ri = r + lw * 0.5, max(0.0, r - lw * 0.5)
        outer = np.stack([cx + ro * np.cos(t), cy + ro * np.sin(t)], axis=1)
        inner = np.stack([cx + ri * np.cos(t), cy + ri * np.sin(t)], axis=1)
        full = abs(a1 - a0) >= 2 * math.pi - 1e-6
        if full:
            self._ring([self.apply(M, outer), self.apply(M, inner)], col)
        else:
            self.fill_poly(self.apply(M, np.concatenate([outer, inner[::-1]])), col)

    def _ring(self, polys, col):
        ymin = max(0, int(math.floor(polys[0][:, 1].min())))
        ymax = min(self.H, int(math.ceil(polys[0][:, 1].max())) + 1)
        xmin = max(0, int(math.floor(polys[0][:, 0].min())))
        xmax = min(self.W, int(math.ceil(polys[0][:, 0].max())) + 1)
        if ymax <= ymin or xmax <= xmin:
            return
        big = np.zeros((ymax - ymin, xmax - xmin), bool)
        for k, P in enumerate(polys):
            m = self.mask_poly(P)
            if m is None:
                continue
            y0, x0, mk = m
            reg = big[y0 - ymin:y0 - ymin + mk.shape[0], x0 - xmin:x0 - xmin + mk.shape[1]]
            if k == 0:
                reg |= mk
            else:
                reg &= ~mk
        self.blend_mask(ymin, xmin, big, col)

    def _polyline(self, M, pts, col, width):
        lw = 1.0 if width is None or width < 0 else width
        quads = []
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            quads.append(self.apply(M, self._line_quad(M, x0, y0, x1, y1, lw)))
        sx, sy = self._scale_of(M)
        if lw * max(sx, sy) > 3.5:
            for (x, y) in pts[1:-1]:
                t = np.linspace(0, 2 * math.pi, 10, endpoint=False)
                quads.append(self.apply(M, np.stack([x + lw * 0.5 * np.cos(t), y + lw * 0.5 * np.sin(t)], axis=1)))
        self.fill_polys(quads, col)

    # ------------------------------------------------------------- text
    def _text(self, M, call):
        _, _, chain, x, y, text, size, col, outline, ocol = call
        if not text or chain is None or chain.primary is None:
            return
        sx, _ = self._scale_of(M)
        px = size * sx
        if px < 0.5:
            return
        X, Y = M[0] * x + M[2] * y + M[4], M[1] * x + M[3] * y + M[5]
        sw = int(round(outline * sx)) if outline else 0
        runs, pen = [], 0.0
        for ch in text:
            if ch == "\n":
                continue
            cp = ord(ch)
            fc = chain.face_for(cp)
            runs.append((ch, fc, pen))
            pen += fc.advance(cp, px)
        pad = sw + int(px * 0.35) + 3
        asc = int(math.ceil(chain.ascent(px) + px * 0.15))
        wimg = int(math.ceil(pen)) + 2 * pad
        himg = asc + int(math.ceil(chain.descent(px) + px * 0.15)) + 2 * pad
        if wimg <= 0 or himg <= 0 or wimg * himg > 60_000_000:
            return
        fx, fy = X - math.floor(X), Y - math.floor(Y)
        ox, oy = int(math.floor(X)) - pad, int(math.floor(Y)) - (pad + asc)

        def render(stroke):
            im = Image.new("L", (wimg, himg), 0)
            dr = ImageDraw.Draw(im)
            for ch, fc, p in runs:
                if ch == " ":
                    continue
                kw = {"stroke_width": stroke} if stroke else {}
                dr.text((pad + fx + p, pad + asc + fy), ch, font=fc.pil(px), fill=255, anchor="ls", **kw)
            return np.asarray(im, dtype=np.float32) / 255.0

        for stroke, c in (((sw, ocol) if sw > 0 and ocol else (0, None)), (0, col)):
            if c is None:
                continue
            m = render(stroke)
            ya, yb = max(0, oy), min(self.H, oy + himg)
            xa, xb = max(0, ox), min(self.W, ox + wimg)
            if yb <= ya or xb <= xa:
                continue
            sub = m[ya - oy:yb - oy, xa - ox:xb - ox]
            reg = self.buf[ya:yb, xa:xb]
            self._mix(reg, sub * np.float32(c[3]), np.asarray(c[:3], np.float32))

    # ------------------------------------------------------------- textures and style boxes
    def _tex(self, M, call):
        _, _, tex, x, y, w, h, tile, col = call
        img = getattr(tex, "_g_image", None)
        if img is None:
            return
        sx, sy = self._scale_of(M)
        X, Y = M[0] * x + M[2] * y + M[4], M[1] * x + M[3] * y + M[5]
        pw, ph = int(round(abs(w) * sx)), int(round(abs(h) * sy))
        if pw <= 0 or ph <= 0 or pw * ph > 40_000_000:
            return
        im = img.convert("RGBA").resize((pw, ph), Image.LANCZOS if pw < img.width else Image.BILINEAR)
        if w < 0:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        if h < 0:
            im = im.transpose(Image.FLIP_TOP_BOTTOM)
        arr = np.asarray(im, dtype=np.float32) / 255.0
        x0, y0 = int(round(X)), int(round(Y))
        xa, xb = max(0, x0), min(self.W, x0 + pw)
        ya, yb = max(0, y0), min(self.H, y0 + ph)
        if xb <= xa or yb <= ya:
            return
        sub = arr[ya - y0:yb - y0, xa - x0:xb - x0]
        reg = self.buf[ya:yb, xa:xb]
        a = sub[..., 3] * np.float32(col[3])
        rgb = sub[..., :3] * np.asarray(col[:3], np.float32)
        ia = (1.0 - a)[..., None]
        reg[..., :3] = reg[..., :3] * ia + rgb * a[..., None]
        reg[..., 3] = a + reg[..., 3] * ia[..., 0]

    def _stylebox(self, M, call):
        _, _, sb, x, y, w, h = call
        r = max(sb._g_radius())
        def rr(px, py, pw, ph, rad):
            rad = min(rad, pw / 2, ph / 2)
            if rad <= 0.5:
                return [(px, py), (px + pw, py), (px + pw, py + ph), (px, py + ph)]
            pts = []
            for cx, cy, a0 in ((px + pw - rad, py + rad, -90), (px + pw - rad, py + ph - rad, 0),
                               (px + rad, py + ph - rad, 90), (px + rad, py + rad, 180)):
                for k in range(7):
                    a = math.radians(a0 + 90 * k / 6)
                    pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
            return pts
        if sb.shadow_size > 0 and sb.shadow_color.a > 0:
            for i in range(int(sb.shadow_size), 0, -2):
                c = sb.shadow_color
                self.fill_poly(self.apply(M, rr(x - i + sb.shadow_offset.x, y - i + sb.shadow_offset.y, w + 2 * i, h + 2 * i, r + i)),
                               (c.r, c.g, c.b, c.a * 0.25 / max(1, sb.shadow_size / 2)))
        bl, bt, br, bb = sb.border_width_left, sb.border_width_top, sb.border_width_right, sb.border_width_bottom
        if bl or bt or br or bb:
            c = sb.border_color
            self.fill_poly(self.apply(M, rr(x, y, w, h, r)), (c.r, c.g, c.b, c.a))
            c = sb.bg_color
            self.fill_poly(self.apply(M, rr(x + bl, y + bt, w - bl - br, h - bt - bb, max(0, r - bl))), (c.r, c.g, c.b, c.a))
        else:
            c = sb.bg_color
            self.fill_poly(self.apply(M, rr(x, y, w, h, r)), (c.r, c.g, c.b, c.a))

    # ------------------------------------------------------------- output
    def image(self):
        ss = self.ss
        b = self.buf
        if ss > 1:
            b = b.reshape(self.fh, ss, self.fw, ss, 4).mean(axis=(1, 3))
        out = np.clip(b * 255.0 + 0.5, 0, 255).astype(np.uint8)
        if (out[..., 3] == 255).all():
            return Image.fromarray(out[..., :3], "RGB")
        return Image.fromarray(out, "RGBA")


def render(calls, w, h, scale=1.0, ss=2, bg=(0.07, 0.06, 0.06, 1.0)):
    cv = Canvas(w, h, scale, ss, bg)
    for c in calls:
        cv.draw(c)
    return cv.image()
