import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { parseMonGen } from '@mir2/shared/game/spawns';
import { createRng } from '@mir2/shared/util/rng';
import { HEN, SCARECROW } from '../testing/monsterDefs';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Monster } from './monster';
import { Spawner, type Gen } from './spawner';

const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(100, 100))));

function make() {
  const [a, b] = parseMonGen('0 50 50 鸡 5 3 1\n0 20 20 稻草人 5 2 2\n');
  const created: [string, number][] = [];
  let id = 1;
  const s = new Spawner([{ entry: a, def: HEN }, { entry: b, def: SCARECROW }], createRng(3), (g: Gen, x, y, now) => {
    created.push([g.def.name, now]);
    return new Monster(id++, g.def, envir, x, y, 0, now);
  });
  return { s, created };
}

describe('Spawner (UsrEngn.pas:1137-1180, 2006-2051)', () => {
  it('fills one entry per call, round-robin, inside the square', () => {
    const { s, created } = make();
    s.regen(100);
    expect(created).toEqual([['鸡', 100], ['鸡', 100], ['鸡', 100]]);
    for (const m of s.gens[0].certs) {
      expect(Math.abs(m.x - 50)).toBeLessThanOrEqual(5);
      expect(Math.abs(m.y - 50)).toBeLessThanOrEqual(5);
    }
    s.regen(105);
    expect(created).toHaveLength(3);
    s.regen(111);
    expect(created.slice(3)).toEqual([['稻草人', 111], ['稻草人', 111]]);
  });

  it('replaces the dead only after the zen time since the last regen of that entry', () => {
    const { s, created } = make();
    s.regen(100);
    s.regen(111);
    s.gens[0].certs[0].death = true;
    expect(Spawner.alive(s.gens[0])).toBe(2);
    s.regen(122); // hen entry, 22 ms after its regen: zen 60 s not passed
    s.regen(133);
    expect(created).toHaveLength(5);
    s.regen(60_101); // hen again: 60,001 ms > 60,000 -> 1 new hen
    expect(created.slice(5)).toEqual([['鸡', 60_101]]);
    expect(s.gens[0].startTick).toBe(60_101);
  });

  it('refillMap (bot window 刷怪) fills every line of one map at once, without waiting for the zen time', () => {
    const { s, created } = make();
    s.regen(100); // the hen line is filled: 3 hens
    s.gens[0].certs[0].death = true;
    s.gens[0].certs[1].death = true;
    expect(s.floorCounts('0')).toEqual({ alive: 1, wanted: 5, gens: 2 }); // 1 hen of 3 and no scarecrow yet of 2
    expect(s.refillMap('0', 200)).toBe(4); // 2 hens and 2 scarecrows
    expect(created.slice(3)).toEqual([['鸡', 200], ['鸡', 200], ['稻草人', 200], ['稻草人', 200]]);
    expect(s.floorCounts('0')).toEqual({ alive: 5, wanted: 5, gens: 2 });
    expect(s.refillMap('0', 300)).toBe(0); // full: nothing to make
    expect(s.refillMap('D001', 300)).toBe(0); // another map: no lines
    expect(s.gens[0].startTick).toBe(300); // the zen time starts again
  });

  it('frees ghosts 5 minutes after MakeGhost', () => {
    const { s } = make();
    s.regen(100);
    const m = s.gens[0].certs[0];
    m.ghost = true;
    m.ghostTick = 1000;
    s.prune(301_000);
    expect(s.gens[0].certs).toContain(m);
    s.prune(301_001);
    expect(s.gens[0].certs).not.toContain(m);
  });
});
