import { describe, expect, it } from 'vitest';
import { STATE_TRANSPARENT } from '@mir2/shared/game/magic';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { SM_DISAPPEAR, SM_HIT, SM_STRUCK, SM_TURN, SM_WALK } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { fakeContext } from '../testing/fakeContext';
import { HEN, SCARECROW, SKELETON } from '../testing/monsterDefs';
import type { Creature } from './creature';
import { Envir } from './envir';
import type { LifeHost } from './life';
import { Monster, processMonster } from './monster';
import { Player } from './player';

function setup(cells: Record<string, { bkImg: number }> = {}) {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40, cells))));
  const died: Creature[] = [];
  const host: LifeHost = { die: (c) => died.push(c), makeGhost: () => {} };
  const player = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 10, 10, 0, () => {});
  envir.add(player);
  return { envir, host, died, player };
}

describe('Monster.create (UsrEngn.pas:1819-1953)', () => {
  it('rolls timers, search time, direction and CoolEye in Delphi order and copies the Monster row', () => {
    const { envir } = setup();
    // hit 2000, walk 1000, search 3000 + 500, TATMonster search 1500 + 700, dir 5, CoolEye roll 0 (< 0 is false).
    const ctx = fakeContext(scriptedRng([2000, 1000, 500, 700, 5, 0]));
    const m = Monster.create(ctx, 7, SCARECROW, envir, 12, 10, 10_000);
    expect([m.hitTick, m.walkTick, m.searchTime, m.dir, m.coolEye]).toEqual([8000, 9000, 2200, 5, false]);
    expect([m.ai, m.animal, m.level, m.hp, m.maxHp, m.dc, m.ac, m.hitPoint, m.speedPoint, m.undead]).toEqual([
      'aggressive', false, 10, 20, 20, { lo: 1, hi: 2 }, { lo: 0, hi: 0 }, 5, 10, true,
    ]);
    expect(m.feature()).toBe(27 * 65536 + 18);
    expect([m.gold, m.items]).toEqual([0, []]);
  });
});

describe('aggressive monster (TATMonster)', () => {
  it('finds the player, walks next to it and attacks with SM_HIT; damage arrives as SM_STRUCK', () => {
    const { envir, host, player } = setup();
    const ctx = fakeContext(createRng(5));
    const m = Monster.create(ctx, 7, SCARECROW, envir, 14, 10, 0);
    envir.add(m);
    for (let now = 10; now <= 40_000; now += 10) {
      ctx.runDue(now);
      processMonster(ctx, host, m, now);
    }
    expect(m.target).toBe(player);
    expect(Math.max(Math.abs(m.x - 10), Math.abs(m.y - 10))).toBe(1);
    const idents = ctx.refs.filter((r) => r.from === m).map((r) => r.m.ident);
    expect(idents).toContain(SM_WALK);
    expect(idents.filter((i) => i === SM_HIT).length).toBeGreaterThanOrEqual(10);
    const struck = ctx.refs.filter((r) => r.m.ident === SM_STRUCK);
    expect(struck.length).toBeGreaterThan(0);
    expect(struck.every((r) => r.from === player && r.includeSelf)).toBe(true);
    expect(player.hp).toBeLessThan(19);
    expect(player.lastHiter).toBe(m);
  });

  it('ignores hidden players without CoolEye on SearchTarget, while CoolEye monsters still acquire them', () => {
    const { envir, host, player } = setup();
    const ctx = fakeContext(createRng(5));
    const blind = new Monster(7, SCARECROW, envir, 13, 10, 0, 0);
    const watcher = new Monster(8, SCARECROW, envir, 13, 11, 0, 0);
    watcher.coolEye = true;
    envir.add(blind);
    envir.add(watcher);

    // Blind monster first acquires visible player, then Hide clears its target and sets hideMode + STATE_TRANSPARENT.
    blind.searchViewRange();
    blind.searchTarget(0);
    expect(blind.target).toBe(player);
    player.hideMode = true;
    player.statusTimes[STATE_TRANSPARENT] = 10;
    blind.target = null;

    for (let now = 260; now <= 5000; now += 260) {
      processMonster(ctx, host, blind, now);
      processMonster(ctx, host, watcher, now);
    }
    // SearchViewRange still keeps the hidden player in visible (visibleActive stays true),
    // but SearchTarget skips it without CoolEye and acquires it with CoolEye.
    expect([blind.visibleActive, blind.target]).toEqual([true, null]);
    expect(watcher.target).toBe(player);

    // Once Hide wears off, the blind monster acquires the player on its next scan.
    player.hideMode = false;
    player.statusTimes[STATE_TRANSPARENT] = 0;
    for (let now = 5260; now <= 7000; now += 260) processMonster(ctx, host, blind, now);
    expect(blind.target).toBe(player);
  });
});

describe('passive monster (TMonster)', () => {
  it('does not search; a struck hen targets the hitter after its next Run (TAnimalObject.Operate)', () => {
    const { envir, host, player } = setup();
    const ctx = fakeContext(createRng(9));
    const m = Monster.create(ctx, 7, HEN, envir, 11, 10, 0);
    envir.add(m);
    for (let now = 10; now <= 5000; now += 10) processMonster(ctx, host, m, now);
    expect(m.target).toBeNull();
    m.onStruck(ctx, player);
    expect(m.target).toBeNull();
    processMonster(ctx, host, m, 5300);
    expect([m.target, m.lastHiter, m.expHitter]).toEqual([player, player, player]);
  });

  it('Struck delays the next attack by 150 - min(130, level * 4) ms', () => {
    const { envir, player } = setup();
    const m = new Monster(7, HEN, envir, 11, 10, 0, 0);
    m.hitTick = 1000;
    m.struck(fakeContext(scriptedRng([])), player, 2000);
    expect([m.hitTick, m.target, m.struckTick]).toEqual([1142, player, 2000]);
  });
});

describe('GotoTargetXY (ObjBase.pas:2709-2759)', () => {
  it('turns clockwise when Random(3) <> 0 and the greedy cell is blocked', () => {
    const { envir } = setup({ '21,20': { bkImg: 0x8000 } });
    const m = new Monster(7, SCARECROW, envir, 20, 20, 0, 0);
    envir.add(m);
    m.targetX = 25;
    m.targetY = 20;
    const ctx = fakeContext(scriptedRng([1]));
    m.gotoTargetXY(ctx);
    expect([m.x, m.y, m.dir]).toEqual([21, 21, 3]);
  });
});

describe('processMonster scheduling (UsrEngn.pas:1205-1235)', () => {
  it('runs every 250 ms with a player in view, else every third time', () => {
    const { envir, host, player } = setup();
    const ctx = fakeContext(createRng(1));
    const far = new Monster(8, HEN, envir, 30, 30, 0, 0);
    envir.add(far);
    let runs = 0;
    const orig = far.run.bind(far);
    far.run = (...a) => {
      runs++;
      orig(...a);
    };
    for (let now = 260; now <= 260 * 9; now += 260) processMonster(ctx, host, far, now);
    expect(runs).toBe(3);
    envir.relocate(far, 12, 10);
    far.searchTick = Number.NEGATIVE_INFINITY;
    runs = 0;
    for (let now = 3000; now < 3000 + 260 * 3; now += 260) processMonster(ctx, host, far, now);
    expect([runs, far.visible]).toEqual([3, [player]]);
  });
});

describe('followMaster cross-map teleport (ObjMon.pas:488-495)', () => {
  it('moves a summon from old map to master.envir near (master.x, master.y) with SM_DISAPPEAR + SM_TURN', () => {
    const { envir: oldEnvir, host, player } = setup();
    const newEnvir = new Envir<Creature>('0140', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
    const summon = new Monster(9, SKELETON, oldEnvir, 11, 10, 0, 0);
    summon.master = player;
    player.slaves.push(summon);
    oldEnvir.add(summon);

    // Master enters new map
    oldEnvir.remove(player);
    player.envir = newEnvir;
    newEnvir.add(player);
    newEnvir.relocate(player, 15, 15);

    const events: { envir: string; ident: number; x: number; y: number }[] = [];
    const ctx = fakeContext(createRng(1));
    ctx.sendRef = (from, m) => events.push({ envir: from.envir.name, ident: m.ident, x: from.x, y: from.y });

    summon.run(ctx, host, 2000);
    expect(oldEnvir.has(summon)).toBe(false);
    expect(newEnvir.has(summon)).toBe(true);
    expect(summon.envir).toBe(newEnvir);
    expect(Math.abs(summon.x - player.x)).toBeLessThanOrEqual(5);
    expect(Math.abs(summon.y - player.y)).toBeLessThanOrEqual(5);
    expect(events[0]).toMatchObject({ envir: '0', ident: SM_DISAPPEAR });
    expect(events[1]).toMatchObject({ envir: '0140', ident: SM_TURN });
  });
});

describe('resting slaves (@Rest, ObjMon.pas:489 and 506-514)', () => {
  it('a resting summon holds its place: no jump to its master on another map, no walk to him; it follows again after', () => {
    const { envir: oldEnvir, host, player } = setup();
    const newEnvir = new Envir<Creature>('0140', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
    const summon = new Monster(9, SKELETON, oldEnvir, 30, 30, 0, 0);
    summon.master = player;
    player.slaves.push(summon);
    oldEnvir.add(summon);
    player.slaveRelax = true;
    const ctx = fakeContext(createRng(1));
    // Same map, 20 cells away: it does not walk to its master.
    for (let now = 2000; now < 8000; now += 300) summon.run(ctx, host, now);
    expect([summon.envir.name, summon.x, summon.y]).toEqual(['0', 30, 30]);
    // Master on another map: it stays.
    oldEnvir.remove(player);
    player.envir = newEnvir;
    newEnvir.add(player);
    newEnvir.relocate(player, 15, 15);
    for (let now = 9000; now < 13_000; now += 300) summon.run(ctx, host, now);
    expect(summon.envir).toBe(oldEnvir);
    // Attack again (@Rest once more): it jumps to its master.
    player.slaveRelax = false;
    for (let now = 14_000; now < 18_000 && summon.envir !== newEnvir; now += 300) summon.run(ctx, host, now);
    expect(summon.envir).toBe(newEnvir);
  });
});
