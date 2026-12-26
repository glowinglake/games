// Writes one library as PNG atlas pages + .idx per chunk + manifest.json + report.json.
// Format: packages/shared/src/assets/atlasFormat.ts.
import { mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { PNG } from 'pngjs';
import {
  EMPTY_ENTRY, encodeAtlasIndex, type AtlasEntry, type BlendMode, type LibraryManifest,
} from '@mir2/shared/assets/atlasFormat';
import type { Library } from './library';
import { pack } from './packer';
import type { DecodedFrame } from './wzl';

export const CHUNK_SIZE = 1000;

export interface ConvertReport {
  name: string;
  frameCount: number;
  headerCount: number;
  decoded: number;
  empty: number;
  errors: { index: number; message: string }[];
}

function blit(frame: DecodedFrame, png: PNG, x: number, y: number): void {
  const rowBytes = frame.width * 4;
  for (let row = 0; row < frame.height; row++) {
    png.data.set(frame.rgba.subarray(row * rowBytes, (row + 1) * rowBytes), ((y + row) * png.width + x) * 4);
  }
}

export function writeLibraryAtlas(lib: Library, outRoot: string, blend: BlendMode): ConvertReport {
  const outDir = path.join(outRoot, lib.name);
  mkdirSync(outDir, { recursive: true });
  const report: ConvertReport = {
    name: lib.name, frameCount: lib.frameCount, headerCount: lib.headerCount, decoded: 0, empty: 0, errors: [],
  };
  const manifest: LibraryManifest = { name: lib.name, frameCount: lib.frameCount, chunkSize: CHUNK_SIZE, blend, chunks: [] };

  for (let c = 0; c * CHUNK_SIZE < lib.frameCount; c++) {
    const start = c * CHUNK_SIZE;
    const end = Math.min(start + CHUNK_SIZE, lib.frameCount);
    const frames: (DecodedFrame | null)[] = [];
    for (let i = start; i < end; i++) {
      const result = lib.frame(i);
      if (result.kind === 'frame') {
        frames.push(result.frame);
        report.decoded++;
      } else {
        frames.push(null);
        if (result.kind === 'empty') report.empty++;
        else report.errors.push({ index: i, message: result.message });
      }
    }

    const rects = frames.flatMap((f, k) => (f ? [{ id: k, w: f.width, h: f.height }] : []));
    const { pages, placements } = pack(rects);
    const pngs = pages.map((p) => {
      const png = new PNG({ width: p.width, height: p.height });
      png.data.fill(0);
      return png;
    });
    const entries: AtlasEntry[] = frames.map(() => ({ ...EMPTY_ENTRY }));
    for (const pl of placements) {
      const f = frames[pl.id]!;
      blit(f, pngs[pl.page], pl.x, pl.y);
      entries[pl.id] = { page: pl.page, x: pl.x, y: pl.y, w: f.width, h: f.height, offX: f.offX, offY: f.offY };
    }

    const pageNames = pngs.map((png, p) => {
      const name = `c${c}_p${p}.png`;
      writeFileSync(path.join(outDir, name), PNG.sync.write(png));
      return name;
    });
    const idxName = `c${c}.idx`;
    writeFileSync(path.join(outDir, idxName), encodeAtlasIndex({ pageCount: pages.length, entries }));
    manifest.chunks.push({ idx: idxName, pages: pageNames });
  }

  writeFileSync(path.join(outDir, 'manifest.json'), JSON.stringify(manifest, null, 2));
  writeFileSync(path.join(outDir, 'report.json'), JSON.stringify(report, null, 2));
  return report;
}
