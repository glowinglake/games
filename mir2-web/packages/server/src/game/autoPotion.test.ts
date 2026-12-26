// 自动喝药 (autoPotion.ts, not Delphi): the server drinks below the two lines the client set.
import { describe, expect, it } from 'vitest';
import { parseMapInfo, parseUnbindList } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_ADDITEM, SM_DELITEMS, SM_MENU_OK } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, STD_POTION_HP, STD_POTION_MP, STD_SUN_POTION, stdRow } from '../testing/monsterDefs';
import { autoPotionRun } from './autoPotion';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Player, type CharacterState } from './player';

const BUNDLE = stdRow({ index: 201, name: '金创药(小)包', stdMode: 31, shape: 102, aniCount: 0, weight: 6, price: 250 });
const data = Object.assign(makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS, BUNDLE], exp: TEST_EXP }), {
  mapInfo: parseMapInfo('[0137 竞技之地 0] NODRUG\n'),
  unbind: parseUnbindList(`102 ${STD_POTION_HP.name}\n`),
});
const item = (makeIndex: number, std: { index: number; duraMax: number }) => ({ makeIndex, index: std.index, dura: std.duraMax, duraMax: std.duraMax });

function setup(ch: Partial<CharacterState>, lines: { hp: number; mp: number }, mapName = '0') {
  const envir = new Envir<Creature>(mapName, walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1, ...ch }, envir, 5, 5, 0, (m) => sent.push(m), 0,
    (i) => data.stdByIndex.get(i));
  envir.add(p);
  p.autoPotion = lines;
  const ctx = fakeContext(createRng(1), data);
  const run = (now: number) => autoPotionRun(ctx, p, now);
  const gone = (): string[] => sent.filter((m) => m.ident === SM_DELITEMS).map((m) => decodeString(m.body));
  return { p, sent, run, gone };
}

const bagIds = (p: Player): number[] => p.bag.map((u) => u.makeIndex);

describe('autoPotionRun', () => {
  it('drinks an HP potion below the line, not again while its healing is still to come', () => {
    const { p, run, gone } = setup({ hp: 8, bag: [item(1, STD_POTION_HP), item(2, STD_POTION_HP), item(3, STD_POTION_MP)] }, { hp: 60, mp: 0 });
    p.maxHp = 40;
    run(0);
    // One of the two equal HP potions is gone, and the client is told which.
    expect([p.incHealth, bagIds(p)]).toEqual([30, [1, 3]]);
    expect(gone()).toEqual([`${STD_POTION_HP.name}/2/`]);
    run(1000); // 8 + 30 is over the line of 24
    expect(bagIds(p)).toEqual([1, 3]);
  });

  it('does nothing above the line, when off, when dead, and on a no-drug map', () => {
    const bag = () => [item(1, STD_POTION_HP), item(2, STD_POTION_MP)];
    const full = setup({ bag: bag() }, { hp: 90, mp: 90 });
    full.run(0);
    const off = setup({ hp: 1, mp: 0, bag: bag() }, { hp: 0, mp: 0 });
    off.run(0);
    const dead = setup({ hp: 1, bag: bag() }, { hp: 90, mp: 90 });
    dead.p.death = true;
    dead.run(0);
    const arena = setup({ hp: 1, bag: bag() }, { hp: 90, mp: 90 }, '0137');
    arena.run(0);
    for (const t of [full, off, dead, arena]) expect(bagIds(t.p)).toEqual([1, 2]);
    expect(arena.sent.filter((m) => m.ident === SM_MENU_OK)).toEqual([]);
  });

  it('drinks MP below its line, one dose each half second, HP first', () => {
    const { p, run } = setup({ hp: 8, mp: 0, bag: [item(1, STD_POTION_HP), item(2, STD_POTION_MP)] }, { hp: 60, mp: 60 });
    p.maxHp = 40;
    p.maxMp = 40;
    run(0);
    run(100); // too soon
    expect(bagIds(p)).toEqual([2]);
    run(600);
    expect(bagIds(p)).toEqual([]);
    expect(p.incSpell).toBeGreaterThan(0);
  });

  it('takes a sun potion first when HP is below half the line, otherwise keeps it', () => {
    const bag = () => [item(1, STD_POTION_HP), item(2, STD_SUN_POTION)];
    const low = setup({ hp: 5, bag: bag() }, { hp: 60, mp: 0 });
    low.p.maxHp = 40;
    low.run(0);
    expect(bagIds(low.p)).toEqual([1]);
    const mild = setup({ hp: 20, bag: bag() }, { hp: 60, mp: 0 });
    mild.p.maxHp = 40;
    mild.run(0);
    expect(bagIds(mild.p)).toEqual([2]);
  });

  it('opens a bundle when there is no loose potion, then drinks from it', () => {
    const { p, sent, run, gone } = setup({ hp: 8, bag: [item(1, BUNDLE)] }, { hp: 60, mp: 0 });
    p.maxHp = 40;
    run(0);
    expect(p.bag).toHaveLength(6);
    expect(sent.filter((m) => m.ident === SM_ADDITEM)).toHaveLength(6);
    expect(gone()).toEqual([`${BUNDLE.name}/1/`]);
    run(600);
    expect(p.bag).toHaveLength(5);
    expect(p.incHealth).toBeGreaterThan(0);
  });
});
