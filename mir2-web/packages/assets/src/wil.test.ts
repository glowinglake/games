import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { mergedLibrary, openLibrary, openWilLibrary } from './library';
import { encodeWil } from './testing/encodeWil';
import { encodeWzl } from './testing/encodeWzl';

const RED = 0xf800;
const GREEN = 0x07e0;

describe('Korean .wil reader (new WeMade, type 2)', () => {
  it('decodes deflated and stored RGB565 frames bottom-up, black transparent; offset 0 is empty', () => {
    const dir = mkdtempSync(path.join(tmpdir(), 'mir2-wil-'));
    const { wil, wix } = encodeWil([
      { width: 2, height: 2, offX: 5, offY: -6, pixels: [RED, 0, 0, GREEN] },
      null,
      { width: 1, height: 1, offX: 0, offY: 0, pixels: [GREEN], stored: true },
    ]);
    writeFileSync(path.join(dir, 'Mon22.wil'), wil);
    writeFileSync(path.join(dir, 'Mon22.WIX'), wix);
    const lib = openWilLibrary(dir, 'mon22');
    expect([lib.name, lib.frameCount, lib.headerCount]).toEqual(['mon22', 3, 3]);
    const f = lib.frame(0);
    expect(f.kind).toBe('frame');
    if (f.kind === 'frame') {
      expect([f.frame.width, f.frame.height, f.frame.offX, f.frame.offY]).toEqual([2, 2, 5, -6]);
      expect([...f.frame.rgba]).toEqual([248, 0, 0, 255, 0, 0, 0, 0, 0, 0, 0, 0, 0, 252, 0, 255]);
    }
    expect(lib.frame(1)).toEqual({ kind: 'empty' });
    expect(lib.frame(2).kind).toBe('frame');
    expect(lib.frame(9).kind).toBe('error');
  });

  it('a merged library keeps the primary frame and fills its empty frames from the fallback', () => {
    const dir = mkdtempSync(path.join(tmpdir(), 'mir2-merge-'));
    const { wzl, wzx } = encodeWzl([{ width: 1, height: 1, offX: 0, offY: 0, bpp: 16, pixels: [RED] }, null]);
    writeFileSync(path.join(dir, 'mon9.wzl'), wzl);
    writeFileSync(path.join(dir, 'mon9.wzx'), wzx);
    const { wil, wix } = encodeWil([
      { width: 1, height: 1, offX: 0, offY: 0, pixels: [GREEN] },
      { width: 1, height: 1, offX: 0, offY: 0, pixels: [GREEN] },
      { width: 1, height: 1, offX: 0, offY: 0, pixels: [GREEN] },
    ]);
    writeFileSync(path.join(dir, 'Mon9.wil'), wil);
    writeFileSync(path.join(dir, 'Mon9.WIX'), wix);
    const m = mergedLibrary(openLibrary(dir, 'mon9'), openWilLibrary(dir, 'mon9'));
    expect([m.name, m.frameCount]).toEqual(['mon9', 3]);
    const red = (i: number) => { const f = m.frame(i); return f.kind === 'frame' ? f.frame.rgba[0] : -1; };
    expect([red(0), red(1), red(2)]).toEqual([248, 0, 0]);
  });
});
