import { describe, expect, it } from 'vitest';
import { repoPathVariants } from './geem2Names';

describe('repoPathVariants', () => {
  it('tries the given name, then lower case, then an upper-case extension (the GeeM2 repo case mismatches)', () => {
    expect(repoPathVariants('Envir/market_def/9redmoon-D1002.txt')).toEqual([
      'Envir/market_def/9redmoon-D1002.txt',
      'Envir/market_def/9redmoon-d1002.txt',
      'Envir/market_def/9redmoon-D1002.TXT',
      'Envir/market_def/9redmoon-d1002.TXT',
    ]);
    expect(repoPathVariants('Envir/Npc_def/老人-3.txt')).toEqual(['Envir/Npc_def/老人-3.txt', 'Envir/Npc_def/老人-3.TXT']);
  });
});
