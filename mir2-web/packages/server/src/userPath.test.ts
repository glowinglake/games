import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { userPath } from './config';

describe('userPath (MIR2_DB, MIR2_MAP_DIR, MIR2_DATA_DIR)', () => {
  it('resolves a relative path from the folder where npm was started (INIT_CWD), not packages/server', () => {
    expect(userPath('data/x.sqlite', { INIT_CWD: '/repo' }, '/repo/packages/server')).toBe(path.resolve('/repo/data/x.sqlite'));
  });

  it('falls back to the current folder without INIT_CWD', () => {
    expect(userPath('data/x.sqlite', {}, '/here')).toBe(path.resolve('/here/data/x.sqlite'));
  });

  it('keeps absolute paths and :memory:', () => {
    expect(userPath('/abs/db.sqlite', { INIT_CWD: '/repo' }, '/x')).toBe('/abs/db.sqlite');
    expect(userPath(':memory:', { INIT_CWD: '/repo' }, '/x')).toBe(':memory:');
  });
});
