import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { CM_WALK } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { MAX_QUEUED_ACTIONS } from '../config';
import { Player } from './player';
import { World } from './world';

describe('Player.enqueue', () => {
  it('drops actions once the queue holds MAX_QUEUED_ACTIONS', () => {
    const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1) });
    const p = w.enter({ name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, { map: '', x: 0, y: 0, dir: 0 }, () => {});
    for (let i = 0; i < MAX_QUEUED_ACTIONS + 10; i++) p.enqueue(CM_WALK, 1, 1, 0, 0);
    expect(p.queue.length).toBe(MAX_QUEUED_ACTIONS);
  });
});

describe('Player stats (RecalcLevelAbilitys, ObjBase.pas:1874-1936)', () => {
  const env = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1) }).envir('0');

  it('a new level-1 warrior has full HP/MP 19/15, DC 1-1, accuracy 5, agility 15', () => {
    const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, env, 5, 5, 0, () => {});
    expect([p.hp, p.maxHp, p.mp, p.maxMp, p.dc, p.hitPoint, p.speedPoint, p.maxWeight]).toEqual([19, 19, 15, 15, { lo: 1, hi: 1 }, 5, 15, 50]);
    expect([p.exp, p.gold, p.bag]).toEqual([0, 0, []]);
  });

  it('keeps saved HP/MP (clamped) and the bag; a taoist has agility 18', () => {
    const bag = [{ makeIndex: 3, index: 6, dura: 100, duraMax: 4000 }];
    const p = new Player(2, { name: 'Tao', account: 'a', job: 2, sex: 0, hair: 3, level: 10, hp: 30, mp: 999, gold: 5, exp: 7, bag }, env, 5, 5, 0, () => {});
    expect([p.hp, p.maxHp, p.mp, p.maxMp, p.speedPoint, p.gold, p.exp, p.bag]).toEqual([30, 56, 41, 41, 18, 5, 7, bag]);
  });
});
