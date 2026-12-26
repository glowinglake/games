import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { checkLibraryDir } from './assetCheck';
import { writeLibraryAtlas } from './atlasWriter';
import type { FrameResult } from './library';
import { fakeLibrary, solidFrame } from './testing/fakeLibrary';

function writeFake(results: FrameResult[]): string {
  const out = mkdtempSync(path.join(tmpdir(), 'mir2-check-'));
  writeLibraryAtlas(fakeLibrary('fake', results), out, 'normal');
  return path.join(out, 'fake');
}

const good: FrameResult[] = Array.from({ length: 1500 }, () => ({ kind: 'frame', frame: solidFrame(4, 4, 0, 0, [1, 2, 3, 255]) }));

describe('checkLibraryDir', () => {
  it('passes a correct library', () => {
    expect(checkLibraryDir(writeFake(good))).toEqual({ name: 'fake', frameCount: 1500, problems: [], warnings: [] });
  });

  it('reports decode errors', () => {
    const r = checkLibraryDir(writeFake([...good.slice(0, 3), { kind: 'error', message: 'bad zlib' }]));
    expect(r.problems).toEqual(['1 decode errors, first: #3 bad zlib']);
  });

  it('reports a missing page file', () => {
    const dir = writeFake(good);
    rmSync(path.join(dir, 'c1_p0.png'));
    expect(checkLibraryDir(dir).problems).toEqual(['missing c1_p0.png']);
  });

  it('reports a library with no decoded frame', () => {
    expect(checkLibraryDir(writeFake([{ kind: 'empty' }])).problems).toEqual(['no frame decoded']);
  });
});
