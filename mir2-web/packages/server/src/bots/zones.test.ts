import { describe, expect, it } from 'vitest';
import { createRng } from '@mir2/shared/util/rng';
import { HALF_ORC, HEN, SCARECROW } from '../testing/monsterDefs';
import {
  beginnerCaves, canFight, dungeonDepths, expRate, HIGH_VISIT_GAP, huntSpots, isEndgameRegion,
  BOSS_FLOOR_BONUS, BOSS_FLOORS, isFarRegion, isMazeRoom, isOpenMap, liking, LIKING, likingFrom, mapFlags, nameHash, pickSpot, regionMapsOfTown, spotRoom, spotTaste, type Fighter, type HuntSpot,
  type SpotTaste,
} from './zones';

const lv1: Fighter = { dc: { lo: 3, hi: 6 }, ac: { lo: 2, hi: 2 }, maxHp: 19, speed: 1.5, level: 1 };
const spot = (map: string, x: number, monster = SCARECROW, count = 40): HuntSpot => ({ map, x, y: 100, range: 10, count, monster });
const first = (): number => 0;

/** The score order only: a band of 1% (the real band picks at random among good spots). */
const narrow = (t: SpotTaste): SpotTaste => ({ ...t, band: 0.99 });

describe('hunting spots', () => {
  it('a level-1 warrior fights hens and scarecrows, not half-orcs 14 levels up', () => {
    expect([canFight(lv1, HEN), canFight(lv1, SCARECROW), canFight(lv1, HALF_ORC)]).toEqual([true, true, false]);
  });

  it('huntSpots leaves out unknown monsters and maps the client does not have', () => {
    const gen = (map: string, monName: string) => ({ line: 1, map, x: 1, y: 1, monName, range: 5, count: 3, zenMs: 1, missionRate: 0 });
    const spots = huntSpots([gen('0', HEN.name), gen('0', '无名'), gen('X', HEN.name)], new Map([[HEN.name, HEN]]), (m) => m === '0');
    expect(spots.map((s) => s.map)).toEqual(['0']);
  });

  it('prefers the near spot to the same one far away or on another map', () => {
    const near = spot('0', 110);
    const far = spot('0', 900);
    const other = spot('1', 110);
    const here = { map: '0', x: 100, y: 100 };
    expect(pickSpot([far, other, near], lv1, here, (m) => (m === '1' ? 1 : undefined), first)).toBe(near);
    expect(pickSpot([far, near], lv1, here, () => undefined, first, (s) => (s === near ? 200 : 0))).toBe(far);
    expect(pickSpot([spot('1', 1)], lv1, here, () => undefined, first)).toBeNull();
  });

  it('walks 5 gates to a spot with twice the exp rather than stay on a poor spot here', () => {
    const here = spot('0', 110);
    const better = spot('D501', 110);
    const rate = (_f: Fighter, m: HuntSpot['monster']): number => (m === better.monster ? 2 : 1) * expRate(lv1, SCARECROW);
    better.monster = { ...SCARECROW };
    expect(pickSpot([here, better], lv1, { map: '0', x: 100, y: 100 }, (m) => (m === 'D501' ? 5 : undefined), first, () => 0, rate)).toBe(better);
  });

  it('a level-5 bot roams its home map: never the same spot twice in a row, never another map', () => {
    const spots = [spot('0', 110), spot('0', 500), spot('0', 700), spot('1', 110)];
    const here = { map: '0', x: 100, y: 100 };
    const hops = (m: string): number | undefined => (m === '1' ? 1 : undefined);
    const seen = new Set<HuntSpot>();
    let cur: HuntSpot | null = null;
    const rng = createRng(1);
    for (let i = 0; i < 12; i++) {
      const next: HuntSpot = pickSpot(spots, lv1, here, hops, (n) => rng.random(n), () => 0, expRate, spotTaste(5, '0', cur, new Set()))!;
      expect(next).not.toBe(cur);
      expect(next.map).toBe('0');
      seen.add(next);
      cur = next;
    }
    expect(seen.size).toBe(3);
  });

  it('a level-12 bot likes a beginner cave 2 gates away over the same monster outside', () => {
    const field = spot('0', 110);
    const cave = spot('D001', 110);
    const caves = beginnerCaves([field, cave, spot('D5', 1, { ...HALF_ORC, level: 40 })]);
    expect([...caves]).toEqual(['D001']);
    const hops = (m: string): number | undefined => (m === 'D001' ? 2 : undefined);
    const here = { map: '0', x: 100, y: 100 };
    expect(pickSpot([field, cave], lv1, here, hops, first, () => 0, expRate, spotTaste(12, '0', null, caves))).toBe(cave);
    expect(pickSpot([field, cave], lv1, here, hops, first, () => 0, expRate, spotTaste(30, '0', null, caves))).toBe(field);
  });

  it('each bot likes spots a little differently (fixed per name), so bots do not all pick the same spot', () => {
    const spots = Array.from({ length: 6 }, (_, i) => spot('0', 110 + i * 50));
    const here = { map: '0', x: 100, y: 100 };
    const picks = new Set<HuntSpot>();
    for (let i = 0; i < 30; i++) {
      const name = `机器人${i}`;
      const s = pickSpot(spots, lv1, here, () => undefined, first, () => 0, expRate, narrow(spotTaste(30, '0', null, new Set(), name)));
      expect(s).toBe(pickSpot(spots, lv1, here, () => undefined, first, () => 0, expRate, narrow(spotTaste(30, '0', null, new Set(), name))));
      picks.add(s!);
    }
    expect(picks.size).toBeGreaterThan(3);
    for (const s of spots) expect(Math.abs(liking('张三', s) - 1)).toBeLessThanOrEqual(LIKING);
  });

  it('a crowded spot loses to an empty one even when the crowd is well below the monster count', () => {
    const busy = spot('0', 110);
    const empty = spot('0', 130);
    const here = { map: '0', x: 100, y: 100 };
    // 40 monsters, 8 hunters: half the score, so the empty spot 20 cells farther wins.
    expect(pickSpot([busy, empty], lv1, here, () => undefined, first, (s) => (s === busy ? 8 : 0))).toBe(empty);
  });

  it('prefers farther regions and deeper dungeon floors for level-appropriate higher-level bots', () => {
    expect(isFarRegion('4')).toBe(true);
    expect(isFarRegion('5')).toBe(true);
    expect(isFarRegion('6')).toBe(true);
    expect(isFarRegion('D2013')).toBe(true);
    expect(isFarRegion('D2079')).toBe(true);
    expect(isFarRegion('H007')).toBe(true);
    expect(isFarRegion('0')).toBe(false);
    expect(isFarRegion('D001')).toBe(false);

    const gates = [
      { srcMap: '3', sx: 1, sy: 1, dstMap: 'D501', dx: 1, dy: 1 },
      { srcMap: 'D501', sx: 1, sy: 1, dstMap: 'D502', dx: 1, dy: 1 },
      { srcMap: 'D502', sx: 1, sy: 1, dstMap: 'D503', dx: 1, dy: 1 },
      { srcMap: 'D503', sx: 1, sy: 1, dstMap: 'D504', dx: 1, dy: 1 },
    ];
    const teleports = [
      { srcMap: '0', sx: 1, sy: 1, dstMap: 'D504', dx: 1, dy: 1, npcTeleport: true as const },
      { srcMap: '3', sx: 1, sy: 1, dstMap: 'H001', dx: 1, dy: 1, npcTeleport: true as const },
      { srcMap: 'H001', sx: 1, sy: 1, dstMap: 'H002', dx: 1, dy: 1, npcTeleport: true as const },
    ];
    const depths = dungeonDepths(gates, teleports);
    // City-to-D504 veteran shortcut must not flatten D504's true dungeon floor depth (4).
    expect(depths.get('D501')).toBe(1);
    expect(depths.get('D504')).toBe(4);
    expect(depths.get('H001')).toBe(1);
    expect(depths.get('H002')).toBe(2);

    const lv35: Fighter = { dc: { lo: 25, hi: 40 }, ac: { lo: 15, hi: 25 }, maxHp: 500, speed: 1.5, level: 35 };
    const mon = { ...SCARECROW, level: 30, hp: 200, exp: 500, dc: 10, dcMax: 15, ac: 5, mac: 5 };
    const floor1 = spot('D501', 100, mon);
    const floor4 = spot('D504', 100, mon);
    const farDeep = spot('D2013', 100, mon);
    const here = { map: '3', x: 330, y: 330 };
    const hops = (m: string) => ({ D501: 1, D504: 2, D2013: 4 }[m]);
    const depth = (m: string) => ({ D501: 1, D504: 4, D2012: 5, D2013: 5 }[m] ?? 0);
    // Deep floor beats shallow floor for identical monsters
    expect(pickSpot([floor1, floor4], lv35, here, hops, first, () => 0, expRate, narrow(spotTaste(35, '3', null, new Set(), '', depth)))).toBe(floor4);
    // Far region deep floor beats near dungeon floor
    expect(pickSpot([floor1, farDeep], lv35, here, hops, first, () => 0, expRate, narrow(spotTaste(35, '3', null, new Set(), '', depth)))).toBe(farDeep);
    // Still level-gated: a level-60 monster is rejected by canFight
    const tooStrong = spot('66', 100, { ...mon, level: 60, exp: 5000 });
    // A capped bonus: far x1.45 times depth x1.6 counts as x1.5 at most (D2012: no boss); a boss floor (D2013 封魔殿)
    // gets BOSS_FLOOR_BONUS on top of the cap.
    expect(spotTaste(35, '3', null, new Set(), '', depth).bonus(spot('D2012', 100, mon))).toBe(1.5);
    expect(spotTaste(35, '3', null, new Set(), '', depth).bonus(farDeep)).toBeCloseTo(1.5 * BOSS_FLOOR_BONUS, 5);
    // 25% of picks go to a lower dungeon (monster 10+ levels below): any one, the exp does not count.
    const low = spot('D401', 100, { ...mon, level: 20, exp: 50 });
    const lowTaste = spotTaste(35, '3', null, new Set(), '', depth, () => 0);
    expect(pickSpot([floor4, low], lv35, here, (m) => (m === 'D401' ? 1 : hops(m)), first, () => 0, expRate, lowTaste)).toBe(low);
    // 10% of picks (rolls 25..34) venture into a higher-level dungeon (brave: true).
    const highTaste = spotTaste(35, '3', null, new Set(), '', depth, () => 25);
    expect(highTaste.brave).toBe(true);
    const higherMon = { ...mon, level: 48, hp: 300, exp: 1200, dc: 14, dcMax: 18 };
    const higherSpot = spot('D2075', 100, higherMon);
    const braveLv35: Fighter = { ...lv35, levelGap: HIGH_VISIT_GAP };
    expect(pickSpot([floor1, higherSpot], braveLv35, here, () => 2, first, () => 0, expRate, highTaste)).toBe(higherSpot);
    expect(spotTaste(35, '3', null, new Set(), '', depth, () => 35).only).toBeNull();
    expect(spotTaste(35, '3', null, new Set(), '', depth, () => 99).only).toBeNull();
    expect(pickSpot([floor1, tooStrong], lv35, here, () => 1, first, () => 0, expRate, spotTaste(35, '3', null, new Set(), '', depth))).toBe(floor1);
  });

  it('excludes maze rooms from low-dungeon visits and balances picks evenly across maps regardless of spot count', () => {
    expect(isMazeRoom('D71601')).toBe(true);
    expect(isMazeRoom('D71625')).toBe(true);
    expect(isMazeRoom('D5069')).toBe(true);
    expect(isMazeRoom('D715')).toBe(false);
    expect(isMazeRoom('D717')).toBe(false);

    const lv35: Fighter = { dc: { lo: 25, hi: 40 }, ac: { lo: 15, hi: 25 }, maxHp: 500, speed: 1.5, level: 35 };
    const mon = { ...SCARECROW, level: 20, hp: 100, exp: 100, dc: 5, dcMax: 8, ac: 2, mac: 2 };
    const mazeSpot = spot('D71605', 50, mon);
    const floorSpot = spot('D012', 50, mon);
    const lowTaste = spotTaste(35, '3', null, new Set(), '', undefined, () => 0);
    expect(pickSpot([mazeSpot, floorSpot], lv35, { map: '3', x: 100, y: 100 }, () => 2, first, () => 0, expRate, lowTaste)).toBe(floorSpot);

    // Map A has 20 identical spots and Map B has 1 identical spot: map-first selection picks Map B ~50% of the time.
    const spots = [...Array.from({ length: 20 }, (_, i) => spot('D601', 100 + i * 5, mon)), spot('D602', 100, mon)];
    const rng = createRng(42);
    let bCount = 0;
    const flatTaste: SpotTaste = { only: null, walkScale: 0, band: 0.9, bonus: () => 1 };
    for (let i = 0; i < 100; i++) {
      if (pickSpot(spots, lv35, { map: '3', x: 100, y: 100 }, () => 1, (n) => rng.random(n), () => 0, expRate, flatTaste)?.map === 'D602') {
        bCount++;
      }
    }
    expect(bCount).toBeGreaterThan(30);
  });

  it('favors the current town region ~80% of the time after shopping, while falling back if local dungeons are outleveled', () => {
    const isMengzhong = regionMapsOfTown('3')!;
    expect(isMengzhong('D504')).toBe(true);
    expect(isMengzhong('D601')).toBe(true);
    expect(isMengzhong('D715')).toBe(true);
    expect(isMengzhong('H005')).toBe(true);
    expect(isMengzhong('D2075')).toBe(false);
    expect(isMengzhong('D10011')).toBe(false);

    const lv35: Fighter = { dc: { lo: 25, hi: 40 }, ac: { lo: 15, hi: 25 }, maxHp: 500, speed: 1.5, level: 35 };
    const mon30 = { ...SCARECROW, level: 30, hp: 200, exp: 500, dc: 10, dcMax: 15, ac: 5, mac: 5 };
    const localMz = spot('D504', 100, mon30);
    const farCangyue = spot('D2071', 100, mon30);
    const rng = createRng(99);
    let mzPicks = 0;
    for (let i = 0; i < 200; i++) {
      const taste = spotTaste(35, '3', null, new Set(), '', undefined, (n) => rng.random(n), '3');
      const s = pickSpot([localMz, farCangyue], lv35, { map: '3', x: 330, y: 330 }, () => 1, (n) => rng.random(n), () => 0, expRate, taste);
      if (s === localMz) mzPicks++;
    }
    // 80% local preference + 20% global split -> ~85-95% in 盟重 dungeons, yet still visits 苍月 sometimes.
    expect(mzPicks).toBeGreaterThan(145);
    expect(mzPicks).toBeLessThan(195);

    // Outleveled town fallback: a Lv 48 bot in 比奇 ('0') with only Lv 15 骷髅 locally vs Lv 45 牛魔 elsewhere does not stay in 骷髅洞.
    const lv48: Fighter = { dc: { lo: 40, hi: 65 }, ac: { lo: 25, hi: 35 }, maxHp: 750, speed: 1.5, level: 48 };
    const weak = spot('D001', 100, { ...mon30, level: 15, hp: 80, exp: 40 });
    const strong = spot('D2075', 100, { ...mon30, level: 45, hp: 350, exp: 1600 });
    // Roll 50 -> triggers local prefer (< 80) and normal band (>= 35), yet bestLocal << bestGlobal * 0.55 so strong wins.
    const rolls = [50, 50];
    let ri = 0;
    const taste = spotTaste(48, '0', null, new Set(), '', undefined, () => rolls[ri++ % rolls.length], '0');
    expect(pickSpot([weak, strong], lv48, { map: '0', x: 333, y: 268 }, () => 2, first, () => 0, expRate, taste)).toBe(strong);
  });

  it('gives Lv 38+ bots an endgame incentive for 赤月, 牛魔, 封魔, 祖玛深层, and 魔龙', () => {
    expect(isEndgameRegion('D10011')).toBe(true);
    expect(isEndgameRegion('D2075')).toBe(true);
    expect(isEndgameRegion('D2013')).toBe(true);
    expect(isEndgameRegion('D504')).toBe(true);
    expect(isEndgameRegion('61')).toBe(true);
    expect(isEndgameRegion('D003')).toBe(false);
    expect(isEndgameRegion('D715')).toBe(false);

    const lv42: Fighter = { dc: { lo: 28, hi: 48 }, ac: { lo: 16, hi: 30 }, maxHp: 650, speed: 1, level: 42, levelGap: 15 };
    const pig = { ...SCARECROW, level: 35, hp: 280, exp: 580, dc: 12, dcMax: 16, ac: 5, mac: 5 };
    const spider = { ...SCARECROW, level: 40, hp: 300, exp: 520, dc: 14, dcMax: 18, ac: 6, mac: 6 };
    const shimu = spot('D715', 100, pig);
    const chiyue = spot('D10011', 100, spider);
    // Despite slightly lower raw exp, Lv 42 endgame bonus makes 赤月 beat 石墓五层.
    const taste = narrow(spotTaste(42, '3', null, new Set()));
    expect(pickSpot([shimu, chiyue], lv42, { map: '3', x: 330, y: 330 }, () => 2, first, () => 0, expRate, taste)).toBe(chiyue);
  });
});

describe('pickSpot speed-ups (same results)', () => {
  it('likingFrom(nameHash(name)) equals the old hash of the string name|map|x|y', () => {
    const old = (name: string, s: HuntSpot): number => {
      let h = 2166136261;
      const key = `${name}|${s.map}|${s.x}|${s.y}`;
      for (let i = 0; i < key.length; i++) h = Math.imul(h ^ key.charCodeAt(i), 16777619);
      return 1 - LIKING + ((h >>> 0) % 1001) / 1000 * 2 * LIKING;
    };
    for (const name of ['景石伟', '包逸', 'Bot7', '']) {
      for (const s of [spot('0', 110), spot('D2013', 50), spot('H006', 7)]) {
        expect(likingFrom(nameHash(name), s)).toBe(old(name, s));
        expect(liking(name, s)).toBe(old(name, s));
      }
    }
  });

  it('mapFlags agrees with the region functions', () => {
    for (const m of ['0', '3', '11', 'D2001', 'D2013', 'D10011', 'D1004', 'H001', 'H010', 'D71601', 'D5061', 'D002', 'B346']) {
      const f = mapFlags(m);
      expect([f.endgame, f.far, f.maze, f.huanjing, f.chiyue]).toEqual([
        isEndgameRegion(m), isFarRegion(m), isMazeRoom(m), /^H0\d\d$/i.test(m), /^D100\d+$/i.test(m),
      ]);
    }
  });
});

describe('boss floors (user, 2026-11-27)', () => {
  it('lists the boss floors: 魔龙血域, 石墓七层, 赤月魔穴, 恶魔祭坛, 祖玛 7 层, 沃玛 3 层, 骨魔 5 层, 牛魔 7 层, 封魔殿 and 幻境 5-10', () => {
    expect([...BOSS_FLOORS].sort()).toEqual([
      '66', 'D024', 'D717', 'D10061', 'D10062', 'D2013', 'D2067', 'D2079', 'D5071', 'D5072', 'D5073', 'D5074', 'D515',
      'H005', 'H006', 'H007', 'H008', 'H009', 'H010',
    ].sort());
    expect([mapFlags('66').boss, mapFlags('D717').boss, mapFlags('D2067').boss, mapFlags('D024').boss, mapFlags('D023').boss, mapFlags('H004').boss, mapFlags('H009').boss]).toEqual([true, true, true, true, false, false, true]);
  });

  it('a boss floor scores BOSS_FLOOR_BONUS times a plain floor, in the cave band and above it', () => {
    for (const level of [20, 30, 45]) {
      const t = spotTaste(level, '0', null, new Set());
      const bossSpot = spot('D024', 100);
      const plainSpot = spot('D023', 100);
      expect(t.bonus(bossSpot) / t.bonus(plainSpot)).toBeCloseTo(BOSS_FLOOR_BONUS, 5);
    }
  });

  it('pickSpot prefers the boss floor when the monsters are the same', () => {
    const spots = [spot('D023', 100), spot('D024', 100)];
    const hops = (): number => 2;
    const lv30: Fighter = { dc: { lo: 20, hi: 30 }, ac: { lo: 10, hi: 15 }, maxHp: 400, speed: 1.5, level: 30 };
    const got = pickSpot(spots, lv30, { map: '0', x: 0, y: 0 }, hops, first, () => 0, expRate, narrow(spotTaste(30, '0', null, new Set())));
    expect(got?.map).toBe('D024');
  });

  it('huntSpots includes race-101 statues, large mini-boss packs (H005 尸王 x80), and boss-only rooms (D515)', () => {
    const statue = { ...SCARECROW, name: '魔龙刀兵', race: 101, level: 54, exp: 4400 };
    const zumaBoss = { ...SCARECROW, name: '祖玛教主', race: 102, level: 60, exp: 12000 };
    const womaBoss = { ...SCARECROW, name: '沃玛教主', race: 81, level: 50, exp: 5000 };
    const shiwang = { ...SCARECROW, name: '尸王', race: 81, level: 40, exp: 800 };
    const guard = { ...SCARECROW, name: '大刀卫士', race: 12, level: 99, exp: 10 };
    const monsters = new Map([
      [statue.name, statue], [zumaBoss.name, zumaBoss], [womaBoss.name, womaBoss], [shiwang.name, shiwang], [guard.name, guard], [SCARECROW.name, SCARECROW],
    ]);
    const gen = (map: string, monName: string, count: number) => ({ line: 1, map, x: 19, y: 24, monName, range: 0, count, zenMs: 60_000, missionRate: 0 });
    const spots = huntSpots([
      gen('66', '魔龙刀兵', 170),
      gen('H005', '尸王', 80),
      gen('D515', '祖玛教主', 1),
      gen('D024', '沃玛教主', 1),
      gen('D024', SCARECROW.name, 20),
      gen('0', '大刀卫士', 5),
    ], monsters, () => true);
    expect(spots.map((s) => `${s.map}:${s.monster.name}`)).toEqual(['66:魔龙刀兵', 'H005:尸王', 'D024:稻草人', 'D515:祖玛教主']);
    expect(spotRoom(spots.find((s) => s.map === 'D515')!)).toBeGreaterThanOrEqual(16);
    expect(spotRoom(spots.find((s) => s.map === 'H005')!)).toBe((80 / 4) * 3);
  });

  it('isOpenMap distinguishes towns/indoor rooms from numeric 魔龙 dungeon floors (61-66, 611-632)', () => {
    for (const m of ['0', '3', '5', '6', '11', '12', '0161', '1004']) expect(isOpenMap(m)).toBe(true);
    for (const m of ['61', '62', '63', '64', '65', '66', '611', '622', '631', '632', 'D504', 'H009']) expect(isOpenMap(m)).toBe(false);
  });
});

