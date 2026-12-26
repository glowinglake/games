import { describe, expect, it } from 'vitest';
import { createRng } from '@mir2/shared/util/rng';
import { nextIdle } from './idle';

const many = (focus: 'level' | 'money', safe: boolean, afterShop = false) => {
  const rng = createRng(7);
  const out = { pause: 0, afk: 0, none: 0, maxAfk: 0 };
  for (let i = 0; i < 2000; i++) {
    const p = nextIdle(focus, safe, afterShop, (n) => rng.random(n));
    if (!p) out.none++;
    else {
      out[p.kind]++;
      if (p.kind === 'afk') out.maxAfk = Math.max(out.maxAfk, p.ms);
    }
  }
  return out;
};

describe('bot breaks', () => {
  it('long AFK breaks come in town; outside only short ones', () => {
    const town = many('money', true);
    const field = many('money', false);
    expect(town.afk).toBeGreaterThan(field.afk * 3);
    expect(town.maxAfk).toBeGreaterThan(5 * 60_000);
    expect(field.maxAfk).toBeLessThanOrEqual(60_000);
    expect(field.pause).toBeGreaterThan(400);
  });

  it('练级狂 bots idle less than 财迷; after shopping some stay in town, never pause', () => {
    expect(many('level', true).none).toBeGreaterThan(many('money', true).none);
    const shop = many('money', true, true);
    expect(shop.pause).toBe(0);
    expect(shop.afk).toBeGreaterThan(500);
  });
});
