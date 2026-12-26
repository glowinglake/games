// WorldOptions.autoPickup (MIR2_AUTO_PICKUP, not Delphi): a player standing on items picks them up without CM_PICKUP.
import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { STD_SWORD } from '../testing/monsterDefs';
import type { MapItem } from './mapItem';
import type { CharacterState } from './player';
import { World } from './world';

const ann: CharacterState = { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 };

function makeWorld(autoPickup: boolean): World {
  const data = makeGameData({ monsters: [], stdItems: [STD_SWORD], exp: TEST_EXP });
  return new World({
    loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data, autoPickup,
  });
}

let nextId = 1;
function floor(name: string, count = 0): MapItem {
  const id = nextId++;
  return {
    id, name, looks: 0, count, x: 0, y: 0, owner: null, dropper: null, dropTick: 0, addTime: 0,
    item: name === '金币' ? null : { makeIndex: 9000 + id, index: STD_SWORD.index, dura: 4000, duraMax: 4000, desc: [] } as never,
  };
}

function enter(w: World) {
  const sent: GameMessage[] = [];
  const p = w.enter(ann, { map: '0', x: 10, y: 10, dir: 0 }, (m) => sent.push(m), 0);
  return { p, sent };
}

describe('auto pick-up (MIR2_AUTO_PICKUP, not Delphi)', () => {
  it('picks up gold and items on the own cell, one per tick, without a click', () => {
    const w = makeWorld(true);
    const { p } = enter(w);
    p.envir.addItem(floor('金币', 70), 10, 10, 0);
    p.envir.addItem(floor('木剑'), 10, 10, 0);
    w.tick(10);
    w.tick(20);
    expect(p.gold).toBe(70);
    expect(p.bag.map((b) => b.index)).toEqual([STD_SWORD.index]);
    expect(p.envir.itemsAt(10, 10)).toEqual([]);
  });

  it('leaves the items the player dropped', () => {
    const w = makeWorld(true);
    const { p } = enter(w);
    const own = floor('木剑');
    own.dropper = p;
    p.envir.addItem(own, 10, 10, 0);
    for (let t = 10; t <= 50; t += 10) w.tick(t);
    expect(p.bag).toEqual([]);
    expect(p.envir.itemsAt(10, 10)).toEqual([own]);
  });

  it('is off by default (Delphi: only CM_PICKUP picks up)', () => {
    const w = makeWorld(false);
    const { p } = enter(w);
    p.envir.addItem(floor('金币', 70), 10, 10, 0);
    w.tick(10);
    expect(p.gold).toBe(0);
  });

  it('a refused item (someone else\'s) says so once, and is tried again after the player leaves and comes back', () => {
    const w = makeWorld(true);
    const { p, sent } = enter(w);
    const other = { ghost: false };
    const it = floor('木剑');
    it.owner = other;
    p.envir.addItem(it, 10, 10, 0);
    for (let t = 10; t <= 100; t += 10) w.tick(t);
    expect(p.bag).toEqual([]);
    expect(sent.filter((m) => m.ident === SM_SYSMESSAGE)).toHaveLength(1);

    it.owner = null;
    w.tick(110);
    expect(p.bag).toEqual([]); // still the same visit to the cell
    p.envir.relocate(p, 11, 10);
    w.tick(120);
    p.envir.relocate(p, 10, 10);
    w.tick(130);
    expect(p.bag.map((b) => b.index)).toEqual([STD_SWORD.index]);
  });
});
