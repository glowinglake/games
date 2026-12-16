#!/usr/bin/env node
/**
 * gen-assets.mjs — procedural pixel-art generator for the Legend of Cao Cao remake.
 * ART 2.0: 64×64 tiles (variants + water animation frames), 64×80 units with a
 * 2-frame idle, labelled contact sheet and a battlefield preview.
 *
 * Pure Node.js (>= 20, tested on Node 24). No external dependencies:
 *   - PNG encoder is hand-written (RGBA8, filter 0 rows, zlib deflate, CRC32 chunks).
 *   - All randomness comes from seeded mulberry32 PRNGs keyed from stable strings,
 *     so the output is byte-for-byte deterministic and re-running is idempotent.
 *
 * Usage:
 *   node tools/gen-assets.mjs           generate / overwrite all assets + docs
 *   node tools/gen-assets.mjs --check   verify files on disk are up to date (exit 1 on drift)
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

class Rng {
  constructor(key) {
    this.key = key;
    this.next = mulberry32(hashString(key));
  }
  float() {
    return this.next();
  }
  int(min, max) {
    return min + Math.floor(this.next() * (max - min + 1));
  }
  chance(p) {
    return this.next() < p;
  }
  pick(list) {
    return list[Math.floor(this.next() * list.length)];
  }
}

/** Order-independent 2D hash in [0,1) — used for fine per-pixel dither. */
function hash2(x, y, seed) {
  let h = seed ^ Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

// ---------------------------------------------------------------------------
// Colours & raster canvas
// ---------------------------------------------------------------------------

const colorCache = new Map();

function col(hex) {
  let c = colorCache.get(hex);
  if (!c) {
    if (!/^#[0-9a-fA-F]{6}$/.test(hex)) throw new Error(`bad colour: ${hex}`);
    c = [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16), 255];
    colorCache.set(hex, c);
  }
  return c;
}

/** Blend two colours; t=0 -> a, t=1 -> b. */
function mix(a, b, t) {
  return [
    Math.round(a[0] + (b[0] - a[0]) * t),
    Math.round(a[1] + (b[1] - a[1]) * t),
    Math.round(a[2] + (b[2] - a[2]) * t),
    255,
  ];
}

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

  rect(x, y, w, h, color) {
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) this.set(x + i, y + j, color);
  }

  hline(y, x0, x1, color) {
    if (x1 < x0) [x0, x1] = [x1, x0];
    for (let x = x0; x <= x1; x++) this.set(x, y, color);
  }

  vline(x, y0, y1, color) {
    if (y1 < y0) [y0, y1] = [y1, y0];
    for (let y = y0; y <= y1; y++) this.set(x, y, color);
  }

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

  /** Blend the current pixel toward `color` by `amount` (0..1). */
  blend(x, y, color, amount) {
    x = Math.round(x);
    y = Math.round(y);
    if (x < 0 || y < 0 || x >= this.w || y >= this.h) return;
    const i = (y * this.w + x) * 4;
    if (this.data[i + 3] === 0) return;
    this.data[i] = Math.round(this.data[i] + (color[0] - this.data[i]) * amount);
    this.data[i + 1] = Math.round(this.data[i + 1] + (color[1] - this.data[i + 1]) * amount);
    this.data[i + 2] = Math.round(this.data[i + 2] + (color[2] - this.data[i + 2]) * amount);
  }

  /** Soft elliptical tint over existing pixels (shadows / AO). */
  shadeEllipse(cx, cy, rx, ry, color, amount) {
    for (let dy = -Math.ceil(ry); dy <= Math.ceil(ry); dy++) {
      const t = 1 - (dy * dy) / (ry * ry);
      if (t < 0) continue;
      const dx = rx * Math.sqrt(t);
      for (let x = Math.ceil(cx - dx); x <= Math.floor(cx + dx); x++) {
        this.blend(x, cy + dy, color, amount);
      }
    }
  }

  /** 1..N px dark outline around every opaque region (8-neighbour dilation). */
  outline(color, thickness = 1) {
    const { w, h, data } = this;
    const opaque = new Uint8Array(w * h);
    for (let i = 0; i < w * h; i++) opaque[i] = data[i * 4 + 3] > 0 ? 1 : 0;
    for (let layer = 0; layer < thickness; layer++) {
      const add = [];
      for (let y = 0; y < h; y++) {
        for (let x = 0; x < w; x++) {
          if (opaque[y * w + x]) continue;
          let hit = false;
          for (let dy = -1; dy <= 1 && !hit; dy++) {
            for (let dx = -1; dx <= 1; dx++) {
              if (!dx && !dy) continue;
              const nx = x + dx;
              const ny = y + dy;
              if (nx < 0 || ny < 0 || nx >= w || ny >= h) continue;
              if (opaque[ny * w + nx]) {
                hit = true;
                break;
              }
            }
          }
          if (hit) add.push(y * w + x);
        }
      }
      for (const i of add) {
        this.set(i % w, Math.floor(i / w), color);
        opaque[i] = 1;
      }
    }
  }

  /** Rim light on silhouette pixels whose top/left neighbour is transparent. */
  rimLight(color, strength = 0.35) {
    const { w, h } = this;
    const add = [];
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        if (this.alphaAt(x, y) === 0) continue;
        const up = this.alphaAt(x, y - 1) === 0;
        const left = this.alphaAt(x - 1, y) === 0;
        const upLeft = this.alphaAt(x - 1, y - 1) === 0;
        if (up || left || upLeft) add.push([x, y, up && left ? strength * 1.25 : strength]);
      }
    }
    for (const [x, y, a] of add) this.blend(x, y, color, a);
  }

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

  colorSet() {
    const out = new Set();
    for (let i = 0; i < this.data.length; i += 4) {
      if (this.data[i + 3] === 0) continue;
      out.add(`${this.data[i]},${this.data[i + 1]},${this.data[i + 2]}`);
    }
    return out;
  }

  bbox() {
    let minX = this.w, minY = this.h, maxX = -1, maxY = -1;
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

function encodePng(canvas) {
  const w = canvas.w;
  const h = canvas.h;
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(w, 0);
  ihdr.writeUInt32BE(h, 4);
  ihdr[8] = 8;
  ihdr[9] = 6;
  ihdr[10] = 0;
  ihdr[11] = 0;
  ihdr[12] = 0;
  const stride = w * 4;
  const filtered = Buffer.alloc((stride + 1) * h);
  for (let y = 0; y < h; y++) {
    filtered[y * (stride + 1)] = 0;
    Buffer.from(canvas.data.buffer, canvas.data.byteOffset + y * stride, stride).copy(filtered, y * (stride + 1) + 1);
  }
  const idat = deflateSync(filtered, { level: 9 });
  return Buffer.concat([
    PNG_SIGNATURE,
    pngChunk('IHDR', ihdr),
    pngChunk('IDAT', idat),
    pngChunk('IEND', Buffer.alloc(0)),
  ]);
}

function readPngSize(buf) {
  if (buf.length < 33 || !buf.subarray(0, 8).equals(PNG_SIGNATURE)) return null;
  if (buf.toString('latin1', 12, 16) !== 'IHDR') return null;
  return { width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
}

/**
 * Median-cut colour quantizer. Tiles are quantized to at most `maxColors`
 * colours so each tile family stays inside the 24–40 colour art budget; the
 * rich draw pass is free to use intermediate blends while composing.
 */
function quantizeCanvas(c, maxColors = 36) {
  const counts = new Map();
  for (let i = 0; i < c.data.length; i += 4) {
    if (c.data[i + 3] === 0) continue;
    const key = (c.data[i] << 16) | (c.data[i + 1] << 8) | c.data[i + 2];
    const e = counts.get(key);
    if (e) e.count++;
    else counts.set(key, { r: c.data[i], g: c.data[i + 1], b: c.data[i + 2], count: 1 });
  }
  const colors = [...counts.values()];
  if (colors.length <= maxColors) return c;
  let boxes = [colors];
  while (boxes.length < maxColors) {
    let best = -1;
    let bestScore = 0;
    for (let i = 0; i < boxes.length; i++) {
      const box = boxes[i];
      if (box.length < 2) continue;
      let minR = 255, maxR = 0, minG = 255, maxG = 0, minB = 255, maxB = 0, total = 0;
      for (const p of box) {
        minR = Math.min(minR, p.r); maxR = Math.max(maxR, p.r);
        minG = Math.min(minG, p.g); maxG = Math.max(maxG, p.g);
        minB = Math.min(minB, p.b); maxB = Math.max(maxB, p.b);
        total += p.count;
      }
      const range = Math.max(maxR - minR, maxG - minG, maxB - minB);
      const score = range * total;
      if (score > bestScore) {
        bestScore = score;
        best = i;
      }
    }
    if (best < 0) break;
    const box = boxes[best];
    let minR = 255, maxR = 0, minG = 255, maxG = 0, minB = 255, maxB = 0;
    for (const p of box) {
      minR = Math.min(minR, p.r); maxR = Math.max(maxR, p.r);
      minG = Math.min(minG, p.g); maxG = Math.max(maxG, p.g);
      minB = Math.min(minB, p.b); maxB = Math.max(maxB, p.b);
    }
    const ch = maxR - minR >= maxG - minG && maxR - minR >= maxB - minB ? 'r' : maxG - minG >= maxB - minB ? 'g' : 'b';
    box.sort((a, b) => a[ch] - b[ch]);
    const total = box.reduce((n, p) => n + p.count, 0);
    let acc = 0;
    let split = 1;
    for (let i = 0; i < box.length - 1; i++) {
      acc += box[i].count;
      if (acc >= total / 2) {
        split = i + 1;
        break;
      }
    }
    split = Math.max(1, Math.min(box.length - 1, split));
    boxes.splice(best, 1, box.slice(0, split), box.slice(split));
  }
  // one representative colour per box, keyed back to every source colour.
  // Boxes can average to the same colour; nudge duplicates slightly so the
  // resulting palette stays rich (≥24 colours) instead of collapsing.
  const map = new Map();
  const palette = [];
  const used = new Set();
  for (const box of boxes) {
    let r = 0, g = 0, b = 0, total = 0;
    for (const p of box) {
      r += p.r * p.count; g += p.g * p.count; b += p.b * p.count; total += p.count;
    }
    let avg = [Math.round(r / total), Math.round(g / total), Math.round(b / total), 255];
    let key = (avg[0] << 16) | (avg[1] << 8) | avg[2];
    let tries = 0;
    while (used.has(key) && tries < 40) {
      tries++;
      const d = ((tries % 3) - 1) * 2;
      const e = ((Math.floor(tries / 3) % 3) - 1) * 2;
      const f = ((Math.floor(tries / 9) % 3) - 1) * 2;
      avg = [
        Math.max(0, Math.min(255, avg[0] + d)),
        Math.max(0, Math.min(255, avg[1] + e)),
        Math.max(0, Math.min(255, avg[2] + f)),
        255,
      ];
      key = (avg[0] << 16) | (avg[1] << 8) | avg[2];
    }
    used.add(key);
    palette.push(avg);
    for (const p of box) map.set((p.r << 16) | (p.g << 8) | p.b, avg);
  }
  for (let i = 0; i < c.data.length; i += 4) {
    if (c.data[i + 3] === 0) continue;
    const q = map.get((c.data[i] << 16) | (c.data[i + 1] << 8) | c.data[i + 2]);
    if (q) {
      c.data[i] = q[0]; c.data[i + 1] = q[1]; c.data[i + 2] = q[2];
    }
  }
  return c;
}

// ---------------------------------------------------------------------------
// Rich shared palette (tiles). Per-tile unique colour counts are checked and
// reported by the generator (target: 24–40 per tile family).
// ---------------------------------------------------------------------------

const TC = {
  shadow: col('#141018'),
  ink: col('#1a1620'),
  white: col('#f2eee2'),
  offwhite: col('#d6d0c2'),
  lightblue: col('#cfe8ff'),
  soil0: col('#2b1e11'),
  soil1: col('#3d2b19'),
  soil2: col('#523a22'),
  soil3: col('#694c2d'),
  soil4: col('#83643c'),
  soil5: col('#a18152'),
  soil6: col('#c0a374'),
  grass0: col('#1a3117'),
  grass1: col('#223f1c'),
  grass2: col('#2d5224'),
  grass3: col('#39662d'),
  grass4: col('#467b36'),
  grass5: col('#579440'),
  grass6: col('#6fae54'),
  grass7: col('#8ec76c'),
  grass8: col('#b0da8e'),
  leaf0: col('#112412'),
  leaf1: col('#18301a'),
  leaf2: col('#213e21'),
  leaf3: col('#2b5129'),
  leaf4: col('#386532'),
  leaf5: col('#487a3c'),
  leaf6: col('#5f954c'),
  leaf7: col('#7cb262'),
  leaf8: col('#9ccb7c'),
  rock0: col('#1e1e24'),
  rock1: col('#2b2b33'),
  rock2: col('#3a3a45'),
  rock3: col('#4c4c59'),
  rock4: col('#61616f'),
  rock5: col('#797987'),
  rock6: col('#9595a2'),
  rock7: col('#b4b4be'),
  rock8: col('#d2d2d8'),
  water0: col('#081728'),
  water1: col('#0d233b'),
  water2: col('#143552'),
  water3: col('#1c476c'),
  water4: col('#265d88'),
  water5: col('#3476a4'),
  water6: col('#4b92bc'),
  water7: col('#6fb2d4'),
  water8: col('#9ed2e7'),
  water9: col('#cdecf5'),
  water10: col('#edfafa'),
  stone0: col('#211f24'),
  stone1: col('#302e35'),
  stone2: col('#433f4a'),
  stone3: col('#58535f'),
  stone4: col('#6f6975'),
  stone5: col('#89828c'),
  stone6: col('#a49da4'),
  stone7: col('#c2bbc0'),
  wood0: col('#1a0f07'),
  wood1: col('#2c1b0c'),
  wood2: col('#412813'),
  wood3: col('#58371b'),
  wood4: col('#704826'),
  wood5: col('#8b5d32'),
  wood6: col('#a87842'),
  wood7: col('#c79858'),
  wood8: col('#e0b878'),
  sand0: col('#3a2c1b'),
  sand1: col('#534027'),
  sand2: col('#6e5533'),
  sand3: col('#896d42'),
  sand4: col('#a68958'),
  sand5: col('#c3a875'),
  sand6: col('#ddc79a'),
  sand7: col('#efdfbb'),
  gold0: col('#5c3d0d'),
  gold1: col('#82571a'),
  gold2: col('#a97825'),
  gold3: col('#c99c35'),
  gold4: col('#e6c15a'),
  gold5: col('#f8df8e'),
  gold6: col('#fff3c4'),
  red0: col('#3e0d0a'),
  red1: col('#5f150f'),
  red2: col('#822218'),
  red3: col('#a43524'),
  red4: col('#c4523c'),
  red5: col('#e07e62'),
  red6: col('#f2ac92'),
  canvas0: col('#5e5541'),
  canvas1: col('#827658'),
  canvas2: col('#a89a76'),
  canvas3: col('#c9bb95'),
  canvas4: col('#e2d6b2'),
  canvas5: col('#f4ecd1'),
  iron0: col('#23262c'),
  iron1: col('#353a42'),
  iron2: col('#4c525c'),
  iron3: col('#666e7a'),
  iron4: col('#858e9a'),
  iron5: col('#a9b2bc'),
  iron6: col('#cfd6dd'),
  moss0: col('#2a361b'),
  moss1: col('#405026'),
  moss2: col('#5b6b32'),
  gemBlue0: col('#193e5c'),
  gemBlue1: col('#2a6d95'),
  gemBlue2: col('#4b9dc4'),
  gemBlue3: col('#9adcf2'),
  gemRed0: col('#5c1a1c'),
  gemRed1: col('#8f2b2e'),
  gemRed2: col('#c14a48'),
  gemRed3: col('#f18a7c'),
  gemGreen0: col('#1c3d24'),
  gemGreen1: col('#2f6b3a'),
  gemGreen2: col('#58a05a'),
  gemGreen3: col('#a6dfa0'),
};

// ---------------------------------------------------------------------------
// Tile drawing helpers (all coordinates wrap at 64 for seamless edges)
// ---------------------------------------------------------------------------

const TS = 64;

function wset(c, x, y, color) {
  c.set(((x % TS) + TS) % TS, ((y % TS) + TS) % TS, color);
}
function wrect(c, x, y, w, h, color) {
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) wset(c, x + i, y + j, color);
}
function wdisc(c, cx, cy, r, color) {
  for (let dy = -Math.ceil(r); dy <= Math.ceil(r); dy++) {
    const t = 1 - (dy * dy) / (r * r);
    if (t < 0) continue;
    const dx = r * Math.sqrt(t);
    for (let x = Math.ceil(cx - dx); x <= Math.floor(cx + dx); x++) wset(c, x, cy + dy, color);
  }
}
function wline(c, x0, y0, x1, y1, color, thick = 1) {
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
    if (thick === 1) wset(c, x, y, color);
    else wrect(c, x - off, y - off, thick, thick, color);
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
function wshade(c, cx, cy, rx, ry, color, amount) {
  for (let dy = -Math.ceil(ry); dy <= Math.ceil(ry); dy++) {
    const t = 1 - (dy * dy) / (ry * ry);
    if (t < 0) continue;
    const dx = rx * Math.sqrt(t);
    for (let x = Math.ceil(cx - dx); x <= Math.floor(cx + dx); x++) {
      c.blend((((x % TS) + TS) % TS), (((cy + dy) % TS) + TS) % TS, color, amount);
    }
  }
}

function noiseField(rng, n) {
  const a = new Float32Array(n * n);
  for (let i = 0; i < a.length; i++) a[i] = rng.float();
  return { n, a };
}

function sampleNoise(field, u, v) {
  const n = field.n;
  const fx = u * n;
  const fy = v * n;
  const x0 = Math.floor(fx) % n;
  const y0 = Math.floor(fy) % n;
  const x1 = (x0 + 1) % n;
  const y1 = (y0 + 1) % n;
  const tx = fx - Math.floor(fx);
  const ty = fy - Math.floor(fy);
  const sx = tx * tx * (3 - 2 * tx);
  const sy = ty * ty * (3 - 2 * ty);
  const a = field.a[y0 * n + x0];
  const b = field.a[y0 * n + x1];
  const c = field.a[y1 * n + x0];
  const d = field.a[y1 * n + x1];
  return (a * (1 - sx) + b * sx) * (1 - sy) + (c * (1 - sx) + d * sx) * sy;
}

function texture(c, rng, ramp, { light = 0.1, jitter = 0.13, contrast = 1.35, seed = 0, edgeFade = 0, fine = false } = {}) {
  const f1 = noiseField(rng, fine ? 8 : 4);
  const f2 = noiseField(rng, fine ? 16 : 8);
  const f3 = noiseField(rng, fine ? 32 : 16);
  const sd = seed || rng.int(1, 0x7fffffff);
  const vals = new Float32Array(TS * TS);
  let sum = 0;
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const u = x / TS;
      const v = y / TS;
      let n = 0.42 * sampleNoise(f1, u, v) + 0.34 * sampleNoise(f2, u, v) + 0.24 * sampleNoise(f3, u, v);
      n = 0.5 + (n - 0.5) * (1 + (contrast - 1) * 0.5);
      n += (hash2(x, y, sd) - 0.5) * jitter;
      n += (0.5 - (u + v) * 0.5) * light * 0.18;
      // Calm the outer band: base texture contrast fades toward the tile border so
      // neighbouring field tiles blend instead of showing a checkerboard.
      const edge = Math.min(x, y, TS - 1 - x, TS - 1 - y);
      if (edgeFade) {
        const fade = edgeFade + (1 - edgeFade) * Math.min(1, edge / 10);
        n = 0.5 + (n - 0.5) * fade;
      }
      vals[y * TS + x] = n;
      sum += n;
    }
  }
  // Normalize the per-tile mean so adjacent tiles of the same terrain keep the
  // same overall value and do not read as a checkerboard.
  const shift = sum / vals.length - 0.5;
  for (let i = 0; i < vals.length; i++) {
    const idx = Math.max(0, Math.min(ramp.length - 1, Math.floor((vals[i] - shift) * ramp.length)));
    c.set(i % TS, Math.floor(i / TS), ramp[idx]);
  }
}

function groundShadow(c, cx, cy, rx, ry, amount = 0.28, offsetX = 2, offsetY = 3) {
  wshade(c, cx + offsetX, cy + offsetY, rx, ry, TC.shadow, amount);
}

function pebble(c, x, y, r = 1) {
  wdisc(c, x, y, r + 0.8, TC.rock4);
  wset(c, x - 1, y - 1, TC.rock6);
  wset(c, x, y - 1, TC.rock5);
  wset(c, x + 1, y + 1, TC.rock2);
  wshade(c, x + 1, y + 2, r + 1.8, r * 1.2, TC.shadow, 0.22);
}

function grassTuft(c, x, y, scale = 1, dry = false) {
  const base = dry ? TC.sand3 : TC.grass3;
  const mid = dry ? TC.sand5 : TC.grass5;
  const tip = dry ? TC.sand6 : TC.grass7;
  wshade(c, x + 1, y + 1, 3.5 * scale, 1.6, TC.shadow, 0.18);
  for (let i = -1; i <= 1; i++) {
    const h = 3 + ((i + 2) % 2) + scale;
    wline(c, x + i, y, x + i * 2, y - h, base);
    wset(c, x + i * 2, y - h - 1, tip);
    wset(c, x + i * 2, y - h, mid);
  }
}

function flower(c, x, y, petals = TC.white, center = TC.gold4) {
  wset(c, x, y, center);
  wset(c, x - 1, y - 1, petals);
  wset(c, x + 1, y - 1, petals);
  wset(c, x - 1, y + 1, petals);
  wset(c, x + 1, y + 1, petals);
  wset(c, x, y - 2, petals);
  wline(c, x, y + 1, x, y + 3, TC.grass2);
}

function scatterWrapped(c, rng, count, margin, fn) {
  for (let i = 0; i < count; i++) {
    const x = rng.int(0, TS - 1);
    const y = rng.int(0, TS - 1);
    fn(x, y);
  }
}

/** Place details only inside the calm tile interior. */
function scatterInterior(c, rng, count, margin, fn) {
  for (let i = 0; i < count; i++) {
    const x = rng.int(margin, TS - 1 - margin);
    const y = rng.int(margin, TS - 1 - margin);
    fn(x, y);
  }
}

function tinyStone(c, x, y) {
  wset(c, x, y, TC.rock4);
  wset(c, x + 1, y, TC.rock3);
  wset(c, x, y - 1, TC.rock5);
  wset(c, x + 1, y + 1, TC.rock2);
  c.blend(x + 1, y + 2, TC.shadow, 0.15);
}
function tinyBlade(c, x, y, h, base, tip) {
  wline(c, x, y, x, y - h, base);
  wset(c, x, y - h - 1, tip);
  wset(c, x + 1, y, TC.grass1);
}
function tinyFlower(c, x, y) {
  wset(c, x, y, TC.gold3);
  wset(c, x - 1, y - 1, TC.white);
  wset(c, x + 1, y - 1, TC.canvas4);
  wset(c, x, y - 2, TC.white);
}

/** Wrap-aware ellipse/line/polygon/blend helpers (pattern defined on a torus). */
function wEllipse(c, cx, cy, rx, ry, color) {
  for (const dx of [-TS, 0, TS]) for (const dy of [-TS, 0, TS]) c.ellipse(cx + dx, cy + dy, rx, ry, color);
}
function wPoly(c, points, color) {
  for (const dx of [-TS, 0, TS]) {
    for (const dy of [-TS, 0, TS]) {
      c.poly(points.map(([x, y]) => [x + dx, y + dy]), color);
    }
  }
}
function wBlend(c, x, y, color, amount) {
  for (const dx of [-TS, 0, TS]) for (const dy of [-TS, 0, TS]) c.blend(x + dx, y + dy, color, amount);
}

const TONE_WARM = col('#f5ead2');
const TONE_COOL = col('#0d1622');

/** Whole-tile tonal shift used for subtle land variants (~±4% brightness/hue). */
function applyTone(c, amount) {
  if (!amount) return;
  const factor = 1 + amount;
  const tint = amount > 0 ? TONE_WARM : TONE_COOL;
  const tintAmt = Math.abs(amount) * 0.16;
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const i = (y * TS + x) * 4;
      c.data[i] = Math.max(0, Math.min(255, Math.round(c.data[i] * factor)));
      c.data[i + 1] = Math.max(0, Math.min(255, Math.round(c.data[i + 1] * factor)));
      c.data[i + 2] = Math.max(0, Math.min(255, Math.round(c.data[i + 2] * factor)));
      c.blend(x, y, tint, tintAmt);
    }
  }
}


/** Blend the outer band toward the tile's own average colour so field tiles do
 *  not present a flat/darker border stamp when repeated. */
function harmonizeBorders(c, margin = 9, strength = 0.6) {
  let r = 0, g = 0, b = 0, n = 0;
  for (let y = margin; y < TS - margin; y++) {
    for (let x = margin; x < TS - margin; x++) {
      const i = (y * TS + x) * 4;
      r += c.data[i]; g += c.data[i + 1]; b += c.data[i + 2]; n++;
    }
  }
  const avg = [Math.round(r / n), Math.round(g / n), Math.round(b / n), 255];
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const edge = Math.min(x, y, TS - 1 - x, TS - 1 - y);
      if (edge >= margin) continue;
      const t = (1 - edge / margin) * strength;
      c.blend(x, y, avg, t);
    }
  }
}

const LAND_TONES = [0, 0.04, -0.04];

// ---------------------------------------------------------------------------
// Terrain tiles — 64×64, rich palette, top-left directional light, soft AO
// ---------------------------------------------------------------------------

function tilePlain(c, rng, variant = 0) {
  // Flat earth with sparse 1px dither + a whisper of large-scale tone. This keeps
  // large fields continuous instead of repeating a bush/cluster stamp.
  const trng = new Rng(`tile|plain|base|${variant}`);
  c.rect(0, 0, TS, TS, TC.soil4);
  const dseed = 1234 + variant * 97;
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const r = hash2(x, y, dseed);
      let tone = TC.soil4;
      if (r < 0.16) tone = TC.soil3;
      else if (r < 0.3) tone = TC.soil5;
      else if (r < 0.335) tone = TC.soil2;
      else if (r < 0.352) tone = TC.soil6;
      c.set(x, y, tone);
    }
  }
  const broad = noiseField(trng, 3);
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const n = sampleNoise(broad, x / TS, y / TS) - 0.5;
      if (n > 0) c.blend(x, y, TC.soil5, n * 0.03);
      else c.blend(x, y, TC.soil1, -n * 0.03);
    }
  }
  // Per-variant seeded tiny details, scattered at varying positions.
  const drng = new Rng(`tile|plain|detail|${variant}`);
  for (let i = 0; i < 4; i++) tinyStone(c, drng.int(3, 60), drng.int(3, 60));
  for (let i = 0; i < 5; i++) {
    tinyBlade(
      c,
      drng.int(3, 60),
      drng.int(4, 60),
      drng.int(2, 4),
      drng.chance(0.5) ? TC.grass3 : TC.grass4,
      TC.grass6,
    );
  }
  if (variant === 1) tinyFlower(c, drng.int(12, 51), drng.int(12, 51));
  // rare 1px colour specks (also widen the palette naturally)
  for (let i = 0; i < 9; i++) wset(c, drng.int(0, 63), drng.int(0, 63), drng.pick([TC.soil0, TC.soil2, TC.soil5, TC.soil6, TC.rock3]));
  for (let i = 0; i < 4; i++) wset(c, drng.int(0, 63), drng.int(0, 63), drng.pick([TC.grass2, TC.grass4, TC.soil3]));
}

function tileGrass(c, rng, variant = 0) {
  // Uniform grass-blade texture, no large clumps. Many tiny 1–2px blades are
  // scattered with per-variant RNG so tiles vary as gentle grass texture.
  const trng = new Rng(`tile|grass|base|${variant}`);
  texture(c, trng, [TC.grass0, TC.grass1, TC.grass2, TC.grass3, TC.grass4, TC.grass5, TC.grass6, TC.grass7], {
    light: 0,
    jitter: 0.04,
    edgeFade: 0,
    fine: true,
    contrast: 1.0,
  });
  const broad = noiseField(trng, 5);
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const n = sampleNoise(broad, x / TS, y / TS) - 0.5;
      if (n > 0) c.blend(x, y, TC.grass6, n * 0.07);
      else c.blend(x, y, TC.grass1, -n * 0.06);
    }
  }
  const drng = new Rng(`tile|grass|detail|${variant}`);
  for (let i = 0; i < 72; i++) {
    const x = drng.int(0, 63);
    const y = drng.int(0, 63);
    const h = drng.int(2, 4);
    const base = drng.chance(0.5) ? TC.grass3 : TC.grass4;
    const tip = drng.chance(0.5) ? TC.grass6 : TC.grass7;
    tinyBlade(c, x, y, h, base, tip);
  }
  for (let i = 0; i < 5; i++) tinyStone(c, drng.int(6, 57), drng.int(6, 57));
  for (let i = 0; i < 4; i++) {
    wset(c, drng.int(0, 63), drng.int(0, 63), drng.chance(0.5) ? TC.grass8 : TC.grass0);
  }
  // No flower motifs: keep grass a continuous blade surface (rare flower-free).
}

function treeCanopy(c, rng, cx, cy, r) {
  // Every primitive wraps at the tile border, so canopies that cross an edge
  // reappear on the opposite side and adjacent forest tiles connect cleanly.
  groundShadow(c, cx + 3, cy + 4, r + 4, r * 0.85 + 4, 0.4, 1, 1);
  const lobes = [
    [0, 0, r],
    [-r * 0.45, -r * 0.4, r * 0.62],
    [r * 0.42, -r * 0.32, r * 0.58],
    [-r * 0.3, r * 0.42, r * 0.55],
    [r * 0.35, r * 0.38, r * 0.5],
  ];
  for (const [dx, dy, rr] of lobes) wdisc(c, cx + dx, cy + dy, rr + 1, TC.leaf0);
  for (const [dx, dy, rr] of lobes) wdisc(c, cx + dx, cy + dy, rr, TC.leaf2);
  wdisc(c, cx - r * 0.16, cy - r * 0.18, r * 0.85, TC.leaf3);
  wdisc(c, cx - r * 0.34, cy - r * 0.36, r * 0.55, TC.leaf4);
  const clumps = Math.round(r * 5);
  for (let i = 0; i < clumps; i++) {
    const a = rng.float() * Math.PI * 2;
    const rr = Math.sqrt(rng.float()) * r * 0.95;
    const lx = Math.round(cx + Math.cos(a) * rr);
    const ly = Math.round(cy + Math.sin(a) * rr * 0.9);
    const lit = Math.cos(a) < -0.15 && Math.sin(a) < 0.15;
    const col = lit
      ? rng.pick([TC.leaf5, TC.leaf6, TC.leaf7])
      : rng.pick([TC.leaf1, TC.leaf2, TC.leaf3]);
    wset(c, lx, ly, col);
    if (rng.chance(0.6)) wset(c, lx + 1, ly, rng.pick([TC.leaf2, TC.leaf4, TC.leaf6]));
    if (rng.chance(0.5)) wset(c, lx, ly + 1, TC.leaf1);
    if (rng.chance(0.25)) wset(c, lx - 1, ly - 1, TC.leaf0);
  }
  for (let i = 0; i < Math.round(r * 0.8); i++) {
    const a = rng.float() * Math.PI * 2;
    const rr = Math.sqrt(rng.float()) * r * 0.7;
    wdisc(c, cx + Math.cos(a) * rr, cy + Math.sin(a) * rr * 0.9, 1.5, TC.leaf0);
  }
  for (let i = 0; i < Math.round(r * 1.1); i++) {
    const a = rng.float() * Math.PI * 0.55;
    const rr = rng.float() * r * 0.8;
    wset(c, Math.round(cx - Math.cos(a) * rr), Math.round(cy - Math.sin(a) * rr), rng.chance(0.5) ? TC.leaf7 : TC.leaf6);
  }
  for (let i = 0; i < clumps; i++) {
    const a = Math.PI * 0.95 + rng.float() * Math.PI * 0.55;
    const rr = r * (0.92 + rng.float() * 0.12);
    wBlend(c, Math.round(cx + Math.cos(a) * rr), Math.round(cy + Math.sin(a) * rr * 0.92), TC.leaf8, 0.45);
  }
  if (rng.chance(0.55)) {
    const tx = Math.round(cx + r * 0.32);
    const ty = Math.round(cy + r * 0.55);
    wset(c, tx, ty, TC.wood2);
    wset(c, tx, ty + 1, TC.wood1);
    wset(c, tx + 1, ty + 1, TC.wood2);
  }
}

function tileForest(c, rng, variant = 0) {
  // Dense, continuous canopy rather than discrete tree stamps: a fine leaf-noise
  // base with organic gaps, wrapped leaf clusters and undergrowth. Because every
  // element wraps, forest fields join seamlessly over the whole 10x8 map.
  texture(c, rng, [TC.leaf1, TC.leaf2, TC.leaf3, TC.leaf4, TC.leaf5], {
    fine: true,
    light: 0,
    jitter: 0.14,
    contrast: 1.2,
    edgeFade: 0,
  });
  const gap = noiseField(rng, 8);
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const g = sampleNoise(gap, x / TS, y / TS) + (hash2(x, y, 3) - 0.5) * 0.09;
      if (g > 0.74) {
        // shaded forest floor gap
        const t = hash2(x, y, 11);
        wset(c, x, y, t < 0.45 ? TC.soil2 : t < 0.8 ? TC.soil3 : TC.grass1);
        if (t < 0.15) wset(c, x, y, TC.grass2);
      } else if (g > 0.69) {
        wset(c, x, y, TC.leaf0); // soft AO rim around gaps
      }
    }
  }
  // leaf clusters across the whole tile (including borders, via wrap)
  for (let i = 0; i < 150; i++) {
    const x = rng.int(0, TS - 1);
    const y = rng.int(0, TS - 1);
    const lit = rng.chance(0.35);
    const base = rng.pick(lit ? [TC.leaf4, TC.leaf5, TC.leaf6] : [TC.leaf1, TC.leaf2, TC.leaf3]);
    wset(c, x, y, base);
    wset(c, x + 1, y, rng.pick([TC.leaf2, TC.leaf3, TC.leaf4]));
    if (rng.chance(0.6)) wset(c, x, y + 1, TC.leaf1);
    if (rng.chance(0.4)) wset(c, x + 1, y + 1, TC.leaf0);
    if (lit && rng.chance(0.5)) {
      wset(c, x, y - 1, rng.chance(0.5) ? TC.leaf6 : TC.leaf7);
      if (rng.chance(0.3)) wset(c, x - 1, y - 1, TC.leaf8);
    }
  }
  // deeper canopy shadows / gaps for volume
  for (let i = 0; i < 10; i++) {
    const x = rng.int(0, TS - 1);
    const y = rng.int(0, TS - 1);
    wdisc(c, x, y, rng.float() * 2.5 + 1, TC.leaf0);
  }
  // specular canopy dabs (kept sparse)
  for (let i = 0; i < 24; i++) {
    const x = rng.int(0, TS - 1);
    const y = rng.int(0, TS - 1);
    wset(c, x, y, rng.chance(0.5) ? TC.leaf7 : TC.leaf8);
  }
  // undergrowth, ferns and leaf litter in and around the gaps
  scatterWrapped(c, rng, 12, 2, (x, y) => {
    wset(c, x, y, TC.grass2);
    wset(c, x, y - 1, TC.grass4);
    wset(c, x + 1, y - 1, TC.grass3);
    if (rng.chance(0.5)) wset(c, x - 1, y, TC.leaf5);
  });
  scatterWrapped(c, rng, 8, 2, (x, y) => {
    wset(c, x, y, rng.pick([TC.soil3, TC.soil4, TC.leaf3]));
    if (rng.chance(0.5)) wset(c, x + 1, y, TC.leaf4);
  });
  // small trunk hints in gaps
  for (let i = 0; i < 3; i++) {
    const x = rng.int(0, TS - 1);
    const y = rng.int(0, TS - 1);
    wset(c, x, y, TC.wood2);
    wset(c, x, y + 1, TC.wood1);
    wset(c, x + 1, y + 1, TC.wood3);
  }
  // palette-rich accents shared by all variants (mushrooms, berries, moss, gold leaves)
  for (const [x, y] of [[30, 32], [38, 27]]) {
    wset(c, x, y + 2, TC.canvas4);
    wset(c, x, y + 1, TC.red3);
    wset(c, x - 1, y + 1, TC.red4);
    wset(c, x + 1, y + 1, TC.red2);
    wset(c, x, y, TC.red6);
  }
  for (const [x, y] of [[33, 44]]) {
    wset(c, x, y, TC.gemBlue1);
    wset(c, x + 1, y, TC.gemBlue2);
    wset(c, x, y - 1, TC.gemBlue3);
  }
  scatterWrapped(c, rng, 6, 2, (x, y) => {
    wset(c, x, y, TC.moss1);
    wset(c, x + 1, y, TC.moss2);
    if (rng.chance(0.4)) wset(c, x, y + 1, TC.moss0);
  });
  scatterWrapped(c, rng, 6, 2, (x, y) => {
    const col = rng.pick([TC.gold3, TC.sand4, TC.canvas3]);
    wset(c, x, y, col);
    if (rng.chance(0.5)) wset(c, x + 1, y, TC.gold2);
  });
  if (variant === 1) {
    for (const [x, y] of [[30, 31], [34, 34]]) {
      wset(c, x, y + 2, TC.canvas4);
      wset(c, x, y + 1, TC.red3);
      wset(c, x - 1, y + 1, TC.red4);
      wset(c, x + 1, y + 1, TC.red2);
      wset(c, x, y, TC.red6);
    }
  } else if (variant === 2) {
    flower(c, 28, 36, TC.canvas4, TC.gold4);
    flower(c, 42, 24, TC.white, TC.gold4);
  }
}

function facetRock(c, rng, cx, cy, r) {
  groundShadow(c, cx + 4, cy + 4, r * 1.15, r * 0.7, 0.42, 1, 1);
  const w = r * 1.02;
  const h = r * 1.08;
  // jagged cliff outline
  const pts = [
    [cx - w * 0.95, cy + h * 0.55],
    [cx - w * 0.8, cy - h * 0.05],
    [cx - w * 0.42, cy - h * 0.72],
    [cx - w * 0.05, cy - h * 0.95],
    [cx + w * 0.42, cy - h * 0.8],
    [cx + w * 0.78, cy - h * 0.28],
    [cx + w * 0.92, cy + h * 0.32],
    [cx + w * 0.55, cy + h * 0.72],
    [cx - w * 0.15, cy + h * 0.82],
    [cx - w * 0.6, cy + h * 0.72],
  ];
  wPoly(c, pts, TC.rock3);
  const litRock = mix(TC.rock5, TC.sand4, 0.22);
  const warmTop = mix(TC.rock5, TC.sand4, 0.3);
  // lit top-left face (warm sunlight from the top-left)
  wPoly(
    c,
    [
      [cx - w * 0.8, cy - h * 0.05],
      [cx - w * 0.42, cy - h * 0.72],
      [cx - w * 0.05, cy - h * 0.95],
      [cx + w * 0.18, cy - h * 0.34],
      [cx - w * 0.12, cy + h * 0.02],
      [cx - w * 0.5, cy + h * 0.25],
    ],
    litRock,
  );
  // small warm top facet; large pale facets read as snow/ice
  wPoly(
    c,
    [
      [cx - w * 0.36, cy - h * 0.7],
      [cx - w * 0.1, cy - h * 0.86],
      [cx + w * 0.02, cy - h * 0.72],
      [cx - w * 0.22, cy - h * 0.62],
    ],
    warmTop,
  );
  wline(c, cx - w * 0.72, cy - h * 0.12, cx - w * 0.02, cy - h * 0.18, TC.rock4, 1);
  wline(c, cx - w * 0.6, cy + h * 0.12, cx + w * 0.08, cy + h * 0.04, TC.rock2, 1);
  wline(c, cx - w * 0.42, cy + h * 0.4, cx + w * 0.18, cy + h * 0.3, TC.rock2, 1);
  // shadow face on the right / bottom
  wPoly(
    c,
    [
      [cx + w * 0.18, cy - h * 0.34],
      [cx + w * 0.78, cy - h * 0.28],
      [cx + w * 0.92, cy + h * 0.32],
      [cx + w * 0.55, cy + h * 0.72],
      [cx + w * 0.12, cy + h * 0.38],
    ],
    TC.rock1,
  );
  wPoly(
    c,
    [
      [cx - w * 0.15, cy + h * 0.82],
      [cx - w * 0.6, cy + h * 0.72],
      [cx - w * 0.95, cy + h * 0.55],
      [cx - w * 0.35, cy + h * 0.45],
    ],
    TC.rock0,
  );
  // rock strata / cracks
  wline(c, cx - w * 0.62, cy + h * 0.1, cx + w * 0.1, cy + h * 0.05, TC.rock2, 1);
  wline(c, cx - w * 0.5, cy + h * 0.28, cx + w * 0.0, cy + h * 0.24, TC.rock2, 1);
  wline(c, cx - w * 0.2, cy - h * 0.55, cx - w * 0.08, cy + h * 0.1, TC.rock0, 1);
  wline(c, cx + w * 0.24, cy - h * 0.2, cx + w * 0.3, cy + h * 0.4, TC.rock0, 1);
  wline(c, cx - w * 0.05, cy - h * 0.95, cx + w * 0.02, cy - h * 0.45, TC.rock6, 1);
  // edge lights
  for (let i = 0; i < 8; i++) {
    const t = i / 8;
    wset(c, cx - w * 0.8 + w * 0.55 * t, cy - h * 0.05 - h * 0.7 * t, warmTop);
  }
  wset(c, cx - w * 0.5, cy - h * 0.3, mix(TC.rock5, TC.sand4, 0.3));
  wset(c, cx - w * 0.2, cy - h * 0.62, mix(TC.rock5, TC.sand4, 0.3));
  // moss and grass at the foot
  for (let i = 0; i < 5; i++) {
    wset(c, cx - w * 0.5 + i * w * 0.22, cy + h * 0.68 + (i % 2) * 2, i % 2 ? TC.moss2 : TC.moss1);
  }
  if (rng.chance(0.8)) {
    wset(c, cx - w * 0.7, cy + h * 0.6, TC.moss1);
    wset(c, cx + w * 0.6, cy + h * 0.62, TC.moss0);
  }
}

function tileMountain(c, rng, variant = 0) {
  texture(c, rng, [TC.rock1, TC.rock2, TC.rock3, TC.rock4, TC.rock5], {
    light: 0,
    jitter: 0.1,
    edgeFade: 0.12,
    fine: true,
  });
  // Periodic strata give the rock field a continuous, tileable structure.
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const s =
        Math.sin(((x + y * 2) / TS) * Math.PI * 2 + 0.4) * 0.7 +
        Math.sin(((x * 2 - y) / TS) * Math.PI * 2 + 1.1) * 0.3;
      if (s > 0.95) c.blend(x, y, TC.rock5, 0.16);
      else if (s < -1.0) c.blend(x, y, TC.rock1, 0.2);
    }
  }
  // Two large cliff masses that cross the tile borders and wrap around.
  for (const [x, y, r] of [[16, 26, 20], [50, 50, 17]]) {
    facetRock(c, rng, x, y, r);
  }
  // wrapped outcrops feather the bases at the borders
  for (const [cx, cy, r] of [[4, 14, 4], [60, 36, 4], [34, 61, 3], [12, 58, 3], [58, 6, 3]]) {
    wdisc(c, cx, cy, r + 1, TC.rock2);
    wdisc(c, cx, cy, r, TC.rock4);
    wdisc(c, cx - 1, cy - 1, r * 0.55, TC.rock5);
    wset(c, cx - 1, cy - 1, TC.rock6);
    wset(c, cx + 1, cy + 1, TC.rock1);
    wshade(c, cx + 1, cy + 2, r + 2, r, TC.shadow, 0.22);
  }
  scatterWrapped(c, rng, 12, 2, (x, y) => pebble(c, x, y, 1));
  scatterWrapped(c, rng, 8, 2, (x, y) => grassTuft(c, x, y, 0.8));
  scatterWrapped(c, rng, 8, 2, (x, y) => {
    wset(c, x, y, TC.moss0);
    wset(c, x + 1, y, TC.moss1);
  });
  if (variant === 1) {
    wset(c, 31, 37, TC.moss2);
    wset(c, 32, 37, TC.moss1);
    wset(c, 33, 38, TC.moss0);
  } else if (variant === 2) {
    scatterInterior(c, rng, 3, 10, (x, y) => pebble(c, x, y, 1));
  }
}

function tileWasteland(c, rng, variant = 0) {
  texture(c, rng, [TC.sand1, TC.sand2, TC.sand3, TC.sand4, TC.sand5], {
    light: 0,
    jitter: 0.1,
    edgeFade: 0.05,
  });
  // Shared toroidal crack layout for all variants; the pattern tiles seamlessly.
  const seeds = [];
  for (let i = 0; i < 10; i++) seeds.push({ x: rng.float() * TS, y: rng.float() * TS });
  const crack = new Uint8Array(TS * TS);
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      let d1 = Infinity;
      let d2 = Infinity;
      for (const s of seeds) {
        let dx = Math.abs(x - s.x);
        let dy = Math.abs(y - s.y);
        dx = Math.min(dx, TS - dx);
        dy = Math.min(dy, TS - dy);
        const d = dx * dx + dy * dy;
        if (d < d1) {
          d2 = d1;
          d1 = d;
        } else if (d < d2) d2 = d;
      }
      const edge = Math.sqrt(d2) - Math.sqrt(d1);
      const wobble = (hash2(x, y, 771) - 0.5) * 1.6;
      if (edge + wobble < 2.4) {
        crack[y * TS + x] = 1;
        c.set(x, y, TC.sand0);
      } else if (edge + wobble < 4.0) {
        c.blend(x, y, TC.sand0, 0.22);
      }
    }
  }
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      if (!crack[y * TS + x]) continue;
      const up = (y + TS - 1) % TS;
      const left = (x + TS - 1) % TS;
      if (!crack[up * TS + x] && hash2(x, y, 99) < 0.6) c.set(left, y, TC.sand6);
      if (!crack[y * TS + left] && hash2(x, y, 123) < 0.4) c.set(x, up, TC.sand5);
    }
  }
  scatterWrapped(c, rng, 8, 2, (x, y) => pebble(c, x, y, 1));
  scatterWrapped(c, rng, 6, 3, (x, y) => {
    wshade(c, x, y + 1, 3, 1.5, TC.shadow, 0.2);
    wline(c, x, y, x - 2, y - 3, TC.sand0);
    wline(c, x, y, x + 2, y - 2, TC.sand0);
    wline(c, x, y, x, y - 4, TC.moss1);
    wset(c, x + 2, y - 3, TC.moss1);
    wset(c, x - 2, y - 4, TC.sand2);
  });
  if (variant === 1) {
    wline(c, 30, 30, 28, 26, TC.sand0);
    wline(c, 30, 30, 33, 27, TC.sand0);
    wset(c, 31, 25, TC.moss1);
  } else if (variant === 2) {
    pebble(c, 38, 38, 1);
    wset(c, 36, 40, TC.moss1);
    wset(c, 37, 40, TC.moss0);
  }
}

// -- water: 4-frame loops ---------------------------------------------------

function waterBase(c, rng, ramp, detail) {
  const n1 = noiseField(rng, 6);
  const n2 = noiseField(rng, 12);
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const u = x / TS;
      const v = y / TS;
      let val = 0.54 * sampleNoise(n1, u, v) + 0.34 * sampleNoise(n2, u, v) + 0.12 * 0.5;
      val += (hash2(x, y, 5) - 0.5) * 0.08;
      const idx = Math.max(0, Math.min(ramp.length - 1, Math.floor(val * ramp.length)));
      c.set(x, y, ramp[idx]);
      if (detail && sampleNoise(n2, u * 2, v * 2) > 0.72) {
        c.blend(x, y, ramp[Math.min(ramp.length - 1, idx + 1)], 0.22);
      }
    }
  }
}

function waterRipple(c, x, y, color, phase) {
  for (let i = 0; i < 8; i++) {
    const xx = (x + i + phase) % TS;
    const yy = y + Math.round(Math.sin((xx / TS) * Math.PI * 2) * 1.2);
    wset(c, xx, yy, color);
  }
}

function tileShallow(c, rng, frame = 0) {
  waterBase(c, rng, [TC.water3, TC.water4, TC.water5, TC.water6, TC.water7], true);
  const phase = frame * 16; // loops after 4 frames
  const tint = noiseField(rng, 4);
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      const s =
        Math.sin(((y * 2 + phase) / TS) * Math.PI * 2 + 0.8 * Math.sin(((x + phase) / TS) * Math.PI * 2)) * 0.7 +
        Math.sin(((y * 3 - phase) / TS) * Math.PI * 2 + 1.2 * Math.sin(((x * 2 + phase) / TS) * Math.PI * 2 + 0.5)) * 0.3;
      if (s > 0.9) c.blend(x, y, TC.water9, 0.55);
      else if (s > 0.62) c.blend(x, y, TC.water8, 0.4);
      else if (s < -0.72) c.blend(x, y, TC.water2, 0.2);
      // soft, large-scale sand/algae tint (no discrete objects or rings)
      const n = sampleNoise(tint, x / TS, y / TS);
      if (n > 0.64) c.blend(x, y, TC.sand3, (n - 0.64) * 0.22);
      else if (n < 0.32) c.blend(x, y, TC.moss1, (0.32 - n) * 0.18);
      const edge = Math.min(x, y, TS - 1 - x, TS - 1 - y);
      if (edge >= 6 && s > 0.96 && hash2(x, y, 41) < 0.04) c.set(x, y, TC.water10);
    }
  }
}

function tileRiver(c, rng, frame = 0) {
  waterBase(c, rng, [TC.water1, TC.water2, TC.water3, TC.water4, TC.water5], true);
  const phase = frame * 16; // loops after 4 frames (64px period)
  const tint = noiseField(rng, 4);
  for (let y = 0; y < TS; y++) {
    for (let x = 0; x < TS; x++) {
      // Broad flowing crests, periodic in x and y so multi-tile water has no grid.
      const band =
        Math.sin(((y * 2 + phase) / TS) * Math.PI * 2 + 0.9 * Math.sin(((x + phase) / TS) * Math.PI * 2)) * 0.7 +
        Math.sin(((y * 3 - phase) / TS) * Math.PI * 2 + 0.6 * Math.sin(((x * 2 + phase) / TS) * Math.PI * 2 + 1.7)) * 0.3;
      if (band > 0.88) c.blend(x, y, TC.water7, 0.5);
      else if (band > 0.58) c.blend(x, y, TC.water6, 0.3);
      else if (band < -0.78) c.blend(x, y, TC.water0, 0.35);
      else if (band < -0.55) c.blend(x, y, TC.water1, 0.22);
      // subtle broad depth/tint variation, no per-tile rocks or foam rings
      const n = sampleNoise(tint, x / TS, y / TS);
      if (n > 0.66) c.blend(x, y, TC.water6, (n - 0.66) * 0.14);
      else if (n < 0.34) c.blend(x, y, TC.water0, (0.34 - n) * 0.12);
      const edge = Math.min(x, y, TS - 1 - x, TS - 1 - y);
      if (edge >= 6 && band > 0.94 && hash2(x, y, 17) < 0.03) c.set(x, y, TC.water8);
      if (edge >= 6 && band > 0.99 && hash2(x, y, 19) < 0.012) c.set(x, y, TC.water9);
    }
  }
}

// -- constructed terrain ----------------------------------------------------

function tileBridge(c, rng) {
  for (let row = 0; row < 8; row++) {
    const y = row * 8;
    const shadePick = rng.pick([TC.wood4, TC.wood5, TC.wood5, TC.wood6]);
    wrect(c, 0, y, TS, 7, shadePick);
    wrect(c, 0, y, TS, 1, mix(shadePick, TC.wood8, 0.35));
    wrect(c, 0, y + 7, TS, 1, TC.wood2);
    for (let i = 0; i < 8; i++) wset(c, rng.int(0, TS - 1), y + rng.int(1, 6), rng.chance(0.5) ? TC.wood3 : TC.wood7);
    for (const nx of [10, 22, 42, 54]) {
      wset(c, nx, y + 2, TC.iron4);
      wset(c, nx + 1, y + 2, TC.iron2);
      wset(c, nx, y + 5, TC.iron3);
    }
  }
  wshade(c, 0, 0, TS, 2, TC.shadow, 0.22);
  for (const [x0, mirror] of [[2, false], [54, true]]) {
    wshade(c, x0 + 5, 32, 6, 30, TC.shadow, 0.3);
    wrect(c, x0, 0, 7, TS, TC.wood2);
    wrect(c, x0 + 1, 0, 5, TS, TC.wood4);
    wrect(c, x0 + 1, 0, 1, TS, TC.wood6);
    wrect(c, x0 + 6, 0, 1, TS, TC.wood1);
    for (let py = 0; py < TS; py += 16) {
      wrect(c, x0 - 1, py, 9, 7, TC.wood3);
      wrect(c, x0, py, 7, 2, TC.wood6);
      wrect(c, x0 + 1, py + 2, 4, 3, TC.wood4);
      wrect(c, x0, py + 5, 7, 1, TC.wood1);
      wset(c, x0 + 2, py + 1, TC.wood8);
      wline(c, mirror ? x0 + 6 : x0 + 1, py + 6, mirror ? x0 + 1 : x0 + 6, py + 16, TC.wood2, 2);
    }
  }
  for (let py = 4; py < TS; py += 16) {
    wset(c, 6, py, TC.canvas2);
    wset(c, 5, py + 1, TC.canvas1);
    wset(c, 57, py, TC.canvas2);
    wset(c, 58, py + 1, TC.canvas1);
  }
  wshade(c, 8, 32, 3, 30, TC.moss0, 0.18);
  wshade(c, 56, 32, 3, 30, TC.moss0, 0.18);
}

function tileCity(c, rng) {
  texture(c, rng, [TC.stone2, TC.stone3, TC.stone4, TC.stone5], { light: 0.12, jitter: 0.14 });
  const slab = 16;
  for (let gy = 0; gy < 4; gy++) {
    for (let gx = 0; gx < 4; gx++) {
      const x = gx * slab + (gy % 2 ? 8 : 0);
      const y = gy * slab;
      const base = [TC.stone4, TC.stone3, TC.stone5][rng.pick([0, 0, 1, 1, 2])];
      wrect(c, x + 1, y + 1, slab - 2, slab - 2, base);
      wrect(c, x + 1, y + 1, slab - 2, 1, mix(base, TC.stone7, 0.55));
      wrect(c, x + 1, y + 1, 1, slab - 2, mix(base, TC.stone7, 0.35));
      wrect(c, x + 1, y + slab - 2, slab - 2, 1, mix(base, TC.stone0, 0.5));
      wrect(c, x + slab - 2, y + 1, 1, slab - 2, mix(base, TC.stone0, 0.4));
      for (let i = 0; i < 6; i++) wset(c, x + rng.int(2, slab - 3), y + rng.int(2, slab - 3), rng.pick([TC.stone3, TC.stone5]));
      if (rng.chance(0.4)) {
        const cx = x + rng.int(4, slab - 4);
        const cy = y + rng.int(4, slab - 4);
        wline(c, cx, cy, cx + rng.int(-3, 3), cy + rng.int(2, 5), TC.stone1);
      }
      if (rng.chance(0.3)) {
        wset(c, x + rng.int(2, slab - 3), y + rng.int(2, slab - 3), TC.moss1);
        wset(c, x + 1, y + slab - 3, TC.moss0);
      }
    }
  }
  for (let i = 0; i <= 4; i++) {
    const y = i * slab;
    c.hline(y % TS, 0, TS - 1, TC.stone1);
    c.blend(0, y % TS, TC.shadow, 0.2);
  }
  for (let gy = 0; gy < 4; gy++) {
    for (let i = 0; i < 4; i++) {
      const x = (i * slab + (gy % 2 ? 8 : 0) + slab - 2) % TS;
      c.vline(x, gy * slab, gy * slab + slab - 1, TC.stone1);
    }
  }
  scatterWrapped(c, rng, 14, 2, (x, y) => {
    wset(c, x, y, rng.pick([TC.soil3, TC.grass2, TC.stone6]));
    if (rng.chance(0.5)) wset(c, x + 1, y, TC.soil2);
  });
  scatterWrapped(c, rng, 6, 2, (x, y) => {
    wset(c, x, y, rng.chance(0.5) ? TC.leaf4 : TC.leaf5);
    wset(c, x + 1, y, TC.leaf3);
  });
  scatterWrapped(c, rng, 5, 2, (x, y) => {
    wset(c, x, y, TC.moss2);
    wset(c, x, y + 1, TC.moss1);
  });
  for (let i = 0; i < 4; i++) {
    wset(c, rng.int(2, 61), rng.int(2, 61), TC.stone7);
    wset(c, rng.int(2, 61), rng.int(2, 61), TC.water7);
  }
}

function tileHouse(c, rng) {
  texture(c, rng, [TC.grass1, TC.grass2, TC.grass3, TC.soil3, TC.soil4], { light: 0.14, jitter: 0.16 });
  scatterWrapped(c, rng, 8, 2, (x, y) => grassTuft(c, x, y, 0.8));
  wshade(c, 35, 40, 30, 22, TC.shadow, 0.3);
  const x0 = 5, x1 = 59, roofTop = 5, roofBottom = 36, wallBottom = 58;
  wrect(c, x0 + 2, roofBottom, x1 - x0 - 3, wallBottom - roofBottom, TC.canvas3);
  wshade(c, x0 + 6, roofBottom + 16, 24, 10, TC.canvas1, 0.25);
  for (let i = 0; i < 60; i++) wset(c, rng.int(x0 + 3, x1 - 4), rng.int(roofBottom + 1, wallBottom - 2), rng.chance(0.5) ? TC.canvas2 : TC.canvas4);
  wrect(c, x0 + 2, roofBottom, x1 - x0 - 3, 2, TC.wood2);
  wrect(c, x0 + 2, roofBottom + 2, x1 - x0 - 3, 1, TC.wood4);
  for (const bx of [x0 + 2, 21, 42, x1 - 4]) wrect(c, bx, roofBottom, 3, wallBottom - roofBottom, TC.wood3);
  for (const bx of [x0 + 2, 21, 42, x1 - 4]) {
    wrect(c, bx, roofBottom, 1, wallBottom - roofBottom, TC.wood5);
    wrect(c, bx + 2, roofBottom, 1, wallBottom - roofBottom, TC.wood1);
  }
  const dx = 27, dw = 11;
  wrect(c, dx, 44, dw, wallBottom - 44 + 1, TC.wood1);
  wrect(c, dx + 1, 45, dw - 2, wallBottom - 45, TC.wood3);
  wrect(c, dx + 2, 46, 2, wallBottom - 47, TC.wood2);
  wrect(c, dx + dw - 4, 46, 2, wallBottom - 47, TC.wood2);
  wline(c, dx + dw / 2, 45, dx + dw / 2, wallBottom - 1, TC.wood1);
  wset(c, dx + dw - 4, 50, TC.gold4);
  wset(c, dx + dw - 4, 51, TC.gold2);
  wrect(c, dx - 2, 42, dw + 4, 2, TC.wood2);
  wrect(c, dx - 2, 42, 1, wallBottom - 42, TC.wood4);
  wrect(c, dx + dw + 1, 42, 1, wallBottom - 42, TC.wood1);
  for (const wx of [10, 47]) {
    wrect(c, wx, 45, 9, 8, TC.wood1);
    wrect(c, wx + 1, 46, 7, 6, TC.canvas4);
    wrect(c, wx + 1, 46, 7, 1, TC.wood3);
    wrect(c, wx + 1, 51, 7, 1, TC.wood3);
    for (let i = 2; i < 7; i += 2) c.vline(wx + i, 46, 51, TC.wood3);
    wset(c, wx + 2, 46, TC.canvas5);
  }
  wrect(c, x0 + 1, wallBottom - 2, x1 - x0 - 1, 3, TC.stone4);
  for (let x = x0 + 1; x < x1; x += 7) {
    wset(c, x, wallBottom - 1, TC.stone2);
    wset(c, x + 1, wallBottom - 2, TC.stone6);
  }
  wrect(c, x0 + 1, wallBottom + 1, x1 - x0 - 1, 2, TC.stone2);
  wshade(c, 32, roofBottom + 3, 30, 4, TC.shadow, 0.35);
  wrect(c, x0, roofTop, x1 - x0, roofBottom - roofTop + 1, TC.stone2);
  wrect(c, x0, roofTop, x1 - x0, 3, TC.stone3);
  wrect(c, x0 + 1, roofTop + 1, x1 - x0 - 2, 1, TC.stone5);
  for (let y = roofTop + 5; y < roofBottom; y += 5) {
    const rowDark = rng.chance(0.5) ? TC.stone1 : TC.stone2;
    wrect(c, x0 + 1, y, x1 - x0 - 2, 4, rowDark);
    for (let x = x0 + 2; x < x1 - 1; x += 6) {
      wset(c, x, y, TC.stone4);
      wset(c, x + 1, y + 1, TC.stone5);
      wset(c, x + 1, y + 2, TC.stone3);
      wset(c, x, y + 3, TC.stone1);
      wset(c, x + 3, y + 1, TC.stone3);
    }
    wrect(c, x0 + 1, y + 3, x1 - x0 - 2, 1, TC.stone0);
  }
  wrect(c, x0 - 1, roofBottom - 2, x1 - x0 + 2, 3, TC.stone3);
  wrect(c, x0 - 1, roofBottom + 1, x1 - x0 + 2, 1, TC.wood2);
  wrect(c, x0, roofTop - 1, x1 - x0, 2, TC.stone1);
  wrect(c, x0 + 1, roofTop - 2, x1 - x0 - 2, 1, TC.stone3);
  for (const fx of [x0 + 1, x1 - 2]) {
    wset(c, fx, roofTop - 4, TC.gold3);
    wset(c, fx, roofTop - 3, TC.gold4);
    wset(c, fx + (fx < 32 ? -1 : 1), roofTop - 2, TC.gold2);
  }
  for (let i = 0; i < 10; i++) wset(c, rng.int(x0 + 2, x1 - 3), rng.int(roofTop + 2, roofBottom - 2), TC.moss1);
  wrect(c, 46, roofTop - 6, 7, 10, TC.stone3);
  wrect(c, 47, roofTop - 5, 5, 8, TC.stone4);
  wrect(c, 46, roofTop - 7, 7, 2, TC.stone2);
  wset(c, 49, roofTop - 6, TC.stone1);
  wset(c, 48, roofTop + 2, TC.stone1);
  for (let i = 0; i < 3; i++) flower(c, 8 + i * 5, 60, TC.canvas4, TC.gold4);
  flower(c, 55, 59, TC.red4, TC.gold4);
}

function tileCamp(c, rng) {
  texture(c, rng, [TC.soil2, TC.soil3, TC.soil4, TC.grass2, TC.grass3], { light: 0.14, jitter: 0.16 });
  scatterWrapped(c, rng, 12, 3, (x, y) => grassTuft(c, x, y, 0.8));
  groundShadow(c, 25, 46, 22, 8, 0.35);
  c.poly([[7, 50], [25, 10], [43, 50]], TC.canvas2);
  c.poly([[25, 10], [43, 50], [33, 50]], TC.canvas1);
  c.poly([[14, 50], [25, 22], [30, 50]], TC.canvas3);
  c.line(7, 50, 25, 10, TC.canvas0, 2);
  c.line(25, 10, 43, 50, TC.canvas0, 2);
  c.hline(50, 7, 43, TC.canvas0);
  for (let i = 0; i < 4; i++) c.line(10 + i * 8, 50, 20 + i * 3, 22 + i * 3, TC.canvas1, 1);
  c.poly([[21, 50], [25, 32], [30, 50]], TC.soil2);
  c.poly([[22, 50], [25, 36], [28, 50]], TC.canvas0);
  c.line(25, 32, 25, 50, TC.wood2, 1);
  wrect(c, 24, 7, 3, 5, TC.wood4);
  wset(c, 25, 5, TC.gold4);
  wline(c, 25, 9, 44, 47, TC.canvas1, 1);
  wline(c, 25, 9, 7, 47, TC.canvas1, 1);
  groundShadow(c, 52, 54, 12, 4, 0.3);
  c.poly([[43, 57], [53, 38], [63, 57]], TC.canvas2);
  c.poly([[53, 38], [63, 57], [57, 57]], TC.canvas1);
  c.poly([[50, 57], [53, 45], [56, 57]], TC.soil2);
  c.line(43, 57, 53, 38, TC.canvas0, 1);
  c.line(53, 38, 63, 57, TC.canvas0, 1);
  wrect(c, 57, 10, 2, 26, TC.wood3);
  c.poly([[59, 11], [63, 13], [62, 22], [59, 20]], TC.red2);
  c.poly([[59, 11], [61, 12], [61, 20], [59, 19]], TC.red4);
  wset(c, 58, 9, TC.gold4);
  wset(c, 61, 14, TC.gold3);
  wshade(c, 12, 58, 9, 7, TC.shadow, 0.25);
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2;
    wset(c, Math.round(12 + Math.cos(a) * 7), Math.round(58 + Math.sin(a) * 4), TC.stone4);
    wset(c, Math.round(12 + Math.cos(a) * 7) + 1, Math.round(58 + Math.sin(a) * 4) + 1, TC.stone2);
  }
  wline(c, 7, 60, 16, 55, TC.wood2, 2);
  wline(c, 8, 55, 15, 61, TC.wood3, 2);
  c.ellipse(12, 57, 4, 3, TC.red2);
  c.ellipse(12, 56, 2.5, 2.5, TC.red4);
  c.ellipse(12, 55, 1.5, 2, TC.gold4);
  wset(c, 12, 53, TC.gold6);
  wset(c, 12, 52, TC.white);
  wshade(c, 48, 60, 8, 3, TC.shadow, 0.25);
  wrect(c, 44, 54, 8, 7, TC.wood3);
  wrect(c, 45, 55, 6, 5, TC.wood5);
  wline(c, 45, 55, 50, 60, TC.wood2, 1);
  wline(c, 50, 55, 45, 60, TC.wood2, 1);
  wset(c, 46, 56, TC.wood7);
  c.ellipse(58, 58, 4, 5, TC.wood2);
  c.ellipse(58, 58, 3, 4, TC.wood4);
  c.hline(55, 55, 61, TC.iron2);
  c.hline(61, 55, 61, TC.iron2);
  wset(c, 57, 56, TC.wood7);
  for (let i = 0; i < 4; i++) {
    wset(c, 20 + i * 6, 58 + (i % 2) * 2, TC.soil2);
    wset(c, 21 + i * 6, 59 + (i % 2) * 2, TC.soil1);
  }
}

function crenel(c, x, y, w, h) {
  wrect(c, x, y, w, h, TC.stone4);
  wrect(c, x, y, w, 2, TC.stone6);
  wrect(c, x, y, 2, h - 1, TC.stone5);
  wrect(c, x + w - 2, y + 1, 2, h - 1, TC.stone2);
  wrect(c, x, y + h - 2, w, 2, TC.stone1);
  for (let yy = y + 4; yy < y + h - 2; yy += 5) c.hline(yy, x + 1, x + w - 2, TC.stone2);
  wset(c, x + 3, y + 3, TC.stone3);
  wset(c, x + w - 4, y + 6, TC.stone3);
}

function brickWall(c, x0, y0, x1, y1, rng, blockH = 8, blockW = 16) {
  wrect(c, x0, y0, x1 - x0, y1 - y0, TC.stone2);
  for (let y = y0; y < y1; y += blockH) {
    const off = (Math.floor((y - y0) / blockH) % 2) * Math.floor(blockW / 2);
    for (let x = x0 - blockW; x < x1; x += blockW) {
      const bx = x + off;
      const tone = rng.pick([TC.stone3, TC.stone4, TC.stone4, TC.stone5]);
      const bx0 = Math.max(x0, bx + 1);
      const bx1 = Math.min(x1 - 1, bx + blockW - 2);
      if (bx1 <= bx0) continue;
      const bh = Math.min(blockH - 2, y1 - y - 2);
      wrect(c, bx0, y + 1, bx1 - bx0 + 1, bh, tone);
      wrect(c, bx0, y + 1, bx1 - bx0 + 1, 1, mix(tone, TC.stone7, 0.5));
      wrect(c, bx0, y + bh, bx1 - bx0 + 1, 1, mix(tone, TC.stone0, 0.5));
      if (rng.chance(0.25)) wset(c, bx0 + rng.int(1, Math.max(1, bx1 - bx0 - 1)), y + rng.int(2, 4), TC.stone2);
      if (rng.chance(0.2)) wset(c, bx0, y + rng.int(2, 4), TC.moss0);
    }
  }
}

function tileTower(c, rng) {
  texture(c, rng, [TC.grass1, TC.grass2, TC.stone3, TC.stone4], { light: 0.12, jitter: 0.16 });
  wshade(c, 34, 40, 32, 26, TC.shadow, 0.3);
  wrect(c, 2, 2, 60, 14, TC.stone3);
  for (let x = 2; x < 62; x += 12) {
    crenel(c, x, 0, 8, 12);
    wrect(c, x + 8, 0, 4, 12, TC.stone1);
    wshade(c, x + 8, 8, 3, 4, TC.shadow, 0.3);
  }
  wrect(c, 2, 12, 60, 2, TC.stone1);
  wshade(c, 32, 16, 30, 3, TC.shadow, 0.4);
  brickWall(c, 2, 17, 62, 58, rng, 8, 16);
  for (const [x, y] of [[11, 26], [49, 26]]) {
    wrect(c, x, y, 3, 9, TC.stone0);
    wrect(c, x + 1, y + 1, 1, 7, TC.stone1);
    wset(c, x, y, TC.stone2);
  }
  wrect(c, 20, 43, 24, 16, TC.stone0);
  c.ellipse(32, 43, 12, 9, TC.stone0);
  for (let i = 0; i < 11; i++) {
    const a = Math.PI + (i / 10) * Math.PI;
    const x = Math.round(32 + Math.cos(a) * 13);
    const y = Math.round(43 + Math.sin(a) * 10);
    wset(c, x, y, TC.stone6);
    wset(c, x, y + 1, TC.stone4);
    wset(c, x + 1, y + 1, TC.stone3);
  }
  wrect(c, 23, 44, 8, 15, TC.wood2);
  wrect(c, 33, 44, 8, 15, TC.wood2);
  for (const dx of [23, 33]) {
    wrect(c, dx, 44, 8, 2, TC.wood4);
    wrect(c, dx, 50, 8, 1, TC.iron2);
    wrect(c, dx, 55, 8, 1, TC.iron2);
    for (let xx = dx + 1; xx < dx + 8; xx += 3) c.vline(xx, 46, 58, TC.wood1);
  }
  wset(c, 30, 51, TC.iron4);
  wset(c, 33, 51, TC.iron4);
  wrect(c, 18, 60, 28, 3, TC.stone4);
  wrect(c, 20, 62, 24, 2, TC.stone3);
  wshade(c, 32, 60, 15, 2, TC.shadow, 0.3);
  wrect(c, 56, 18, 2, 22, TC.wood2);
  c.poly([[58, 19], [62, 21], [61, 31], [58, 29]], TC.red2);
  c.poly([[58, 19], [60, 20], [60, 29], [58, 28]], TC.red4);
  wset(c, 57, 17, TC.gold4);
  for (const tx of [16, 48]) {
    wrect(c, tx, 35, 2, 5, TC.wood2);
    wset(c, tx, 33, TC.red3);
    wset(c, tx, 32, TC.gold4);
    wset(c, tx, 31, TC.gold6);
  }
  for (let i = 0; i < 18; i++) wset(c, rng.int(4, 60), rng.int(18, 62), TC.moss0);
  wshade(c, 32, 64, 34, 4, TC.shadow, 0.28);
}

function tileTreasure(c, rng) {
  texture(c, rng, [TC.stone1, TC.stone2, TC.stone3, TC.stone4], { light: 0.1, jitter: 0.14 });
  for (let gy = 0; gy < 4; gy++) {
    for (let gx = 0; gx < 4; gx++) {
      const x = (gx * 16 + (gy % 2 ? 8 : 0)) % TS;
      const y = gy * 16;
      wrect(c, x + 1, y + 1, 14, 14, rng.pick([TC.stone2, TC.stone3]));
      wrect(c, x + 1, y + 1, 14, 1, TC.stone5);
      wrect(c, x + 1, y + 14, 14, 1, TC.stone1);
      wset(c, x + 1, y + 1, TC.stone6);
    }
  }
  for (const [px, py] of [[6, 8], [50, 8]]) {
    groundShadow(c, px + 4, py + 26, 8, 5, 0.35);
    wrect(c, px, py, 9, 26, TC.stone3);
    wrect(c, px + 1, py, 7, 26, TC.stone5);
    wrect(c, px, py, 1, 26, TC.stone6);
    wrect(c, px + 8, py, 1, 26, TC.stone1);
    wrect(c, px - 2, py + 24, 13, 3, TC.stone4);
    wrect(c, px - 1, py + 23, 11, 1, TC.stone6);
    for (let y = py + 4; y < py + 22; y += 6) c.hline(y, px + 1, px + 7, TC.stone3);
  }
  groundShadow(c, 32, 51, 18, 7, 0.4);
  wrect(c, 16, 36, 32, 17, TC.wood2);
  wrect(c, 17, 37, 30, 15, TC.wood4);
  for (let i = 0; i < 5; i++) c.hline(38 + i * 3, 17, 46, i % 2 ? TC.wood3 : TC.wood5);
  c.ellipse(32, 37, 16, 6, TC.wood2);
  c.ellipse(32, 36, 15, 5, TC.wood4);
  c.ellipse(32, 34, 14, 3, TC.wood6);
  for (const bx of [19, 31, 43]) {
    wrect(c, bx, 35, 3, 18, TC.iron2);
    wrect(c, bx, 35, 2, 18, TC.iron4);
    wset(c, bx, 36, TC.iron5);
  }
  wrect(c, 16, 43, 32, 1, TC.iron2);
  wrect(c, 29, 42, 7, 7, TC.gold2);
  wrect(c, 30, 43, 5, 5, TC.gold4);
  wset(c, 32, 45, TC.iron1);
  wset(c, 32, 46, TC.iron1);
  wset(c, 30, 43, TC.gold6);
  wrect(c, 22, 33, 20, 3, TC.gold3);
  wrect(c, 23, 34, 18, 2, TC.gold5);
  for (let i = 0; i < 14; i++) wset(c, rng.int(23, 40), rng.int(33, 35), TC.gold6);
  for (const [cx, cy, r] of [[11, 52, 6], [50, 54, 5], [58, 45, 4]]) {
    groundShadow(c, cx, cy + 2, r + 2, 3, 0.3);
    c.ellipse(cx, cy, r, r * 0.45, TC.gold2);
    c.ellipse(cx, cy - 1, r - 1, r * 0.35, TC.gold3);
    for (let i = 0; i < 8; i++) wset(c, cx + rng.int(-r + 1, r - 1), cy + rng.int(-2, 2), TC.gold5);
  }
  for (const [gx, gy, gem] of [[44, 50, [TC.gemBlue1, TC.gemBlue2, TC.gemBlue3]], [20, 54, [TC.gemRed1, TC.gemRed2, TC.gemRed3]], [36, 53, [TC.gemGreen1, TC.gemGreen2, TC.gemGreen3]]]) {
    wset(c, gx, gy, gem[0]);
    wset(c, gx + 1, gy, gem[1]);
    wset(c, gx, gy - 1, gem[2]);
    wset(c, gx + 1, gy - 1, gem[2]);
    wset(c, gx + 2, gy, gem[1]);
    wset(c, gx + 1, gy + 1, gem[0]);
    wset(c, gx - 1, gy - 2, TC.white);
  }
  wshade(c, 32, 36, 20, 10, TC.gold4, 0.12);
  for (const [sx, sy] of [[10, 24], [52, 30], [28, 22], [57, 58]]) {
    wset(c, sx, sy, TC.gold6);
    wset(c, sx + 1, sy, TC.gold4);
    wset(c, sx, sy + 1, TC.gold4);
    wset(c, sx - 1, sy, TC.white);
  }
}

function tileWall(c, rng) {
  texture(c, rng, [TC.stone2, TC.stone3, TC.stone4], { light: 0.12, jitter: 0.14 });
  wrect(c, 0, 0, 64, 15, TC.stone3);
  for (let x = 0; x < 64; x += 16) {
    crenel(c, x, 0, 11, 14);
    wrect(c, x + 11, 0, 5, 14, TC.stone1);
    wshade(c, x + 11, 9, 4, 4, TC.shadow, 0.35);
  }
  wrect(c, 0, 13, 64, 2, TC.stone1);
  wshade(c, 32, 17, 32, 4, TC.shadow, 0.4);
  brickWall(c, 0, 17, 64, 64, rng, 8, 16);
  wrect(c, 29, 27, 4, 11, TC.stone0);
  wrect(c, 30, 28, 2, 9, TC.stone1);
  wset(c, 29, 27, TC.stone2);
  for (let i = 0; i < 22; i++) wset(c, rng.int(2, 61), rng.int(19, 62), TC.moss0);
  for (let i = 0; i < 10; i++) wset(c, rng.int(2, 61), rng.int(19, 62), TC.moss1);
  let cx = rng.int(8, 56);
  let cy = 20;
  for (let i = 0; i < 10; i++) {
    wset(c, cx, cy, TC.stone1);
    cx += rng.int(-1, 2);
    cy += rng.int(2, 4);
  }
  wshade(c, 32, 62, 32, 3, TC.shadow, 0.3);
  for (let x = 0; x < 64; x++) c.blend(x, 1, TC.stone7, 0.4);
}

// ===========================================================================
// Units — 64×80 chibi soldiers, 2-frame idle, rich palette, 2px outline
// ===========================================================================

const UW = 64;
const UH = 80;
const UX = 32;
const OUTLINE_PX = 2;
const FEET_ROW = 77;

const UT = {
  outline: col('#191320'),
  rim: col('#f6ecd2'),
  shadow: col('#18131a'),
  white: col('#f4efe4'),
  offwhite: col('#d7d0bf'),
  skin0: col('#9c6341'),
  skin1: col('#bf8354'),
  skin2: col('#dda06f'),
  skin3: col('#eec08d'),
  skin4: col('#f8d9ae'),
  hair0: col('#191316'),
  hair1: col('#261d23'),
  hair2: col('#392a31'),
  hair3: col('#523d46'),
  iron0: col('#232830'),
  iron1: col('#333c47'),
  iron2: col('#4a5563'),
  iron3: col('#65717f'),
  iron4: col('#8994a2'),
  iron5: col('#b6c1cb'),
  iron6: col('#e4eaf0'),
  rock4: col('#5b5b68'),
  rock5: col('#767684'),
  leather0: col('#2a1b0f'),
  leather1: col('#402c18'),
  leather2: col('#5d4326'),
  leather3: col('#7c5d38'),
  leather4: col('#9a7a4e'),
  wood0: col('#25160b'),
  wood1: col('#3d2712'),
  wood2: col('#56381b'),
  wood3: col('#724e28'),
  wood4: col('#906737'),
  wood5: col('#b08851'),
  gold0: col('#68450f'),
  gold1: col('#916719'),
  gold2: col('#ba8d2b'),
  gold3: col('#dfb94e'),
  gold4: col('#f7dd8d'),
  red0: col('#4e1210'),
  red1: col('#761d17'),
  red2: col('#9f3023'),
  red3: col('#c64f38'),
  red4: col('#e87c5d'),
  gemBlue0: col('#1b405f'),
  gemBlue1: col('#2b6f99'),
  gemBlue2: col('#4fa2c8'),
  gemBlue3: col('#a2e3f4'),
  gemRed0: col('#5c171a'),
  gemRed1: col('#8f2b2e'),
  gemRed2: col('#c24c4a'),
  gemRed3: col('#f28e7f'),
  gemGreen0: col('#1d3b22'),
  gemGreen1: col('#2f6b3a'),
  gemGreen2: col('#5aa35c'),
  gemGreen3: col('#a9e1a2'),
  canvas0: col('#5c5340'),
  canvas1: col('#817558'),
  canvas2: col('#a89a78'),
  canvas3: col('#cbbd98'),
  canvas4: col('#e5dab8'),
  canvas5: col('#f6efd8'),
  clay0: col('#6f4630'),
  clay1: col('#8f5c40'),
  clay2: col('#b07755'),
  clay3: col('#c99169'),
  clay4: col('#e0ac82'),
  clay5: col('#f0c9a2'),
  fur0: col('#241d16'),
  fur1: col('#3a2e21'),
  fur2: col('#55432f'),
  fur3: col('#705a3f'),
  fur4: col('#8e7553'),
  fur5: col('#ae946d'),
  horse0: col('#3c2614'),
  horse1: col('#55361c'),
  horse2: col('#6f4a28'),
  horse3: col('#8a5f34'),
  horse4: col('#a67a48'),
  horse5: col('#c59a63'),
  mane0: col('#25170e'),
  mane1: col('#382617'),
  mane2: col('#4e3622'),
  hoof0: col('#2b2523'),
  hoof1: col('#44403c'),
  gem: col('#6fe0ff'),
};

const TEAM = {
  cao: {
    deep: col('#121f36'),
    dark: col('#1e3150'),
    base: col('#2b4770'),
    main: col('#3e6298'),
    light: col('#5e86bb'),
    lighter: col('#8fb2dc'),
    trim: col('#d3e3f6'),
    accent: col('#abc8ea'),
    cloth: col('#20324c'),
    shadow: col('#0d1727'),
  },
  enemy: {
    deep: col('#3a2909'),
    dark: col('#5d4415'),
    base: col('#856326'),
    main: col('#b28d32'),
    light: col('#d6b555'),
    lighter: col('#f0d98e'),
    trim: col('#f6e8b8'),
    accent: col('#dbc47c'),
    cloth: col('#5b4718'),
    shadow: col('#241804'),
  },
  ally: {
    deep: col('#142a15'),
    dark: col('#244224'),
    base: col('#345c34'),
    main: col('#4a764a'),
    light: col('#6c9c6d'),
    lighter: col('#9bc597'),
    trim: col('#d6e9cd'),
    accent: col('#b8d5af'),
    cloth: col('#29462a'),
    shadow: col('#0e1c0f'),
  },
};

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
const FACTIONS = ['cao', 'enemy', 'ally'];
const DIRECTIONS = ['down', 'up', 'left', 'right'];
const MOUNTED = new Set(['cavalry', 'horseArcher', 'horseStrategist', 'xiliang']);
const ROBED = new Set(['strategist', 'taoist', 'fengshui', 'dancer', 'civilian', 'emperor', 'wizard']);

// -- small drawing helpers ---------------------------------------------------

function bevel(c, x, y, w, h, base, light, dark) {
  c.rect(x, y, w, h, base);
  c.hline(y, x, x + w - 1, light);
  c.vline(x, y, y + h - 1, light);
  c.hline(y + h - 1, x + 1, x + w - 1, dark);
  c.vline(x + w - 1, y + 1, y + h - 1, dark);
}

function plate(c, x, y, w, h, base, light, dark, shine = false) {
  bevel(c, x, y, w, h, base, light, dark);
  if (shine) c.rect(x + 2, y + 2, Math.max(1, w - 5), 1, light);
}

function metalBand(c, x, y, w, h) {
  c.rect(x, y, w, h, UT.iron2);
  c.hline(y, x, x + w - 1, UT.iron4);
  c.hline(y + h - 1, x, x + w - 1, UT.iron0);
  for (let i = x + 2; i < x + w - 1; i += 5) c.set(i, y + 1, UT.iron5);
}

function foldLine(c, x, y0, y1, dark, light) {
  c.vline(x, y0, y1, dark);
  c.vline(x + 1, y0 + 2, y1 - 1, light);
}

function drawEye(c, x, y) {
  c.rect(x, y, 3, 3, UT.outline);
  c.set(x + 1, y, UT.white);
  c.set(x + 2, y + 1, UT.skin0);
  c.set(x, y + 2, UT.skin1);
}

// -- head & headgear --------------------------------------------------------

function drawHead(c, f, family, facing, bob, hb) {
  const up = facing === 'up';
  const profile = facing === 'right';
  // hair mass
  c.ellipse(UX, hb, 13, 12, UT.hair1);
  c.ellipse(UX - 1, hb - 1, 11, 10, UT.hair2);
  c.ellipse(UX - 3, hb - 5, 5, 3, UT.hair3);

  if (up) {
    // back of the head: strands + tied hair / headgear
    for (let i = -1; i <= 1; i++) {
      c.line(UX + i * 5, hb - 10, UX + i * 6, hb + 9, UT.hair0, 1);
      c.line(UX + i * 5, hb - 8, UX + i * 5 + 1, hb + 6, UT.hair3, 1);
    }
    c.ellipse(UX, hb + 4, 9, 6, UT.hair1);
    c.rect(UX - 2, hb + 8, 4, 6, UT.skin1);
    drawHeadgear(c, f, family, facing, bob, hb);
    return;
  }

  if (!profile) {
    // front face
    c.ellipse(UX, hb + 6, 10, 8, UT.skin3);
    c.ellipse(UX + 2, hb + 7, 7, 6, UT.skin2);
    c.ellipse(UX - 3, hb + 4, 5, 4, UT.skin4);
    c.ellipse(UX + 4, hb + 2, 3, 2, UT.skin2);
    // ears
    c.ellipse(UX - 11, hb + 5, 2, 3.5, UT.skin2);
    c.ellipse(UX + 11, hb + 5, 2, 3.5, UT.skin2);
    c.set(UX - 11, hb + 5, UT.skin1);
    c.set(UX + 11, hb + 5, UT.skin1);
    // jagged fringe
    c.rect(UX - 11, hb - 3, 22, 4, UT.hair1);
    for (let i = -10; i <= 10; i += 3) {
      c.set(UX + i, hb + 1, UT.hair1);
      c.set(UX + i + 1, hb + 2, UT.hair2);
    }
    // sideburns
    c.rect(UX - 12, hb - 1, 3, 9, UT.hair1);
    c.rect(UX + 10, hb - 1, 3, 9, UT.hair1);
    // brows, eyes, nose, mouth
    c.hline(hb + 2, UX - 7, UX - 4, UT.hair0);
    c.hline(hb + 2, UX + 4, UX + 7, UT.hair0);
    drawEye(c, UX - 8, hb + 3);
    drawEye(c, UX + 5, hb + 3);
    c.hline(hb + 4, UX - 6, UX - 5, UT.skin1);
    c.hline(hb + 4, UX + 5, UX + 6, UT.skin1);
    c.set(UX, hb + 6, UT.skin1);
    c.set(UX, hb + 7, UT.skin0);
    c.hline(hb + 9, UX - 3, UX + 2, UT.skin0);
    c.set(UX - 1, hb + 10, UT.skin1);
    c.set(UX + 1, hb + 10, UT.skin1);
    // chin shading
    c.hline(hb + 12, UX - 4, UX + 3, UT.skin1);
  } else {
    // profile looking right
    c.ellipse(UX + 3, hb + 6, 9, 8, UT.skin3);
    c.ellipse(UX + 5, hb + 7, 6, 5, UT.skin2);
    c.ellipse(UX - 4, hb + 2, 7, 9, UT.hair1);
    c.ellipse(UX - 6, hb + 2, 5, 7, UT.hair2);
    c.rect(UX + 2, hb - 4, 9, 3, UT.hair1);
    c.rect(UX - 6, hb - 1, 4, 10, UT.hair1);
    c.set(UX + 12, hb + 6, UT.skin4);
    c.hline(hb + 5, UX + 11, UX + 12, UT.skin2);
    drawEye(c, UX + 7, hb + 3);
    c.hline(hb + 2, UX + 6, UX + 9, UT.hair0);
    c.hline(hb + 10, UX + 7, UX + 10, UT.skin0);
    c.set(UX + 10, hb + 11, UT.skin1);
    c.ellipse(UX - 4, hb + 5, 2, 3, UT.skin1);
    c.hline(hb + 12, UX + 1, UX + 8, UT.skin1);
  }
  drawHeadgear(c, f, family, facing, bob, hb);
}

function drawHeadgear(c, f, family, facing, bob, hb) {
  const up = facing === 'up';
  const front = !up;
  switch (family) {
    case 'lord': {
      // metal helmet with gold trim and a tall red plume
      c.ellipse(UX, hb - 5, 14, 7, UT.iron1);
      c.ellipse(UX, hb - 6, 12, 5.5, UT.iron2);
      c.ellipse(UX - 3, hb - 8, 7, 2.5, UT.iron4);
      metalBand(c, UX - 14, hb - 1, 28, 3);
      plate(c, UX - 13, hb - 1, 26, 4, f.main, f.light, f.dark);
      c.hline(hb, UX - 11, UX + 10, f.trim);
      // cheek guards
      plate(c, UX - 17, hb + 2, 5, 11, f.dark, f.base, f.shadow);
      if (facing === 'right') plate(c, UX + 11, hb + 8, 4, 6, f.dark, f.base, f.shadow);
      else plate(c, UX + 12, hb + 2, 5, 11, f.dark, f.base, f.shadow);
      // gold ridge + plume
      c.rect(UX - 1, hb - 12, 2, 9, UT.gold2);
      c.rect(UX - 1, hb - 15, 2, 3, UT.gold3);
      c.rect(UX - 2, hb - 23, 4, 9, UT.red1);
      c.rect(UX - 1, hb - 25, 2, 5, UT.red2);
      c.rect(UX - 1, hb - 27, 2, 3, UT.red3);
      c.rect(UX - 2, hb - 23, 1, 8, UT.red0);
      c.set(UX, hb - 28, UT.gold4);
      c.set(UX, hb - 20, UT.gold3);
      break;
    }
    case 'infantry': {
      c.ellipse(UX, hb - 5, 14, 7, UT.iron1);
      c.ellipse(UX, hb - 6, 12, 5.5, UT.iron3);
      c.ellipse(UX - 3, hb - 8, 7, 2.5, UT.iron5);
      metalBand(c, UX - 14, hb - 1, 28, 3);
      plate(c, UX - 13, hb - 1, 26, 3, f.main, f.light, f.dark);
      c.rect(UX - 17, hb + 1, 5, 12, f.dark);
      if (facing === 'right') c.rect(UX + 11, hb + 7, 4, 7, f.dark);
      else c.rect(UX + 12, hb + 1, 5, 12, f.dark);
      c.rect(UX - 2, hb - 11, 4, 4, f.trim);
      c.set(UX - 8, hb + 2, UT.gold3);
      c.set(UX + 7, hb + 2, UT.gold3);
      break;
    }
    case 'cavalry':
    case 'xiliang': {
      c.ellipse(UX, hb - 5, 14, 7, UT.iron1);
      c.ellipse(UX, hb - 6, 12, 5.5, UT.iron3);
      c.ellipse(UX - 3, hb - 8, 7, 2.5, UT.iron5);
      metalBand(c, UX - 14, hb - 1, 28, 3);
      plate(c, UX - 13, hb - 1, 26, 4, f.main, f.light, f.dark);
      c.rect(UX - 17, hb + 2, 5, 12, f.dark);
      if (facing === 'right') c.rect(UX + 11, hb + 8, 4, 7, f.dark);
      else c.rect(UX + 12, hb + 2, 5, 12, f.dark);
      c.rect(UX - 1, hb - 12, 2, 8, UT.gold2);
      c.rect(UX - 2, hb - 18, 4, 7, UT.red1);
      c.rect(UX - 1, hb - 20, 2, 3, UT.red2);
      c.set(UX, hb - 21, UT.gold4);
      if (family === 'xiliang') {
        // fur trim + heavier cheek guards
        c.rect(UX - 17, hb - 1, 34, 4, UT.fur5);
        c.rect(UX - 17, hb - 1, 34, 1, UT.fur4);
        c.rect(UX - 18, hb + 2, 4, 12, UT.leather1);
        c.rect(UX + 14, hb + 2, 4, 12, UT.leather1);
      }
      break;
    }
    case 'archer':
    case 'horseArcher': {
      c.ellipse(UX, hb - 5, 14, 6, UT.leather0);
      c.ellipse(UX, hb - 6, 12, 5, UT.leather2);
      c.ellipse(UX - 3, hb - 8, 7, 2.5, UT.leather4);
      c.hline(hb - 1, UX - 14, UX + 13, UT.leather1);
      c.rect(UX - 13, hb - 1, 26, 4, f.main);
      c.hline(hb - 1, UX - 12, UX + 11, f.light);
      c.rect(UX - 17, hb + 1, 4, 9, f.dark);
      if (facing === 'right') c.rect(UX + 12, hb + 8, 3, 6, f.dark);
      else c.rect(UX + 14, hb + 1, 4, 9, f.dark);
      // feather
      c.line(UX + 10, hb - 10, UX + 18, hb - 22, UT.white, 2);
      c.line(UX + 12, hb - 10, UX + 19, hb - 20, f.trim, 1);
      c.set(UX + 16, hb - 21, UT.offwhite);
      break;
    }
    case 'martial': {
      c.rect(UX - 13, hb - 4, 26, 5, f.trim);
      c.rect(UX - 13, hb - 5, 26, 2, f.light);
      c.rect(UX - 2, hb - 8, 4, 4, UT.hair1);
      c.line(UX - 13, hb - 2, UX - 20, hb + 8, f.trim, 2);
      c.line(UX - 20, hb + 8, UX - 17, hb + 14, f.light, 2);
      c.ellipse(UX - 18, hb + 15, 2, 3, f.dark);
      break;
    }
    case 'navy': {
      c.rect(UX - 14, hb - 4, 28, 5, f.dark);
      c.rect(UX - 14, hb - 5, 28, 2, f.main);
      c.rect(UX + 12, hb - 1, 5, 4, f.trim);
      c.line(UX + 16, hb + 1, UX + 21, hb + 12, f.main, 2);
      c.line(UX - 15, hb + 1, UX - 20, hb + 10, f.main, 2);
      c.set(UX + 17, hb + 12, UT.gold3);
      c.set(UX - 16, hb + 10, UT.gold3);
      break;
    }
    case 'bandit': {
      c.rect(UX - 14, hb - 7, 28, 7, UT.leather0);
      c.rect(UX - 14, hb - 7, 28, 2, UT.leather2);
      for (let i = -12; i <= 12; i += 4) c.set(UX + i, hb - 6, UT.leather1);
      c.rect(UX - 13, hb + 7, 26, 6, UT.leather0);
      c.rect(UX - 12, hb + 7, 24, 2, UT.leather2);
      c.rect(UX - 17, hb - 7, 4, 10, UT.leather1);
      c.rect(UX + 14, hb - 7, 4, 10, UT.leather1);
      c.set(UX - 17, hb + 3, UT.leather2);
      c.set(UX + 17, hb + 3, UT.leather2);
      // red headband knot
      c.rect(UX - 3, hb - 9, 6, 2, UT.red2);
      c.set(UX + 4, hb - 9, UT.red1);
      c.set(UX + 6, hb - 8, UT.red1);
      break;
    }
    case 'strategist':
    case 'fengshui':
    case 'horseStrategist': {
      c.rect(UX - 9, hb - 15, 18, 4, UT.canvas0);
      c.rect(UX - 7, hb - 18, 14, 4, UT.canvas1);
      c.rect(UX - 9, hb - 11, 18, 3, f.dark);
      c.hline(hb - 11, UX - 8, UX + 7, f.trim);
      c.rect(UX - 11, hb - 9, 22, 3, f.main);
      c.hline(hb - 8, UX - 10, UX + 9, f.light);
      c.rect(UX - 14, hb - 6, 4, 10, f.dark);
      c.rect(UX + 11, hb - 6, 4, 10, f.dark);
      c.rect(UX - 1, hb - 20, 2, 3, UT.gold2);
      c.set(UX, hb - 21, UT.gold3);
      if (family === 'fengshui') {
        c.rect(UX - 3, hb - 16, 7, 2, UT.white);
        c.set(UX - 2, hb - 17, UT.white);
        c.set(UX + 1, hb - 17, UT.white);
      } else {
        c.set(UX - 5, hb - 16, UT.gold3);
      }
      break;
    }
    case 'taoist': {
      c.rect(UX - 11, hb - 13, 22, 6, UT.canvas0);
      c.rect(UX - 9, hb - 16, 18, 4, UT.canvas1);
      c.rect(UX - 12, hb - 7, 24, 4, UT.iron1);
      c.hline(hb - 7, UX - 11, UX + 10, UT.iron3);
      c.rect(UX - 7, hb - 6, 14, 3, UT.white);
      c.set(UX - 3, hb - 5, UT.red2);
      c.set(UX, hb - 5, UT.red2);
      c.set(UX + 3, hb - 5, UT.red2);
      c.rect(UX - 15, hb - 6, 4, 10, UT.canvas0);
      c.rect(UX + 12, hb - 6, 4, 10, UT.canvas0);
      c.rect(UX - 1, hb - 18, 2, 3, UT.gold2);
      break;
    }
    case 'dancer': {
      c.ellipse(UX, hb - 10, 8, 6, UT.hair1);
      c.ellipse(UX - 2, hb - 12, 4, 3, UT.hair3);
      c.set(UX - 7, hb - 13, UT.gold3);
      c.set(UX + 6, hb - 14, UT.gold4);
      c.rect(UX - 1, hb - 17, 2, 6, UT.gold2);
      c.set(UX + 7, hb - 10, UT.gemRed2);
      c.set(UX - 7, hb - 7, UT.gemBlue2);
      c.line(UX + 7, hb - 8, UX + 15, hb + 6, f.trim, 1);
      c.line(UX - 7, hb - 7, UX - 16, hb + 8, f.light, 1);
      break;
    }
    case 'emperor': {
      // mian'guan: flat board crown + hanging beads
      c.rect(UX - 18, hb - 15, 36, 4, UT.gold2);
      c.rect(UX - 17, hb - 16, 34, 2, UT.gold3);
      c.rect(UX - 15, hb - 13, 30, 2, UT.gold1);
      c.rect(UX - 9, hb - 11, 18, 5, f.main);
      c.hline(hb - 11, UX - 8, UX + 7, f.trim);
      c.rect(UX - 18, hb - 12, 2, 8, UT.gold2);
      c.rect(UX + 16, hb - 12, 2, 8, UT.gold2);
      c.set(UX - 18, hb - 4, UT.red2);
      c.set(UX + 17, hb - 4, UT.red2);
      for (let i = -12; i <= 12; i += 6) c.set(UX + i, hb - 17, UT.gold4);
      // hanging bead strings at the sides
      for (const bx of [UX - 20, UX + 19]) {
        for (let i = 0; i < 4; i++) c.set(bx, hb - 10 + i * 2, i % 2 ? UT.red3 : UT.gold3);
      }
      break;
    }
    case 'civilian': {
      c.ellipse(UX, hb - 4, 21, 5, UT.canvas2);
      c.ellipse(UX, hb - 4, 19, 4, UT.canvas3);
      c.ellipse(UX, hb - 7, 11, 5, UT.canvas2);
      c.ellipse(UX - 2, hb - 9, 7, 3, UT.canvas3);
      for (let i = -17; i <= 17; i += 4) c.line(UX + i * 0.55, hb - 8, UX + i, hb - 1, UT.canvas1, 1);
      c.hline(hb - 2, UX - 18, UX + 17, UT.canvas1);
      c.rect(UX - 12, hb - 3, 24, 3, f.main);
      c.hline(hb - 3, UX - 11, UX + 10, f.trim);
      break;
    }
    case 'wizard': {
      c.poly([[UX - 13, hb - 3], [UX, hb - 26], [UX + 13, hb - 3]], UT.canvas0);
      c.poly([[UX - 9, hb - 3], [UX, hb - 21], [UX + 9, hb - 3]], f.dark);
      c.ellipse(UX, hb - 3, 19, 4, UT.canvas1);
      c.hline(hb - 2, UX - 18, UX + 17, UT.canvas0);
      c.rect(UX - 13, hb - 5, 26, 2, f.main);
      c.set(UX - 2, hb - 17, UT.gold4);
      c.set(UX + 4, hb - 12, UT.gold3);
      c.set(UX - 6, hb - 9, UT.gold3);
      c.set(UX + 1, hb - 23, UT.gold4);
      // long white beard
      c.rect(UX - 5, hb + 9, 11, 4, UT.white);
      c.rect(UX - 4, hb + 12, 9, 5, UT.offwhite);
      c.poly([[UX - 4, hb + 16], [UX + 4, hb + 16], [UX, hb + 24]], UT.white);
      c.hline(hb + 10, UX - 4, UX + 4, UT.offwhite);
      c.rect(UX - 8, hb + 6, 4, 3, UT.white);
      c.rect(UX + 5, hb + 6, 4, 3, UT.white);
      break;
    }
    default:
      break;
  }
}

// -- body -------------------------------------------------------------------

function drawLegs(c, f, facing, bob, mounted) {
  if (mounted) {
    // thighs over the saddle, boots in stirrups
    c.rect(UX - 10, 44 + bob, 8, 9, UT.leather1);
    c.rect(UX + 2, 44 + bob, 8, 9, UT.leather1);
    c.hline(44 + bob, UX - 9, UX - 3, UT.leather2);
    c.hline(44 + bob, UX + 3, UX + 9, UT.leather2);
    c.rect(UX - 11, 50 + bob, 8, 5, UT.leather1);
    c.rect(UX + 3, 50 + bob, 8, 5, UT.leather1);
    if (true) {
      c.rect(UX - 9, 45 + bob, 6, 3, f.base);
      c.hline(45 + bob, UX - 8, UX - 4, f.light);
      c.rect(UX + 3, 45 + bob, 6, 3, f.base);
      c.hline(45 + bob, UX + 4, UX + 8, f.light);
    }
    c.rect(UX - 12, 53 + bob, 9, 4, UT.iron2);
    c.rect(UX + 4, 53 + bob, 9, 4, UT.iron2);
    c.hline(53 + bob, UX - 11, UX - 4, UT.iron4);
    c.hline(53 + bob, UX + 4, UX + 11, UT.iron4);
    return;
  }
  // neutral cloth trousers + team-coloured knee plates
  c.rect(UX - 9, 53, 8, 17, UT.leather1);
  c.rect(UX + 1, 53, 8, 17, UT.leather1);
  c.rect(UX - 9, 53, 2, 17, UT.leather0);
  c.rect(UX + 7, 53, 2, 17, UT.leather0);
  c.hline(55, UX - 7, UX - 3, UT.leather2);
  c.hline(55, UX + 3, UX + 7, UT.leather2);
  c.rect(UX - 8, 58, 6, 4, f.base);
  c.rect(UX + 2, 58, 6, 4, f.base);
  c.hline(58, UX - 7, UX - 3, f.light);
  c.hline(58, UX + 3, UX + 7, f.light);
  // boots
  for (const bx of [UX - 12, UX + 2]) {
    c.rect(bx, 68, 11, 9, UT.leather1);
    c.rect(bx, 68, 11, 2, UT.leather3);
    c.rect(bx + 1, 70, 9, 3, UT.leather2);
    c.rect(bx + 2, 69, 7, 1, UT.leather4);
    c.rect(bx, 75, 11, 2, UT.leather0);
    c.hline(75, bx + 1, bx + 10, UT.leather2);
    c.rect(bx, 70, 1, 5, UT.leather0);
    c.rect(bx + 10, 70, 1, 5, UT.leather0);
  }
  // boot toes
  c.rect(UX - 12, 76, 11, 1, UT.leather3);
  c.rect(UX + 2, 76, 11, 1, UT.leather3);
}

function drawRobeSkirt(c, f, family, facing, bob) {
  const top = 52 + bob;
  // flared skirt
  c.poly([[UX - 9, top], [UX + 9, top], [UX + 17, 73], [UX - 16, 73]], f.main);
  c.poly([[UX + 3, top], [UX + 9, top], [UX + 17, 73], [UX + 8, 73]], f.dark);
  c.poly([[UX - 9, top], [UX - 4, top], [UX - 8, 73], [UX - 16, 73]], f.light);
  // vertical folds
  for (const fx of [-12, -6, 0, 6, 12]) {
    c.line(UX + fx, top + 2, UX + fx * 1.5, 71, fx % 2 ? f.dark : f.light, 1);
  }
  // hem trim
  c.poly([[UX - 16, 69], [UX + 17, 69], [UX + 17, 73], [UX - 16, 73]], f.trim);
  c.hline(71, UX - 15, UX + 16, f.dark);
  // shoes
  c.rect(UX - 8, 73, 7, 5, UT.leather1);
  c.rect(UX + 2, 73, 7, 5, UT.leather1);
  c.hline(73, UX - 7, UX - 2, UT.leather3);
  c.hline(73, UX + 3, UX + 8, UT.leather3);
  c.rect(UX - 8, 76, 7, 1, UT.leather0);
  c.rect(UX + 2, 76, 7, 1, UT.leather0);

  if (family === 'dancer') {
    // slit showing legs + anklets
    c.poly([[UX - 4, 55], [UX + 4, 55], [UX + 6, 72], [UX - 6, 72]], f.dark);
    c.rect(UX - 4, 56, 3, 16, UT.skin2);
    c.rect(UX + 2, 56, 3, 16, UT.skin2);
    c.rect(UX - 4, 56, 1, 16, UT.skin3);
    c.rect(UX + 4, 56, 1, 16, UT.skin3);
    c.rect(UX - 4, 68, 3, 2, UT.gold2);
    c.rect(UX + 2, 68, 3, 2, UT.gold2);
  }
  if (family === 'emperor') {
    c.line(UX - 8, top + 1, UX - 13, 70, UT.gold2, 2);
    c.line(UX + 7, top + 1, UX + 12, 70, UT.gold2, 2);
    c.hline(68, UX - 14, UX + 15, UT.gold2);
    c.ellipse(UX, 61, 5, 5, UT.gold2);
    c.ellipse(UX, 61, 3, 3, UT.gold4);
    c.set(UX, 61, UT.red2);
  }
  if (family === 'wizard') {
    c.set(UX - 7, 56, UT.gold4);
    c.set(UX + 8, 60, UT.gold3);
    c.set(UX - 2, 64, UT.gold3);
    c.set(UX + 4, 66, UT.gold4);
    c.set(UX - 10, 63, UT.offwhite);
  }
  if (family === 'taoist') {
    c.rect(UX - 4, 55, 8, 6, UT.white);
    c.set(UX, 57, UT.red2);
    c.set(UX - 2, 58, UT.red2);
    c.set(UX + 2, 58, UT.red2);
  }
  if (family === 'fengshui') {
    c.ellipse(UX, 58, 4, 4, UT.white);
    c.hline(57, UX - 2, UX + 2, UT.iron1);
    c.hline(59, UX - 2, UX + 2, UT.iron1);
    c.set(UX - 2, 55, UT.iron1);
    c.set(UX + 2, 55, UT.iron1);
  }
}

function drawTorsoRobe(c, f, family, facing, bob) {
  const top = 30 + bob;
  c.rect(UX - 2, top - 3, 4, 4, UT.skin1);
  // collar V
  c.rect(UX - 9, top, 18, 4, f.main);
  c.hline(top, UX - 8, UX + 7, f.trim);
  c.line(UX - 7, top + 1, UX, top + 7, UT.white, 1);
  c.line(UX + 7, top + 1, UX, top + 7, UT.white, 1);
  // body
  c.rect(UX - 9, top + 4, 18, 18, f.main);
  c.rect(UX - 9, top + 4, 18, 2, f.light);
  c.rect(UX + 2, top + 5, 7, 16, f.dark);
  // wide sleeves
  for (const side of [-1, 1]) {
    const sx = side < 0 ? UX - 21 : UX + 9;
    c.rect(sx, top + 5, 12, 15, f.main);
    c.rect(sx + (side < 0 ? 0 : 8), top + 5, 4, 15, f.dark);
    c.rect(sx, top + 18, 12, 4, f.trim);
    c.hline(top + 18, sx + 1, sx + 10, f.light);
    // hands
    c.rect(side < 0 ? UX - 20 : UX + 12, top + 21, 5, 5, UT.skin2);
    c.rect(side < 0 ? UX - 20 : UX + 12, top + 21, 2, 5, UT.skin1);
  }
  // sash
  c.rect(UX - 9, top + 17, 18, 4, f.dark);
  c.hline(top + 17, UX - 8, UX + 7, f.light);
  c.rect(UX - 2, top + 17, 5, 4, f.trim);
  c.rect(UX - 1, top + 18, 3, 2, UT.gold2);
  // folds
  for (const fx of [-6, -3, 3, 6]) c.vline(UX + fx, top + 6, top + 20, fx % 2 ? f.dark : f.light);
  // family emblems
  if (family === 'emperor') {
    c.hline(top + 3, UX - 8, UX + 7, UT.gold2);
    c.hline(top + 14, UX - 8, UX + 7, UT.gold2);
    c.ellipse(UX, top + 9, 4, 4, UT.gold2);
    c.ellipse(UX, top + 9, 2, 2, UT.gold4);
  } else if (family === 'wizard') {
    c.set(UX - 5, top + 6, UT.gold4);
    c.set(UX + 4, top + 11, UT.gold3);
    c.set(UX - 2, top + 15, UT.gold3);
    c.set(UX + 6, top + 7, UT.offwhite);
  } else if (family === 'dancer') {
    c.hline(top + 5, UX - 7, UX + 6, f.trim);
    c.set(UX - 1, top + 8, UT.gold3);
    c.set(UX + 3, top + 12, UT.gemBlue2);
  } else if (family === 'civilian') {
    c.rect(UX - 9, top + 15, 18, 3, f.main);
    c.hline(top + 15, UX - 8, UX + 7, f.trim);
  }
}

function drawArmourTorso(c, f, family, facing, bob) {
  const top = 30 + bob;
  const ragged = family === 'bandit';
  const sleeveless = family === 'navy' || family === 'martial';
  const main = ragged ? UT.leather2 : f.main;
  const light = ragged ? UT.leather4 : f.light;
  const dark = ragged ? UT.leather0 : f.dark;
  if (!sleeveless) c.rect(UX - 2, top - 3, 4, 4, UT.skin1);
  // shoulder base
  c.rect(UX - 11, top, 22, 4, dark);
  if (sleeveless) {
    // bare chest + team vest straps
    c.rect(UX - 9, top + 3, 18, 20, UT.skin2);
    c.rect(UX - 9, top + 3, 18, 2, UT.skin3);
    c.rect(UX + 2, top + 4, 7, 18, UT.skin1);
    c.rect(UX - 9, top + 1, 5, 22, main);
    c.rect(UX + 5, top + 1, 5, 22, main);
    c.hline(top + 1, UX - 8, UX - 5, light);
    c.hline(top + 1, UX + 6, UX + 8, light);
    // muscle / wrap
    c.rect(UX - 4, top + 6, 8, 3, UT.skin1);
    c.hline(top + 7, UX - 5, UX + 4, UT.skin0);
    c.rect(UX - 2, top + 12, 4, 6, f.dark);
    c.rect(UX - 1, top + 13, 2, 2, f.light);
    // arms bare
    for (const side of [-1, 1]) {
      const ax = side < 0 ? UX - 21 : UX + 10;
      c.rect(ax, top + 5, 11, 17, UT.skin2);
      c.rect(ax + 8, top + 5, 3, 17, UT.skin1);
      c.rect(ax, top + 19, 11, 4, UT.skin1);
      c.rect(ax + 2, top + 21, 6, 2, UT.skin0);
    }
  } else {
    // chest armour
    c.rect(UX - 10, top + 3, 20, 20, main);
    plate(c, UX - 9, top + 4, 18, 9, light, f.lighter, dark, true);
    plate(c, UX - 9, top + 14, 18, 7, f.base, light, dark);
    c.hline(top + 13, UX - 9, UX + 8, dark);
    c.vline(UX, top + 4, top + 21, dark);
    c.vline(UX - 2, top + 5, top + 12, light);
    // side lames
    for (let i = 0; i < 3; i++) {
      c.rect(UX - 11, top + 7 + i * 4, 3, 3, dark);
      c.rect(UX + 9, top + 7 + i * 4, 3, 3, dark);
      c.hline(top + 7 + i * 4, UX - 10, UX - 9, f.base);
      c.hline(top + 7 + i * 4, UX + 9, UX + 10, f.base);
    }
    // gold trim for lord / xiliang
    if (family === 'lord' || family === 'xiliang') {
      c.hline(top + 4, UX - 8, UX + 7, UT.gold2);
      c.hline(top + 20, UX - 8, UX + 7, UT.gold2);
      c.set(UX - 4, top + 6, UT.gold3);
      c.set(UX + 3, top + 6, UT.gold3);
    }
    if (family === 'xiliang') {
      c.rect(UX - 13, top, 26, 4, UT.fur5);
      c.rect(UX - 13, top, 26, 2, UT.fur4);
      c.set(UX - 12, top + 1, UT.fur3);
      c.set(UX + 11, top + 1, UT.fur3);
    }
    // arms with vambraces
    for (const side of [-1, 1]) {
      const ax = side < 0 ? UX - 21 : UX + 11;
      c.rect(ax, top + 4, 10, 8, dark);
      c.rect(ax + (side < 0 ? 0 : 7), top + 4, 3, 8, main);
      c.hline(top + 4, ax + 1, ax + 8, light);
      metalBand(c, ax, top + 12, 10, 8);
      c.rect(ax + 2, top + 13, 6, 2, UT.iron4);
      c.rect(ax + 2, top + 19, 6, 4, UT.skin2);
      c.rect(ax + 2, top + 19, 2, 4, UT.skin1);
    }
  }
  // belt
  c.rect(UX - 10, top + 21, 20, 4, UT.leather1);
  c.hline(top + 21, UX - 9, UX + 8, UT.leather3);
  c.rect(UX - 3, top + 21, 7, 4, UT.gold2);
  c.rect(UX - 2, top + 22, 5, 2, UT.gold4);
  c.set(UX, top + 23, UT.gold0);
  // tassets
  c.rect(UX - 10, top + 25, 9, 6, f.base);
  c.rect(UX + 2, top + 25, 9, 6, f.base);
  c.hline(top + 25, UX - 9, UX - 3, f.light);
  c.hline(top + 25, UX + 3, UX + 9, f.light);
  c.hline(top + 30, UX - 9, UX - 3, f.dark);
  c.hline(top + 30, UX + 3, UX + 9, f.dark);
  c.set(UX - 6, top + 27, UT.gold3);
  c.set(UX + 5, top + 27, UT.gold3);
  if (ragged) {
    // torn hem + team sash
    c.line(UX - 10, top + 4, UX + 9, top + 19, f.main, 3);
    c.line(UX - 10, top + 4, UX + 9, top + 19, f.light, 1);
    for (let x = UX - 10; x <= UX + 10; x += 4) c.set(x, top + 30, UT.leather0);
  }
}

function drawCape(c, f, facing, bob, overlay) {
  if (facing === 'up') {
    if (!overlay) return;
    c.poly([[UX - 13, 30 + bob], [UX + 12, 30 + bob], [UX + 16, 52 + bob], [UX + 11, 70], [UX - 10, 70], [UX - 16, 52 + bob]], f.deep);
    c.poly([[UX - 11, 32 + bob], [UX + 10, 32 + bob], [UX + 12, 52 + bob], [UX + 7, 67], [UX - 7, 67], [UX - 12, 52 + bob]], f.dark);
    c.vline(UX, 33 + bob, 68, f.main);
    c.line(UX - 12, 33 + bob, UX - 14, 51 + bob, f.trim, 1);
    c.line(UX + 11, 33 + bob, UX + 13, 51 + bob, f.trim, 1);
    c.hline(68, UX - 9, UX + 9, f.trim);
    for (const fx of [-8, -4, 5, 9]) foldLine(c, UX + fx, 36 + bob, 64, f.deep, f.main);
    c.ellipse(UX, 41 + bob, 3, 3, UT.gold2);
    return;
  }
  if (overlay) return;
  if (facing === 'down') {
    c.poly([[UX - 13, 30 + bob], [UX + 12, 30 + bob], [UX + 18, 55], [UX + 12, 70], [UX - 11, 70], [UX - 18, 55]], f.deep);
    c.line(UX - 17, 53, UX - 11, 69, f.trim, 1);
    c.line(UX + 16, 53, UX + 11, 69, f.trim, 1);
    c.set(UX - 15, 58, f.main);
    c.set(UX + 14, 58, f.main);
  } else {
    c.poly([[UX - 5, 30 + bob], [UX + 9, 30 + bob], [UX + 8, 46], [UX + 2, 66], [UX - 14, 70], [UX - 21, 54], [UX - 17, 40]], f.deep);
    c.line(UX - 19, 52, UX - 13, 68, f.trim, 1);
    for (let i = 0; i < 3; i++) foldLine(c, UX - 16 + i * 4, 38, 65, f.shadow, f.dark);
  }
}

// -- weapons & props --------------------------------------------------------

function drawSword(c, facing, hx, hy, gold = false, sway = 0) {
  if (facing === 'right') {
    c.line(hx - 4, hy + 6, hx + 2, hy - 1, UT.leather1, 4);
    c.line(hx, hy, hx + 5, hy - 5, gold ? UT.gold3 : UT.iron4, 4);
    const bx = hx + 3, by = hy - 3;
    c.line(bx, by, bx + 13, by - 22, UT.iron3, 4);
    c.line(bx + 2, by - 2, bx + 14, by - 21, UT.iron5, 1);
    c.line(bx + 1, by - 4, bx + 4, by - 10, UT.iron6, 1);
    c.set(bx + 14, by - 24, UT.iron5);
    c.set(hx - 5, hy + 7, UT.gold2);
  } else {
    const x = hx + sway;
    c.rect(x, hy - 7, 5, 9, UT.leather1);
    c.rect(x, hy - 7, 2, 9, UT.leather2);
    c.rect(x - 2, hy - 10, 9, 3, gold ? UT.gold3 : UT.iron4);
    c.rect(x, hy - 33, 5, 24, UT.iron3);
    c.rect(x + 1, hy - 32, 2, 22, UT.iron5);
    c.rect(x + 3, hy - 32, 1, 20, UT.iron2);
    c.rect(x + 1, hy - 35, 3, 3, UT.iron5);
    c.rect(x + 1, hy - 12, 3, 1, UT.iron1);
    c.rect(x, hy + 1, 5, 2, UT.gold2);
  }
}

function drawShield(c, f, facing, bob) {
  const cy = 44 + bob;
  if (facing === 'right') {
    // held forward
    c.ellipse(UX + 20, cy, 8, 15, f.dark);
    c.ellipse(UX + 19, cy, 7, 14, f.main);
    c.ellipse(UX + 17, cy - 1, 4, 12, f.light);
    c.ellipse(UX + 19, cy, 3, 8, f.base);
    c.ellipse(UX + 20, cy, 2, 6, UT.iron3);
    c.ellipse(UX + 20, cy, 1, 3, UT.iron5);
    c.vline(UX + 13, cy - 12, cy + 12, UT.iron2);
    for (let i = -10; i <= 10; i += 5) c.set(UX + 25, cy + i, UT.iron4);
  } else {
    const bx = UX - 20;
    c.ellipse(bx + 1, cy + 1, 11, 16, f.shadow);
    c.ellipse(bx, cy, 11, 16, f.dark);
    c.ellipse(bx, cy, 9, 14, f.main);
    c.ellipse(bx - 2, cy - 2, 6, 10, f.light);
    c.ellipse(bx, cy, 3, 8, f.base);
    c.ellipse(bx, cy, 2, 5, UT.iron4);
    c.ellipse(bx - 1, cy - 1, 1, 2, UT.iron6);
    c.hline(cy - 16, bx - 8, bx + 8, f.trim);
    c.hline(cy + 15, bx - 8, bx + 8, f.dark);
    for (let i = -12; i <= 12; i += 6) {
      c.set(bx - 8, cy + i, UT.iron3);
      c.set(bx + 8, cy + i, UT.iron3);
    }
    c.rect(bx - 1, cy - 20, 2, 4, UT.leather1);
  }
}

function drawSpear(c, facing, hx, hy, sway = 0) {
  if (facing === 'right') {
    c.line(hx - 26, 68, hx + 20, hy - 6, UT.wood2, 4);
    c.line(hx - 25, 67, hx + 20, hy - 7, UT.wood4, 1);
    c.line(hx + 18, hy - 10, hx + 30, hy - 28, UT.iron3, 4);
    c.line(hx + 19, hy - 12, hx + 30, hy - 27, UT.iron5, 1);
    c.set(hx + 31, hy - 30, UT.iron6);
    c.rect(hx + 10, hy - 2, 6, 5, UT.red2);
    c.rect(hx + 10, hy - 2, 3, 4, UT.red3);
    c.rect(hx - 6, 46, 6, 3, UT.leather2);
  } else {
    const x = hx + sway;
    c.rect(x, 5, 4, 70, UT.wood2);
    c.rect(x + 1, 6, 1, 68, UT.wood4);
    c.rect(x + 3, 6, 1, 68, UT.wood1);
    c.rect(x - 1, 20, 6, 3, UT.leather2);
    c.rect(x - 1, 52, 6, 3, UT.leather2);
    c.rect(x, 2, 4, 8, UT.iron3);
    c.rect(x + 1, 2, 2, 6, UT.iron5);
    c.rect(x + 1, 0, 2, 3, UT.iron4);
    c.rect(x - 2, 10, 8, 3, UT.red2);
    c.rect(x - 1, 10, 5, 2, UT.red3);
    c.rect(x, 13, 3, 2, UT.red1);
    c.rect(x + 1, 8, 2, 1, UT.gold3);
  }
}

function drawBow(c, facing, hx, hy, sway = 0, quiver = true) {
  if (facing === 'right') {
    // curved bow held forward
    for (let i = 0; i <= 22; i++) {
      const t = i / 22;
      const x = hx + 1 + Math.round(4 * Math.sin(Math.PI * t));
      const y = hy - 22 + i * 2;
      c.set(x, y, UT.wood0);
      c.set(x + 1, y, UT.wood2);
      c.set(x + 2, y, UT.wood4);
    }
    c.line(hx + 2, hy - 22, hx + 2, hy + 22, UT.offwhite, 1);
    c.rect(hx + 3, hy - 2, 4, 6, UT.leather2);
    c.hline(hy, hx + 4, hx + 22, UT.wood3);
    c.set(hx + 23, hy, UT.iron5);
    c.line(hx + 18, hy - 6, hx + 21, hy - 3, UT.red3, 1);
  } else {
    const x = hx + 2 + sway;
    for (let i = 0; i <= 22; i++) {
      const t = i / 22;
      const bx = x + Math.round(5 * Math.sin(Math.PI * t));
      const y = hy - 24 + i * 2;
      c.set(bx, y, UT.wood0);
      c.set(bx - 1, y, UT.wood2);
      c.set(bx - 2, y, UT.wood4);
    }
    c.vline(x, hy - 24, hy + 20, UT.offwhite);
    c.rect(x - 2, hy - 4, 6, 8, UT.leather2);
    c.rect(x - 1, hy - 3, 4, 6, UT.leather3);
    c.rect(x - 1, hy - 1, 4, 1, UT.gold2);
    c.set(x, hy - 26, UT.iron4);
    c.set(x, hy + 22, UT.iron4);
  }
  if (quiver && facing !== 'down') {
    // quiver on the back / hip (drawn here so it reads next to the bow)
    const bx = facing === 'right' ? UX - 20 : UX + 12;
    c.rect(bx, 26, 7, 18, UT.leather1);
    c.rect(bx + 1, 27, 5, 15, UT.leather3);
    c.hline(29, bx + 1, bx + 5, UT.leather4);
    for (let i = 0; i < 3; i++) {
      c.vline(bx + 1 + i * 2, 18, 26, UT.wood3);
      c.set(bx + 1 + i * 2, 17, UT.iron4);
      c.set(bx + 2 + i * 2, 20, UT.white);
    }
  }
}

function drawFan(c, f, facing, hx, hy, sway = 0) {
  const fx = hx + 2 + sway;
  const fy = hy - 14;
  if (facing === 'right') {
    c.line(hx - 2, hy, fx, fy + 8, f.dark, 3);
    c.ellipse(fx + 5, fy, 8, 6, f.trim);
    c.ellipse(fx + 5, fy, 7, 5, UT.canvas4);
    c.ellipse(fx + 4, fy - 1, 5, 3, UT.white);
    for (let i = -2; i <= 2; i++) c.line(fx - 1, fy + 6, fx + 5 + i * 3, fy - 4, f.dark, 1);
    c.rect(fx - 2, fy + 6, 3, 3, UT.wood3);
    c.set(fx + 8, fy - 4, f.light);
  } else {
    c.line(hx - 3, hy, fx, fy + 12, f.dark, 3);
    c.ellipse(fx, fy, 9, 7, f.trim);
    c.ellipse(fx, fy, 8, 6, UT.canvas4);
    c.ellipse(fx - 1, fy - 1, 6, 4, UT.white);
    for (let i = -3; i <= 3; i++) c.line(fx, fy + 6, fx + i * 2.6, fy - 5, f.dark, 1);
    c.rect(fx - 1, fy + 6, 3, 4, UT.wood3);
    c.set(fx - 3, fy - 4, f.light);
    c.set(fx + 2, fy - 6, f.trim);
  }
}

function drawStaff(c, f, facing, hx, hy, sway = 0) {
  if (facing === 'right') {
    c.line(hx - 28, 70, hx + 10, hy - 12, UT.wood2, 4);
    c.line(hx - 27, 69, hx + 10, hy - 13, UT.wood4, 1);
    c.line(hx + 8, hy - 16, hx + 16, hy - 30, UT.wood2, 4);
    c.ellipse(hx + 17, hy - 32, 4, 4, UT.wood3);
    c.ellipse(hx + 17, hy - 33, 3, 3, UT.wood5);
    c.rect(hx + 13, hy - 26, 5, 2, UT.gold2);
    c.rect(hx - 2, 44, 6, 4, UT.leather2);
    c.rect(hx + 14, hy - 36, 2, 2, f.trim);
  } else {
    const x = hx + sway;
    c.vline(x, 5, 74, UT.wood2);
    c.vline(x + 1, 6, 73, UT.wood4);
    c.vline(x + 2, 7, 73, UT.wood1);
    c.ellipse(x, 4, 4, 4, UT.wood3);
    c.ellipse(x - 1, 3, 2, 2, UT.wood5);
    c.rect(x - 3, 9, 7, 2, UT.gold2);
    c.rect(x - 3, 18, 7, 2, f.trim);
    c.rect(x - 3, 56, 7, 3, UT.leather2);
    c.rect(x - 1, 2, 2, 2, f.light);
  }
}

function drawDao(c, facing, hx, hy, sway = 0) {
  if (facing === 'right') {
    c.line(hx - 3, hy + 5, hx + 2, hy, UT.leather1, 4);
    c.line(hx, hy - 1, hx + 4, hy - 5, UT.gold2, 4);
    c.line(hx + 3, hy - 4, hx + 10, hy - 14, UT.iron3, 4);
    c.line(hx + 6, hy - 8, hx + 13, hy - 17, UT.iron4, 3);
    c.line(hx + 8, hy - 10, hx + 15, hy - 18, UT.iron5, 1);
    c.set(hx + 16, hy - 19, UT.iron6);
    c.set(hx - 4, hy + 6, UT.gold2);
  } else {
    const x = hx + sway;
    c.rect(x, hy - 2, 4, 10, UT.leather1);
    c.rect(x - 1, hy - 4, 6, 3, UT.gold2);
    c.rect(x + 3, hy - 22, 4, 16, UT.iron3);
    c.rect(x + 4, hy - 21, 1, 12, UT.iron5);
    c.line(x + 5, hy - 24, x + 12, hy - 30, UT.iron3, 4);
    c.line(x + 7, hy - 26, x + 13, hy - 31, UT.iron5, 1);
    c.set(x + 14, hy - 32, UT.iron6);
    c.rect(x - 1, hy + 7, 6, 2, UT.gold2);
  }
}

function drawTrident(c, f, facing, hx, hy, sway = 0) {
  if (facing === 'right') {
    c.line(hx - 26, 70, hx + 16, hy - 14, UT.wood2, 4);
    c.line(hx - 25, 69, hx + 16, hy - 15, UT.wood4, 1);
    c.line(hx + 14, hy - 18, hx + 26, hy - 32, UT.iron3, 3);
    c.line(hx + 24, hy - 32, hx + 28, hy - 40, UT.iron4, 2);
    c.line(hx + 26, hy - 36, hx + 32, hy - 34, UT.iron4, 2);
    c.line(hx + 26, hy - 36, hx + 22, hy - 42, UT.iron4, 2);
    c.rect(hx + 12, hy - 20, 5, 3, f.trim);
  } else {
    const x = hx + sway;
    c.rect(x, 10, 4, 64, UT.wood2);
    c.rect(x + 1, 11, 1, 62, UT.wood4);
    c.rect(x + 3, 12, 1, 60, UT.wood1);
    c.rect(x - 7, 8, 18, 3, UT.iron3);
    c.hline(8, x - 6, x + 10, UT.iron5);
    c.rect(x - 7, 2, 3, 8, UT.iron3);
    c.rect(x - 6, 1, 1, 6, UT.iron5);
    c.rect(x + 1, 0, 4, 9, UT.iron3);
    c.rect(x + 2, 0, 1, 7, UT.iron5);
    c.rect(x + 10, 2, 3, 8, UT.iron3);
    c.rect(x + 11, 1, 1, 6, UT.iron5);
    c.set(x - 6, 0, UT.iron6);
    c.set(x + 2, 0, UT.iron6);
    c.set(x + 11, 0, UT.iron6);
    c.rect(x - 2, 16, 8, 3, f.trim);
    c.rect(x - 2, 56, 8, 3, UT.leather2);
  }
}

function drawRibbons(c, f, facing, bob, sway = 0) {
  const top = 32 + bob;
  if (facing === 'right') {
    c.line(UX - 14, top + 6, UX - 24, top - 2, f.lighter, 2);
    c.line(UX - 24, top - 2, UX - 30, top + 8, f.trim, 2);
    c.line(UX - 30, top + 8, UX - 24, top + 18, UT.white, 1);
    c.line(UX - 8, top + 20, UX - 22, top + 28, f.lighter, 2);
    c.line(UX - 22, top + 28, UX - 28, top + 40, f.trim, 2);
    c.line(UX - 28, top + 40, UX - 20, top + 48, UT.white, 1);
    c.line(UX + 10, top + 4, UX + 20, top - 8, f.trim, 2);
    c.line(UX + 20, top - 8, UX + 28, top - 2, f.lighter, 2);
  } else {
    c.line(UX - 12, top + 4, UX - 24, top - 4, f.lighter, 2);
    c.line(UX - 24, top - 4, UX - 30, top + 6, f.trim, 2);
    c.line(UX - 30, top + 6, UX - 24, top + 16, UT.white, 1);
    c.line(UX + 11, top + 4, UX + 24, top - 6, f.trim, 2);
    c.line(UX + 24, top - 6, UX + 30, top + 2, f.lighter, 2);
    c.line(UX + 30, top + 2, UX + 24, top + 12, UT.white, 1);
    c.line(UX - 6, top + 27, UX - 20, top + 36, f.lighter, 2);
    c.line(UX - 20, top + 36, UX - 26, top + 50, f.trim, 2);
    c.line(UX + 5, top + 27, UX + 20, top + 38, f.trim, 2);
    c.line(UX + 20, top + 38, UX + 26, top + 50, f.lighter, 2);
  }
}

// -- mounts -----------------------------------------------------------------

function drawMount(c, f, facing, rng) {
  const H = UT;
  if (facing === 'down') {
    // front legs + hooves
    for (const lx of [UX - 19, UX + 10]) {
      c.rect(lx, 58, 9, 17, UT.horse1);
      c.rect(lx + 1, 58, 6, 15, UT.horse2);
      c.rect(lx + 1, 74, 9, 4, UT.hoof0);
      c.rect(lx + 2, 75, 7, 2, UT.hoof1);
      c.hline(76, lx + 2, lx + 8, UT.iron3);
    }
    // chest / body
    c.ellipse(UX + 2, 55, 20, 16, UT.horse1);
    c.ellipse(UX + 1, 58, 16, 12, UT.horse2);
    c.ellipse(UX - 2, 62, 10, 7, UT.horse3);
    c.ellipse(UX - 5, 60, 5, 4, UT.horse4);
    // neck + head turned to the viewer-left
    c.poly([[UX - 8, 54], [UX - 20, 34], [UX - 29, 37], [UX - 16, 64]], UT.horse1);
    c.ellipse(UX - 24, 45, 9, 13, UT.horse2);
    c.ellipse(UX - 26, 48, 6, 10, UT.horse3);
    c.rect(UX - 37, 48, 12, 7, UT.horse4);
    c.rect(UX - 37, 53, 11, 2, UT.horse1);
    c.rect(UX - 26, 37, 2, 14, UT.canvas5);
    c.set(UX - 30, 43, UT.outline);
    c.set(UX - 31, 52, UT.outline);
    c.set(UX - 28, 52, UT.outline);
    c.ellipse(UX - 29, 28, 3, 6, UT.horse1);
    c.ellipse(UX - 20, 29, 3, 6, UT.horse1);
    c.ellipse(UX - 29, 29, 1.5, 3, UT.horse3);
    c.ellipse(UX - 20, 30, 1.5, 3, UT.horse3);
    c.poly([[UX - 22, 36], [UX - 17, 27], [UX - 13, 36]], UT.mane0);
    c.line(UX - 16, 36, UX - 23, 50, UT.mane0, 3);
    c.line(UX - 15, 37, UX - 22, 49, UT.mane1, 1);
    c.hline(52, UX - 37, UX - 27, UT.leather1);
    c.hline(51, UX - 36, UX - 28, UT.leather3);
    // saddle
    c.rect(UX - 8, 44, 26, 8, UT.leather1);
    c.rect(UX - 7, 44, 24, 2, f.main);
    c.hline(44, UX - 6, UX + 16, f.light);
    c.rect(UX - 6, 47, 22, 3, UT.leather2);
    c.rect(UX - 10, 49, 6, 3, UT.gold2);
    c.rect(UX + 14, 49, 6, 3, UT.gold2);
    c.rect(UX - 13, 52, 4, 10, UT.leather1);
    c.rect(UX + 19, 52, 4, 10, UT.leather1);
    c.rect(UX - 13, 61, 6, 3, UT.iron2);
    c.rect(UX + 17, 61, 6, 3, UT.iron2);
  } else if (facing === 'up') {
    for (const lx of [UX - 19, UX + 10]) {
      c.rect(lx, 58, 9, 17, UT.horse1);
      c.rect(lx + 1, 58, 6, 15, UT.horse2);
      c.rect(lx + 1, 74, 9, 4, UT.hoof0);
      c.rect(lx + 2, 75, 7, 2, UT.hoof1);
    }
    c.ellipse(UX, 54, 20, 16, UT.horse1);
    c.ellipse(UX - 2, 51, 15, 11, UT.horse2);
    c.ellipse(UX - 4, 48, 8, 5, UT.horse3);
    c.ellipse(UX + 6, 58, 9, 8, UT.horse1);
    // braided tail
    c.rect(UX - 2, 55, 5, 19, UT.mane0);
    c.rect(UX - 1, 56, 2, 17, UT.mane1);
    c.rect(UX - 4, 70, 9, 6, UT.mane0);
    c.rect(UX - 3, 71, 6, 4, UT.mane2);
    c.hline(64, UX - 3, UX + 2, f.trim);
    c.set(UX, 67, f.light);
    // saddle
    c.rect(UX - 8, 44, 26, 8, UT.leather1);
    c.rect(UX - 7, 44, 24, 2, f.main);
    c.hline(44, UX - 6, UX + 16, f.light);
    c.rect(UX - 6, 47, 22, 3, UT.leather2);
    c.rect(UX - 10, 49, 6, 3, UT.gold2);
    c.rect(UX + 14, 49, 6, 3, UT.gold2);
    c.ellipse(UX - 14, 52, 4, 7, UT.horse2);
    c.ellipse(UX + 15, 52, 4, 7, UT.horse2);
  } else {
    // side profile facing right
    const legs = [[UX - 22, 58], [UX - 15, 58], [UX + 12, 58], [UX + 19, 58]];
    legs.forEach(([lx], i) => {
      c.rect(lx, 58, 6, 17, i === 0 || i === 3 ? UT.horse1 : UT.horse2);
      c.rect(lx + 1, 59, 4, 14, UT.horse3);
      c.rect(lx, 74, 8, 4, UT.hoof0);
      c.rect(lx + 1, 75, 6, 2, UT.hoof1);
      c.rect(lx + 1, 68, 4, 2, UT.horse1);
    });
    c.ellipse(UX - 4, 53, 19, 13, UT.horse1);
    c.ellipse(UX - 5, 56, 15, 9, UT.horse2);
    c.ellipse(UX - 9, 52, 9, 6, UT.horse3);
    c.ellipse(UX - 12, 48, 5, 3, UT.horse4);
    // neck and head
    c.poly([[UX + 7, 52], [UX + 19, 32], [UX + 26, 35], [UX + 14, 58]], UT.horse1);
    c.ellipse(UX + 23, 35, 8, 11, UT.horse2);
    c.rect(UX + 27, 36, 6, 8, UT.horse4);
    c.rect(UX + 29, 42, 4, 2, UT.horse1);
    c.rect(UX + 21, 27, 2, 6, UT.canvas5);
    c.set(UX + 25, 33, UT.outline);
    c.set(UX + 31, 42, UT.outline);
    c.set(UX + 28, 42, UT.outline);
    c.ellipse(UX + 20, 24, 3, 5, UT.horse1);
    c.ellipse(UX + 27, 25, 3, 5, UT.horse1);
    c.ellipse(UX + 20, 25, 1.5, 3, UT.horse3);
    c.ellipse(UX + 27, 26, 1.5, 3, UT.horse3);
    c.poly([[UX + 19, 29], [UX + 23, 20], [UX + 27, 29]], UT.mane0);
    c.line(UX + 21, 30, UX + 19, 48, UT.mane0, 3);
    c.line(UX + 22, 31, UX + 21, 47, UT.mane1, 1);
    // tail
    c.line(UX - 22, 45, UX - 29, 62, UT.mane0, 4);
    c.line(UX - 24, 47, UX - 30, 60, UT.mane1, 1);
    c.line(UX - 29, 62, UX - 25, 70, UT.mane0, 3);
    c.set(UX - 26, 71, UT.mane2);
    // bridle + saddle
    c.hline(40, UX + 25, UX + 32, UT.leather1);
    c.line(UX + 27, 40, UX + 20, 48, UT.leather2, 1);
    c.rect(UX - 10, 44, 24, 8, UT.leather1);
    c.rect(UX - 9, 44, 22, 2, f.main);
    c.hline(44, UX - 8, UX + 12, f.light);
    c.rect(UX - 8, 47, 20, 3, UT.leather2);
    c.rect(UX - 12, 49, 5, 3, UT.gold2);
    c.rect(UX + 11, 49, 5, 3, UT.gold2);
    c.rect(UX - 5, 51, 4, 9, UT.leather1);
    c.rect(UX + 7, 51, 4, 9, UT.leather1);
    c.rect(UX - 6, 60, 6, 3, UT.iron2);
    c.rect(UX + 6, 60, 6, 3, UT.iron2);
  }
}

// -- quiver & small extras --------------------------------------------------

function drawQuiver(c, facing) {
  if (facing === 'up') {
    c.rect(UX - 6, 22, 12, 20, UT.leather1);
    c.rect(UX - 5, 23, 10, 17, UT.leather3);
    c.hline(24, UX - 4, UX + 3, UT.leather4);
    c.hline(38, UX - 4, UX + 3, UT.leather0);
    for (let i = 0; i < 3; i++) {
      c.vline(UX - 4 + i * 4, 12, 22, UT.wood3);
      c.set(UX - 4 + i * 4, 11, UT.iron4);
      c.set(UX - 3 + i * 4, 14, UT.white);
    }
  } else if (facing === 'down') {
    c.rect(UX + 9, 24, 8, 18, UT.leather1);
    c.rect(UX + 10, 25, 6, 15, UT.leather3);
    c.hline(26, UX + 10, UX + 15, UT.leather4);
    for (let i = 0; i < 2; i++) {
      c.vline(UX + 11 + i * 3, 15, 24, UT.wood3);
      c.set(UX + 11 + i * 3, 14, UT.iron4);
      c.set(UX + 12 + i * 3, 17, UT.white);
    }
  } else {
    c.rect(UX - 18, 24, 8, 18, UT.leather1);
    c.rect(UX - 17, 25, 6, 15, UT.leather3);
    c.hline(26, UX - 17, UX - 12, UT.leather4);
    for (let i = 0; i < 2; i++) {
      c.vline(UX - 16 + i * 3, 15, 24, UT.wood3);
      c.set(UX - 16 + i * 3, 14, UT.iron4);
      c.set(UX - 15 + i * 3, 17, UT.white);
    }
  }
}

// -- special bodies ---------------------------------------------------------

function drawBeast(c, f, facing, bob, rng) {
  const F = UT;
  const lift = bob;
  if (facing === 'down') {
    // four legs
    for (const lx of [10, 22, 34, 46]) {
      c.rect(lx, 60, 9, 15, UT.fur1);
      c.rect(lx + 1, 61, 6, 12, UT.fur2);
      c.rect(lx, 72, 11, 5, UT.fur0);
      c.rect(lx + 1, 74, 9, 3, UT.fur1);
      for (let i = 0; i < 3; i++) c.set(lx + 2 + i * 3, 76, UT.canvas4);
    }
    // body
    c.ellipse(UX, 50 + lift, 23, 18, UT.fur1);
    c.ellipse(UX, 54 + lift, 18, 13, UT.fur2);
    c.ellipse(UX - 3, 56 + lift, 12, 8, UT.fur3);
    c.ellipse(UX - 6, 58 + lift, 7, 5, UT.fur4);
    // fur texture
    for (let i = 0; i < 30; i++) {
      const a = rng.float() * Math.PI * 2;
      const rr = rng.float() * 17;
      c.set(UX + Math.cos(a) * rr, 52 + lift + Math.sin(a) * rr * 0.7, rng.chance(0.5) ? UT.fur0 : UT.fur4);
    }
    // team harness
    c.rect(UX - 18, 42 + lift, 36, 6, f.main);
    c.hline(42 + lift, UX - 17, UX + 16, f.light);
    c.hline(47 + lift, UX - 17, UX + 16, f.dark);
    c.rect(UX - 3, 42 + lift, 7, 6, f.trim);
    c.rect(UX - 2, 43 + lift, 5, 4, UT.gold2);
    // mane ruff
    c.ellipse(UX, 31 + lift, 19, 13, UT.fur0);
    // head
    c.ellipse(UX, 24 + lift, 16, 15, UT.fur1);
    c.ellipse(UX - 3, 21 + lift, 12, 10, UT.fur2);
    c.ellipse(UX - 5, 19 + lift, 6, 4, UT.fur4);
    // ears
    c.ellipse(UX - 12, 10 + lift, 5, 6, UT.fur1);
    c.ellipse(UX + 12, 10 + lift, 5, 6, UT.fur1);
    c.ellipse(UX - 12, 11 + lift, 2, 3, UT.fur0);
    c.ellipse(UX + 12, 11 + lift, 2, 3, UT.fur0);
    // muzzle + face
    c.ellipse(UX, 30 + lift, 9, 7, UT.fur4);
    c.ellipse(UX, 32 + lift, 6, 4, UT.fur5);
    c.ellipse(UX, 31 + lift, 2, 2, UT.fur0);
    c.rect(UX - 1, 33 + lift, 3, 1, UT.fur0);
    c.set(UX - 6, 27 + lift, UT.canvas4);
    c.set(UX + 5, 27 + lift, UT.canvas4);
    c.set(UX - 6, 26 + lift, UT.outline);
    c.set(UX + 5, 26 + lift, UT.outline);
    // fangs
    c.set(UX - 3, 34 + lift, UT.white);
    c.set(UX + 2, 34 + lift, UT.white);
    // claws
    c.rect(UX - 8, 39 + lift, 16, 2, UT.fur0);
  } else if (facing === 'up') {
    for (const lx of [10, 22, 34, 46]) {
      c.rect(lx, 60, 9, 15, UT.fur1);
      c.rect(lx + 1, 61, 6, 12, UT.fur2);
      c.rect(lx, 72, 11, 5, UT.fur0);
      c.rect(lx + 1, 74, 9, 3, UT.fur1);
    }
    c.ellipse(UX, 50 + lift, 23, 18, UT.fur1);
    c.ellipse(UX, 46 + lift, 18, 13, UT.fur2);
    c.ellipse(UX - 2, 44 + lift, 11, 8, UT.fur3);
    c.ellipse(UX, 32 + lift, 17, 15, UT.fur1);
    c.ellipse(UX - 1, 29 + lift, 12, 10, UT.fur2);
    c.ellipse(UX - 12, 18 + lift, 5, 6, UT.fur1);
    c.ellipse(UX + 12, 18 + lift, 5, 6, UT.fur1);
    c.ellipse(UX - 12, 19 + lift, 2, 3, UT.fur0);
    c.ellipse(UX + 12, 19 + lift, 2, 3, UT.fur0);
    c.rect(UX - 2, 42 + lift, 5, 6, UT.fur0);
    c.rect(UX - 1, 43 + lift, 3, 4, UT.fur4);
    c.rect(UX - 18, 50 + lift, 36, 6, f.main);
    c.hline(50 + lift, UX - 17, UX + 16, f.light);
    c.rect(UX - 3, 50 + lift, 7, 6, f.trim);
    // tail
    c.rect(UX - 2, 64, 4, 10, UT.fur0);
    c.rect(UX - 3, 72, 6, 4, UT.fur1);
  } else {
    // quadruped profile facing right
    const legSets = [UX - 24, UX - 17, UX + 10, UX + 17];
    legSets.forEach((lx, i) => {
      c.rect(lx, 60, 7, 15, i === 0 || i === 3 ? UT.fur1 : UT.fur2);
      c.rect(lx + 1, 61, 4, 12, UT.fur3);
      c.rect(lx, 72, 9, 5, UT.fur0);
      c.rect(lx + 1, 74, 7, 3, UT.fur1);
      for (let k = 0; k < 2; k++) c.set(lx + 2 + k * 3, 76, UT.canvas4);
    });
    c.ellipse(UX - 8, 50 + lift, 21, 16, UT.fur1);
    c.ellipse(UX - 8, 54 + lift, 16, 10, UT.fur2);
    c.ellipse(UX - 12, 52 + lift, 10, 7, UT.fur3);
    c.ellipse(UX - 15, 49 + lift, 6, 4, UT.fur4);
    // head
    c.ellipse(UX + 15, 30 + lift, 14, 14, UT.fur1);
    c.ellipse(UX + 17, 28 + lift, 10, 9, UT.fur2);
    c.ellipse(UX + 12, 24 + lift, 5, 3, UT.fur4);
    c.ellipse(UX + 25, 32 + lift, 7, 6, UT.fur4);
    c.ellipse(UX + 28, 33 + lift, 4, 4, UT.fur5);
    c.set(UX + 31, 33 + lift, UT.fur0);
    c.rect(UX + 25, 37 + lift, 6, 1, UT.fur0);
    c.set(UX + 21, 28 + lift, UT.canvas4);
    c.set(UX + 21, 27 + lift, UT.outline);
    c.ellipse(UX + 8, 18 + lift, 4, 6, UT.fur1);
    c.ellipse(UX + 8, 19 + lift, 2, 3, UT.fur0);
    c.ellipse(UX + 24, 20 + lift, 4, 5, UT.fur1);
    c.ellipse(UX + 24, 21 + lift, 2, 2, UT.fur0);
    c.set(UX + 26, 38 + lift, UT.white);
    c.set(UX + 29, 38 + lift, UT.white);
    // harness + tail
    c.rect(UX - 22, 40 + lift, 26, 5, f.main);
    c.hline(40 + lift, UX - 21, UX + 3, f.light);
    c.line(UX - 28, 44 + lift, UX - 34, 58 + lift, UT.fur0, 4);
    c.line(UX - 31, 47 + lift, UX - 36, 58 + lift, UT.fur1, 2);
  }
}

function drawPuppet(c, f, facing, bob) {
  const lift = bob;
  if (facing === 'up') {
    c.rect(UX - 6, 60, 7, 14, UT.clay1);
    c.rect(UX + 1, 60, 7, 14, UT.clay1);
    c.rect(UX - 7, 72, 9, 5, UT.clay0);
    c.rect(UX + 0, 72, 9, 5, UT.clay0);
    c.rect(UX - 12, 30 + lift, 24, 26, UT.clay1);
    c.rect(UX - 10, 32 + lift, 20, 22, UT.clay2);
    c.rect(UX - 6, 35 + lift, 12, 3, f.main);
    c.rect(UX - 12, 30 + lift, 3, 26, UT.clay0);
    c.rect(UX + 9, 30 + lift, 3, 26, UT.clay3);
    c.rect(UX - 20, 32 + lift, 8, 18, UT.clay1);
    c.ellipse(UX - 20, 51 + lift, 5, 5, UT.clay0);
    c.rect(UX - 22, 55 + lift, 8, 10, UT.clay1);
    c.rect(UX + 12, 32 + lift, 8, 18, UT.clay1);
    c.ellipse(UX + 16, 51 + lift, 5, 5, UT.clay0);
    c.rect(UX + 14, 55 + lift, 8, 10, UT.clay1);
    c.rect(UX - 11, 12 + lift, 22, 18, UT.clay1);
    c.rect(UX - 9, 14 + lift, 18, 14, UT.clay2);
    c.hline(21 + lift, UX - 10, UX + 9, UT.clay0);
    c.rect(UX - 1, 12 + lift, 2, 18, UT.clay0);
    c.rect(UX - 13, 28 + lift, 26, 3, f.main);
    return;
  }
  const profile = facing === 'right';
  // blocky legs
  c.rect(UX - 7, 60, 6, 14, UT.clay1);
  c.rect(UX + 1, 60, 6, 14, UT.clay1);
  c.ellipse(UX - 4, 59, 4, 3, UT.clay0);
  c.ellipse(UX + 4, 59, 4, 3, UT.clay0);
  c.rect(UX - 8, 72, 8, 5, UT.clay0);
  c.rect(UX, 72, 8, 5, UT.clay0);
  // blocky body
  c.rect(UX - 11, 31 + lift, 22, 27, UT.clay1);
  c.rect(UX - 9, 33 + lift, 18, 23, UT.clay2);
  c.rect(UX - 11, 31 + lift, 2, 27, UT.clay0);
  c.rect(UX + 9, 31 + lift, 2, 27, UT.clay3);
  c.hline(37 + lift, UX - 9, UX + 8, UT.clay3);
  c.hline(48 + lift, UX - 9, UX + 8, UT.clay0);
  c.vline(UX, 33 + lift, 55 + lift, UT.clay0);
  // team emblem
  c.rect(UX - 5, 40 + lift, 10, 5, f.main);
  c.rect(UX - 4, 41 + lift, 8, 3, f.light);
  c.rect(UX - 1, 42 + lift, 2, 1, f.trim);
  // segmented arms
  c.rect(UX - 20, 33 + lift, 8, 11, UT.clay1);
  c.ellipse(UX - 17, 45 + lift, 5, 5, UT.clay0);
  c.rect(UX - 21, 49 + lift, 8, 10, UT.clay1);
  c.rect(UX + 12, 33 + lift, 8, 11, UT.clay1);
  c.ellipse(UX + 15, 45 + lift, 5, 5, UT.clay0);
  c.rect(UX + 13, 49 + lift, 8, 10, UT.clay1);
  // head
  c.rect(UX - 11, 8 + lift, 22, 20, UT.clay1);
  c.rect(UX - 9, 10 + lift, 18, 16, UT.clay2);
  c.rect(UX - 9, 10 + lift, 18, 2, UT.clay3);
  c.rect(UX - 11, 8 + lift, 2, 20, UT.clay0);
  c.rect(UX, 8 + lift, 1, 20, UT.clay0);
  c.rect(UX - 6, 15 + lift, 4, 4, UT.outline);
  c.rect(UX + 3, 15 + lift, 4, 4, UT.outline);
  c.set(UX - 5, 16 + lift, UT.clay5);
  c.set(UX + 4, 16 + lift, UT.clay5);
  c.rect(UX - 4, 22 + lift, 9, 2, UT.clay0);
  c.rect(UX - 3, 24 + lift, 7, 1, UT.clay1);
  c.rect(UX - 12, 27 + lift, 25, 3, f.main);
  if (profile) {
    c.rect(UX + 9, 30 + lift, 8, 12, UT.clay1);
    c.ellipse(UX + 14, 43 + lift, 4, 4, UT.clay0);
    c.rect(UX + 12, 47 + lift, 7, 9, UT.clay1);
  }
}

function drawSiege(c, f, facing, bob) {
  const lift = bob;
  if (facing === 'right') {
    for (const wx of [UX - 18, UX + 12]) {
      c.ellipse(wx, 66, 11, 11, UT.leather0);
      c.ellipse(wx, 66, 9, 9, UT.wood2);
      c.ellipse(wx, 66, 6, 6, UT.wood4);
      c.ellipse(wx, 66, 2, 2, UT.wood1);
      c.set(wx, 66, UT.gold2);
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2;
        c.line(wx, 66, wx + Math.cos(a) * 8, 66 + Math.sin(a) * 8, UT.wood5, 1);
      }
      c.ellipse(wx, 66, 11, 11, UT.leather1);
      c.ellipse(wx, 66, 9, 9, UT.wood3);
      c.set(wx, 66, UT.gold2);
    }
    // cart bed
    c.rect(UX - 24, 52, 44, 12, UT.wood2);
    c.rect(UX - 23, 53, 42, 3, UT.wood4);
    c.hline(62, UX - 24, UX + 19, UT.wood0);
    for (let x = UX - 20; x < UX + 18; x += 6) c.vline(x, 55, 61, UT.wood1);
    c.rect(UX - 24, 52, 3, 12, UT.wood0);
    // catapult arm + bucket
    c.line(UX - 4, 52, UX + 21, 13 + lift, UT.wood2, 5);
    c.line(UX - 3, 52, UX + 22, 14 + lift, UT.wood4, 2);
    c.ellipse(UX + 23, 12 + lift, 7, 6, UT.wood1);
    c.ellipse(UX + 23, 12 + lift, 5, 4, UT.wood3);
    c.rect(UX + 18, 8 + lift, 11, 3, UT.wood1);
    // support + rope
    c.line(UX - 4, 52, UX + 2, 34 + lift, UT.wood1, 3);
    c.line(UX + 2, 34 + lift, UX + 20, 16 + lift, UT.canvas1, 1);
    c.set(UX + 2, 33 + lift, UT.iron3);
    // banner
    c.rect(UX - 20, 20, 3, 34, UT.wood2);
    c.poly([[UX - 19, 21], [UX - 7, 24], [UX - 12, 33], [UX - 19, 31]], f.main);
    c.poly([[UX - 19, 21], [UX - 13, 23], [UX - 15, 31], [UX - 19, 30]], f.light);
    c.set(UX - 20, 18, UT.gold3);
    c.set(UX - 16, 27, f.trim);
    // stones
    c.ellipse(UX + 12, 57, 3, 2, UT.rock4);
    c.ellipse(UX + 6, 58, 2, 2, UT.rock5);
  } else {
    // front/back view: wheels at the sides, bed across, arm in the middle
    for (const wx of [UX - 22, UX + 22]) {
      c.ellipse(wx, 62, 7, 14, UT.leather0);
      c.ellipse(wx, 62, 5, 12, UT.wood2);
      c.ellipse(wx, 62, 2, 6, UT.wood4);
      c.set(wx, 62, UT.gold2);
      for (let i = 0; i < 3; i++) {
        c.hline(56 + i * 6, wx - 4, wx + 4, UT.wood1);
      }
    }
    c.rect(UX - 20, 52, 40, 10, UT.wood2);
    c.rect(UX - 19, 53, 38, 3, UT.wood4);
    c.hline(61, UX - 20, UX + 19, UT.wood0);
    for (let x = UX - 16; x < UX + 16; x += 6) c.vline(x, 55, 60, UT.wood1);
    c.line(UX, 52, UX - 10, 12 + lift, UT.wood2, 5);
    c.line(UX + 1, 52, UX - 9, 13 + lift, UT.wood4, 2);
    c.ellipse(UX - 11, 10 + lift, 7, 6, UT.wood1);
    c.ellipse(UX - 11, 10 + lift, 5, 4, UT.wood3);
    c.line(UX, 52, UX + 2, 32 + lift, UT.wood1, 3);
    c.rect(UX + 16, 20, 3, 34, UT.wood2);
    c.poly([[UX + 17, 21], [UX + 29, 24], [UX + 24, 33], [UX + 17, 31]], f.main);
    c.poly([[UX + 17, 21], [UX + 23, 23], [UX + 21, 31], [UX + 17, 30]], f.light);
    c.set(UX + 16, 18, UT.gold3);
    c.rect(UX - 6, 40, 12, 5, UT.wood1);
    c.hline(40, UX - 5, UX + 5, UT.wood4);
  }
}

function drawSupply(c, f, facing, bob) {
  const lift = bob;
  if (facing === 'right') {
    for (const wx of [UX - 16, UX + 14]) {
      c.ellipse(wx, 68, 10, 10, UT.leather0);
      c.ellipse(wx, 68, 8, 8, UT.wood2);
      c.ellipse(wx, 68, 5, 5, UT.wood4);
      c.ellipse(wx, 68, 2, 2, UT.wood1);
      c.set(wx, 68, UT.gold2);
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * Math.PI * 2 + 0.4;
        c.line(wx, 68, wx + Math.cos(a) * 7, 68 + Math.sin(a) * 7, UT.wood5, 1);
      }
    }
    c.rect(UX - 22, 54, 40, 11, UT.wood2);
    c.rect(UX - 21, 55, 38, 3, UT.wood4);
    c.hline(64, UX - 22, UX + 17, UT.wood0);
    for (let x = UX - 18; x < UX + 16; x += 6) c.vline(x, 57, 63, UT.wood1);
    // sacks (bob on frame B)
    c.ellipse(UX - 8, 48 + lift, 10, 8, UT.canvas2);
    c.ellipse(UX + 4, 44 + lift, 10, 9, UT.canvas3);
    c.ellipse(UX + 13, 49 + lift, 7, 6, UT.canvas2);
    c.ellipse(UX - 8, 46 + lift, 7, 4, UT.canvas4);
    c.ellipse(UX + 4, 42 + lift, 7, 4, UT.canvas4);
    c.ellipse(UX + 13, 47 + lift, 5, 3, UT.canvas3);
    c.hline(46 + lift, UX - 14, UX - 2, UT.leather1);
    c.hline(41 + lift, UX - 1, UX + 9, UT.leather1);
    c.hline(50 + lift, UX + 9, UX + 18, UT.leather1);
    // wheat
    for (let i = 0; i < 4; i++) c.line(UX + 16, 44 + lift, UX + 20 + i, 30 + lift, UT.gold2, 1);
    for (let i = 0; i < 6; i++) c.set(UX + 19 + (i % 3), 32 + lift + i * 2, UT.gold4);
    // barrel
    c.ellipse(UX + 19, 58, 5, 6, UT.wood1);
    c.ellipse(UX + 19, 58, 4, 5, UT.wood3);
    c.hline(55, UX + 15, UX + 23, UT.iron2);
    c.hline(61, UX + 15, UX + 23, UT.iron2);
    // banner
    c.rect(UX - 24, 22, 3, 32, UT.wood2);
    const wave = lift ? 1 : 0;
    c.poly([[UX - 23, 23], [UX - 11 + wave, 26], [UX - 16 + wave, 35], [UX - 23, 33]], f.main);
    c.poly([[UX - 23, 23], [UX - 17, 25], [UX - 19 + wave, 33], [UX - 23, 32]], f.light);
    c.set(UX - 24, 20, UT.gold3);
  } else {
    for (const wx of [UX - 24, UX + 24]) {
      c.ellipse(wx, 64, 6, 14, UT.leather0);
      c.ellipse(wx, 64, 4, 12, UT.wood2);
      c.ellipse(wx, 64, 2, 6, UT.wood4);
      c.set(wx, 64, UT.gold2);
      for (let i = 0; i < 3; i++) c.hline(58 + i * 5, wx - 4, wx + 3, UT.wood1);
    }
    c.rect(UX - 20, 54, 40, 10, UT.wood2);
    c.rect(UX - 19, 55, 38, 3, UT.wood4);
    c.hline(63, UX - 20, UX + 19, UT.wood0);
    c.ellipse(UX - 7, 48 + lift, 10, 8, UT.canvas2);
    c.ellipse(UX + 6, 46 + lift, 11, 9, UT.canvas3);
    c.ellipse(UX + 15, 50 + lift, 6, 5, UT.canvas2);
    c.ellipse(UX - 7, 46 + lift, 7, 4, UT.canvas4);
    c.ellipse(UX + 6, 44 + lift, 7, 4, UT.canvas4);
    c.hline(46 + lift, UX - 13, UX, UT.leather1);
    c.hline(43 + lift, UX + 1, UX + 10, UT.leather1);
    for (let i = 0; i < 4; i++) c.line(UX + 18, 46, UX + 22 + i, 34, UT.gold2, 1);
    for (let i = 0; i < 6; i++) c.set(UX + 21 + (i % 3), 36 + i * 2, UT.gold4);
    c.rect(UX - 22, 22, 3, 30, UT.wood2);
    c.poly([[UX - 21, 23], [UX - 9, 26], [UX - 14, 35], [UX - 21, 33]], f.main);
    c.poly([[UX - 21, 23], [UX - 15, 25], [UX - 17, 33], [UX - 21, 32]], f.light);
    c.set(UX - 22, 20, UT.gold3);
  }
}

// -- soldier assembly -------------------------------------------------------

function drawSoldier(c, f, family, facing, bob) {
  const mounted = MOUNTED.has(family);
  const robed = ROBED.has(family);
  const top = (mounted ? 27 : 30) + bob;
  const hb = (mounted ? 14 : 17) + bob;
  if (mounted) {
    drawLegs(c, f, facing, bob, true);
  } else {
    drawLegs(c, f, facing, bob, false);
  }
  // archers carry the quiver behind the torso (front/back handled separately)
  if ((family === 'archer' || family === 'horseArcher') && facing !== 'up') drawQuiver(c, facing);
  if (robed && !mounted) drawRobeSkirt(c, f, family, facing, bob);
  if (robed) drawTorsoRobe(c, f, family, facing, bob);
  else drawArmourTorso(c, f, family, facing, bob);
  drawHead(c, f, family, facing, bob, hb);
  if ((family === 'archer' || family === 'horseArcher') && facing === 'up') drawQuiver(c, facing);
}

function drawWeapon(c, f, family, facing, bob, mounted, sway) {
  const hi = mounted ? -7 : 0;
  const hy = 49 + bob + hi;
  const hx = 49;
  switch (family) {
    case 'lord':
      drawSword(c, facing, hx, hy, true, sway);
      break;
    case 'infantry':
      drawShield(c, f, facing, bob);
      drawSword(c, facing, hx, hy, false, sway);
      break;
    case 'cavalry':
    case 'xiliang':
      drawSpear(c, facing, hx, hy, sway);
      break;
    case 'archer':
    case 'horseArcher':
      drawBow(c, facing, hx, hy, sway, false);
      break;
    case 'martial':
      drawStaff(c, f, facing, hx, hy, sway);
      break;
    case 'bandit':
      drawDao(c, facing, hx, hy, sway);
      break;
    case 'strategist':
    case 'horseStrategist':
      drawFan(c, f, facing, hx, hy, sway);
      break;
    case 'taoist':
    case 'fengshui':
      drawSword(c, facing, hx, hy, false, sway);
      break;
    case 'dancer':
      drawRibbons(c, f, facing, bob, sway);
      break;
    case 'navy':
      drawTrident(c, f, facing, hx, hy, sway);
      break;
    case 'wizard':
      drawStaff(c, f, facing, hx, hy, sway);
      break;
    default:
      break;
  }
}

function buildUnit(factionId, family, dir, frame = 0) {
  const f = TEAM[factionId];
  const facing = dir === 'left' ? 'right' : dir;
  const rng = new Rng(`unit|${factionId}|${family}|${facing}|${frame}`);
  const c = new Canvas(UW, UH);
  const bob = frame ? -1 : 0;
  const sway = frame ? 1 : 0;
  const mounted = MOUNTED.has(family);

  if (family === 'beast') {
    drawBeast(c, f, facing, bob, rng);
  } else if (family === 'puppet') {
    drawPuppet(c, f, facing, bob);
  } else if (family === 'siege') {
    drawSiege(c, f, facing, bob);
  } else if (family === 'supply') {
    drawSupply(c, f, facing, bob);
  } else {
    if (mounted) drawMount(c, f, facing, rng);
    if (family === 'lord') drawCape(c, f, facing, bob, false);
    drawSoldier(c, f, family, facing, bob);
    if (family === 'lord') drawCape(c, f, facing, bob, true);
    drawWeapon(c, f, family, facing, bob, mounted, sway);
  }

  c.rimLight(UT.rim, 0.22);
  c.outline(UT.outline, OUTLINE_PX);
  return dir === 'left' ? c.mirrorX() : c;
}

const familyLabel = (family) => family.replace(/([a-z])([A-Z])/g, '$1 $2').toUpperCase();

// -- contact-sheet font -----------------------------------------------------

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


const TILE_IDS = ['plain', 'grass', 'forest', 'mountain', 'wasteland', 'shallow', 'river', 'bridge', 'city', 'house', 'camp', 'tower', 'treasure', 'wall'];
const LAND_VARIANTS = ['plain', 'grass', 'forest', 'wasteland', 'mountain'];
const WATER_IDS = ['shallow', 'river'];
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

function buildTileCanvases() {
  const tiles = new Map();
  for (const id of TILE_IDS) {
    const isWater = WATER_IDS.includes(id);
    const isLand = LAND_VARIANTS.includes(id);
    const variants = isWater ? 4 : isLand ? 3 : 1;
    for (let v = 0; v < variants; v++) {
      // Land variants share one feature layout and differ only by a subtle tonal
      // shift + tiny feature swaps. Water frames share one static base so edges
      // line up; only the animated wave phase differs per frame.
      const rng = new Rng(isLand ? `tile|${id}|layout` : isWater ? `tile|${id}|base` : `tile|${id}`);
      const c = new Canvas(TS, TS);
      TILE_BUILDERS[id](c, rng, v);
      if (isLand) applyTone(c, LAND_TONES[v]);
      quantizeCanvas(c, 36);
      tiles.set(isWater ? `${id}-f${v}` : v === 0 ? id : `${id}-v${v}`, c);
    }
    if (isWater) tiles.set(id, tiles.get(`${id}-f0`));
  }
  return tiles;
}

function generateTiles(tiles) {
  const outputs = new Map();
  let bytes = 0;
  const colorCounts = [];
  for (const [key, canvas] of tiles) {
    const png = encodePng(canvas);
    outputs.set(`public/assets/tiles/${key}.png`, png);
    bytes += png.length;
    colorCounts.push([key, canvas.colorSet().size]);
  }
  return { outputs, bytes, colorCounts };
}

// ---------------------------------------------------------------------------
// Contact sheet (all 504 base+idle frames, labelled) and battlefield preview
// ---------------------------------------------------------------------------

const SHEET_BG = col('#1b1e25');
const SHEET_ROW_A = col('#20242c');
const SHEET_ROW_B = col('#1d2129');
const SHEET_GRID = col('#323844');
const SHEET_LABEL = col('#ece8de');
const SHEET_MUTED = col('#98a1b2');
const SHEET_HEADER = { cao: col('#88b0e0'), enemy: col('#e6c966'), ally: col('#93c893') };
const SHEET_SWATCH = { cao: TEAM.cao.main, enemy: TEAM.enemy.main, ally: TEAM.ally.main };

function buildContactSheet(units) {
  const cellW = 67;
  const cellH = 84;
  const pad = 16;
  const labelW = 160;
  const groupGap = 10;
  const colsPerFaction = 8;
  const groupW = colsPerFaction * cellW - 3;
  const width = pad * 2 + labelW + 3 * groupW + 2 * groupGap;
  const headerH = 84;
  const rowH = cellH + 6;
  const footerH = 30;
  const height = pad * 2 + headerH + FAMILIES.length * rowH + footerH;

  const c = new Canvas(width, height);
  c.rect(0, 0, width, height, SHEET_BG);
  drawText(c, 'LEGEND OF CAO CAO - UNIT SPRITES 2.0', pad, pad, SHEET_LABEL, 3);
  drawText(
    c,
    '64X80 - 3 FACTIONS X 21 FAMILIES X 4 DIRECTIONS X 2 FRAMES = 504 SPRITES',
    pad,
    pad + 20,
    SHEET_MUTED,
    1,
  );

  const headTop = pad + 40;
  const groupStart = (gi) => pad + labelW + gi * (groupW + groupGap);
  for (let gi = 0; gi < FACTIONS.length; gi++) {
    const faction = FACTIONS[gi];
    const gx = groupStart(gi);
    drawText(c, faction.toUpperCase(), gx + groupW / 2 - textWidth(faction, 2) / 2, headTop, SHEET_HEADER[faction], 2);
    const subtitle = faction === 'cao' ? 'STEEL BLUE' : faction === 'enemy' ? 'OCHRE / YELLOW TURBANS' : 'GREEN';
    drawText(c, subtitle, gx + groupW / 2 - textWidth(subtitle, 1) / 2, headTop + 13, SHEET_MUTED, 1);
    c.rect(gx, headTop + 21, groupW, 2, SHEET_HEADER[faction]);
    for (let di = 0; di < DIRECTIONS.length; di++) {
      const pairX = gx + di * 2 * cellW;
      const label = DIRECTIONS[di].toUpperCase();
      drawText(c, label, pairX + cellW - textWidth(label, 1) / 2, headTop + 27, SHEET_MUTED, 1);
      drawText(c, 'A', pairX + 26, headTop + 37, SHEET_MUTED, 1);
      drawText(c, 'B', pairX + cellW + 26, headTop + 37, SHEET_MUTED, 1);
    }
  }

  const tableTop = pad + headerH;
  for (let fi = 0; fi < FAMILIES.length; fi++) {
    const family = FAMILIES[fi];
    const rowY = tableTop + fi * rowH;
    c.rect(pad, rowY, width - pad * 2, cellH, fi % 2 ? SHEET_ROW_A : SHEET_ROW_B);
    for (let k = 0; k < 3; k++) {
      c.rect(pad + 4, rowY + cellH / 2 - 13 + k * 4, 10, 3, SHEET_SWATCH[FACTIONS[k]]);
    }
    const label = family.replace(/([a-z])([A-Z])/g, '$1 $2').toUpperCase();
    drawText(c, label, pad + 20, rowY + cellH / 2 - 5, SHEET_LABEL, 2);
    drawText(c, 'X3', pad + 20, rowY + cellH / 2 + 12, SHEET_MUTED, 1);
    c.hline(rowY + cellH, pad, width - pad - 1, SHEET_GRID);

    for (let gi = 0; gi < FACTIONS.length; gi++) {
      const faction = FACTIONS[gi];
      const gx = groupStart(gi);
      const sprite = units.get(`${faction}-${family}`);
      for (let di = 0; di < DIRECTIONS.length; di++) {
        for (let frame = 0; frame < 2; frame++) {
          const x = gx + (di * 2 + frame) * cellW;
          const y = rowY;
          c.rect(x, y, cellW - 3, cellH - 4, fi % 2 ? SHEET_ROW_A : SHEET_ROW_B);
          c.hline(y, x, x + cellW - 4, SHEET_GRID);
          c.hline(y + cellH - 5, x, x + cellW - 4, SHEET_GRID);
          c.vline(x, y, y + cellH - 5, SHEET_GRID);
          c.vline(x + cellW - 4, y, y + cellH - 5, SHEET_GRID);
          const key = frame ? `${DIRECTIONS[di]}-b` : DIRECTIONS[di];
          c.blit(sprite[key], x + 1, y + 2);
        }
      }
      if (gi < FACTIONS.length - 1) {
        c.vline(gx + groupW + groupGap / 2, rowY, rowY + cellH - 1, SHEET_GRID);
      }
    }
  }

  const footY = height - pad - 10;
  drawText(
    c,
    'GENERATED BY tools/gen-assets.mjs - IDLE FRAMES ALTERNATE <DIR>.PNG (A) AND <DIR>-B.PNG (B) - DO NOT EDIT',
    pad,
    footY,
    SHEET_MUTED,
    1,
  );
  return c;
}

function buildPreviewBattlefield(tiles, units) {
  // Base land ids; variants are auto-picked with a low-frequency field (the same
  // idea the renderer uses so variant patches form regions, not per-tile noise).
  const MAP = [
    ['mountain', 'mountain', 'forest', 'forest', 'grass', 'plain', 'grass', 'house', 'tower', 'city'],
    ['mountain', 'forest', 'forest', 'grass', 'grass', 'plain', 'camp', 'city', 'city', 'wall'],
    ['wasteland', 'forest', 'grass', 'grass', 'plain', 'grass', 'grass', 'city', 'treasure', 'tower'],
    ['wasteland', 'grass', 'grass', 'plain', 'grass', 'grass', 'city', 'city', 'city', 'wall'],
    ['plain', 'grass', 'grass', 'grass', 'plain', 'grass', 'plain', 'city', 'city', 'city'],
    ['grass', 'plain', 'shallow-f2', 'river-f1', 'river-f1', 'bridge', 'river-f1', 'river-f1', 'shallow-f2', 'grass'],
    ['plain', 'grass', 'shallow-f2', 'river-f1', 'river-f1', 'bridge', 'river-f1', 'river-f1', 'shallow-f2', 'grass'],
    ['grass', 'plain', 'grass', 'grass', 'plain', 'grass', 'plain', 'grass', 'grass', 'plain'],
  ];
  const previewVariant = (x, y, id) => {
    if (!LAND_VARIANTS.includes(id)) return id;
    const n = Math.sin(x * 0.63 + y * 0.37 + id.length * 1.9) + Math.sin(x * 0.21 - y * 0.53 + 2.3);
    const v = n > 0.9 ? 2 : n > -0.25 ? 1 : 0;
    return v ? `${id}-v${v}` : id;
  };
  const PICKS = [
    { key: 'cao-lord', dir: 'down', x: 5, y: 6, why: 'player lord crossing the bridge (bridge tile readability)' },
    { key: 'cao-cavalry', dir: 'right', x: 6, y: 7, why: 'mounted profile next to the river' },
    { key: 'cao-archer', dir: 'down', frame: 1, x: 3, y: 4, why: 'ranged infantry on grass, idle B frame' },
    { key: 'enemy-bandit', dir: 'left', x: 1, y: 2, why: 'enemy in the forest edge (team colour contrast)' },
    { key: 'enemy-beast', dir: 'down', x: 0, y: 1, why: 'beast on the mountain (silhouette vs terrain)' },
    { key: 'ally-strategist', dir: 'down', x: 6, y: 1, why: 'ally caster near the camp (green vs ochre/blue)' },
  ];
  const scale = 2;
  const tilePx = TS * scale;
  const mapW = 10 * tilePx;
  const mapH = MAP.length * tilePx;
  const capH = 104;
  const pad = 16;
  const width = mapW + pad * 2;
  const height = mapH + pad * 2 + capH;
  const c = new Canvas(width, height);
  c.rect(0, 0, width, height, SHEET_BG);

  for (let y = 0; y < MAP.length; y++) {
    for (let x = 0; x < MAP[y].length; x++) {
      const key = previewVariant(x, y, MAP[y][x]);
      const tile = tiles.get(key);
      if (!tile) throw new Error(`preview missing tile ${key}`);
      c.blit(tile.scale(scale), pad + x * tilePx, pad + y * tilePx);
    }
  }

  for (const pick of PICKS) {
    const feetX = pad + pick.x * tilePx + tilePx / 2;
    const feetY = pad + pick.y * tilePx + tilePx - 6;
    // soft contact shadow (renderer will emulate this at runtime)
    c.shadeEllipse(feetX, feetY - 12, 46, 16, UT.shadow, 0.3);
    c.shadeEllipse(feetX, feetY - 12, 26, 9, UT.shadow, 0.2);
    const frames = units.get(pick.key);
    const sprite = frames[pick.frame ? `${pick.dir}-b` : pick.dir];
    if (!sprite) throw new Error(`preview missing unit ${pick.key}/${pick.dir}`);
    const scaled = sprite.scale(scale);
    c.blit(scaled, Math.round(feetX - scaled.w / 2), Math.round(feetY - 156));
  }

  // frame + caption
  const border = col('#0e1116');
  c.rect(0, 0, width, 3, border);
  c.rect(0, height - 3, width, 3, border);
  c.rect(0, 0, 3, height, border);
  c.rect(width - 3, 0, 3, height, border);

  const capY = pad + mapH + 10;
  drawText(c, 'BATTLEFIELD PREVIEW - 10X8 TILES @2X + 6 UNITS - ART 2.1', pad, capY, SHEET_LABEL, 2);
  drawText(
    c,
    'PICKS: CAO LORD ON BRIDGE / CAO CAVALRY BY RIVER / CAO ARCHER (IDLE B) ON GRASS /',
    pad,
    capY + 18,
    SHEET_MUTED,
    1,
  );
  drawText(
    c,
    'LAND VARIANTS AUTO-PICKED BY LOW-FREQUENCY NOISE / RIVER-F1 + SHALLOW-F2 FRAMES - ENEMY BANDIT IN FOREST',
    pad,
    capY + 28,
    SHEET_MUTED,
    1,
  );
  drawText(c, 'ALLY STRATEGIST AT CAMP / CAO LORD ON BRIDGE / CAO CAVALRY BY RIVER / CAO ARCHER (IDLE B) ON GRASS - SOFT DIRECTIONAL LIGHT + AO', pad, capY + 42, SHEET_MUTED, 1);
  drawText(c, 'GENERATED BY tools/gen-assets.mjs', pad, capY + 56, SHEET_MUTED, 1);
  return c;
}

// ---------------------------------------------------------------------------
// Generated documentation
// ---------------------------------------------------------------------------

const TILE_INFO = {
  plain: ['平原', 'uniform dirt dither, subtle tonal noise, tiny scattered stones/blades'],
  grass: ['草原', 'uniform blade texture, subtle tone, no large motifs'],
  forest: ['树林', 'continuous wrapped canopy, gaps, undergrowth'],
  mountain: ['山地', 'wrapped cliff masses, strata, feathered scree/moss'],
  wasteland: ['荒地', 'cracked plates (seamless Voronoi), dry scrub'],
  shallow: ['浅滩', 'seamless animated caustics/tints, no discrete objects'],
  river: ['大河', 'seamless animated wave crests, no rocks or foam rings'],
  bridge: ['桥梁', 'plank deck, rails, posts, iron nails'],
  city: ['城内', 'large stone paving slabs, cracks, moss'],
  house: ['民居', 'tiled roof, plaster wall, beams, door, chimney'],
  camp: ['兵营', 'tents, banner, campfire, crates, barrel'],
  tower: ['关隘', 'crenellated gatehouse, arch, doors, torches'],
  treasure: ['宝物库', 'stone chamber, pillars, chest, gold, gems'],
  wall: ['城墙', 'crenellated parapet, stone blocks, arrow slit'],
};

const FAMILY_INFO = {
  lord: 'gold-trimmed plate + cape + plume + sword',
  infantry: 'metal helmet + tower shield + sword',
  cavalry: 'plate rider + horse anatomy + spear',
  archer: 'leather cap + bow + back quiver',
  horseArcher: 'mounted archer + bow + quiver',
  siege: 'wooden catapult cart, wheels, rope, banner',
  martial: 'bare arms, headband, long staff',
  bandit: 'face scarf, ragged tunic, curved dao',
  strategist: 'scholar cap, robes, feather fan',
  taoist: 'hood cap, white talisman, short sword',
  fengshui: 'scholar cap, trigram disc, short sword',
  horseStrategist: 'mounted caster, feather fan',
  dancer: 'hair bun, flowing ribbons, slit skirt',
  xiliang: 'fur-trimmed heavy cavalry, plume, spear',
  navy: 'bandana, bare arms, trident',
  beast: 'bear-like beast, fur texture, fangs, harness',
  puppet: 'clay figure, visible ball joints, team emblem',
  supply: 'cart, sacks, barrel, wheat, banner',
  civilian: 'straw hat, plain robe, team sash',
  emperor: 'mian-guan crown, gold-trimmed robe, emblem',
  wizard: 'pointed hat, long beard, starred robe, staff',
};

function buildAssetsMarkdown(stats) {
  const L = [];
  L.push('# Asset pack — caocao-legend (Art 2.1)');
  L.push('');
  L.push('**Generated file — do not hand-edit.** Regenerate with `node tools/gen-assets.mjs`');
  L.push('(or `npm run assets`). Fully deterministic: the same source always produces');
  L.push('byte-identical PNGs.');
  L.push('');
  L.push('Art 2.0 upgraded the pack to 64px tiles, 64×80 units, land variants, a 4-frame');
  L.push('water loop, a second idle frame for every unit, a labelled contact sheet and a');
  L.push('battlefield preview. Art 2.1 is a targeted tiling-artifact pass: calmer plain/grass');
  L.push('field edges, subtle (±3–6% brightness) variants sharing one layout, seamless water');
  L.push('wave phases, and wrap-feathered forest canopies / mountain cliff bases. Units are');
  L.push('unchanged from 2.0.');
  L.push('');
  L.push('## Summary');
  L.push('');
  L.push('| Kind | Count | Dimensions | Location | Bytes |');
  L.push('| --- | ---: | --- | --- | ---: |');
  L.push(`| Terrain tiles (base + variants + water frames) | ${stats.tileCount} | 64×64 RGBA | \`public/assets/tiles/<key>.png\` | ${stats.tileBytes.toLocaleString('en-US')} |`);
  L.push(`| Unit sprites (base + idle) | ${stats.unitCount} | 64×80 RGBA | \`public/assets/units/<faction>-<family>/<key>.png\` | ${stats.unitBytes.toLocaleString('en-US')} |`);
  L.push(`| Contact sheet | 1 | ${stats.sheetW}×${stats.sheetH} RGBA | \`public/assets/units/contact-sheet.png\` | ${stats.sheetBytes.toLocaleString('en-US')} |`);
  L.push(`| Battlefield preview | 1 | ${stats.previewW}×${stats.previewH} RGBA | \`public/assets/preview-battlefield.png\` | ${stats.previewBytes.toLocaleString('en-US')} |`);
  L.push('');
  L.push(`Total generated PNG files: **${stats.pngCount}** (${stats.pngBytes.toLocaleString('en-US')} bytes).`);
  L.push('');
  L.push('## Terrain tiles — `public/assets/tiles/`');
  L.push('');
  L.push('All tiles are 64×64 RGBA, opaque and edge-to-edge with no baked grid lines.');
  L.push('Directional light and ambient occlusion are applied to objects (cliff facets, roofs,');
  L.push('tents, chests) rather than as a per-tile gradient, so large fields do not show a');
  L.push('checkerboard. `plain` is mostly uniform earth (fine 1px dither + a whisper of');
  L.push('large-scale tone + a handful of tiny stones/blades scattered with per-variant RNG);');
  L.push('`grass` is mostly uniform 1–4px blade texture with no large motifs. There are no');
  L.push('large bush/cluster motifs to stamp a one-tile pattern into a big field. Each tile is');
  L.push('quantized to **24–36 unique colours** (24–40 budget).');
  L.push('');
  L.push('| Key | Name | Look |');
  L.push('| --- | --- | --- |');
  for (const id of TILE_IDS) {
    const [name, look] = TILE_INFO[id];
    L.push(`| \`${id}\` | ${name} | ${look} |`);
  }
  L.push('');
  L.push('### Land variants (subtle per-cell variation)');
  L.push('');
  L.push('`plain`, `grass`, `forest`, `wasteland`, `mountain` also provide `-v1` and `-v2`');
  L.push('variants. They keep the same **composition** (uniform earth / blade texture /');
  L.push('forest canopy / cliff terrain) and do not introduce a different large motif. They');
  L.push('differ by a subtle whole-tile brightness/temperature shift (measured ~+3.1% to');
  L.push('+5.6% / −3.1% to −4.4%) plus tiny detail shifts: plain/grass scatter their handful');
  L.push('of 1–2px stones/blades with a per-variant seed; forest/mountain/wasteland share');
  L.push('their feature layout with only tiny accents toggled.');
  L.push('');
  L.push('Pick variants from **coherent low-frequency noise regions**, not per-tile hashing,');
  L.push('e.g. sample smooth value-noise at the cell and map to {0,1,2}. This makes tonal');
  L.push('variation form soft areas instead of salt-and-pepper tiles. A per-cell hash is only');
  L.push('appropriate for feature variety if you disable variant tone differences.');
  L.push('');
  L.push('| Base | v1 | v2 |');
  L.push('| --- | --- | --- |');
  for (const id of LAND_VARIANTS) L.push(`| \`${id}.png\` | \`${id}-v1.png\` | \`${id}-v2.png\` |`);
  L.push('');
  L.push('### Animated water (4-frame loop)');
  L.push('');
  L.push('`shallow` and `river` provide `-f0.png` … `-f3.png`. **The base file is byte-identical');
  L.push('to `-f0.png`**. All frames share one static base texture (so tile edges line up) and');
  L.push('animate only a periodic wave phase shifted by an integer number of pixels per frame;');
  L.push('4 frames complete a 64px period and loop. There are **no discrete rocks, sand bars');
  L.push('or foam rings** in the water tiles at all — only continuous caustic/crest bands — so');
  L.push('a multi-tile river cannot show a per-tile motif. Playback: keep **one frame index for');
  L.push('all water tiles** so a river never shows a frame seam, e.g.');
  L.push('`f = floor(timeMs / 160) % 4`; 6–8 fps reads well.');
  L.push('');
  L.push('| Terrain | Frames |');
  L.push('| --- | --- |');
  for (const id of WATER_IDS) L.push(`| \`${id}\` | \`${id}.png\` (= f0), \`${id}-f1.png\`, \`${id}-f2.png\`, \`${id}-f3.png\` |`);
  L.push('');
  L.push('## Unit sprites — `public/assets/units/`');
  L.push('');
  L.push('Path pattern: `public/assets/units/<faction>-<family>/<frame>.png` — e.g.');
  L.push('`public/assets/units/cao-cavalry/down.png` and its idle partner');
  L.push('`public/assets/units/cao-cavalry/down-b.png`.');
  L.push('');
  L.push('| Frame key | Meaning |');
  L.push('| --- | --- |');
  L.push('| `down`, `up`, `left`, `right` | base frame for each direction |');
  L.push('| `down-b`, `up-b`, `left-b`, `right-b` | idle/breathing frame (upper body bobs 1 px, weapon sways 1 px) |');
  L.push('');
  L.push('All 504 files are 64×80 RGBA with transparent background, a 2px dark outline');
  L.push('(`#191320`), a warm rim light on top-left silhouette edges and **exact left =');
  L.push('mirror(right)**. Sprites are bottom-anchored: feet/hooves/wheels occupy the bottom');
  L.push('rows (~76–78) and the outline reaches row 79. The renderer can alternate');
  L.push('`<dir>.png` ↔ `<dir>-b.png` at ~2–3 fps while a unit idles.');
  L.push('');
  L.push('### Factions and team colours');
  L.push('');
  L.push('| faction | Deep | Dark | Base | Main | Light | Lighter | Trim |');
  L.push('| --- | --- | --- | --- | --- | --- | --- | --- |');
  const teamHex = {
    cao: ['#121f36', '#1e3150', '#2b4770', '#3e6298', '#5e86bb', '#8fb2dc', '#d3e3f6'],
    enemy: ['#3a2909', '#5d4415', '#856326', '#b28d32', '#d6b555', '#f0d98e', '#f6e8b8'],
    ally: ['#142a15', '#244224', '#345c34', '#4a764a', '#6c9c6d', '#9bc597', '#d6e9cd'],
  };
  for (const faction of FACTIONS) {
    const t = teamHex[faction];
    L.push(`| \`${faction}\` | \`${t[0]}\` | \`${t[1]}\` | \`${t[2]}\` | \`${t[3]}\` | \`${t[4]}\` | \`${t[5]}\` | \`${t[6]}\` |`);
  }
  L.push('');
  L.push('### Families (silhouette identity)');
  L.push('');
  L.push(`| family | Signature |`);
  L.push('| --- | --- |');
  for (const family of FAMILIES) L.push(`| \`${family}\` | ${FAMILY_INFO[family]} |`);
  L.push('');
  L.push('## Contact sheet');
  L.push('');
  L.push(`\`public/assets/units/contact-sheet.png\` (${stats.sheetW}×${stats.sheetH}) shows all`);
  L.push('504 frames at 1× (native 64×80), grouped by faction → direction → base/idle (A/B),');
  L.push('with family labels. Review artifact only; the game does not load it.');
  L.push('');
  L.push('## Battlefield preview');
  L.push('');
  L.push(`\`public/assets/preview-battlefield.png\` (${stats.previewW}×${stats.previewH}) composites a`);
  L.push('10×8 tile area at 2× with six units (with a soft contact shadow, as the renderer');
  L.push('will draw) to check readability in context. Land variants are auto-picked from a');
  L.push('smooth low-frequency sine field, matching the region-based renderer approach; water');
  L.push('uses `river-f1` and `shallow-f2` with one frame index across connected water. The');
  L.push('map also exercises `bridge`, `city`, `wall`, `tower`, `house`, `camp` and `treasure`');
  L.push('so tiling artifacts are easy to spot at a glance.');
  L.push('');
  L.push('Picks and justification:');
  L.push('');
  L.push('- **Cao lord on the bridge** — checks bridge deck/rail contrast plus the faction');
  L.push('  steel-blue armour against warm wood.');
  L.push('- **Cao cavalry in profile next to the river** — mounted silhouette over a busy');
  L.push('  animated water background.');
  L.push('- **Cao archer (idle B) on grass** — checks the second idle frame and ranged');
  L.push('  silhouette over the busiest green terrain.');
  L.push('- **Enemy bandit in the forest** — ochre against dark canopy (faction readability).');
  L.push('- **Enemy beast on the mountain** — large non-humanoid silhouette against grey rock.');
  L.push('- **Ally strategist near the camp** — green caster against tents/canvas; covers the');
  L.push('  third faction and a robed class.');
  L.push('');
  L.push('## Renderer integration checklist');
  L.push('');
  L.push('- Tile size is now **64×64**; unit sprites are **64×80** with feet at row 77.');
  L.push('  Draw sprites bottom-anchored on the tile (the 64×80 art can overhang the tile top).');
  L.push('- `spriteKey` is unchanged (`<faction>-<family>`); load base frames as before and');
  L.push('  add `<dir>-b.png` for idle. Alternate base/idle every ~350–500 ms while idle.');
  L.push('- Tile keys keep the 14 base ids; resolve `-v1`/`-v2` for plain/grass/forest/');
  L.push('  wasteland/mountain and `-f0..-f3` for shallow/river. `<id>.png` for water equals');
  L.push('  `-f0.png`; animate all connected water tiles with the same frame index.');
  L.push('- Sprites already have a 2px outline + rim light and a transparent background; draw a');
  L.push('  soft contact shadow (e.g. an ellipse under the feet, ~40–50 px wide at 1×) and the');
  L.push('  optional screen vignette in the renderer, not in the PNGs.');
  L.push('- Pick land variants from low-frequency value noise at (x, y) mapped to {0,1,2} so');
  L.push('  subtle tone shifts form regions; keep water frame indices in sync across the map.');
  L.push('');
  L.push('## Regeneration and verification');
  L.push('');
  L.push('```bash');
  L.push('node tools/gen-assets.mjs          # write all assets + docs (deterministic)');
  L.push('node tools/gen-assets.mjs --check  # verify files on disk match the generator (exit 1 on drift)');
  L.push('npm run assets                     # package.json wrapper for the first command');
  L.push('```');
  L.push('');
  L.push('The script uses only Node.js built-ins (`node:zlib`, `node:fs`, `node:path`) and');
  L.push('prints file counts, byte totals, colour-budget checks, and re-reads every PNG');
  L.push('header to verify signature and dimensions.');
  L.push('');
  L.push('## Art direction and compromises');
  L.push('');
  L.push('- **Lighting:** soft top-left key light: highlights on top/left faces, shadows and');
  L.push('  AO on bottom/right, cast shadows for trees/buildings/tents/chests.');
  L.push('- **Tiles:** 64px, hand-authored ramps, 24–36 colours per tile, no black grid lines.');
  L.push('  Plain is a flat earth dither with a whisper of large-scale tone and a handful of');
  L.push('  tiny per-variant stones/blades; grass is uniform blade texture with tiny rare');
  L.push('  stones/specks. No large bush/cluster/flower stamps. Variants keep the same');
  L.push('  composition and only shift tone ±3–6% plus tiny detail placement.');
  L.push('- **Water:** static base shared by all frames and tiles; only continuous periodic');
  L.push('  caustic/crest bands animate. No rocks, sand bars or foam rings anywhere, so');
  L.push('  multi-tile rivers/shallows have no grid seams. All connected water must use the');
  L.push('  same frame.');
  L.push('- **Forest / mountain:** canopies and cliff masses are drawn with wrap-aware');
  L.push('  primitives (leaf clusters, outcrops, scree) so their footprints feather across tile');
  L.push('  borders and forest/mountain fields connect instead of showing square stamps.');
  L.push('- **Units:** stylised top-down / three-quarter chibi, 2px outline + rim light, layered');
  L.push('  armour plates, cloth folds, faces, per-family weapons/props. Mounted down/up frames');
  L.push('  turn the horse head sideways / show rump+braided tail because a head-on horse face');
  L.push('  reads as a second character at this size.');
  L.push('- **Wall tiling:** the `wall` tile carries its own crenellated parapet. Stacked');
  L.push('  vertically it repeats the battlement band; for a cleaner skyline the renderer can');
  L.push('  draw the parapet only on the top wall row.');
  L.push('- **Frames:** 4-frame water loop and 2-frame idle only; no walk/attack animations.');
  L.push('- **Left/right:** left is the exact mirror of right (per contract).');
  L.push('');
  return L.join('\n') + '\n';
}

function buildToolsReadme(stats) {
  const L = [];
  L.push('# tools/');
  L.push('');
  L.push('## gen-assets.mjs — procedural pixel-art generator (Art 2.1)');
  L.push('');
  L.push('Pure Node.js (>= 20, tested on Node 24), **zero external dependencies**. Generates');
  L.push('the full art pack for the 64px renderer:');
  L.push('');
  L.push('| Output | Count | Details |');
  L.push('| --- | ---: | --- |');
  L.push(`| \`public/assets/tiles/<key>.png\` | ${stats.tileCount} | 64×64 RGBA; 14 base + 10 land variants + 8 water frames |`);
  L.push(`| \`public/assets/units/<faction>-<family>/<key>.png\` | ${stats.unitCount} | 64×80 RGBA; 252 base + 252 idle frames |`);
  L.push(`| \`public/assets/units/contact-sheet.png\` | 1 | ${stats.sheetW}×${stats.sheetH} labelled review grid |`);
  L.push(`| \`public/assets/preview-battlefield.png\` | 1 | ${stats.previewW}×${stats.previewH} 10×8 battlefield mock at 2× |`);
  L.push('| `public/assets/ASSETS.md` | 1 | generated key list + integration + art direction |');
  L.push('');
  L.push('### Usage');
  L.push('');
  L.push('```bash');
  L.push('node tools/gen-assets.mjs          # generate / overwrite everything');
  L.push('node tools/gen-assets.mjs --check  # verify existing files are current (CI-friendly)');
  L.push('npm run assets                     # npm wrapper for default generation');
  L.push('```');
  L.push('');
  L.push('The script is safe to re-run: identical source ⇒ byte-identical output. `--check`');
  L.push('regenerates in memory, compares against disk, and exits `1` on missing/stale/hand-');
  L.push('edited files.');
  L.push('');
  L.push('### How it works');
  L.push('');
  L.push('1. Raster `Canvas`: RGBA set/rect/line/ellipse/polygon/blend/shadeEllipse/outline/');
  L.push('   rimLight/mirrorX/scale/blit — the whole generator is built on this primitive.');
  L.push('2. Hand-written PNG encoder: RGBA8 (colour type 6), filter-0 rows, `node:zlib`');
  L.push('   `deflateSync`, CRC32 per chunk (IHDR/IDAT/IEND).');
  L.push('3. Deterministic `mulberry32` PRNG seeded from FNV-1a hashes of stable keys');
  L.push('   (`tile|<id>|<variant|frame>`, `unit|<faction>|<family>|<facing>|<frame>`),');
  L.push('   plus an order-independent 2D hash for dither. No `Math.random`, no timestamps.');
  L.push('4. Tiles: plain is a flat earth dither + subtle large-scale tone + a handful of tiny');
  L.push('   per-variant stones/blades; grass is uniform 1–4px blade texture with tiny rare');
  L.push('   specks. No large bush/cluster motifs. Land variants keep the same composition and');
  L.push('   apply a ±3–6% multiplicative tone shift plus tiny per-variant detail placement.');
  L.push('   Forest canopies and mountain cliff masses use wrap-aware primitives so footprints');
  L.push('   feather across tile edges. Water frames share one static base and animate only a');
  L.push('   periodic phase; there are no discrete rocks/sand/foam rings. Everything is');
  L.push('   quantized with a deterministic median-cut to at most 36 colours.');
  L.push('5. Units: layered mount/cape/legs/torso/arms/head/headgear/weapon pipeline. Frame B');
  L.push('   reuses the same geometry with a 1px upper-body bob and 1px weapon sway. Then a rim');
  L.push('   light pass and a 2px outline dilation; `left` is the exact mirror of `right`.');
  L.push('6. Composites (contact sheet + battlefield preview) are composed from the same');
  L.push('   in-memory canvases as the PNG exports, so they can never drift from the assets.');
  L.push('7. `--check` regenerates into memory and byte-compares all 540 generated files.');
  L.push('');
  L.push('### Extending');
  L.push('');
  L.push('- **Tile**: add a builder to `TILE_BUILDERS`; add the id to `TILE_IDS` and (if it');
  L.push('  needs variants/frames) to `LAND_VARIANTS` / `WATER_IDS`. Keep everything inside');
  L.push('  the 24–40 colour budget (quantizer max is 36).');
  L.push('- **Unit family**: append to `FAMILIES`, add headgear in `drawHeadgear`, body/robe');
  L.push('  branches and a weapon/prop in `drawWeapon` (or a custom body like `drawBeast`).');
  L.push('  504 PNGs + contact sheet + preview are generated automatically.');
  L.push('- **Palette**: faction ramps live in `TEAM`; shared unit tones in `UT`; terrain tones');
  L.push('  in `TC`. Keep `TC` ramps coherent; the tile quantizer enforces the colour cap.');
  L.push('- Generated PNGs are committed artifacts: change the script, regenerate, run');
  L.push('  `--check`, and never hand-edit output files.');
  L.push('');
  L.push('### Review workflow');
  L.push('');
  L.push('1. Open `public/assets/units/contact-sheet.png` for all 504 frames.');
  L.push('2. Open `public/assets/preview-battlefield.png` for in-context readability.');
  L.push('3. Spot-check individual tiles/sprites in any image viewer; all are plain RGBA PNGs.');
  L.push('');
  return L.join('\n') + '\n';
}

// ---------------------------------------------------------------------------
// Final pipeline
// ---------------------------------------------------------------------------

function buildUnitSet() {
  const units = new Map();
  let bytes = 0;
  const outputs = new Map();
  for (const faction of FACTIONS) {
    for (const family of FAMILIES) {
      const key = `${faction}-${family}`;
      const frames = {};
      for (const dir of DIRECTIONS) {
        for (let frame = 0; frame < 2; frame++) {
          const c = buildUnit(faction, family, dir, frame);
          const frameKey = frame ? `${dir}-b` : dir;
          frames[frameKey] = c;
          const png = encodePng(c);
          bytes += png.length;
          outputs.set(`public/assets/units/${key}/${frameKey}.png`, png);
        }
      }
      // hard guarantees for the renderer contract
      for (const [frameKey, c] of Object.entries(frames)) {
        const box = c.bbox();
        if (!box) throw new Error(`empty sprite ${key}/${frameKey}`);
        if (box.maxY < 74) throw new Error(`sprite not bottom-anchored ${key}/${frameKey} maxY=${box.maxY}`);
      }
      units.set(key, frames);
    }
  }
  return { units, outputs, bytes };
}

function buildTileSet() {
  const tiles = buildTileCanvases();
  const { outputs, bytes, colorCounts } = generateTiles(tiles);
  // water base must be byte-identical to f0
  for (const id of WATER_IDS) {
    if (!outputs.get(`public/assets/tiles/${id}.png`).equals(outputs.get(`public/assets/tiles/${id}-f0.png`))) {
      throw new Error(`water base ${id}.png != ${id}-f0.png`);
    }
  }
  const minColors = Math.min(...colorCounts.map((c) => c[1]));
  const maxColors = Math.max(...colorCounts.map((c) => c[1]));
  if (minColors < 24 || maxColors > 40) {
    const offenders = colorCounts.filter(([, n]) => n < 24 || n > 40).map(([k, n]) => `${k}:${n}`).join(', ');
    throw new Error(`tile colour budget violated: ${minColors}-${maxColors} (${offenders})`);
  }
  return { tiles, outputs, bytes, colorCounts, minColors, maxColors };
}

function generateAll() {
  const started = Date.now();
  const tileSet = buildTileSet();
  const unitSet = buildUnitSet();
  const sheet = buildContactSheet(unitSet.units);
  const preview = buildPreviewBattlefield(tileSet.tiles, unitSet.units);
  const sheetPng = encodePng(sheet);
  const previewPng = encodePng(preview);
  const outputs = new Map();
  for (const [rel, buf] of tileSet.outputs) outputs.set(rel, buf);
  for (const [rel, buf] of unitSet.outputs) outputs.set(rel, buf);
  outputs.set('public/assets/units/contact-sheet.png', sheetPng);
  outputs.set('public/assets/preview-battlefield.png', previewPng);

  const pngFiles = [...outputs.entries()].filter(([p]) => p.endsWith('.png'));
  const pngBytes = pngFiles.reduce((n, [, b]) => n + b.length, 0);
  const stats = {
    tileCount: tileSet.outputs.size,
    tileBytes: tileSet.bytes,
    unitCount: unitSet.outputs.size,
    unitBytes: unitSet.bytes,
    sheetW: sheet.w,
    sheetH: sheet.h,
    sheetBytes: sheetPng.length,
    previewW: preview.w,
    previewH: preview.h,
    previewBytes: previewPng.length,
    pngCount: pngFiles.length,
    pngBytes,
    tileMinColors: tileSet.minColors,
    tileMaxColors: tileSet.maxColors,
  };
  const assetsMd = Buffer.from(buildAssetsMarkdown(stats), 'utf8');
  const readme = Buffer.from(buildToolsReadme(stats), 'utf8');
  outputs.set('public/assets/ASSETS.md', assetsMd);
  outputs.set('tools/README.md', readme);
  stats.assetsBytes = assetsMd.length;
  stats.readmeBytes = readme.length;
  stats.elapsed = Date.now() - started;
  return { outputs, stats, sheet, preview };
}

function verifyOutputs(outputs) {
  let checked = 0;
  for (const [rel, buf] of outputs) {
    if (!rel.endsWith('.png')) continue;
    const size = readPngSize(buf);
    if (!size) throw new Error(`invalid PNG: ${rel}`);
    if (rel.includes('/tiles/')) {
      if (size.width !== 64 || size.height !== 64) throw new Error(`bad tile dimensions ${rel}: ${size.width}x${size.height}`);
    } else if (rel.includes('/units/') && !rel.endsWith('contact-sheet.png')) {
      if (size.width !== 64 || size.height !== 80) throw new Error(`bad unit dimensions ${rel}: ${size.width}x${size.height}`);
    }
    checked++;
  }
  return checked;
}

function main() {
  const started = Date.now();
  const { outputs, stats } = generateAll();
  const pngChecked = verifyOutputs(outputs);

  if (CHECK_ONLY) {
    const mismatches = [];
    for (const [rel, buf] of outputs) {
      const abs = join(ROOT, rel);
      if (!existsSync(abs)) mismatches.push(`${rel} (missing)`);
      else if (!readFileSync(abs).equals(buf)) mismatches.push(`${rel} (stale)`);
    }
    if (mismatches.length) {
      console.error(`Art pack check FAILED — ${mismatches.length} file(s) out of date:`);
      for (const m of mismatches.slice(0, 25)) console.error(`  - ${m}`);
      if (mismatches.length > 25) console.error(`  ... and ${mismatches.length - 25} more`);
      console.error('Run: node tools/gen-assets.mjs');
      process.exit(1);
    }
    console.log(`Art pack up to date: ${outputs.size} files identical to disk (${pngChecked} PNGs verified).`);
    return;
  }

  let written = 0;
  for (const [rel, buf] of outputs) {
    const abs = join(ROOT, rel);
    mkdirSync(dirname(abs), { recursive: true });
    writeFileSync(abs, buf);
    written++;
  }

  console.log('ART 2.0 procedural pack generated by tools/gen-assets.mjs');
  console.log(`  tiles:            ${String(stats.tileCount).padStart(3)} files  ${String(stats.tileBytes).padStart(9)} bytes  (14 base + 10 variants + 8 water frames, 64x64)`);
  console.log(`  unit sprites:     ${String(stats.unitCount).padStart(3)} files  ${String(stats.unitBytes).padStart(9)} bytes  (252 base + 252 idle, 64x80)`);
  console.log(`  contact sheet:      1 file  ${String(stats.sheetBytes).padStart(9)} bytes  (${stats.sheetW}x${stats.sheetH})`);
  console.log(`  battlefield:        1 file  ${String(stats.previewBytes).padStart(9)} bytes  (${stats.previewW}x${stats.previewH})`);
  console.log(`  docs:               2 files  ${String(stats.assetsBytes + stats.readmeBytes).padStart(9)} bytes  (ASSETS.md + tools/README.md)`);
  console.log('  ----------------------------------------------------------------');
  console.log(`  total:            ${String(written).padStart(3)} files  ${String(stats.pngBytes).padStart(9)} PNG bytes`);
  console.log(`  verified:         ${pngChecked} PNG headers (signature + IHDR dimensions)`);
  console.log(`  tile palette:     ${stats.tileMinColors}-${stats.tileMaxColors} colours per tile (budget 24-40)`);
  console.log(`  water frames:     shallow/river base = f0 (byte-identical), 4-frame loops`);
  console.log(`  unit anchor:      64x80, 2px outline, bottom-anchored (outline to row 79), left = mirror(right)`);
  console.log(`  deterministic:    seeded mulberry32 + FNV-1a keys, no Math.random / timestamps`);
  console.log(`  elapsed:          ${Date.now() - started} ms`);
  console.log('');
  console.log(`Wrote ${ROOT}/public/assets/ and ${ROOT}/tools/README.md`);
  console.log('Review: public/assets/units/contact-sheet.png + public/assets/preview-battlefield.png');
}

main();
