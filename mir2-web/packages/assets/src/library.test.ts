import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { openLibrary } from './library';
import { encodeWzl } from './testing/encodeWzl';

function libDir(): string {
  const dir = mkdtempSync(path.join(tmpdir(), 'mir2-lib-'));
  const { wzl, wzx } = encodeWzl([
    { width: 2, height: 1, offX: 3, offY: -4, bpp: 8, pixels: [1, 2] },
    null,
    { width: 5, height: 5, offX: 0, offY: 0, bpp: 8, pixels: [], blank: true },
  ]);
  // Mixed case on purpose, like Shanda "Objects.wzx" + "objects.wzl".
  writeFileSync(path.join(dir, 'Test.WZL'), wzl);
  writeFileSync(path.join(dir, 'test.Wzx'), wzx);
  return dir;
}

describe('openLibrary', () => {
  it('finds files without case and reports frame kinds', () => {
    const lib = openLibrary(libDir(), 'TEST');
    expect(lib.name).toBe('test');
    expect(lib.frameCount).toBe(3);
    expect(lib.headerCount).toBe(3);
    const first = lib.frame(0);
    expect(first.kind).toBe('frame');
    if (first.kind === 'frame') expect(first.frame).toMatchObject({ width: 2, height: 1, offX: 3, offY: -4 });
    expect(lib.frame(1)).toEqual({ kind: 'empty' });
    expect(lib.frame(2)).toEqual({ kind: 'empty' });
  });

  it('reports a frame that points outside the .wzl as an error, not a throw', () => {
    const dir = libDir();
    const bad = new Uint8Array(52);
    new DataView(bad.buffer).setInt32(48, 999_999, true);
    writeFileSync(path.join(dir, 'test.Wzx'), bad);
    const result = openLibrary(dir, 'test').frame(0);
    expect(result.kind).toBe('error');
  });

  it('returns an error for a frame index outside 0..frameCount-1 or a non-integer', () => {
    const lib = openLibrary(libDir(), 'test');
    for (const index of [3, -1, 1.5]) {
      const result = lib.frame(index);
      expect(result.kind).toBe('error');
      if (result.kind === 'error') expect(result.message).toBe(`frame index ${index} outside 0..2`);
    }
  });

  it('throws when a library file is missing', () => {
    expect(() => openLibrary(libDir(), 'nothere')).toThrow(/not found/);
  });
});
