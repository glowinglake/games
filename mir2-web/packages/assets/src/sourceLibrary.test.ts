import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { openSourceLibrary } from './sourceLibrary';
import { encodeWil } from './testing/encodeWil';
import { encodeWzl } from './testing/encodeWzl';

/** Shanda has frame 0 only; the Korean copy has frames 0 and 1 (frame 0 a different size). */
function dirs(name: string): { shanda: string; korea: string } {
  const shanda = mkdtempSync(path.join(tmpdir(), 'mir2-src-s-'));
  const korea = mkdtempSync(path.join(tmpdir(), 'mir2-src-k-'));
  const s = encodeWzl([{ width: 2, height: 1, offX: 0, offY: 0, bpp: 8, pixels: [1, 2] }, null]);
  writeFileSync(path.join(shanda, `${name}.wzl`), s.wzl);
  writeFileSync(path.join(shanda, `${name}.wzx`), s.wzx);
  const k = encodeWil([
    { width: 3, height: 1, offX: 0, offY: 0, pixels: [0xf800, 0xf800, 0xf800] },
    { width: 1, height: 1, offX: 0, offY: 0, pixels: [0x07e0] },
  ]);
  writeFileSync(path.join(korea, `${name}.wil`), k.wil);
  writeFileSync(path.join(korea, `${name}.WIX`), k.wix);
  return { shanda, korea };
}

const width = (r: ReturnType<ReturnType<typeof openSourceLibrary>['frame']>) => (r.kind === 'frame' ? r.frame.width : r.kind);

describe('openSourceLibrary', () => {
  it('merges a fill library: Shanda frame first, Korean frame where Shanda is empty', () => {
    const lib = openSourceLibrary('mon9', dirs('mon9'));
    expect([width(lib.frame(0)), width(lib.frame(1))]).toEqual([2, 1]);
  });

  it('takes a Korea-only library from the Korean client alone', () => {
    const lib = openSourceLibrary('mon22', dirs('mon22'));
    expect([width(lib.frame(0)), width(lib.frame(1))]).toEqual([3, 1]);
  });

  it('keeps other libraries Shanda-only', () => {
    const lib = openSourceLibrary('mon15', dirs('mon15'));
    expect([width(lib.frame(0)), width(lib.frame(1))]).toEqual([2, 'empty']);
  });
});
