// The 'spread' spot rule (user decision 2026-12-01): bots fill the whole world by free room, lower floors too; boss and
// endgame floors get more room and keep their score bonus.
import { describe, expect, it } from 'vitest';
import { createRng } from '@mir2/shared/util/rng';
import { SCARECROW } from '../testing/monsterDefs';
import {
  BOSS_ROOM, ENDGAME_ROOM, expRate, pickSpotSpread, SPREAD_HOP, SPREAD_HOP_DEEP, SPREAD_LOW_GAP, spotRoom, spreadBonus, type Fighter,
  type HuntSpot,
} from './zones';

const lv45: Fighter = { dc: { lo: 30, hi: 50 }, ac: { lo: 20, hi: 30 }, maxHp: 700, speed: 1.5, level: 45 };
const mon = (level: number) => ({ ...SCARECROW, level, hp: 200, exp: 10 * level, dc: 10, dcMax: 15, ac: 5, mac: 5 });
const spot = (map: string, count: number, level = 40, x = 100): HuntSpot => ({ map, x, y: 100, range: 30, count, monster: mon(level) });
const here = { map: 'D401' };

/** How often each spot is picked in n picks (seeded). */
function share(spots: HuntSpot[], load: (s: HuntSpot) => number, hops: (m: string) => number | undefined, n = 4000) {
  const rng = createRng(7);
  const counts = new Map<HuntSpot, number>();
  for (let i = 0; i < n; i++) {
    const s = pickSpotSpread(spots, lv45, here, hops, (k) => rng.random(k), load, expRate, () => 1);
    if (s) counts.set(s, (counts.get(s) ?? 0) + 1);
  }
  return (s: HuntSpot) => (counts.get(s) ?? 0) / n;
}

describe('pickSpotSpread', () => {
  it('picks in proportion to free room, and a full spot seldom', () => {
    const big = spot('D401', 80, 40, 100);
    const small = spot('D401', 40, 40, 300);
    const full = spot('D401', 40, 40, 500);
    // Free room: big 20, small 10, full 10 - 12 hunters -> 0.25.
    const got = share([big, small, full], (s) => (s === full ? 12 : 0), () => 0);
    expect(got(big) / got(small)).toBeGreaterThan(1.7);
    expect(got(big) / got(small)).toBeLessThan(2.3);
    expect(got(full)).toBeLessThan(0.03);
  });

  it('lower floors qualify down to SPREAD_LOW_GAP levels below the bot; weaker ones do not', () => {
    const low = spot('D401', 40, 45 - SPREAD_LOW_GAP);
    const tooLow = spot('D402', 40, 45 - SPREAD_LOW_GAP - 1);
    const got = share([low, tooLow], () => 0, () => 0);
    expect(got(low)).toBe(1);
    expect(got(tooLow)).toBe(0);
  });

  it('a far floor is picked less: SPREAD_HOP per map (SPREAD_HOP_DEEP capped at 6 hops for boss and endgame floors)', () => {
    const near = spot('D401', 40);
    const far = spot('H010', 40);
    const got = share([near, far], () => 0, (m) => (m === 'H010' ? 6 : 0));
    const plain = spot('D402', 40);
    const got2 = share([near, plain], () => 0, (m) => (m === 'D402' ? 6 : 0));
    expect(got2(plain)).toBeGreaterThan(SPREAD_HOP ** 6 / (1 + SPREAD_HOP ** 6) - 0.03);
    expect(got2(plain)).toBeLessThan(SPREAD_HOP ** 6 / (1 + SPREAD_HOP ** 6) + 0.03);
    // H010 is a boss floor (room x3, SPREAD_HOP_DEEP per map; the score bonus is left out here), 6 maps away.
    const want = (BOSS_ROOM * SPREAD_HOP_DEEP ** 6) / (1 + BOSS_ROOM * SPREAD_HOP_DEEP ** 6);
    expect(got(far)).toBeGreaterThan(want - 0.04);
    expect(got(far)).toBeLessThan(want + 0.04);
    // Deep endgame halls like 封魔殿 D2013 (14 hops) cap hop penalty at 6 hops so they compete fairly.
    const deep = spot('D2013', 40);
    const gotDeep = share([near, deep], () => 0, (m) => (m === 'D2013' ? 14 : 0));
    expect(gotDeep(deep)).toBeGreaterThan(want - 0.04);
    expect(gotDeep(deep)).toBeLessThan(want + 0.04);
  });

  it('boss and endgame floors have more room, so small ones like D2079, D515 and D10061 hold more bots', () => {
    expect(spotRoom(spot('D2079', 20))).toBe(5 * BOSS_ROOM);
    expect(spotRoom(spot('D515', 20))).toBe(5 * BOSS_ROOM);
    expect(spotRoom(spot('D10061', 20))).toBe(5 * BOSS_ROOM);
    expect(spotRoom(spot('D2075', 20))).toBe(5 * ENDGAME_ROOM);
    expect(spotRoom(spot('D401', 20))).toBe(5);
    // The score bonus stays: endgame x1.85 (赤月 x2.2) from level 38, boss floors x1.5.
    const bonus = spreadBonus(45, '');
    expect(bonus(spot('D2075', 20))).toBeCloseTo(1.85);
    expect(bonus(spot('D10031', 20))).toBeCloseTo(2.2);
    expect(bonus(spot('D515', 20))).toBeCloseTo(1.5);
    expect(bonus(spot('D401', 20))).toBe(1);
  });

  it('skips bad spots (load 1e9) and returns null when nothing qualifies', () => {
    const a = spot('D401', 40);
    expect(pickSpotSpread([a], lv45, here, () => 0, () => 0, () => 1e9, expRate, () => 1)).toBeNull();
    expect(pickSpotSpread([spot('D401', 40, 60)], lv45, here, () => 0, () => 0, () => 0, expRate, () => 1)).toBeNull();
  });
});
