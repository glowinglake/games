// Reads a converted library (manifest.json + c<k>.idx + PNG pages, atlasFormat.ts) back as a Library, so tools can
// make new libraries from the converted art. The last two chunks stay decoded (frame i and i + 1 can sit in two chunks).
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { PNG } from 'pngjs';
import { decodeAtlasIndex, EMPTY_PAGE, type AtlasEntry, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import type { FrameResult, Library } from './library';

interface Chunk {
  entries: AtlasEntry[];
  pages: PNG[];
}

export function readManifest(dir: string): LibraryManifest {
  return JSON.parse(readFileSync(path.join(dir, 'manifest.json'), 'utf8')) as LibraryManifest;
}

export function openAtlasLibrary(dir: string): Library {
  const m = readManifest(dir);
  const cache = new Map<number, Chunk>();
  const chunk = (c: number): Chunk => {
    let ch = cache.get(c);
    if (!ch) {
      const info = m.chunks[c];
      ch = {
        entries: decodeAtlasIndex(new Uint8Array(readFileSync(path.join(dir, info.idx)))).entries,
        pages: info.pages.map((p) => PNG.sync.read(readFileSync(path.join(dir, p)))),
      };
      cache.set(c, ch);
      if (cache.size > 2) cache.delete(cache.keys().next().value!);
    }
    return ch;
  };
  return {
    name: m.name,
    frameCount: m.frameCount,
    headerCount: m.frameCount,
    frame(index: number): FrameResult {
      if (!Number.isInteger(index) || index < 0 || index >= m.frameCount) {
        return { kind: 'error', message: `frame index ${index} outside 0..${m.frameCount - 1}` };
      }
      const c = Math.floor(index / m.chunkSize);
      const ch = chunk(c);
      const e = ch.entries[index - c * m.chunkSize];
      if (!e || e.page === EMPTY_PAGE) return { kind: 'empty' };
      const page = ch.pages[e.page];
      const rgba = new Uint8Array(e.w * e.h * 4);
      for (let row = 0; row < e.h; row++) {
        const from = ((e.y + row) * page.width + e.x) * 4;
        rgba.set(page.data.subarray(from, from + e.w * 4), row * e.w * 4);
      }
      return { kind: 'frame', frame: { width: e.w, height: e.h, offX: e.offX, offY: e.offY, rgba } };
    },
  };
}
