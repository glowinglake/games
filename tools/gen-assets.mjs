#!/usr/bin/env node
/**
 * gen-assets.mjs — procedural pixel-art generator for the Legend of Cao Cao remake.
 *
 * Pure Node.js (>= 20, tested on Node 24). No external dependencies:
 *   - PNG encoder is hand-written below (RGBA8, filter 0, zlib deflate, CRC32 chunks).
 *   - All randomness comes from a seeded mulberry32 PRNG keyed from stable strings,
 *     so the output is byte-for-byte deterministic and re-running is idempotent.
 *
 * Outputs (see docs/DATA-CONTRACT.md §2):
 *   public/assets/tiles/<terrainId>.png                14 files, 32x32 RGBA
 *   public/assets/units/<faction>-<family>/<dir>.png  252 files, 32x48 RGBA
 *   public/assets/units/contact-sheet.png               1 review sheet (2x sprites + labels)
 *   public/assets/ASSETS.md, tools/README.md            generated documentation
 *
 * Usage:
 *   node tools/gen-assets.mjs           generate / overwrite all assets
 *   node tools/gen-assets.mjs --check   verify existing files are up to date (exit 1 on drift)
 */
import { deflateSync } from 'node:zlib';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = dirname(dirname(fileURLToPath(import.meta.url)));
const CHECK_ONLY = process.argv.includes('--check');

// ---------------------------------------------------------------------------
// Deterministic RNG
// ---------------------------------------------------------------------------

/** FNV-1a 32-bit string hash: stable across runs and platforms. */
function hashString(value) {
  let h = 0x811c9dc5;
  for (let i = 0; i < value.length; i++) {
    h ^= value.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}

/** mulberry32 — small, fast, fully deterministic seeded PRNG. */
function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Tiny RNG wrapper with the helpers the generators use. */
class Rng {
  constructor(key) {
    this.key = key;
    this.next = mulberry32(hashString(key));
  }
  /** float in [0, 1) */
  float() {
    return this.next();
  }
  /** int in [min, max] inclusive */
  int(min, max) {
    return min + Math.floor(this.next() * (max - min + 1));
  }
  /** true with probability p */
  chance(p) {
    return this.next() < p;
  }
  pick(list) {
    return list[Math.floor(this.next() * list.length)];
  }
}

// ---------------------------------------------------------------------------
// Colours & raster canvas
// ---------------------------------------------------------------------------

const colorCache = new Map();

/** Parse '#rrggbb' into a cached [r,g,b,a] tuple. */
function col(hex) {
  let c = colorCache.get(hex);
  if (!c) {
    if (!/^#[0-9a-fA-F]{6}$/.test(hex)) throw new Error(`bad colour: ${hex}`);
    c = [
      parseInt(hex.slice(1, 3), 16),
      parseInt(hex.slice(3, 5), 16),
      parseInt(hex.slice(5, 7), 16),
      255,
    ];
    colorCache.set(hex, c);
  }
  return c;
}

/** An RGBA8 pixel canvas with the drawing primitives the generators need. */
class Canvas {
  constructor(w, h) {
    this.w = w;
    this.h = h;
    this.data = new Uint8ClampedArray(w * h * 4);
  }

  set(x, y, color) {
    x = Math.round(x);
    y = Math.round(y);
    if (x < 0 || y < 0 || x >= this.w || y >= this.h) return;
    const i = (y * this.w + x) * 4;
    this.data[i] = color[0];
    this.data[i + 1] = color[1];
    this.data[i + 2] = color[2];
    this.data[i + 3] = color[3] ?? 255;
  }

  alphaAt(x, y) {
    if (x < 0 || y < 0 || x >= this.w || y >= this.h) return 0;
    return this.data[(y * this.w + x) * 4 + 3];
  }

  /** Filled rect; x,y is the top-left corner. */
  rect(x, y, w, h, color) {
    for (let j = 0; j < h; j++) {
      for (let i = 0; i < w; i++) this.set(x + i, y + j, color);
    }
  }

  /** Horizontal run y=const, from x0 to x1 inclusive. */
  hline(y, x0, x1, color) {
    if (x1 < x0) [x0, x1] = [x1, x0];
    for (let x = x0; x <= x1; x++) this.set(x, y, color);
  }

  /** Vertical run x=const, from y0 to y1 inclusive. */
  vline(x, y0, y1, color) {
    if (y1 < y0) [y0, y1] = [y1, y0];
    for (let y = y0; y <= y1; y++) this.set(x, y, color);
  }

  /** Filled axis-aligned ellipse. */
  ellipse(cx, cy, rx, ry, color) {
    for (let dy = -Math.ceil(ry); dy <= Math.ceil(ry); dy++) {
      const t = 1 - (dy * dy) / (ry * ry);
      if (t < 0) continue;
      const dx = rx * Math.sqrt(t);
      const x0 = Math.ceil(cx - dx);
      const x1 = Math.floor(cx + dx);
      if (x1 >= x0) this.hline(cy + dy, x0, x1, color);
    }
  }

  /** Bresenham line with a square brush of the given thickness. */
  line(x0, y0, x1, y1, color, thick = 1) {
    let x = Math.round(x0);
    let y = Math.round(y0);
    const ex = Math.round(x1);
    const ey = Math.round(y1);
    const dx = Math.abs(ex - x);
    const dy = -Math.abs(ey - y);
    const sx = x < ex ? 1 : -1;
    const sy = y < ey ? 1 : -1;
    let err = dx + dy;
    const off = thick > 1 ? Math.floor(thick / 2) : 0;
    for (;;) {
      if (thick === 1) this.set(x, y, color);
      else this.rect(x - off, y - off, thick, thick, color);
      if (x === ex && y === ey) break;
      const e2 = 2 * err;
      if (e2 >= dy) {
        err += dy;
        x += sx;
      }
      if (e2 <= dx) {
        err += dx;
        y += sy;
      }
    }
  }

  /** Scanline-filled polygon from [[x,y], ...]. */
  poly(points, color) {
    if (points.length < 3) return;
    const ys = points.map((p) => p[1]);
    const minY = Math.floor(Math.min(...ys));
    const maxY = Math.ceil(Math.max(...ys));
    for (let y = minY; y <= maxY; y++) {
      const xs = [];
      for (let i = 0; i < points.length; i++) {
        const [x1, y1] = points[i];
        const [x2, y2] = points[(i + 1) % points.length];
        if ((y1 <= y && y2 > y) || (y2 <= y && y1 > y)) {
          const t = (y - y1) / (y2 - y1);
          xs.push(x1 + t * (x2 - x1));
        }
      }
      xs.sort((a, b) => a - b);
      for (let i = 0; i + 1 < xs.length; i += 2) {
        const xa = Math.ceil(xs[i]);
        const xb = Math.floor(xs[i + 1]);
        if (xb >= xa) this.hline(y, xa, xb, color);
      }
    }
  }

  /** 1px dark outline around every opaque region (8-neighbour dilation into empty pixels). */
  outline(color) {
    const { w, h, data } = this;
    const add = [];
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        if (data[(y * w + x) * 4 + 3] !== 0) continue;
        let hit = false;
        for (let dy = -1; dy <= 1 && !hit; dy++) {
          for (let dx = -1; dx <= 1; dx++) {
            if (!dx && !dy) continue;
            const nx = x + dx;
            const ny = y + dy;
            if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
            if (data[(ny * w + nx) * 4 + 3] !== 0) {
              hit = true;
              break;
            }
          }
        }
        if (hit) add.push(y * w + x);
      }
    }
    for (const i of add) this.set(i % w, Math.floor(i / w), color);
  }

  /** Exact horizontal mirror (used so left/right profiles are true mirrors). */
  mirrorX() {
    const out = new Canvas(this.w, this.h);
    for (let y = 0; y < this.h; y++) {
      for (let x = 0; x < this.w; x++) {
        const src = (y * this.w + x) * 4;
        const dst = (y * this.w + (this.w - 1 - x)) * 4;
        out.data[dst] = this.data[src];
        out.data[dst + 1] = this.data[src + 1];
        out.data[dst + 2] = this.data[src + 2];
        out.data[dst + 3] = this.data[src + 3];
      }
    }
    return out;
  }

  /** Nearest-neighbour upscale. */
  scale(factor) {
    const out = new Canvas(this.w * factor, this.h * factor);
    for (let y = 0; y < out.h; y++) {
      for (let x = 0; x < out.w; x++) {
        const src = (Math.floor(y / factor) * this.w + Math.floor(x / factor)) * 4;
        const dst = (y * out.w + x) * 4;
        out.data[dst] = this.data[src];
        out.data[dst + 1] = this.data[src + 1];
        out.data[dst + 2] = this.data[src + 2];
        out.data[dst + 3] = this.data[src + 3];
      }
    }
    return out;
  }

  /** Alpha compositing blit (source over destination). */
  blit(src, dx, dy) {
    for (let y = 0; y < src.h; y++) {
      for (let x = 0; x < src.w; x++) {
        const si = (y * src.w + x) * 4;
        const a = src.data[si + 3];
        if (a === 0) continue;
        const tx = dx + x;
        const ty = dy + y;
        if (tx < 0 || ty < 0 || tx >= this.w || ty >= this.h) continue;
        const di = (ty * this.w + tx) * 4;
        const alpha = a / 255;
        this.data[di] = Math.round(src.data[si] * alpha + this.data[di] * (1 - alpha));
        this.data[di + 1] = Math.round(src.data[si + 1] * alpha + this.data[di + 1] * (1 - alpha));
        this.data[di + 2] = Math.round(src.data[si + 2] * alpha + this.data[di + 2] * (1 - alpha));
        this.data[di + 3] = 255;
      }
    }
  }

  /** Set of opaque pixel colours as 'r,g,b' strings (QA stat). */
  colorSet() {
    const out = new Set();
    for (let i = 0; i < this.data.length; i += 4) {
      if (this.data[i + 3] === 0) continue;
      out.add(`${this.data[i]},${this.data[i + 1]},${this.data[i + 2]}`);
    }
    return out;
  }

  /** Bounding box of opaque pixels, or null when empty. */
  bbox() {
    let minX = this.w;
    let minY = this.h;
    let maxX = -1;
    let maxY = -1;
    for (let y = 0; y < this.h; y++) {
      for (let x = 0; x < this.w; x++) {
        if (this.data[(y * this.w + x) * 4 + 3] === 0) continue;
        if (x < minX) minX = x;
        if (y < minY) minY = y;
        if (x > maxX) maxX = x;
        if (y > maxY) maxY = y;
      }
    }
    return maxX < 0 ? null : { minX, minY, maxX, maxY };
  }
}

// ---------------------------------------------------------------------------
// Minimal PNG encoder (RGBA8, no interlacing)
// ---------------------------------------------------------------------------

const CRC_TABLE = (() => {
  const table = new Uint32Array(256);
  for (let n = 0; n < 256; n++) {
    let c = n;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    table[n] = c >>> 0;
  }
  return table;
})();

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i++) c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

function pngChunk(type, data) {
  const typeBuf = Buffer.from(type, 'latin1');
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length, 0);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(Buffer.concat([typeBuf, data])), 0);
  return Buffer.concat([length, typeBuf, data, crc]);
}

const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);

/** Encode a Canvas as a valid PNG (bit depth 8, colour type 6 = RGBA, filter 0). */
function encodePng(canvas) {
  const w = canvas.w;
  const h = canvas.h;
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8; // bit depth
  ihdr[9] = 6; // RGBA
  ihdr[10] = 0; // deflate
  ihdr[11] = 0; // adaptive filtering
  ihdr[12] = 0; // no interlace

  const stride = w * 4;
  const filtered = Buffer.alloc((stride + 1) * h);
  for (let y = 0; y < h; y++) {
    filtered[y * (stride + 1)] = 0; // filter type None
    const row = Buffer.from(canvas.data.buffer, canvas.data.byteOffset + y * stride, stride);
    row.copy(filtered, y * (stride + 1) + 1);
  }
  const idat = deflateSync(filtered, { level: 9 });

  return Buffer.concat([
    PNG_SIGNATURE,
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', idat),
    pngChunk('IEND', Buffer.alloc(0)),
  ]);
}

/** Parse width/height out of an in-memory PNG buffer (verification only). */
function readPngSize(buf) {
  if (buf.length < 33 || !buf.subarray(0, 8).equals(PNG_SIGNATURE)) return null;
  if (buf.toString('latin1', 12, 16) !== 'IHDR') return null;
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
}

// ---------------------------------------------------------------------------
// Terrain tiles — 32x32, top-down, 24-colour shared palette
// ---------------------------------------------------------------------------

/**
 * Contract: "16–24 colour palette". This shared terrain palette is exactly
 * 24 colours and every tile is drawn from it only.
 */
const TL = {
  soilDark: col('#4a3720'),
  soil: col('#6b5232'),
  soilLight: col('#8a6f45'),
  sand: col('#c2b184'),
  grassDark: col('#2f5429'),
  grass: col('#3f7238'),
  grassLight: col('#5a8a45'),
  grassHi: col('#7fae5c'),
  rockDark: col('#45454e'),
  rock: col('#6a6a74'),
  rockLight: col('#94949e'),
  waterDark: col('#1d3c62'),
  water: col('#2e5c8c'),
  waterLight: col('#5a8fbf'),
  waterHi: col('#a6cbe4'),
  woodDark: col('#3f2814'),
  wood: col('#6e4720'),
  woodLight: col('#9a6b33'),
  stoneDark: col('#4a4a50'),
  stone: col('#70707a'),
  stoneLight: col('#9c9ca6'),
  gold: col('#d8b13a'),
  red: col('#a83a2a'),
  white: col('#e6e2d6'),
};

function wset(c, x, y, color) {
  c.set(((x % c.w) + c.w) % c.w, ((y % c.h) + c.h) % c.h, color);
}

function wrect(c, x, y, w, h, color) {
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) wset(c, x + i, y + j, color);
}

function groundSpeckle(c, rng, colors, count) {
  for (let i = 0; i < count; i++) {
    const x = rng.int(0, c.w - 1);
    const y = rng.int(0, c.h - 1);
    wset(c, x, y, rng.pick(colors));
  }
}

function grassTuft(c, x, y, base, hi, dark) {
  c.set(x, y, hi);
  c.set(x, y - 1, base);
  c.set(x - 1, y, base);
  c.set(x + 1, y, dark);
  c.set(x + 2, y, dark);
  c.set(x - 1, y - 1, dark);
}

function pebble(c, x, y, light, dark) {
  c.set(x, y, light);
  c.set(x + 1, y, dark);
  c.set(x, y + 1, dark);
}

function tilePlain(c, rng) {
  c.rect(0, 0, 32, 32, TL.soil);
  for (let i = 0; i < 46; i++) {
    const x = rng.int(0, 31);
    const y = rng.int(0, 31);
    const t = rng.float();
    wset(c, x, y, t < 0.42 ? TL.soilDark : t < 0.78 ? TL.soilLight : TL.grassDark);
  }
  for (let i = 0; i < 9; i++) {
    const x = rng.int(1, 29);
    const y = rng.int(1, 29);
    wrect(c, x, y, 2, 2, TL.grassDark);
    wset(c, x, y, TL.grass);
  }
  for (let i = 0; i < 8; i++) {
    grassTuft(c, rng.int(2, 28), rng.int(3, 29), TL.grass, TL.grassHi, TL.grassDark);
  }
  for (let i = 0; i < 7; i++) pebble(c, rng.int(2, 28), rng.int(3, 28), TL.rockLight, TL.soilDark);
  for (let i = 0; i < 5; i++) wset(c, rng.int(0, 31), rng.int(0, 31), TL.soilDark);
}

function tileGrass(c, rng) {
  c.rect(0, 0, 32, 32, TL.grass);
  for (let i = 0; i < 22; i++) {
    const x = rng.int(0, 30);
    const y = rng.int(0, 30);
    const t = rng.float();
    wrect(c, x, y, 2, 2, t < 0.5 ? TL.grassDark : TL.grassLight);
  }
  for (let i = 0; i < 70; i++) {
    const x = rng.int(0, 31);
    const y = rng.int(1, 31);
    wset(c, x, y, rng.chance(0.55) ? TL.grassHi : TL.grassDark);
    if (rng.chance(0.4)) wset(c, x, y - 1, TL.grassLight);
  }
  for (let i = 0; i < 7; i++) {
    grassTuft(c, rng.int(2, 28), rng.int(3, 29), TL.grassLight, TL.grassHi, TL.grassDark);
  }
}

function canopy(c, cx, cy, r, rng) {
  c.ellipse(cx, cy + 1, r, r, TL.grassDark);
  c.ellipse(cx, cy, r - 1, r - 1, TL.grass);
  c.ellipse(cx - r * 0.28, cy - r * 0.3, r * 0.55, r * 0.45, TL.grassLight);
  for (let i = 0; i < 10; i++) {
    const ang = rng.float() * Math.PI * 2;
    const rad = (0.25 + rng.float() * 0.6) * r;
    wset(c, Math.round(cx + Math.cos(ang) * rad), Math.round(cy + Math.sin(ang) * rad),
      rng.chance(0.5) ? TL.grassHi : TL.grassDark);
  }
  c.ellipse(cx + r * 0.25, cy + r * 0.35, r * 0.4, r * 0.3, TL.grassDark);
}

function tileForest(c, rng) {
  c.rect(0, 0, 32, 32, TL.grassDark);
  groundSpeckle(c, rng, [TL.grass, TL.grassDark, TL.soilDark], 24);
  const clusters = [
    [9, 10, 8],
    [25, 8, 7],
    [13, 25, 8],
    [27, 26, 6],
  ];
  for (const [x, y, r] of clusters) canopy(c, x, y, r, rng);
  for (let i = 0; i < 8; i++) {
    wset(c, rng.int(0, 31), rng.int(0, 31), rng.chance(0.5) ? TL.soilDark : TL.grassHi);
  }
}

function boulder(c, cx, cy, r, rng) {
  const pts = [];
  const sides = 8;
  for (let i = 0; i < sides; i++) {
    const ang = (i / sides) * Math.PI * 2 + rng.float() * 0.2;
    const rad = r * (0.72 + rng.float() * 0.34);
    pts.push([cx + Math.cos(ang) * rad, cy + Math.sin(ang) * rad]);
  }
  c.poly(pts, TL.rock);
  c.poly(
    [
      [cx - r * 0.75, cy - r * 0.05],
      [cx - r * 0.15, cy - r * 0.85],
      [cx + r * 0.05, cy - r * 0.2],
      [cx - r * 0.4, cy + r * 0.15],
    ],
    TL.rockLight,
  );
  c.poly(
    [
      [cx + r * 0.15, cy + r * 0.15],
      [cx + r * 0.9, cy + r * 0.05],
      [cx + r * 0.35, cy + r * 0.8],
    ],
    TL.rockDark,
  );
  c.line(cx - r * 0.4, cy - r * 0.1, cx + r * 0.15, cy + r * 0.45, TL.rockDark);
  c.line(cx + r * 0.2, cy - r * 0.5, cx + r * 0.4, cy, TL.rockDark);
}

function tileMountain(c, rng) {
  c.rect(0, 0, 32, 32, TL.rockDark);
  groundSpeckle(c, rng, [TL.rockDark, TL.rock, TL.soilDark], 26);
  boulder(c, 9, 13, 7, rng);
  boulder(c, 23, 17, 7.5, rng);
  boulder(c, 13, 27, 5.5, rng);
  for (let i = 0; i < 6; i++) {
    const x = rng.int(1, 30);
    const y = rng.int(1, 30);
    wset(c, x, y, TL.rockLight);
    wset(c, x, y + 1, TL.rockDark);
  }
}

function tileWasteland(c, rng) {
  c.rect(0, 0, 32, 32, TL.sand);
  for (let i = 0; i < 30; i++) {
    const x = rng.int(0, 30);
    const y = rng.int(0, 30);
    wrect(c, x, y, 2, 2, rng.chance(0.55) ? TL.soilLight : TL.soil);
  }
  for (let k = 0; k < 4; k++) {
    let x = rng.int(0, 8);
    let y = rng.int(2, 18);
    for (let s = 0; s < 12; s++) {
      wset(c, x, y, TL.soilDark);
      wset(c, x, y + 1, TL.soilDark);
      if (s % 4 === 0) {
        wset(c, x + 1, y, TL.soilDark);
        wset(c, x + 2, y + 1, TL.soilDark);
      }
      x += rng.int(1, 3);
      y += rng.int(-2, 2);
    }
  }
  for (let i = 0; i < 8; i++) {
    const x = rng.int(0, 31);
    const y = rng.int(0, 31);
    wset(c, x, y, TL.grassDark);
    wset(c, x + 1, y, TL.grass);
  }
  for (let i = 0; i < 5; i++) pebble(c, rng.int(1, 29), rng.int(1, 29), TL.rockLight, TL.soilDark);
  for (let i = 0; i < 4; i++) wset(c, rng.int(0, 31), rng.int(0, 31), TL.soil);
}

function tileShallow(c, rng) {
  c.rect(0, 0, 32, 32, TL.waterLight);
  for (let y = 0; y < 32; y++) {
    for (let x = 0; x < 32; x++) {
      const t = Math.sin((x + y * 0.6) * 0.45) + rng.float() * 0.35;
      if (t > 1.05) wset(c, x, y, TL.waterHi);
      else if (t < 0.15) wset(c, x, y, TL.water);
    }
  }
  c.ellipse(4, 28, 6, 4, TL.sand);
  c.ellipse(28, 5, 5, 3, TL.sand);
  for (let i = 0; i < 8; i++) {
    const y = rng.int(0, 31);
    const x = rng.int(0, 26);
    c.hline(y, x, x + rng.int(2, 5), TL.waterHi);
  }
  for (const [x, y, r] of [[13, 17, 3], [23, 25, 2.5], [27, 15, 2]]) {
    c.ellipse(x + 1, y + 1, r, r * 0.8, TL.waterDark);
    c.ellipse(x, y, r, r * 0.8, TL.rock);
    c.ellipse(x - 1, y - 1, r * 0.5, r * 0.4, TL.rockLight);
  }
  for (let i = 0; i < 12; i++) wset(c, rng.int(0, 31), rng.int(0, 31), TL.white);
}

function tileRiver(c, rng) {
  c.rect(0, 0, 32, 32, TL.water);
  for (let y = 0; y < 32; y++) {
    const band = Math.sin((y + 1) * 0.5) * 0.5 + 0.5;
    for (let x = 0; x < 32; x++) {
      const wave = Math.sin(x * 0.5 + y * 1.3);
      if (wave > 0.75) wset(c, x, y, TL.waterLight);
      else if (wave < -0.8) wset(c, x, y, TL.waterDark);
      else if (band > 0.8 && rng.chance(0.08)) wset(c, x, y, TL.waterLight);
    }
  }
  for (let i = 0; i < 9; i++) {
    const y = rng.int(0, 31);
    const x = rng.int(0, 24);
    c.hline(y, x, x + rng.int(3, 7), TL.waterHi);
  }
  for (let i = 0; i < 7; i++) wset(c, rng.int(0, 31), rng.int(0, 31), TL.white);
  for (let i = 0; i < 5; i++) wset(c, rng.int(0, 31), rng.int(0, 31), TL.waterDark);
}

function tileBridge(c, rng) {
  c.rect(0, 0, 32, 32, TL.wood);
  for (let y = 0; y < 32; y += 5) {
    c.hline(y, 0, 31, TL.woodDark);
    c.hline(y + 1, 0, 31, TL.woodLight);
    for (let i = 0; i < 6; i++) {
      wset(c, rng.int(1, 30), y + rng.int(2, 4), TL.woodDark);
    }
    for (const x of [5, 13, 21, 29]) wset(c, x, y + 2, TL.gold);
  }
  for (const rx of [1, 28]) {
    c.rect(rx, 0, 3, 32, TL.woodDark);
    c.rect(rx + 1, 0, 1, 32, TL.woodLight);
  }
  for (let y = 2; y < 32; y += 8) {
    c.rect(0, y, 32, 2, TL.woodDark);
    c.hline(y + 2, 0, 31, TL.woodLight);
    c.rect(0, y, 3, 2, TL.wood);
    c.rect(29, y, 3, 2, TL.wood);
  }
  c.hline(0, 0, 31, TL.woodDark);
  c.hline(31, 0, 31, TL.woodDark);
}

function tileCity(c, rng) {
  c.rect(0, 0, 32, 32, TL.stoneDark);
  for (let row = 0; row < 4; row++) {
    const y = row * 8;
    const off = row % 2 ? 4 : 0;
    for (let k = 0; k < 4; k++) {
      const x = (k * 8 + off + 32) % 32;
      const tint = rng.float();
      const color = tint < 0.2 ? TL.stoneLight : tint < 0.32 ? TL.stoneDark : TL.stone;
      wrect(c, x, y, 7, 7, color);
      for (let i = 0; i < 7; i++) wset(c, x + i, y, TL.stoneLight);
      if (rng.chance(0.35)) wset(c, x + rng.int(1, 5), y + rng.int(2, 5), TL.stoneDark);
    }
  }
  for (let y = 7; y < 32; y += 8) c.hline(y, 0, 31, TL.stoneDark);
  for (let i = 0; i < 10; i++) wset(c, rng.int(0, 31), rng.int(0, 31), TL.stoneLight);
}

function tileHouse(c, rng) {
  c.rect(0, 0, 32, 32, TL.soil);
  groundSpeckle(c, rng, [TL.soilDark, TL.soilLight, TL.grassDark], 10);
  c.rect(2, 2, 28, 20, TL.stoneDark);
  for (let y = 4; y < 21; y += 4) {
    c.hline(y, 3, 28, TL.stone);
    for (let x = 4; x < 28; x += 4) {
      wset(c, x, y + 1, TL.stoneLight);
      wset(c, x + 1, y + 2, TL.stone);
      wset(c, x, y + 3, TL.stoneDark);
    }
  }
  c.hline(2, 2, 29, TL.woodDark);
  c.hline(3, 4, 27, TL.wood);
  c.set(2, 1, TL.gold);
  c.set(29, 1, TL.gold);
  c.set(3, 2, TL.gold);
  c.set(28, 2, TL.gold);
  c.rect(4, 22, 24, 9, TL.white);
  c.hline(22, 4, 27, TL.stoneDark);
  c.hline(23, 5, 26, TL.stoneLight);
  c.rect(13, 24, 7, 7, TL.woodDark);
  c.rect(14, 25, 5, 6, TL.wood);
  c.vline(16, 25, 30, TL.woodDark);
  c.set(18, 27, TL.gold);
  for (const wx of [6, 23]) {
    c.rect(wx, 24, 4, 4, TL.woodDark);
    c.rect(wx + 1, 25, 2, 2, TL.stoneLight);
    c.vline(wx + 2, 24, 27, TL.woodDark);
    c.hline(26, wx, wx + 3, TL.woodDark);
  }
  c.hline(30, 4, 27, TL.stoneDark);
  c.hline(31, 2, 29, TL.soilDark);
}

function tileCamp(c, rng) {
  c.rect(0, 0, 32, 32, TL.soil);
  groundSpeckle(c, rng, [TL.soilDark, TL.soilLight, TL.grass, TL.grassDark], 22);
  c.poly([[5, 27], [16, 8], [27, 27]], TL.white);
  c.poly([[16, 8], [27, 27], [20, 27]], TL.stoneLight);
  c.line(5, 27, 16, 8, TL.soilDark);
  c.line(16, 8, 27, 27, TL.soilDark);
  c.hline(27, 5, 27, TL.soilDark);
  c.poly([[13, 27], [16, 19], [19, 27]], TL.stoneDark);
  c.vline(16, 19, 27, TL.soilDark);
  c.set(16, 6, TL.woodDark);
  c.set(16, 7, TL.wood);
  c.set(15, 7, TL.woodLight);
  c.vline(29, 10, 27, TL.woodDark);
  c.rect(28, 10, 3, 7, TL.red);
  c.set(29, 9, TL.gold);
  c.set(28, 11, TL.white);
  c.set(6, 28, TL.red);
  c.set(7, 29, TL.gold);
  c.set(5, 29, TL.woodDark);
  c.set(7, 28, TL.red);
  c.hline(30, 4, 27, TL.soilDark);
  c.set(4, 29, TL.soilDark);
}

function tileTower(c, rng) {
  c.rect(0, 0, 32, 32, TL.stone);
  for (let x = 0; x < 32; x += 8) {
    c.rect(x, 0, 5, 6, TL.stoneLight);
    c.hline(0, x, x + 4, TL.stone);
    c.rect(x + 5, 0, 3, 6, TL.stoneDark);
  }
  c.hline(6, 0, 31, TL.stoneDark);
  for (let y = 7; y < 32; y += 5) {
    const off = (Math.floor((y - 7) / 5) % 2) * 4;
    for (let k = 0; k < 4; k++) {
      const x = (k * 8 + off + 32) % 32;
      const color = rng.chance(0.25) ? TL.stoneLight : TL.stone;
      wrect(c, x, y, 7, 4, color);
      for (let i = 0; i < 7; i++) wset(c, x + i, y, TL.stoneLight);
      wset(c, x + 7, y + 4, TL.stoneDark);
    }
  }
  for (const tx of [0, 28]) {
    c.rect(tx, 7, 4, 25, TL.stoneLight);
    c.vline(tx === 0 ? 3 : 28, 7, 31, TL.stoneDark);
    c.vline(tx === 0 ? 0 : 31, 7, 31, TL.stoneDark);
    for (let y = 10; y < 31; y += 7) wset(c, tx + 1, y, TL.stoneDark);
  }
  c.ellipse(16, 26, 6, 6, TL.stoneDark);
  c.rect(10, 26, 13, 6, TL.stoneDark);
  c.rect(12, 25, 9, 7, TL.woodDark);
  for (let x = 13; x < 21; x += 3) c.vline(x, 25, 31, TL.wood);
  c.set(16, 25, TL.woodLight);
  c.hline(31, 10, 22, TL.stoneDark);
  c.rect(3, 10, 1, 12, TL.woodDark);
  c.rect(4, 10, 4, 5, TL.red);
  c.set(5, 10, TL.white);
  for (const y of [14, 21]) c.rect(7, y, 1, 3, TL.stoneDark);
}

function tileTreasure(c, rng) {
  c.rect(0, 0, 32, 32, TL.stoneDark);
  for (let row = 0; row < 4; row++) {
    const y = row * 8;
    const off = row % 2 ? 4 : 0;
    for (let k = 0; k < 4; k++) {
      const x = (k * 8 + off + 32) % 32;
      wrect(c, x, y, 7, 7, rng.chance(0.3) ? TL.stone : TL.rock);
      for (let i = 0; i < 7; i++) wset(c, x + i, y, TL.stoneLight);
    }
  }
  c.ellipse(16, 30, 11, 3, TL.rockDark);
  c.ellipse(16, 18, 9, 4, TL.wood);
  c.rect(7, 17, 18, 3, TL.woodLight);
  c.rect(7, 20, 18, 9, TL.wood);
  c.rect(7, 20, 18, 1, TL.woodLight);
  c.rect(7, 27, 18, 2, TL.woodDark);
  for (const x of [10, 15, 20]) c.vline(x, 15, 28, TL.gold);
  c.hline(20, 7, 24, TL.gold);
  c.rect(14, 22, 4, 5, TL.gold);
  c.set(15, 24, TL.stoneDark);
  c.set(16, 24, TL.stoneDark);
  c.ellipse(26, 29, 4, 2, TL.gold);
  c.set(25, 28, TL.white);
  c.set(27, 28, TL.gold);
  c.set(28, 27, TL.white);
  c.set(6, 13, TL.white);
  c.set(27, 12, TL.gold);
  c.set(9, 11, TL.gold);
}

function tileWall(c, rng) {
  c.rect(0, 0, 32, 32, TL.stoneDark);
  // Crenellated parapet: pale merlons separated by deep shadow embrasures.
  for (let x = 0; x < 32; x += 8) {
    c.rect(x, 0, 5, 10, TL.stoneLight);
    c.hline(0, x, x + 4, TL.stone);
    c.hline(1, x, x + 4, TL.stoneLight);
    c.vline(x + 4, 1, 9, TL.stone);
    c.hline(5, x, x + 4, TL.stone);
    c.set(x, 9, TL.stone);
    c.set(x + 2, 5, TL.stone);
    c.rect(x + 5, 0, 3, 10, TL.rockDark);
    c.set(x + 5, 0, TL.stoneDark);
  }
  c.hline(10, 0, 31, TL.rockDark);
  c.hline(11, 0, 31, TL.stoneDark);
  // Wall face is deliberately darker than the parapet so the silhouette reads.
  for (let y = 12; y < 32; y += 5) {
    const off = (Math.floor((y - 12) / 5) % 2) * 4;
    for (let k = 0; k < 4; k++) {
      const x = (k * 8 + off + 32) % 32;
      const color = rng.chance(0.3) ? TL.stone : TL.rockDark;
      wrect(c, x, y, 7, 4, color);
      for (let i = 0; i < 7; i++) wset(c, x + i, y, TL.stone);
      wset(c, x + 7, y + 4, TL.rockDark);
    }
  }
  c.hline(31, 0, 31, TL.rockDark);
  // Arrow slit.
  c.rect(15, 17, 1, 4, TL.rockDark);
  c.rect(14, 18, 3, 2, TL.rockDark);
  for (let i = 0; i < 6; i++) wset(c, rng.int(1, 30), rng.int(13, 30), TL.stoneLight);
}

const TILE_BUILDERS = {
  plain: tilePlain,
  grass: tileGrass,
  forest: tileForest,
  mountain: tileMountain,
  wasteland: tileWasteland,
  shallow: tileShallow,
  river: tileRiver,
  bridge: tileBridge,
  city: tileCity,
  house: tileHouse,
  camp: tileCamp,
  tower: tileTower,
  treasure: tileTreasure,
  wall: tileWall,
};

const TILE_IDS = Object.keys(TILE_BUILDERS);

// ---------------------------------------------------------------------------
// Unit sprites — 32x48 chibi soldiers, top-down, 1px dark outline
// ---------------------------------------------------------------------------

const TEAM = {
  cao: {
    main: col('#4a6fa5'),
    light: col('#7d9fd0'),
    dark: col('#2b4468'),
    deeper: col('#1d2f4a'),
    cloth: col('#3a527a'),
    trim: col('#b9cce0'),
    accent: col('#d7e3f2'),
  },
  enemy: {
    main: col('#c8a13a'),
    light: col('#e8cd72'),
    dark: col('#87651b'),
    deeper: col('#5c4512'),
    cloth: col('#8a6a2a'),
    trim: col('#d9c37a'),
    accent: col('#f5e4ae'),
  },
  ally: {
    main: col('#4f7a4f'),
    light: col('#7fab7f'),
    dark: col('#315030'),
    deeper: col('#203a20'),
    cloth: col('#3f6040'),
    trim: col('#a9c9a0'),
    accent: col('#d3e6c8'),
  },
};

const UC = {
  outline: col('#1a1420'),
  skin: col('#eec08a'),
  skinShade: col('#c08a5c'),
  skinLight: col('#f7d6a8'),
  hair: col('#2a2026'),
  hairLight: col('#46353c'),
  metal: col('#c9d2dc'),
  metalDark: col('#848e9c'),
  metalLight: col('#eef2f6'),
  leather: col('#5e4226'),
  leatherDark: col('#3b2a18'),
  leatherLight: col('#8a6438'),
  wood: col('#8a5a2a'),
  woodDark: col('#593818'),
  woodLight: col('#b08048'),
  gold: col('#e2bd4a'),
  goldLight: col('#f6e290'),
  red: col('#b23a2e'),
  redDark: col('#7a231a'),
  white: col('#eee8da'),
  cloth: col('#6b6a78'),
  hood: col('#3a3446'),
  straw: col('#c8a860'),
  strawDark: col('#8f7440'),
  clay: col('#b9764c'),
  clayLight: col('#d99a6e'),
  clayDark: col('#7f4a2e'),
  horse: col('#8a5a32'),
  horseLight: col('#b98a56'),
  horseDark: col('#5a381c'),
  mane: col('#30241a'),
  fur: col('#5c4a32'),
  furLight: col('#8f7752'),
  furDark: col('#392d20'),
  bow: col('#7a5a2c'),
  bowDark: col('#4a3418'),
  sack: col('#c4b284'),
  sackDark: col('#96855a'),
  ribbon: col('#f2c6d8'),
};

const FACTIONS = ['cao', 'enemy', 'ally'];

const FAMILIES = [
  'lord',
  'infantry',
  'cavalry',
  'archer',
  'horseArcher',
  'siege',
  'martial',
  'bandit',
  'strategist',
  'taoist',
  'fengshui',
  'horseStrategist',
  'dancer',
  'xiliang',
  'navy',
  'beast',
  'puppet',
  'supply',
  'civilian',
  'emperor',
  'wizard',
];

const DIRECTIONS = ['down', 'up', 'left', 'right'];

/** Families that ride a horse (the mount is drawn behind the rider). */
const MOUNTED = new Set(['cavalry', 'horseArcher', 'horseStrategist', 'xiliang']);

/** Families that wear a robe/skirt instead of armour and boots. */
const ROBED = new Set(['strategist', 'taoist', 'fengshui', 'dancer', 'civilian', 'emperor', 'wizard']);

const UNIT_W = 32;
const UNIT_H = 48;
const CX = 16;

const familyLabel = (family) => family.replace(/([a-z])([A-Z])/g, '$1 $2').toUpperCase();

// -- mount ------------------------------------------------------------------

function drawMount(c, f, rng, facing) {
  const cx = CX;
  if (facing === 'down') {
    // Three-quarter front view: the horse's head is turned to the viewer's
    // left (weapons are held on the right), which reads as a mount instead
    // of a second face in the middle of the sprite.
    c.ellipse(17, 34, 8, 6, UC.horse);
    c.ellipse(17, 36, 5, 4, UC.horseLight);
    c.poly([[14, 32], [9, 26], [5, 28], [10, 36]], UC.horse);
    c.ellipse(6, 33, 3.5, 4.5, UC.horseLight);
    c.rect(3, 35, 4, 2, UC.horseLight);
    c.rect(3, 37, 3, 1, UC.horseDark);
    c.rect(6, 29, 1, 8, UC.sack);
    c.set(4, 32, UC.outline);
    c.set(5, 36, UC.outline);
    c.line(14, 31, 9, 26, UC.mane, 2);
    c.set(9, 25, UC.mane);
    c.set(7, 25, UC.mane);
    c.set(7, 27, UC.mane);
    c.hline(35, 4, 7, UC.leatherDark);
    c.rect(12, 37, 3, 8, UC.horseDark);
    c.rect(20, 37, 3, 8, UC.horseDark);
    c.rect(12, 44, 3, 2, UC.leatherDark);
    c.rect(20, 44, 3, 2, UC.leatherDark);
    c.hline(45, 12, 14, UC.leatherLight);
    c.hline(45, 20, 22, UC.leatherLight);
    c.rect(11, 26, 11, 3, UC.leatherDark);
    c.rect(12, 25, 9, 2, f.main);
    c.hline(27, 12, 20, f.light);
    c.set(11, 27, UC.gold);
    c.set(21, 27, UC.gold);
  } else if (facing === 'up') {
    // Rear view: rump, braided tail, hind hooves and saddle.
    c.ellipse(16, 34, 8, 6, UC.horse);
    c.ellipse(16, 32, 6, 4, UC.horseLight);
    c.ellipse(16, 38, 5, 3, UC.horseDark);
    c.rect(11, 37, 3, 8, UC.horseDark);
    c.rect(20, 37, 3, 8, UC.horseDark);
    c.rect(11, 44, 3, 2, UC.leatherDark);
    c.rect(20, 44, 3, 2, UC.leatherDark);
    c.hline(45, 11, 13, UC.leatherLight);
    c.hline(45, 20, 22, UC.leatherLight);
    c.rect(15, 34, 3, 8, UC.mane);
    c.rect(14, 41, 5, 4, UC.mane);
    c.hline(36, 15, 17, f.trim);
    c.set(15, 44, UC.horseLight);
    c.set(17, 44, UC.horseLight);
    c.set(16, 37, UC.horseLight);
    c.ellipse(16, 29, 5, 3, UC.horseLight);
    c.rect(11, 26, 11, 3, UC.leatherDark);
    c.rect(12, 25, 9, 2, f.main);
    c.hline(27, 12, 20, f.light);
    c.set(11, 27, UC.gold);
    c.set(21, 27, UC.gold);
    c.set(9, 24, UC.horseDark);
    c.set(22, 24, UC.horseDark);
  } else {
    const legs = [6, 10, 18, 22];
    legs.forEach((x, i) => {
      c.rect(x, 36, 2, 9, i === 0 || i === 3 ? UC.horseDark : UC.horse);
      c.rect(x, 44, 3, 2, UC.leatherDark);
      c.set(x, 45, UC.leatherLight);
    });
    c.ellipse(14, 33, 9, 5, UC.horse);
    c.ellipse(14, 35, 7, 3, UC.horseLight);
    c.poly([[18, 30], [23, 23], [27, 24], [22, 33]], UC.horse);
    c.rect(24, 21, 5, 5, UC.horse);
    c.rect(28, 23, 2, 2, UC.horseLight);
    c.rect(27, 22, 1, 3, UC.sack);
    c.set(29, 23, UC.horseDark);
    c.set(25, 23, UC.outline);
    c.hline(24, 26, 29, UC.leatherDark);
    c.rect(24, 19, 2, 2, UC.mane);
    c.set(23, 20, UC.mane);
    c.line(19, 29, 24, 23, UC.mane, 1);
    c.line(18, 27, 23, 22, UC.mane, 1);
    c.line(6, 29, 4, 35, UC.mane, 2);
    c.set(4, 37, UC.mane);
    c.rect(10, 28, 9, 3, UC.leatherDark);
    c.rect(11, 27, 7, 2, f.main);
    c.hline(28, 11, 17, f.light);
  }
}

// -- lord cape --------------------------------------------------------------

function drawCape(c, f, facing, overlay) {
  const cx = CX;
  if (facing === 'up') {
    if (!overlay) return;
    c.poly([[cx - 7, 15], [cx + 6, 15], [cx + 7, 25], [cx + 4, 35], [cx - 5, 35], [cx - 8, 25]], f.deeper);
    c.poly([[cx - 7, 15], [cx + 6, 15], [cx + 6, 23], [cx + 3, 33], [cx - 4, 33], [cx - 7, 23]], f.dark);
    c.vline(cx, 16, 34, f.main);
    c.line(cx - 7, 16, cx - 8, 24, f.trim, 1);
    c.line(cx + 6, 16, cx + 7, 24, f.trim, 1);
    c.hline(34, cx - 5, cx + 4, f.trim);
    c.set(cx - 2, 26, f.light);
    c.set(cx + 1, 29, f.light);
    return;
  }
  if (overlay) return;
  if (facing === 'down') {
    c.poly([[cx - 6, 15], [cx + 5, 15], [cx + 7, 25], [cx + 4, 34], [cx - 5, 34], [cx - 8, 25]], f.deeper);
    c.line(cx - 8, 24, cx - 5, 33, f.trim, 1);
    c.line(cx + 7, 24, cx + 4, 33, f.trim, 1);
    c.set(cx - 7, 29, f.dark);
    c.set(cx + 6, 29, f.dark);
  } else {
    c.poly([[cx - 3, 15], [cx + 4, 15], [cx + 3, 24], [cx - 1, 34], [cx - 8, 37], [cx - 10, 27], [cx - 8, 20]], f.deeper);
    c.line(cx - 8, 35, cx - 9, 28, f.trim, 1);
    c.line(cx - 8, 24, cx - 6, 20, f.dark, 1);
  }
}

// -- head + headgear --------------------------------------------------------

function drawTrigram(c, x, y) {
  c.ellipse(x, y, 3, 3, UC.white);
  c.hline(y - 2, x - 1, x + 1, UC.hood);
  c.hline(y, x - 1, x + 1, UC.hood);
  c.set(x - 1, y + 2, UC.hood);
  c.set(x + 1, y + 2, UC.hood);
}

function drawHeadgear(c, f, family, rng, facing) {
  const cx = CX;
  const profile = facing === 'right';
  const forward = profile ? 1 : 0;

  switch (family) {
    case 'lord': {
      c.ellipse(cx, 7, 6, 3.5, UC.metalDark);
      c.ellipse(cx, 7, 5, 2.8, UC.metal);
      c.hline(9, cx - 6, cx + 6, f.main);
      c.rect(cx - 6, 9, 12, 1, f.deeper);
      c.rect(cx - 1, 9, 2, 2, UC.gold);
      if (facing !== 'up') {
        c.rect(cx - 7, 9, 2, 3, f.dark);
        c.rect(cx + 5, 9, 2, 3, f.dark);
      }
      c.rect(cx, 1, 2, 5, UC.red);
      c.rect(cx, 0, 2, 1, UC.goldLight);
      c.set(cx - 1, 3, UC.redDark);
      c.set(cx + 2, 4, UC.redDark);
      c.set(cx - 2, 8, UC.gold);
      break;
    }
    case 'infantry': {
      c.ellipse(cx, 7, 6, 3.5, UC.metalDark);
      c.ellipse(cx, 7, 5, 2.6, UC.metal);
      c.rect(cx - 6, 8, 12, 2, f.main);
      c.hline(8, cx - 6, cx + 5, f.light);
      c.rect(cx - 7, 9, 2, 4, f.dark);
      c.rect(cx + 5, 9, 2, 4, f.dark);
      c.rect(cx - 1, 6, 2, 2, f.trim);
      break;
    }
    case 'cavalry':
    case 'horseArcher':
    case 'xiliang':
    case 'horseStrategist': {
      c.ellipse(cx, 7, 6, 3.5, UC.metalDark);
      c.ellipse(cx, 7, 5, 2.6, UC.metal);
      c.rect(cx - 6, 8, 12, 2, f.main);
      if (family === 'xiliang') {
        c.rect(cx - 7, 9, 14, 2, UC.white);
        c.set(cx - 7, 10, UC.white);
        c.set(cx + 6, 10, UC.white);
        c.rect(cx, 1, 2, 5, UC.red);
        c.rect(cx, 0, 2, 1, UC.gold);
      } else if (family === 'horseArcher') {
        c.line(cx + 4, 6, cx + 8, 2, UC.white, 1);
        c.line(cx + 5, 6, cx + 9, 3, f.light, 1);
      } else {
        c.rect(cx - 1, 5, 2, 2, f.light);
      }
      c.rect(cx - 7, 9, 2, 3, f.dark);
      c.rect(cx + 5, 9, 2, 3, f.dark);
      break;
    }
    case 'archer': {
      c.ellipse(cx, 7, 6, 3.5, UC.leatherDark);
      c.ellipse(cx, 7, 5, 2.6, UC.leather);
      c.rect(cx - 6, 8, 12, 2, f.main);
      c.hline(9, cx - 6, cx + 6, f.dark);
      c.line(cx + 4, 6, cx + 8, 1, UC.white, 1);
      c.line(cx + 5, 6, cx + 9, 2, f.light, 1);
      if (facing !== 'up') {
        c.rect(cx - 7, 9, 2, 3, f.dark);
        c.rect(cx + 5, 9, 2, 3, f.dark);
      }
      break;
    }
    case 'martial': {
      c.rect(cx - 6, 5, 12, 2, f.trim);
      c.rect(cx - 6, 6, 12, 1, f.dark);
      c.rect(cx - 1, 4, 2, 2, f.main);
      if (facing !== 'up') {
        c.line(cx - 6, 6, cx - 9, 10, f.trim, 1);
        c.line(cx - 9, 10, cx - 8, 12, f.light, 1);
      } else {
        c.line(cx + 5, 6, cx + 8, 11, f.trim, 1);
        c.line(cx + 8, 11, cx + 7, 13, f.light, 1);
      }
      break;
    }
    case 'navy': {
      c.rect(cx - 6, 6, 12, 3, f.dark);
      c.hline(6, cx - 6, cx + 5, f.main);
      c.rect(cx + 5, 7, 2, 2, f.trim);
      c.line(cx + 7, 8, cx + 9, 12, f.main, 1);
      c.line(cx - 7, 8, cx - 9, 10, f.main, 1);
      break;
    }
    case 'bandit': {
      c.rect(cx - 6, 5, 12, 4, UC.hood);
      c.hline(5, cx - 6, cx + 5, f.dark);
      c.hline(8, cx - 6, cx + 5, UC.hood);
      // face scarf covers only the lower half, leaving the eye band readable
      c.rect(cx - 5, 12, 10, 2, UC.hood);
      c.hline(12, cx - 5, cx + 4, f.dark);
      c.rect(cx - 4, 14, 8, 1, UC.skinShade);
      c.set(cx - 5, 9, UC.hood);
      c.set(cx + 4, 9, UC.hood);
      c.set(cx - 6, 8, f.main);
      c.set(cx + 5, 8, f.main);
      c.set(cx - 7, 6, UC.hood);
      c.set(cx + 6, 6, UC.hood);
      c.set(cx - 8, 5, UC.hood);
      c.set(cx + 6, 9, UC.hood);
      c.rect(cx - 3, 10, 1, 2, UC.outline);
      c.rect(cx + 2, 10, 1, 2, UC.outline);
      c.set(cx - 3, 9, UC.hair);
      c.set(cx + 2, 9, UC.hair);
      break;
    }
    case 'strategist':
    case 'fengshui': {
      c.rect(cx - 5, 4, 10, 3, UC.hood);
      c.rect(cx - 4, 2, 8, 3, UC.hood);
      c.hline(2, cx - 4, cx + 3, f.trim);
      c.rect(cx - 5, 6, 10, 1, f.trim);
      c.rect(cx - 6, 5, 1, 4, UC.hood);
      c.rect(cx + 5, 5, 1, 4, UC.hood);
      if (family === 'fengshui') {
        c.set(cx - 1, 3, UC.white);
        c.set(cx, 3, UC.white);
        c.set(cx + 1, 3, UC.white);
      } else {
        c.set(cx, 3, f.light);
      }
      break;
    }
    case 'taoist': {
      c.rect(cx - 5, 4, 10, 3, UC.hood);
      c.rect(cx - 4, 2, 8, 3, UC.hood);
      c.rect(cx - 5, 6, 10, 2, UC.white);
      c.set(cx - 1, 6, UC.red);
      c.set(cx + 1, 6, UC.red);
      c.rect(cx - 6, 5, 1, 4, UC.hood);
      c.rect(cx + 5, 5, 1, 4, UC.hood);
      break;
    }
    case 'dancer': {
      c.ellipse(cx, 3.5, 3, 2.5, UC.hair);
      c.ellipse(cx - 1, 3, 1.5, 1, UC.hairLight);
      c.set(cx + 2, 2, UC.gold);
      c.set(cx + 3, 1, UC.goldLight);
      c.line(cx + 2, 4, cx + 5, 8, f.trim, 1);
      c.line(cx - 2, 4, cx - 5, 9, f.light, 1);
      break;
    }
    case 'emperor': {
      c.rect(cx - 8, 1, 16, 2, UC.gold);
      c.hline(1, cx - 8, cx + 7, UC.goldLight);
      c.rect(cx - 6, 3, 12, 2, f.main);
      c.rect(cx - 5, 5, 10, 1, f.trim);
      c.rect(cx - 8, 2, 1, 6, UC.gold);
      c.rect(cx + 7, 2, 1, 6, UC.gold);
      c.set(cx - 8, 8, UC.red);
      c.set(cx + 7, 8, UC.red);
      c.set(cx - 3, 4, UC.gold);
      c.set(cx + 2, 4, UC.gold);
      break;
    }
    case 'civilian': {
      c.ellipse(cx, 7, 7, 2.5, UC.straw);
      c.hline(7, cx - 7, cx + 6, UC.strawDark);
      c.ellipse(cx, 5, 4, 2, UC.straw);
      c.hline(4, cx - 3, cx + 3, UC.strawDark);
      c.rect(cx - 4, 8, 8, 1, f.dark);
      break;
    }
    case 'wizard': {
      c.poly([[cx - 6, 9], [cx, 0], [cx + 6, 9]], UC.hood);
      c.poly([[cx - 4, 9], [cx, 3], [cx + 4, 9]], f.dark);
      c.rect(cx - 8, 8, 16, 2, f.main);
      c.hline(8, cx - 7, cx + 6, f.trim);
      c.set(cx, 3, UC.gold);
      c.set(cx + 1, 5, UC.goldLight);
      c.set(cx - 2, 6, UC.gold);
      c.rect(cx - 2, 12, 5, 3, UC.white);
      c.rect(cx - 1, 15, 3, 2, UC.white);
      c.set(cx, 17, UC.white);
      break;
    }
    default:
      break;
  }
}

function drawHead(c, f, family, rng, facing, mounted) {
  const cx = CX;
  const top = 4;
  if (facing === 'up') {
    c.ellipse(cx, 9, 6, 6, UC.hair);
    c.ellipse(cx - 1, 7, 3, 2, UC.hairLight);
    c.ellipse(cx + 2, 12, 2, 2, UC.hair);
    c.set(cx - 5, 11, UC.hair);
    c.set(cx + 4, 11, UC.hair);
  } else if (facing === 'down') {
    c.ellipse(cx, 9, 6, 6, UC.hair);
    c.ellipse(cx, 11, 4, 4, UC.skin);
    c.ellipse(cx - 3, 7, 1.5, 1, UC.skinLight);
    c.rect(cx - 5, 6, 10, 2, UC.hair);
    c.rect(cx - 5, 8, 2, 3, UC.hair);
    c.rect(cx + 4, 8, 2, 3, UC.hair);
    c.set(cx - 6, 11, UC.skinShade);
    c.set(cx + 5, 11, UC.skinShade);
    c.rect(cx - 3, 10, 1, 2, UC.outline);
    c.rect(cx + 2, 10, 1, 2, UC.outline);
    c.set(cx, 13, UC.skinShade);
    c.hline(14, cx - 2, cx + 2, UC.skinShade);
  } else {
    c.ellipse(cx - 1, 9, 5, 6, UC.hair);
    c.ellipse(cx + 1, 11, 4, 4, UC.skin);
    c.ellipse(cx - 3, 8, 2, 3, UC.hair);
    c.rect(cx + 1, 6, 4, 2, UC.hair);
    c.set(cx + 5, 11, UC.skinLight);
    c.rect(cx + 3, 10, 1, 2, UC.outline);
    c.set(cx + 4, 13, UC.skinShade);
    c.set(cx + 1, 13, UC.skinShade);
    c.set(cx - 5, 12, UC.hair);
  }
  // 1px jaw shadow keeps the chibi head readable against the torso.
  if (facing !== 'up') c.hline(15, cx - 3, cx + 2, UC.outline);
  drawHeadgear(c, f, family, rng, facing);
}

// -- torso / legs / robe ----------------------------------------------------

function drawRobeSkirt(c, f, family, facing) {
  const cx = CX;
  const hemY = 43;
  c.poly([[cx - 5, 27], [cx + 4, 27], [cx + 7, hemY], [cx - 8, hemY]], f.main);
  c.poly([[cx - 5, 27], [cx - 2, 27], [cx - 3, hemY], [cx - 8, hemY]], f.dark);
  c.rect(cx - 8, hemY - 2, 16, 2, f.trim);
  c.vline(cx, 30, hemY - 3, f.dark);
  c.set(cx - 6, hemY - 4, f.light);
  c.set(cx + 5, hemY - 6, f.light);
  if (family === 'dancer') {
    c.rect(cx - 4, 34, 3, 9, UC.skinShade);
    c.rect(cx + 2, 34, 3, 9, UC.skinShade);
    c.rect(cx - 4, 34, 1, 9, UC.skin);
    c.rect(cx + 4, 34, 1, 9, UC.skin);
    c.rect(cx - 7, 38, 3, 5, f.light);
    c.rect(cx + 5, 38, 3, 5, f.light);
    c.rect(cx - 4, 42, 3, 1, UC.gold);
    c.rect(cx + 2, 42, 3, 1, UC.gold);
  }
  if (family === 'emperor') {
    c.line(cx - 5, 29, cx - 6, 42, UC.gold, 1);
    c.line(cx + 4, 29, cx + 5, 42, UC.gold, 1);
    c.hline(42, cx - 7, cx + 6, UC.gold);
    c.set(cx - 2, 36, UC.gold);
    c.set(cx + 1, 36, UC.gold);
  }
  if (family === 'wizard') {
    c.set(cx - 4, 32, UC.goldLight);
    c.set(cx + 3, 35, UC.goldLight);
    c.set(cx - 1, 39, UC.gold);
    c.set(cx + 5, 30, UC.white);
  }
  if (family === 'civilian') {
    c.rect(cx - 5, 29, 10, 2, f.main);
    c.set(cx - 2, 29, f.light);
  }
}

function drawRobeTorso(c, f, family, facing, mounted, top) {
  const cx = CX;
  c.rect(cx - 5, top, 10, 12, f.main);
  if (mounted) {
    c.rect(cx - 7, top + 2, 3, 7, f.main);
    c.rect(cx + 5, top + 2, 3, 7, f.main);
    c.rect(cx - 7, top + 9, 3, 1, f.trim);
    c.rect(cx + 5, top + 9, 3, 1, f.trim);
  } else {
    c.rect(cx - 7, top + 2, 3, 9, f.main);
    c.rect(cx + 5, top + 2, 3, 9, f.main);
    c.rect(cx - 7, top + 11, 3, 1, f.trim);
    c.rect(cx + 5, top + 11, 3, 1, f.trim);
  }
  c.set(cx - 3, top, UC.white);
  c.set(cx + 2, top, UC.white);
  c.line(cx - 3, top, cx, top + 3, UC.white, 1);
  c.line(cx + 3, top, cx, top + 3, UC.white, 1);
  c.vline(cx, top + 4, top + 9, f.trim);
  c.rect(cx - 5, top + 9, 10, 2, f.dark);
  c.rect(cx - 2, top + 9, 4, 2, f.trim);
  c.rect(cx - 7, top + 11, 2, 2, UC.skin);
  c.rect(cx + 6, top + 11, 2, 2, UC.skin);

  switch (family) {
    case 'taoist': {
      c.rect(cx - 2, top + 3, 4, 5, UC.white);
      c.set(cx - 1, top + 4, UC.red);
      c.set(cx, top + 5, UC.red);
      c.set(cx + 1, top + 6, UC.red);
      break;
    }
    case 'fengshui': {
      drawTrigram(c, cx, top + 5);
      break;
    }
    case 'emperor': {
      c.hline(top + 2, cx - 5, cx + 4, UC.gold);
      c.hline(top + 8, cx - 5, cx + 4, UC.gold);
      c.ellipse(cx, top + 5, 2, 2, UC.gold);
      c.set(cx, top + 5, UC.red);
      break;
    }
    case 'wizard': {
      c.set(cx - 3, top + 3, UC.goldLight);
      c.set(cx + 2, top + 6, UC.goldLight);
      c.set(cx - 1, top + 8, UC.gold);
      break;
    }
    case 'strategist': {
      c.rect(cx - 1, top + 2, 2, 2, UC.gold);
      break;
    }
    case 'dancer': {
      c.hline(top + 2, cx - 4, cx + 3, f.trim);
      c.set(cx, top + 4, UC.gold);
      c.set(cx - 2, top + 6, UC.goldLight);
      break;
    }
    case 'civilian': {
      c.rect(cx - 5, top + 7, 10, 2, f.main);
      break;
    }
    default:
      break;
  }
}

function drawArmourTorso(c, f, family, facing, mounted, top, height) {
  const cx = CX;
  const sleeveless = family === 'navy' || family === 'martial';
  const ragged = family === 'bandit';
  const main = ragged ? UC.leather : f.main;
  const light = ragged ? UC.leatherLight : f.light;
  const dark = ragged ? UC.leatherDark : f.dark;
  c.rect(cx - 1, top - 2, 3, 2, UC.skinShade);

  if (sleeveless) {
    c.rect(cx - 4, top + 1, 8, height - 3, UC.skinShade);
    c.rect(cx - 4, top + 1, 8, 1, UC.skin);
    c.rect(cx - 5, top + 1, 2, height - 3, main);
    c.rect(cx + 4, top + 1, 2, height - 3, main);
    c.rect(cx - 5, top, 10, 2, main);
    c.hline(top, cx - 5, cx + 4, light);
    c.rect(cx - 7, top + 2, 3, 7, UC.skin);
    c.rect(cx + 5, top + 2, 3, 7, UC.skin);
    c.rect(cx - 7, top + 8, 3, 1, UC.skinShade);
    c.rect(cx + 5, top + 8, 3, 1, UC.skinShade);
    c.rect(cx - 5, top + height - 2, 10, 2, UC.leatherDark);
    c.rect(cx - 1, top + height - 2, 2, 2, UC.gold);
    if (family === 'martial') {
      c.rect(cx - 2, top + 3, 2, 2, f.main);
      c.rect(cx + 1, top + 5, 1, 1, f.main);
    } else {
      c.vline(cx, top + 2, top + height - 3, f.main);
      c.rect(cx - 2, top + 3, 4, 2, f.main);
    }
    return;
  }

  c.rect(cx - 5, top, 10, height, main);
  if (ragged) {
    c.line(cx - 5, top + 1, cx + 4, top + height - 3, f.main, 2);
    c.line(cx - 5, top + 1, cx + 4, top + height - 3, f.light, 1);
    c.rect(cx - 5, top, 10, 2, light);
    for (let x = cx - 5; x <= cx + 4; x += 2) c.set(x, top + height - 1, UC.leatherDark);
    c.set(cx - 3, top + 3, UC.leatherDark);
    c.set(cx + 2, top + 6, UC.leatherDark);
  } else {
    c.rect(cx - 5, top, 10, 2, light);
    c.rect(cx - 3, top + 3, 6, 5, light);
    c.vline(cx - 5, top + 1, top + height - 2, dark);
    c.vline(cx + 4, top + 1, top + height - 2, dark);
    c.vline(cx, top + 2, top + 6, dark);
  }

  if (family === 'lord' || family === 'xiliang') {
    c.hline(top + 8, cx - 5, cx + 4, UC.gold);
    c.hline(top + 7, cx - 5, cx + 4, light);
  }
  if (family === 'xiliang') {
    c.rect(cx - 6, top, 12, 2, UC.white);
    c.set(cx - 6, top + 1, UC.white);
    c.set(cx + 5, top + 1, UC.white);
  }
  c.rect(cx - 5, top + height - 2, 10, 2, UC.leatherDark);
  c.rect(cx - 1, top + height - 2, 2, 2, UC.gold);
  c.ellipse(cx - 6, top + 1, 3, 2, dark);
  c.ellipse(cx + 5, top + 1, 3, 2, dark);
  c.set(cx - 7, top + 1, light);
  c.set(cx + 6, top + 1, light);
  c.rect(cx - 8, top + 2, 3, 7, dark);
  c.rect(cx + 5, top + 2, 3, 7, dark);
  c.rect(cx - 8, top + 9, 2, 2, UC.skin);
  c.rect(cx + 6, top + 9, 2, 2, UC.skin);
}

function drawLegs(c, f, family, facing, mounted) {
  const cx = CX;
  if (mounted) {
    c.rect(cx - 6, 24, 4, 5, f.deeper);
    c.rect(cx + 2, 24, 4, 5, f.deeper);
    c.rect(cx - 7, 28, 3, 3, UC.leatherDark);
    c.rect(cx + 4, 28, 3, 3, UC.leatherDark);
    c.hline(28, cx - 6, cx - 4, UC.leather);
    c.hline(28, cx + 4, cx + 6, UC.leather);
    if (facing === 'right') {
      c.rect(cx - 5, 24, 4, 5, f.dark);
      c.rect(cx - 6, 28, 3, 3, UC.leatherDark);
    }
    return;
  }
  if (ROBED.has(family)) {
    c.rect(cx - 3, 44, 3, 2, UC.leatherDark);
    c.rect(cx + 1, 44, 3, 2, UC.leatherDark);
    return;
  }
  c.rect(cx - 4, 28, 3, 12, f.deeper);
  c.rect(cx + 1, 28, 3, 12, f.deeper);
  c.rect(cx - 4, 29, 1, 9, f.dark);
  c.rect(cx + 3, 29, 1, 9, f.dark);
  c.rect(cx - 4, 33, 3, 1, f.main);
  c.rect(cx + 1, 33, 3, 1, f.main);
  c.rect(cx - 5, 40, 5, 6, UC.leatherDark);
  c.rect(cx, 40, 5, 6, UC.leatherDark);
  c.vline(cx, 40, 45, UC.outline);
  c.hline(41, cx - 4, cx - 2, UC.leather);
  c.hline(41, cx + 1, cx + 3, UC.leather);
  c.hline(45, cx - 5, cx - 1, UC.leatherLight);
  c.hline(45, cx, cx + 4, UC.leatherLight);
  c.set(cx - 5, 40, UC.leather);
  c.set(cx + 4, 40, UC.leather);
}

function drawQuiver(c, f, facing) {
  const cx = CX;
  if (facing === 'up') {
    c.rect(cx - 3, 17, 6, 9, UC.leatherDark);
    c.rect(cx - 2, 18, 4, 7, UC.leather);
    for (const x of [cx - 2, cx, cx + 2]) {
      c.vline(x, 13, 17, UC.woodLight);
      c.set(x, 12, UC.metalLight);
      c.set(x + 1, 14, UC.white);
    }
  } else if (facing === 'down') {
    c.rect(cx + 2, 17, 3, 7, UC.leatherDark);
    c.rect(cx + 3, 18, 1, 5, UC.leather);
    c.vline(cx + 4, 14, 18, UC.woodLight);
    c.set(cx + 4, 13, UC.metalLight);
    c.set(cx + 5, 15, UC.white);
  } else {
    c.rect(cx - 4, 17, 3, 8, UC.leatherDark);
    c.rect(cx - 3, 18, 1, 6, UC.leather);
    c.vline(cx - 5, 13, 18, UC.woodLight);
    c.set(cx - 5, 12, UC.metalLight);
    c.set(cx - 6, 14, UC.white);
  }
}

// -- held weapons / props ---------------------------------------------------

function drawSword(c, f, facing, { gold = false, short = false } = {}) {
  const cx = CX;
  const guard = gold ? UC.gold : UC.metalDark;
  if (facing === 'right') {
    c.line(20, 27, 23, 24, UC.leatherDark, 2);
    c.line(22, 24, 25, 22, guard, 2);
    c.line(24, 22, short ? 29 : 30, short ? 16 : 13, UC.metal, 2);
    c.line(25, 21, short ? 29 : 30, short ? 15 : 12, UC.metalLight, 1);
    c.set(20, 28, UC.gold);
  } else {
    if (short) {
      // Held clear of the sleeve so the 1px outline separates blade and body.
      c.rect(25, 23, 2, 3, UC.leatherDark);
      c.rect(24, 22, 3, 1, guard);
      c.rect(25, 14, 2, 8, UC.metal);
      c.vline(26, 15, 21, UC.metalLight);
      c.set(25, 13, UC.metal);
      c.set(26, 13, UC.metalLight);
      c.set(25, 26, UC.gold);
      c.rect(23, 24, 2, 2, UC.skin);
    } else {
      c.rect(23, 23, 2, 4, UC.leatherDark);
      c.rect(22, 22, 4, 1, guard);
      c.rect(23, 11, 2, 11, UC.metal);
      c.vline(24, 12, 21, UC.metalLight);
      c.set(23, 10, UC.metal);
      c.set(24, 10, UC.metalLight);
      c.set(23, 27, UC.gold);
      c.rect(22, 24, 2, 2, UC.skin);
    }
  }
}

function drawShield(c, f, facing) {
  const cx = CX;
  if (facing === 'right') {
    c.ellipse(27, 25, 4, 6, f.dark);
    c.ellipse(27, 25, 3, 5, f.main);
    c.ellipse(27, 25, 1.5, 2, UC.metal);
    c.vline(23, 20, 30, UC.metalDark);
    c.set(29, 21, f.light);
    c.set(29, 27, f.light);
  } else {
    c.ellipse(7, 25, 5, 7, f.dark);
    c.ellipse(7, 25, 4, 6, f.main);
    c.ellipse(7, 25, 1.5, 2, UC.metal);
    c.hline(19, 4, 10, f.light);
    c.hline(30, 4, 10, f.deeper);
    c.set(4, 21, f.trim);
    c.set(9, 21, f.trim);
  }
}

function drawSpear(c, f, facing) {
  const cx = CX;
  if (facing === 'right') {
    c.line(8, 44, 29, 6, UC.wood, 2);
    c.line(9, 43, 29, 7, UC.woodLight, 1);
    c.rect(28, 2, 2, 5, UC.metal);
    c.set(29, 1, UC.metalLight);
    c.rect(26, 8, 3, 2, UC.red);
    c.set(25, 10, UC.redDark);
    c.line(20, 29, 22, 27, UC.leatherDark, 2);
  } else {
    c.vline(26, 8, 43, UC.wood);
    c.vline(25, 9, 42, UC.woodLight);
    c.rect(25, 4, 2, 4, UC.metal);
    c.set(25, 3, UC.metal);
    c.set(26, 3, UC.metalLight);
    c.rect(24, 9, 3, 2, UC.red);
    c.set(24, 11, UC.redDark);
    c.rect(24, 24, 2, 3, UC.leatherDark);
    c.rect(24, 24, 2, 1, UC.skin);
  }
}

function drawBow(c, f, facing) {
  const cx = CX;
  if (facing === 'right') {
    for (let i = 0; i <= 16; i++) {
      const t = i / 16;
      const x = 26 + Math.round(2.5 * Math.sin(Math.PI * t));
      const y = 13 + i;
      c.set(x, y, UC.bowDark);
      c.set(x + 1, y, UC.bow);
    }
    c.vline(25, 13, 29, UC.metalLight);
    c.hline(22, 24, 31, UC.woodLight);
    c.set(31, 22, UC.metalLight);
    c.set(30, 21, UC.white);
    c.line(21, 22, 25, 24, f.dark, 2);
    c.rect(24, 23, 2, 2, UC.skin);
  } else {
    for (let i = 0; i <= 16; i++) {
      const t = i / 16;
      const x = 25 + Math.round(3 * Math.sin(Math.PI * t));
      const y = 13 + i;
      c.set(x, y, UC.bowDark);
      c.set(x - 1, y, UC.bow);
    }
    c.vline(23, 13, 29, UC.metalLight);
    c.rect(21, 22, 3, 2, UC.skin);
    c.rect(24, 20, 2, 3, UC.leatherDark);
  }
}

function drawFan(c, f, facing) {
  const cx = CX;
  const fx = facing === 'right' ? 26 : 26;
  const fy = facing === 'right' ? 16 : 18;
  c.line(21, 21, fx - 2, fy + 2, f.dark, 2);
  c.rect(fx - 2, fy + 1, 2, 2, UC.skin);
  c.ellipse(fx, fy, 4, 3, f.trim);
  c.ellipse(fx, fy, 3, 2, UC.white);
  c.line(fx - 2, fy + 2, fx, fy - 2, UC.hood, 1);
  c.line(fx, fy + 2, fx, fy - 2, UC.hood, 1);
  c.line(fx + 2, fy + 2, fx, fy - 2, UC.hood, 1);
  c.vline(fx - 1, fy + 2, fy + 4, UC.woodDark);
  c.set(fx + 1, fy - 1, f.light);
}

function drawStaff(c, f, facing) {
  const cx = CX;
  if (facing === 'right') {
    c.line(9, 44, 29, 9, UC.wood, 2);
    c.line(10, 43, 29, 10, UC.woodLight, 1);
    c.ellipse(29, 7, 2, 2, UC.woodLight);
    c.set(29, 4, UC.gold);
    c.hline(30, 27, 29, f.trim);
    c.line(19, 31, 21, 29, UC.leatherDark, 2);
  } else {
    c.line(21, 22, 25, 22, f.dark, 2);
    c.rect(24, 21, 2, 2, UC.skin);
    c.vline(25, 8, 42, UC.wood);
    c.vline(26, 9, 41, UC.woodDark);
    c.ellipse(25, 6, 2, 2, UC.woodLight);
    c.set(25, 4, UC.gold);
    c.hline(12, 24, 26, UC.leatherDark);
    c.hline(34, 24, 26, f.trim);
    c.rect(24, 24, 2, 2, UC.skin);
  }
}

function drawDao(c, f, facing) {
  const cx = CX;
  if (facing === 'right') {
    c.line(21, 27, 24, 25, UC.leatherDark, 2);
    c.set(20, 28, UC.gold);
    c.line(23, 24, 25, 23, UC.gold, 2);
    c.line(24, 22, 27, 19, UC.metal, 2);
    c.line(26, 20, 30, 17, UC.metal, 2);
    c.line(25, 19, 29, 16, UC.metalLight, 1);
    c.set(30, 16, UC.metalLight);
  } else {
    c.rect(24, 24, 2, 4, UC.leatherDark);
    c.set(23, 28, UC.gold);
    c.rect(23, 23, 4, 1, UC.gold);
    c.line(25, 22, 28, 19, UC.metal, 2);
    c.line(27, 20, 30, 17, UC.metal, 2);
    c.line(25, 21, 29, 17, UC.metalLight, 1);
    c.set(30, 16, UC.metalLight);
    c.set(24, 25, UC.skin);
  }
}

function drawTrident(c, f, facing) {
  if (facing === 'right') {
    c.line(9, 44, 27, 13, UC.woodDark, 2);
    c.line(10, 43, 27, 14, UC.woodLight, 1);
    c.line(27, 13, 29, 4, UC.metal, 2);
    c.line(27, 14, 24, 7, UC.metal, 1);
    c.line(27, 14, 30, 8, UC.metal, 1);
    c.set(24, 5, UC.metalLight);
    c.set(30, 6, UC.metalLight);
    c.set(29, 2, UC.metalLight);
    c.line(20, 30, 23, 28, UC.leatherDark, 2);
  } else {
    c.vline(26, 10, 43, UC.wood);
    c.vline(25, 11, 42, UC.woodLight);
    c.rect(22, 10, 9, 1, UC.metal);
    c.vline(26, 3, 10, UC.metal);
    c.set(26, 2, UC.metalLight);
    c.vline(22, 6, 10, UC.metal);
    c.vline(30, 6, 10, UC.metal);
    c.set(22, 5, UC.metalLight);
    c.set(30, 5, UC.metalLight);
    c.rect(24, 24, 2, 3, UC.skin);
  }
}

function drawRibbons(c, f, facing) {
  if (facing === 'right') {
    c.line(18, 22, 12, 18, f.trim, 1);
    c.line(12, 18, 8, 20, f.light, 1);
    c.line(8, 20, 5, 15, f.trim, 1);
    c.set(4, 13, f.light);
    c.line(17, 26, 10, 29, f.trim, 1);
    c.line(10, 29, 5, 27, f.light, 1);
    c.line(22, 22, 28, 16, f.trim, 1);
    c.line(28, 16, 31, 18, f.light, 1);
    c.line(14, 6, 10, 3, f.light, 1);
    c.line(18, 6, 22, 4, f.trim, 1);
  } else {
    c.line(22, 23, 28, 19, f.trim, 1);
    c.line(28, 19, 31, 13, f.light, 1);
    c.line(31, 13, 28, 9, f.trim, 1);
    c.line(10, 23, 5, 18, f.trim, 1);
    c.line(5, 18, 2, 12, f.light, 1);
    c.line(2, 12, 5, 8, f.trim, 1);
    c.line(14, 6, 10, 3, f.light, 1);
    c.line(18, 6, 22, 4, f.trim, 1);
    c.set(30, 7, UC.white);
    c.set(3, 12, UC.white);
  }
}

function drawHeldItem(c, f, family, facing) {
  switch (family) {
    case 'lord':
      drawSword(c, f, facing, { gold: true });
      break;
    case 'infantry':
      drawShield(c, f, facing);
      drawSword(c, f, facing, { short: true });
      break;
    case 'cavalry':
    case 'xiliang':
      drawSpear(c, f, facing);
      break;
    case 'archer':
    case 'horseArcher':
      drawBow(c, f, facing);
      break;
    case 'martial':
      drawStaff(c, f, facing);
      break;
    case 'bandit':
      drawDao(c, f, facing);
      break;
    case 'strategist':
    case 'horseStrategist':
      drawFan(c, f, facing);
      break;
    case 'taoist':
    case 'fengshui':
      drawSword(c, f, facing, { short: true });
      break;
    case 'dancer':
      drawRibbons(c, f, facing);
      break;
    case 'navy':
      drawTrident(c, f, facing);
      break;
    default:
      break;
  }
}

// -- special bodies ---------------------------------------------------------

function drawBeast(c, f, rng, facing) {
  const cx = CX;
  const fur = UC.fur;
  const furL = UC.furLight;
  const furD = UC.furDark;
  if (facing === 'down') {
    for (const x of [7, 12, 19, 24]) {
      c.rect(x, 36, 3, 8, furD);
      c.rect(x, 43, 4, 3, furD);
      c.set(x + 1, 45, UC.leatherDark);
      c.set(x, 45, UC.sack);
      c.set(x + 2, 45, UC.sack);
    }
    c.ellipse(cx, 31, 10, 9, fur);
    c.ellipse(cx, 34, 7, 5, furL);
    c.ellipse(cx - 3, 27, 4, 2, furD);
    c.rect(cx - 8, 28, 16, 2, f.main);
    c.hline(28, cx - 8, cx + 7, f.light);
    c.ellipse(cx, 17, 7, 7, fur);
    c.ellipse(cx, 20, 4, 3, furL);
    c.set(cx - 1, 21, UC.outline);
    c.set(cx + 1, 21, UC.outline);
    c.set(cx - 4, 15, UC.outline);
    c.set(cx + 3, 15, UC.outline);
    c.hline(23, cx - 2, cx + 2, UC.outline);
    c.set(cx - 2, 24, UC.white);
    c.set(cx + 2, 24, UC.white);
    c.ellipse(cx - 5, 9, 3, 3, fur);
    c.ellipse(cx + 5, 9, 3, 3, fur);
    c.ellipse(cx - 5, 9, 1.5, 1.5, furD);
    c.ellipse(cx + 5, 9, 1.5, 1.5, furD);
    c.ellipse(cx - 2, 12, 2, 2, furL);
    c.rect(cx - 5, 23, 10, 2, f.main);
    c.set(cx - 5, 23, f.light);
    c.set(cx + 4, 23, f.light);
  } else if (facing === 'up') {
    for (const x of [7, 12, 19, 24]) {
      c.rect(x, 36, 3, 8, furD);
      c.rect(x, 43, 4, 3, furD);
    }
    c.ellipse(cx, 31, 10, 9, fur);
    c.ellipse(cx, 28, 7, 4, furL);
    c.ellipse(cx, 33, 6, 4, furD);
    c.ellipse(cx, 17, 7, 7, fur);
    c.ellipse(cx - 5, 9, 3, 3, fur);
    c.ellipse(cx + 5, 9, 3, 3, fur);
    c.ellipse(cx - 5, 9, 1.5, 1.5, furD);
    c.ellipse(cx + 5, 9, 1.5, 1.5, furD);
    c.ellipse(cx - 2, 13, 3, 2, furD);
    c.rect(cx - 1, 36, 3, 8, furD);
    c.set(cx, 45, UC.leatherDark);
    c.rect(cx - 5, 23, 10, 2, f.main);
    c.rect(cx - 8, 28, 16, 2, f.main);
    c.hline(28, cx - 8, cx + 7, f.light);
    c.vline(cx, 29, 34, f.trim);
  } else {
    const legs = [6, 10, 18, 22];
    legs.forEach((x, i) => {
      c.rect(x, 36, 2, 9, i === 0 || i === 3 ? furD : fur);
      c.rect(x, 44, 3, 2, furD);
      c.set(x, 45, UC.sack);
    });
    c.ellipse(13, 32, 9, 7, fur);
    c.ellipse(13, 34, 7, 4, furL);
    c.ellipse(9, 29, 4, 2, furD);
    c.ellipse(23, 17, 6, 6, fur);
    c.ellipse(23, 20, 3, 2, furL);
    c.rect(28, 18, 3, 3, furL);
    c.set(30, 18, UC.outline);
    c.set(29, 21, UC.white);
    c.set(26, 16, UC.outline);
    c.ellipse(22, 11, 2, 2, fur);
    c.ellipse(22, 11, 1, 1, furD);
    c.ellipse(27, 12, 2, 2, fur);
    c.ellipse(27, 12, 1, 1, furD);
    c.ellipse(21, 22, 4, 3, fur);
    c.line(5, 27, 3, 33, furD, 2);
    c.set(3, 35, furD);
    c.rect(9, 26, 8, 2, f.main);
    c.rect(10, 25, 6, 2, f.light);
  }
}

function drawPuppet(c, f, rng, facing) {
  const cx = CX;
  const base = UC.clay;
  const light = UC.clayLight;
  const dark = UC.clayDark;
  if (facing === 'down') {
    c.rect(11, 31, 4, 12, base);
    c.rect(17, 31, 4, 12, base);
    c.rect(10, 41, 5, 5, dark);
    c.rect(17, 41, 5, 5, dark);
    c.hline(45, 10, 14, UC.clayDark);
    c.hline(45, 17, 21, UC.clayDark);
    c.rect(10, 16, 12, 15, base);
    c.rect(12, 18, 8, 9, light);
    c.rect(13, 19, 6, 2, f.main);
    c.rect(14, 21, 4, 2, f.dark);
    c.rect(7, 17, 3, 7, base);
    c.ellipse(8, 25, 2, 2, dark);
    c.rect(7, 26, 3, 6, base);
    c.rect(22, 17, 3, 7, base);
    c.ellipse(23, 25, 2, 2, dark);
    c.rect(22, 26, 3, 6, base);
    c.rect(10, 4, 12, 12, base);
    c.rect(12, 6, 8, 6, light);
    c.vline(16, 4, 15, dark);
    c.hline(10, 10, 21, dark);
    c.rect(13, 9, 2, 2, UC.outline);
    c.rect(17, 9, 2, 2, UC.outline);
    c.rect(14, 13, 4, 1, dark);
    c.rect(11, 15, 10, 2, f.main);
    c.set(12, 15, f.light);
    c.set(20, 15, f.light);
    c.rect(9, 6, 1, 6, dark);
    c.rect(22, 6, 1, 6, dark);
  } else if (facing === 'up') {
    c.rect(11, 31, 4, 12, base);
    c.rect(17, 31, 4, 12, base);
    c.rect(10, 41, 5, 5, dark);
    c.rect(17, 41, 5, 5, dark);
    c.rect(10, 16, 12, 15, base);
    c.rect(12, 18, 8, 9, dark);
    c.rect(13, 19, 6, 3, f.main);
    c.rect(7, 17, 3, 7, base);
    c.ellipse(8, 25, 2, 2, dark);
    c.rect(7, 26, 3, 6, base);
    c.rect(22, 17, 3, 7, base);
    c.ellipse(23, 25, 2, 2, dark);
    c.rect(22, 26, 3, 6, base);
    c.rect(10, 4, 12, 12, base);
    c.rect(12, 6, 8, 6, dark);
    c.vline(16, 4, 15, dark);
    c.hline(10, 10, 21, dark);
    c.rect(11, 15, 10, 2, f.main);
    c.set(12, 15, f.light);
    c.set(20, 15, f.light);
  } else {
    c.rect(12, 31, 4, 12, base);
    c.rect(19, 31, 4, 12, base);
    c.rect(11, 41, 5, 5, dark);
    c.rect(19, 41, 5, 5, dark);
    c.rect(11, 16, 11, 15, base);
    c.rect(13, 18, 6, 9, light);
    c.rect(13, 19, 5, 2, f.main);
    c.rect(7, 17, 3, 7, base);
    c.ellipse(8, 25, 2, 2, dark);
    c.rect(7, 26, 3, 6, base);
    c.rect(10, 4, 12, 12, base);
    c.rect(12, 6, 8, 6, light);
    c.vline(16, 4, 15, dark);
    c.hline(9, 13, 19, dark);
    c.rect(15, 9, 2, 2, UC.outline);
    c.rect(17, 13, 2, 1, dark);
    c.rect(11, 15, 11, 2, f.main);
    c.rect(22, 17, 3, 7, base);
    c.ellipse(23, 25, 2, 2, dark);
    c.rect(22, 26, 3, 6, base);
  }
}

function drawSiege(c, f, rng, facing) {
  if (facing === 'right') {
    for (const wx of [9, 21]) {
      c.ellipse(wx + 1, 41, 4.5, 4.5, UC.leatherDark);
      c.ellipse(wx, 40, 4, 4, UC.wood);
      c.ellipse(wx, 40, 2, 2, UC.woodDark);
      c.set(wx, 40, UC.gold);
      c.line(wx, 37, wx, 43, UC.woodLight, 1);
      c.line(wx - 3, 40, wx + 3, 40, UC.woodLight, 1);
    }
    c.rect(5, 31, 20, 7, UC.wood);
    c.rect(5, 31, 20, 2, UC.woodLight);
    c.hline(37, 5, 24, UC.woodDark);
    c.rect(5, 31, 2, 7, UC.woodDark);
    c.line(14, 31, 26, 14, UC.wood, 2);
    c.line(15, 31, 26, 15, UC.woodLight, 1);
    c.ellipse(26, 13, 3, 3, UC.woodDark);
    c.ellipse(26, 13, 2, 2, UC.wood);
    c.line(18, 31, 18, 22, UC.woodDark, 2);
    c.line(18, 22, 25, 22, UC.wood, 1);
    c.vline(4, 12, 30, UC.woodDark);
    c.rect(2, 12, 3, 6, f.main);
    c.hline(12, 2, 4, f.light);
    c.set(3, 11, UC.gold);
    c.hline(38, 5, 24, f.dark);
  } else {
    // Front/back view: draw the two wheels first, then the cart bed over them.
    for (const wx of [4, 27]) {
      c.ellipse(wx + 1, 41, 4.5, 4.5, UC.leatherDark);
      c.ellipse(wx, 40, 4, 4, UC.wood);
      c.ellipse(wx, 40, 2, 2, UC.woodDark);
      c.set(wx, 40, UC.gold);
      c.line(wx, 37, wx, 43, UC.woodLight, 1);
    }
    c.rect(7, 31, 18, 8, UC.wood);
    c.rect(7, 31, 18, 2, UC.woodLight);
    c.hline(37, 7, 24, UC.woodDark);
    c.hline(34, 7, 24, UC.woodDark);
    for (let x = 10; x < 24; x += 4) c.vline(x, 33, 36, UC.woodDark);
    c.line(16, 31, 11, 12, UC.wood, 2);
    c.line(15, 31, 10, 12, UC.woodLight, 1);
    c.ellipse(10, 11, 3, 3, UC.woodDark);
    c.ellipse(10, 11, 2, 2, UC.wood);
    c.line(16, 31, 16, 19, UC.woodDark, 2);
    c.line(11, 19, 21, 19, UC.wood, 1);
    c.vline(27, 12, 30, UC.woodDark);
    c.rect(28, 12, 3, 6, f.main);
    c.set(29, 11, UC.gold);
    c.hline(38, 7, 24, f.dark);
    c.rect(16, 20, 2, 2, UC.gold);
  }
}

function drawSupply(c, f, rng, facing) {
  if (facing === 'right') {
    for (const wx of [8, 19]) {
      c.ellipse(wx + 1, 41, 4.5, 4.5, UC.leatherDark);
      c.ellipse(wx, 40, 4, 4, UC.wood);
      c.ellipse(wx, 40, 2, 2, UC.woodDark);
      c.set(wx, 40, UC.gold);
      c.line(wx, 37, wx, 43, UC.woodLight, 1);
    }
    c.rect(4, 30, 21, 9, UC.wood);
    c.rect(4, 30, 21, 2, UC.woodLight);
    c.hline(38, 4, 24, UC.woodDark);
    c.ellipse(10, 28, 5, 4, UC.sack);
    c.ellipse(18, 26, 5, 4, UC.sack);
    c.ellipse(23, 29, 4, 3, UC.sack);
    c.ellipse(9, 27, 3, 2, UC.sackDark);
    c.ellipse(17, 25, 3, 2, UC.sackDark);
    c.line(6, 29, 14, 29, UC.leatherDark, 1);
    c.line(14, 27, 22, 27, UC.leatherDark, 1);
    c.line(21, 24, 25, 18, UC.gold, 1);
    c.line(22, 24, 26, 18, UC.goldLight, 1);
    c.line(23, 24, 27, 19, UC.gold, 1);
    c.vline(3, 14, 30, UC.woodDark);
    c.rect(1, 14, 3, 5, f.main);
    c.set(2, 13, UC.gold);
    c.hline(30, 4, 24, f.dark);
    c.rect(25, 31, 4, 5, UC.woodDark);
    c.rect(26, 32, 2, 3, UC.woodLight);
    c.hline(33, 25, 28, UC.gold);
  } else {
    for (const wx of [4, 27]) {
      c.ellipse(wx + 1, 41, 4.5, 4.5, UC.leatherDark);
      c.ellipse(wx, 40, 4, 4, UC.wood);
      c.ellipse(wx, 40, 2, 2, UC.woodDark);
      c.set(wx, 40, UC.gold);
      c.line(wx, 37, wx, 43, UC.woodLight, 1);
    }
    c.rect(6, 31, 20, 7, UC.wood);
    c.rect(6, 31, 20, 2, UC.woodLight);
    c.hline(37, 6, 25, UC.woodDark);
    c.ellipse(11, 28, 5, 4, UC.sack);
    c.ellipse(19, 27, 6, 4, UC.sack);
    c.ellipse(12, 27, 3, 2, UC.sackDark);
    c.ellipse(18, 26, 3, 2, UC.sackDark);
    c.line(7, 29, 15, 29, UC.leatherDark, 1);
    c.line(15, 28, 23, 28, UC.leatherDark, 1);
    c.line(21, 25, 24, 19, UC.gold, 1);
    c.line(22, 25, 25, 19, UC.goldLight, 1);
    c.line(20, 25, 23, 19, UC.gold, 1);
    c.vline(27, 15, 30, UC.woodDark);
    c.rect(28, 15, 3, 5, f.main);
    c.set(29, 14, UC.gold);
    c.hline(30, 6, 25, f.dark);
    c.rect(9, 31, 4, 5, UC.woodDark);
    c.rect(10, 32, 2, 3, UC.woodLight);
    c.hline(33, 9, 12, UC.gold);
  }
}

// -- assembly ---------------------------------------------------------------

function drawSoldier(c, f, family, rng, facing, mounted) {
  const cx = CX;
  const top = mounted ? 14 : 16;
  drawLegs(c, f, family, facing, mounted);
  if (ROBED.has(family) && !mounted) drawRobeSkirt(c, f, family, facing);
  if (ROBED.has(family)) drawRobeTorso(c, f, family, facing, mounted, top);
  else drawArmourTorso(c, f, family, facing, mounted, top, mounted ? 11 : 12);
  drawHead(c, f, family, rng, facing, mounted);
  if (family === 'archer' || family === 'horseArcher') drawQuiver(c, f, facing);
  if (family === 'navy') {
    c.rect(cx - 3, 37, 2, 6, UC.skin);
    c.rect(cx + 1, 37, 2, 6, UC.skin);
  }
}

function buildUnit(factionId, family, dir) {
  const f = TEAM[factionId];
  const facing = dir === 'left' ? 'right' : dir;
  const rng = new Rng(`unit|${factionId}|${family}|${facing}`);
  const c = new Canvas(UNIT_W, UNIT_H);
  const mounted = MOUNTED.has(family);

  if (family === 'beast') {
    drawBeast(c, f, rng, facing);
  } else if (family === 'puppet') {
    drawPuppet(c, f, rng, facing);
  } else if (family === 'siege') {
    drawSiege(c, f, rng, facing);
  } else if (family === 'supply') {
    drawSupply(c, f, rng, facing);
  } else {
    if (mounted) drawMount(c, f, rng, facing);
    if (family === 'lord') drawCape(c, f, facing, false);
    drawSoldier(c, f, family, rng, facing, mounted);
    if (family === 'lord') drawCape(c, f, facing, true);
    drawHeldItem(c, f, family, facing);
  }

  c.outline(UC.outline);
  return dir === 'left' ? c.mirrorX() : c;
}

// ---------------------------------------------------------------------------
// Contact sheet (all 252 sprites at 2x, labelled)
// ---------------------------------------------------------------------------

// 3x5 pixel font, uppercase only. Good enough for generated review labels.
const FONT = {
  A: ['010', '101', '111', '101', '101'],
  B: ['110', '101', '110', '101', '110'],
  C: ['011', '100', '100', '100', '011'],
  D: ['110', '101', '101', '101', '110'],
  E: ['111', '100', '110', '100', '111'],
  F: ['111', '100', '110', '100', '100'],
  G: ['011', '100', '101', '101', '011'],
  H: ['101', '101', '111', '101', '101'],
  I: ['111', '010', '010', '010', '111'],
  J: ['001', '001', '001', '101', '010'],
  K: ['101', '101', '110', '101', '101'],
  L: ['100', '100', '100', '100', '111'],
  M: ['101', '111', '111', '101', '101'],
  N: ['110', '101', '101', '101', '101'],
  O: ['010', '101', '101', '101', '010'],
  P: ['110', '101', '110', '100', '100'],
  Q: ['010', '101', '101', '110', '011'],
  R: ['110', '101', '110', '101', '101'],
  S: ['011', '100', '010', '001', '110'],
  T: ['111', '010', '010', '010', '010'],
  U: ['101', '101', '101', '101', '111'],
  V: ['101', '101', '101', '101', '010'],
  W: ['101', '101', '111', '111', '101'],
  X: ['101', '101', '010', '101', '101'],
  Y: ['101', '101', '010', '010', '010'],
  Z: ['111', '001', '010', '100', '111'],
  0: ['111', '101', '101', '101', '111'],
  1: ['010', '110', '010', '010', '111'],
  2: ['110', '001', '010', '100', '111'],
  3: ['110', '001', '010', '001', '110'],
  4: ['101', '101', '111', '001', '001'],
  5: ['111', '100', '110', '001', '110'],
  6: ['011', '100', '111', '101', '111'],
  7: ['111', '001', '010', '010', '010'],
  8: ['111', '101', '111', '101', '111'],
  9: ['111', '101', '111', '001', '110'],
  '-': ['000', '000', '111', '000', '000'],
  ' ': ['000', '000', '000', '000', '000'],
  '.': ['000', '000', '000', '000', '010'],
  '/': ['001', '001', '010', '100', '100'],
  ':': ['000', '010', '000', '010', '000'],
  '+': ['000', '010', '111', '010', '000'],
  '(': ['001', '010', '010', '010', '001'],
  ')': ['100', '010', '010', '010', '100'],
};

function textWidth(text, scale) {
  return Math.max(0, text.length * 4 * scale - scale);
}

function drawText(c, text, x, y, color, scale = 1) {
  let cx = x;
  for (const raw of text.toUpperCase()) {
    const glyph = FONT[raw] ?? FONT[' '];
    for (let gy = 0; gy < 5; gy++) {
      for (let gx = 0; gx < 3; gx++) {
        if (glyph[gy][gx] === '1') c.rect(cx + gx * scale, y + gy * scale, scale, scale, color);
      }
    }
    cx += 4 * scale;
  }
  return cx;
}

const SHEET_BG = col('#1d2027');
const SHEET_ROW_A = col('#23272f');
const SHEET_ROW_B = col('#20242b');
const SHEET_GRID = col('#363b46');
const SHEET_GROUP = col('#484f5e');
const SHEET_LABEL = col('#e8e6df');
const SHEET_MUTED = col('#9aa3b2');
const FACTION_HEADER = {
  cao: col('#7fa8d8'),
  enemy: col('#e8c95a'),
  ally: col('#8fbf8f'),
};
const FACTION_SWATCH = { cao: TEAM.cao.main, enemy: TEAM.enemy.main, ally: TEAM.ally.main };

function buildContactSheet(units) {
  const scale = 2;
  const cellW = UNIT_W * scale + 4;
  const cellH = UNIT_H * scale + 4;
  const gapX = 4;
  const gapY = 6;
  const pad = 14;
  const labelW = 150;
  const groupW = 4 * cellW + 3 * gapX;
  const width = pad * 2 + labelW + 3 * groupW + 2 * 8;
  const headerH = 78;
  const rowH = cellH + gapY;
  const height = pad * 2 + headerH + FAMILIES.length * rowH - gapY;

  const c = new Canvas(width, height);
  c.rect(0, 0, width, height, SHEET_BG);

  // Title
  drawText(c, 'LEGEND OF CAO CAO - PROCEDURAL UNIT SPRITES', pad, pad, SHEET_LABEL, 3);
  drawText(
    c,
    '3 FACTIONS X 21 FAMILIES X 4 DIRECTIONS = 252 SPRITES - 32X48 SOURCE - SHOWN AT 2X',
    pad,
    pad + 22,
    SHEET_MUTED,
    1,
  );

  const gridTop = pad + 40;
  const groupStart = (gi) => pad + labelW + gi * (groupW + 8);

  // Faction group headers
  FACTIONS.forEach((faction, gi) => {
    const gx = groupStart(gi);
    drawText(c, faction.toUpperCase(), gx + groupW / 2 - textWidth(faction, 2) / 2, gridTop, FACTION_HEADER[faction], 2);
    const subtitle = faction === 'cao' ? 'STEEL BLUE' : faction === 'enemy' ? 'OCHRE' : 'GREEN';
    drawText(c, subtitle, gx + groupW / 2 - textWidth(subtitle, 1) / 2, gridTop + 12, SHEET_MUTED, 1);
    c.rect(gx, gridTop + 21, groupW, 2, FACTION_HEADER[faction]);
  });

  const dirTop = gridTop + 28;
  DIRECTIONS.forEach((dir, di) => {
    FACTIONS.forEach((faction, gi) => {
      const gx = groupStart(gi);
      const x = gx + di * (cellW + gapX);
      drawText(c, dir.toUpperCase(), x + cellW / 2 - textWidth(dir, 1) / 2, dirTop, SHEET_MUTED, 1);
    });
  });

  const tableTop = dirTop + 12;
  FAMILIES.forEach((family, fi) => {
    const rowY = tableTop + fi * rowH;
    c.rect(pad, rowY, width - pad * 2, cellH, fi % 2 ? SHEET_ROW_A : SHEET_ROW_B);
    // family label + faction swatch
    c.rect(pad + 4, rowY + cellH / 2 - 4, 8, 8, FACTION_SWATCH.cao);
    drawText(c, familyLabel(family), pad + 18, rowY + cellH / 2 - 5, SHEET_LABEL, 2);
    c.rect(pad, rowY + cellH, width - pad * 2, 1, SHEET_GRID);
    FACTIONS.forEach((faction, gi) => {
      const gx = groupStart(gi);
      const sprite = units.get(`${faction}-${family}`);
      DIRECTIONS.forEach((dir, di) => {
        const x = gx + di * (cellW + gapX);
        c.rect(x, rowY, cellW, cellH, fi % 2 ? SHEET_ROW_A : SHEET_ROW_B);
        c.hline(rowY, x, x + cellW - 1, SHEET_GRID);
        c.hline(rowY + cellH - 1, x, x + cellW - 1, SHEET_GRID);
        c.vline(x, rowY, rowY + cellH - 1, SHEET_GRID);
        c.vline(x + cellW - 1, rowY, rowY + cellH - 1, SHEET_GRID);
        if (sprite) c.blit(sprite[dir].scale(scale), x + 2, rowY + 2);
      });
    });
  });

  // Footer
  const footerY = height - pad - 10;
  drawText(
    c,
    'GENERATED BY tools/gen-assets.mjs - DO NOT EDIT - RUN "NODE tools/gen-assets.mjs" TO REGENERATE',
    pad,
    footerY,
    SHEET_MUTED,
    1,
  );
  return c;
}

// ---------------------------------------------------------------------------
// Generated documentation
// ---------------------------------------------------------------------------

const TILE_INFO = {
  plain: ['平原', 'soil with sparse grass tufts and pebbles'],
  grass: ['草原', 'denser grass, blades and patches'],
  forest: ['树林', 'dark canopy clusters with highlights'],
  mountain: ['山地', 'grey faceted boulders and scree'],
  wasteland: ['荒地', 'cracked dry earth, sparse scrub'],
  shallow: ['浅滩', 'pale blue water, ripples and stones'],
  river: ['大河', 'dark blue water with flowing waves'],
  bridge: ['桥梁', 'wooden plank deck with side rails'],
  city: ['城内', 'grey stone paving blocks'],
  house: ['民居', 'tiled roof over plaster wall and door'],
  camp: ['兵营', 'tented camp with banner and campfire'],
  tower: ['关隘', 'stone gatehouse with crenellations and arch'],
  treasure: ['宝物库', 'treasure chest with gold and sparkles'],
  wall: ['城墙', 'crenellated stone wall with arrow slit'],
};

const FAMILY_INFO = {
  lord: 'sword + plume helmet + cape',
  infantry: 'sword + round shield',
  cavalry: 'horse + spear',
  archer: 'bow + quiver + feathered cap',
  horseArcher: 'horse + bow + quiver',
  siege: 'wooden catapult cart',
  martial: 'long staff + headband tails',
  bandit: 'curved blade + face scarf',
  strategist: 'feather fan + scholar cap',
  taoist: 'short sword + talisman + hood cap',
  fengshui: 'short sword + trigram disc',
  horseStrategist: 'horse + feather fan',
  dancer: 'flowing ribbons + skirt slit',
  xiliang: 'horse + spear + fur trim + plume',
  navy: 'trident + bandana + bare arms',
  beast: 'bear-like beast with team harness',
  puppet: 'clay figure with visible joints',
  supply: 'sack cart with wheat and barrel',
  civilian: 'plain robe + straw hat + team sash',
  emperor: 'wide imperial crown + gold-trimmed robe',
  wizard: 'pointed hat, beard, starred robe',
};

function buildAssetsMarkdown(stats) {
  const lines = [];
  lines.push('# Asset pack — caocao-legend');
  lines.push('');
  lines.push('**Generated file — do not hand-edit.** Regenerate with `node tools/gen-assets.mjs`');
  lines.push('(or `npm run assets`). The generator is fully deterministic, so the same source');
  lines.push('always produces byte-identical PNGs.');
  lines.push('');
  lines.push('Spec: `docs/DATA-CONTRACT.md` §2. Generator: [`tools/gen-assets.mjs`](../../tools/gen-assets.mjs).');
  lines.push('');
  lines.push('## Summary');
  lines.push('');
  lines.push('| Kind | Count | Dimensions | Location | Bytes |');
  lines.push('| --- | ---: | --- | --- | ---: |');
  lines.push(`| Terrain tiles | ${TILE_IDS.length} | 32×32 RGBA | \`public/assets/tiles/<terrainId>.png\` | ${stats.tileBytes.toLocaleString('en-US')} |`);
  lines.push(`| Unit sprites | ${FACTIONS.length * FAMILIES.length * DIRECTIONS.length} | 32×48 RGBA | \`public/assets/units/<faction>-<family>/<dir>.png\` | ${stats.unitBytes.toLocaleString('en-US')} |`);
  lines.push(`| Contact sheet | 1 | ${stats.sheetW}×${stats.sheetH} RGBA | \`public/assets/units/contact-sheet.png\` | ${stats.sheetBytes.toLocaleString('en-US')} |`);
  lines.push('');
  lines.push(`Total generated PNG bytes: **${(stats.tileBytes + stats.unitBytes + stats.sheetBytes).toLocaleString('en-US')}**.`);
  lines.push('');
  lines.push('## Terrain tiles (32×32, `public/assets/tiles/`)');
  lines.push('');
  lines.push('All tiles are drawn with a shared 24-colour palette (within the 16–24 colour');
  lines.push('budget in the data contract) and are deterministic.');
  lines.push('');
  lines.push('| terrainId | Name | Look |');
  lines.push('| --- | --- | --- |');
  for (const id of TILE_IDS) {
    const [name, look] = TILE_INFO[id];
    lines.push(`| \`${id}\` | ${name} | ${look} |`);
  }
  lines.push('');
  lines.push('## Unit sprites (32×48, `public/assets/units/`)');
  lines.push('');
  lines.push('Path pattern: `public/assets/units/<faction>-<family>/<direction>.png` — e.g.');
  lines.push('`public/assets/units/cao-cavalry/down.png`. The renderer resolves a unit via its');
  lines.push('`spriteKey` (`${faction}-${family}`, matching `Unit.spriteKey` in `src/core/types.ts`)');
  lines.push('plus the current facing direction (`down` / `up` / `left` / `right`).');
  lines.push('');
  lines.push('### Factions and team colours');
  lines.push('');
  lines.push('| faction | Armour main | Light | Dark | Meaning |');
  lines.push('| --- | --- | --- | --- | --- |');
  const teamHex = { cao: ['#4a6fa5', '#7d9fd0', '#2b4468'], enemy: ['#c8a13a', '#e8cd72', '#87651b'], ally: ['#4f7a4f', '#7fab7f', '#315030'] };
  const teamMeaning = { cao: 'Cao Cao / player', enemy: 'enemy forces (Yellow Turbans etc.)', ally: 'allied NPCs' };
  for (const faction of FACTIONS) {
    const [main, light, dark] = teamHex[faction];
    lines.push(`| \`${faction}\` | \`${main}\` | \`${light}\` | \`${dark}\` | ${teamMeaning[faction]} |`);
  }
  lines.push('');
  lines.push('### Families (scene identity)');
  lines.push('');
  lines.push(`Each of the ${FAMILIES.length} families is generated for every faction in all`);
  lines.push(`4 directions (${FACTIONS.length * FAMILIES.length * DIRECTIONS.length} PNGs total).`);
  lines.push('');
  lines.push('| family | Silhouette / prop |');
  lines.push('| --- | --- |');
  for (const family of FAMILIES) lines.push(`| \`${family}\` | ${FAMILY_INFO[family]} |`);
  lines.push('');
  lines.push('### Directions');
  lines.push('');
  lines.push('| direction | pose |');
  lines.push('| --- | --- |');
  lines.push('| `down` | facing the camera: face, chest, front of legs |');
  lines.push('| `up` | back view: hair/back, cape, quiver |');
  lines.push('| `right` | right-facing profile |');
  lines.push('| `left` | exact horizontal mirror of `right` |');
  lines.push('');
  lines.push('Sprites are chibi-proportioned with feet anchored at the bottom centre (row 45 of');
  lines.push('48, plus the 1px outline), and every opaque region is enclosed by a 1px dark');
  lines.push('outline (`#1a1420`). Transparent background; do not add a ground shadow here —');
  lines.push('the renderer draws it per tile.');
  lines.push('');
  lines.push('## Contact sheet');
  lines.push('');
  lines.push(`\`${stats.sheetW}×${stats.sheetH}\` — \`public/assets/units/contact-sheet.png\` shows all 252 sprites at 2×, grouped by`);
  lines.push('faction and direction, with family labels. It is a review artifact only; the game');
  lines.push('does not load it. Regenerate it with the rest of the pack.');
  lines.push('');
  lines.push('## Regeneration and verification');
  lines.push('');
  lines.push('```bash');
  lines.push('node tools/gen-assets.mjs          # write all assets + docs (deterministic)');
  lines.push('node tools/gen-assets.mjs --check  # verify files on disk match the generator (exit 1 on drift)');
  lines.push('npm run assets                     # package.json wrapper for the first command');
  lines.push('```');
  lines.push('');
  lines.push('The script needs only Node.js built-ins (`node:zlib`, `node:fs`,');
  lines.push('`node:path`); there are no image libraries and no network access. It prints file');
  lines.push('counts and byte totals, then re-reads every PNG to verify signature and dimensions.');
  lines.push('');
  lines.push('### Implementation notes');
  lines.push('');
  lines.push('- PNG encoder: hand-written; RGBA8, filter type 0, `zlib.deflateSync`, CRC32 + chunk framing.');
  lines.push('- Randomness: `mulberry32` seeded from FNV-1a hashes of stable keys (`tile|<id>`,');
  lines.push('  `unit|<faction>|<family>|<facing>`). No `Math.random`, no timestamps.');
  lines.push('- Outline: silhouette dilation (8-neighbour) into transparent pixels, so every prop');
  lines.push('  and limb gets the same 1px dark edge.');
  lines.push('- Left sprites are generated by mirroring the right sprite pixel-for-pixel.');
  lines.push('');
  lines.push('## Art-direction notes and compromises');
  lines.push('');
  lines.push('- Unit sprites use a stylised top-down / three-quarter chibi view rather than a strict');
  lines.push('  90-degree overhead view; this keeps faces, weapons and team colours readable at 32×48.');
  lines.push('- Mounted `down`/`up` frames turn the horse head to the side / show the rump and braided');
  lines.push('  tail. A literal head-on horse face reads as a second character at this size, so the');
  lines.push('  three-quarter mount is a deliberate readability compromise.');
  lines.push('- The `wall` tile carries its own crenellated parapet, so stacking wall tiles vertically');
  lines.push('  repeats the battlement band. This is a single-tile art limitation; the renderer can');
  lines.push('  draw wall rows with the parapet only on the top row if a cleaner skyline is wanted.');
  lines.push('- Tiles are opaque and edge-to-edge; props are clipped at tile borders (e.g. bridge rails,');
  lines.push('  house eaves). No tile-level outline is baked in, so the map does not get a grid.');
  lines.push('- No idle/animation frames are included (the contract marks them optional).');
  lines.push('- Sprites have transparent backgrounds; the renderer owns ground shadows/highlights.');
  lines.push('');
  return lines.join('\n') + '\n';
}

function buildToolsReadme(stats) {
  const lines = [];
  lines.push('# tools/');
  lines.push('');
  lines.push('## gen-assets.mjs — procedural pixel-art generator');
  lines.push('');
  lines.push('Pure Node.js (>= 20, tested on Node 24), **zero external dependencies**. Writes the');
  lines.push('whole art pack required by `docs/DATA-CONTRACT.md` §2:');
  lines.push('');
  lines.push('| Output | Count | Details |');
  lines.push('| --- | ---: | --- |');
  lines.push(`| \`public/assets/tiles/<terrainId>.png\` | ${TILE_IDS.length} | 32×32 RGBA top-down terrain |`);
  lines.push(`| \`public/assets/units/<faction>-<family>/<dir>.png\` | ${FACTIONS.length * FAMILIES.length * DIRECTIONS.length} | 32×48 RGBA chibi soldiers |`);
  lines.push(`| \`public/assets/units/contact-sheet.png\` | 1 | ${stats.sheetW}×${stats.sheetH} review grid, 2× sprites + labels |`);
  lines.push('| `public/assets/ASSETS.md` | 1 | generated key list + integration notes |');
  lines.push('');
  lines.push('### Usage');
  lines.push('');
  lines.push('```bash');
  lines.push('node tools/gen-assets.mjs          # generate / overwrite everything');
  lines.push('node tools/gen-assets.mjs --check  # verify existing files are up to date (CI-friendly)');
  lines.push('npm run assets                     # npm wrapper for the default generation');
  lines.push('```');
  lines.push('');
  lines.push('The script is safe to re-run: it always writes the same bytes for the same source.');
  lines.push('`--check` regenerates in memory and compares against disk, exiting `1` if anything is');
  lines.push('missing, stale, or hand-edited.');
  lines.push('');
  lines.push('### How it works');
  lines.push('');
  lines.push('1. A tiny raster `Canvas` class (RGBA, set/rect/line/ellipse/polygon/outline/mirror/scale).');
  lines.push('2. A hand-written PNG encoder: RGBA8 colour type 6, filter 0 rows, `node:zlib`');
  lines.push('   `deflateSync`, CRC32 over each chunk (`IHDR`, `IDAT`, `IEND`).');
  lines.push('3. A deterministic `mulberry32` PRNG seeded with FNV-1a hashes of stable strings, so');
  lines.push('   terrain speckle, canopy highlights and boulder facets are reproducible forever.');
  lines.push('4. A 24-colour terrain palette shared by all 14 tiles; unit sprites add skin, metal,');
  lines.push('   leather, wood, horse and clay tones on top of the faction armour palette.');
  lines.push('5. Unit pipeline: mount/cape/body/limbs → head + family headgear → family weapon or');
  lines.push('   prop → 1px dark outline dilation → (for `left`) exact horizontal mirror.');
  lines.push('6. The contact sheet composes the generated sprites at 2× with a 3×5 bitmap font for');
  lines.push('   labels; it uses the same in-memory sprites, so it can never drift from the PNGs.');
  lines.push('');
  lines.push('### Adding or changing content');
  lines.push('');
  lines.push('- **Terrain**: add a builder to `TILE_BUILDERS` in `gen-assets.mjs`; re-run. The tile id');
  lines.push('  must match the `terrainId` used by `src/data/terrain.ts`.');
  lines.push('- **Family**: append to `FAMILIES`; add headgear in `drawHeadgear`, a body branch in');
  lines.push('  `drawArmourTorso`/`drawRobeTorso` and a weapon/prop in `drawHeldItem` (or a custom');
  lines.push('  body like `drawBeast`). 3 factions × 4 directions are generated automatically;');
  lines.push('  update `FAMILY_INFO` for the docs.');
  lines.push('- **Palette**: faction colours live in `TEAM`; shared unit tones in `UC`; terrain tones');
  lines.push('  in `TL`. Keep `TL` at 24 colours or fewer to stay inside the contract budget.');
  lines.push('- Generated files are committed artifacts: never hand-edit them. Change the script and');
  lines.push('  regenerate, then run `--check` to confirm the tree is current.');
  lines.push('');
  lines.push('### Review workflow');
  lines.push('');
  lines.push('Open `public/assets/units/contact-sheet.png` (all 252 sprites at 2×, labelled).');
  lines.push('Individual tiles and sprites are plain RGBA PNGs, so they can be inspected in any');
  lines.push('image viewer or dropped straight onto the map. At 2× zoom the 1px dark outline and');
  lines.push('the family weapon silhouettes remain readable.');
  lines.push('');
  return lines.join('\n') + '\n';
}

// ---------------------------------------------------------------------------
// Main
// ---------------------------------------------------------------------------

function generate() {
  const started = Date.now();
  const outputs = new Map(); // repo-relative path -> Buffer

  // Terrain tiles
  let tileBytes = 0;
  const tileColors = new Set();
  const tileCanvases = new Map();
  for (const id of TILE_IDS) {
    const rng = new Rng(`tile|${id}`);
    const c = new Canvas(32, 32);
    TILE_BUILDERS[id](c, rng);
    tileCanvases.set(id, c);
    for (const rgb of c.colorSet()) tileColors.add(rgb);
    const png = encodePng(c);
    tileBytes += png.length;
    outputs.set(`public/assets/tiles/${id}.png`, png);
  }

  // Unit sprites (grouped by faction-family for the contact sheet)
  const units = new Map(); // '<faction>-<family>' -> { down, up, left, right }
  let unitBytes = 0;
  for (const faction of FACTIONS) {
    for (const family of FAMILIES) {
      const key = `${faction}-${family}`;
      const dirs = {};
      for (const dir of DIRECTIONS) {
        const c = buildUnit(faction, family, dir);
        const bbox = c.bbox();
        if (!bbox) throw new Error(`empty sprite: ${key}/${dir}`);
        if (bbox.maxY < 44) throw new Error(`sprite not bottom-anchored: ${key}/${dir} maxY=${bbox.maxY}`);
        const png = encodePng(c);
        unitBytes += png.length;
        outputs.set(`public/assets/units/${key}/${dir}.png`, png);
        dirs[dir] = c;
      }
      units.set(key, dirs);
    }
  }

  // Contact sheet
  const sheet = buildContactSheet(units);
  const sheetPng = encodePng(sheet);
  outputs.set('public/assets/units/contact-sheet.png', sheetPng);

  const stats = {
    tileBytes,
    unitBytes,
    sheetBytes: sheetPng.length,
    sheetW: sheet.w,
    sheetH: sheet.h,
    tileColors: tileColors.size,
  };

  // Generated docs
  const assetsMd = Buffer.from(buildAssetsMarkdown(stats), 'utf8');
  const toolsReadme = Buffer.from(buildToolsReadme(stats), 'utf8');
  outputs.set('public/assets/ASSETS.md', assetsMd);
  outputs.set('tools/README.md', toolsReadme);

  return { outputs, stats, tileCanvases };
}

function verifyPngs(outputs) {
  let checked = 0;
  for (const [path, buf] of outputs) {
    if (!path.endsWith('.png')) continue;
    const size = readPngSize(buf);
    if (!size) throw new Error(`invalid PNG output: ${path}`);
    if (path.includes('/units/') && path.includes('contact-sheet') === false) {
      if (size.width !== UNIT_W || size.height !== UNIT_H) {
        throw new Error(`bad unit dimensions: ${path} -> ${size.width}x${size.height}`);
      }
    } else if (path.includes('/tiles/')) {
      if (size.width !== 32 || size.height !== 32) {
        throw new Error(`bad tile dimensions: ${path} -> ${size.width}x${size.height}`);
      }
    }
    checked++;
  }
  return checked;
}

function main() {
  const started = Date.now();
  const { outputs, stats } = generate();
  const pngCount = verifyPngs(outputs);
  const bytes = (list) => list.reduce((n, [p, b]) => n + (p.endsWith('.png') ? b.length : 0), 0);

  if (CHECK_ONLY) {
    const mismatches = [];
    for (const [rel, buf] of outputs) {
      const abs = join(ROOT, rel);
      if (!existsSync(abs)) mismatches.push(`${rel} (missing)`);
      else if (!readFileSync(abs).equals(buf)) mismatches.push(`${rel} (stale)`);
    }
    if (mismatches.length) {
      console.error(`Art pack check FAILED — ${mismatches.length} file(s) out of date:`);
      for (const m of mismatches.slice(0, 20)) console.error(`  - ${m}`);
      if (mismatches.length > 20) console.error(`  ... and ${mismatches.length - 20} more`);
      console.error('Run: node tools/gen-assets.mjs');
      process.exit(1);
    }
    console.log(`Art pack up to date: ${outputs.size} generated files identical to disk (${pngCount} PNGs verified).`);
    return;
  }

  let written = 0;
  for (const [rel, buf] of outputs) {
    const abs = join(ROOT, rel);
    mkdirSync(dirname(abs), { recursive: true });
    writeFileSync(abs, buf);
    written++;
  }

  const tileList = [...outputs].filter(([p]) => p.startsWith('public/assets/tiles/'));
  const unitList = [...outputs].filter(([p]) => p.startsWith('public/assets/units/') && !p.endsWith('contact-sheet.png'));
  const docList = [...outputs].filter(([p]) => !p.endsWith('.png'));
  const allPngBytes = bytes([...outputs]);

  console.log('Procedural art pack generated by tools/gen-assets.mjs');
  console.log(`  tiles:            ${String(tileList.length).padStart(4)} files  ${String(bytes(tileList)).padStart(9)} bytes`);
  console.log(`  unit sprites:     ${String(unitList.length).padStart(4)} files  ${String(bytes(unitList)).padStart(9)} bytes  (3 factions x 21 families x 4 dirs, 32x48)`);
  console.log(`  contact sheet:    1 file   ${String(stats.sheetBytes).padStart(9)} bytes  (${stats.sheetW}x${stats.sheetH}, 2x sprites + labels)`);
  console.log(`  docs:             ${String(docList.length).padStart(4)} files  ${String(docList.reduce((n, [, b]) => n + b.length, 0)).padStart(9)} bytes`);
  console.log(`  ----------------------------------------------------------------`);
  console.log(`  total:            ${String(written).padStart(4)} files  ${String(allPngBytes).padStart(9)} PNG bytes`);
  console.log(`  verified:         ${pngCount} PNG headers (signature + IHDR dimensions)`);
  console.log(`  terrain palette:  ${stats.tileColors} colours (contract: 16-24)`);
  console.log(`  unit anchors:     all 252 sprites opaque at bottom rows, feet at row 45 + outline`);
  console.log(`  deterministic:    seeded mulberry32 (FNV-1a keys), no Math.random / timestamps`);
  console.log(`  elapsed:          ${Date.now() - started} ms`);
  console.log('');
  console.log(`Wrote ${ROOT}/public/assets/ (tiles/, units/, ASSETS.md) and ${ROOT}/tools/README.md`);
  console.log('Review: public/assets/units/contact-sheet.png');
}

main();
