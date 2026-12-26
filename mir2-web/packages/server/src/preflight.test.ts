import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { preflight } from './preflight';

function layout(): { paths: Parameters<typeof preflight>[0] } {
  const root = mkdtempSync(path.join(tmpdir(), 'mir2-pre-'));
  return {
    paths: {
      libsDir: path.join(root, 'libs'), mapsDir: path.join(root, 'maps'), serverMapDir: path.join(root, 'Map'),
      dataDir: path.join(root, 'geem2'), requiredLibs: ['prguse', 'chrsel'], requiredMaps: ['0'],
    },
  };
}

describe('preflight', () => {
  it('lists every missing piece with the command that fixes it', () => {
    const { paths } = layout();
    const p = preflight(paths);
    expect(p.map((x) => x.what)).toEqual([
      'art library prguse', 'art library chrsel', 'client map 0', 'server map 0', 'GeeM2 game data',
    ]);
    expect(p.every((x) => x.fix === 'npm run setup')).toBe(true);
  });
  it('is empty when everything is there', () => {
    const { paths } = layout();
    for (const l of paths.requiredLibs) {
      mkdirSync(path.join(paths.libsDir, l), { recursive: true });
      writeFileSync(path.join(paths.libsDir, l, 'manifest.json'), '{}');
    }
    mkdirSync(paths.mapsDir, { recursive: true });
    writeFileSync(path.join(paths.mapsDir, '0.map'), 'x');
    mkdirSync(paths.serverMapDir, { recursive: true });
    writeFileSync(path.join(paths.serverMapDir, '0.map'), 'x');
    mkdirSync(paths.dataDir, { recursive: true });
    writeFileSync(path.join(paths.dataDir, 'GEEM2.db'), 'x');
    expect(preflight(paths)).toEqual([]);
  });
});
