// 吸血手镯 (not Delphi): a worn bracelet that heals the player by 100 % of the HP a melee hit takes.
import { describe, expect, it } from 'vitest';
import { U_ARMRINGL } from '@mir2/shared/game/items';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { CM_HIT, SM_HEALTHSPELLCHANGED } from '@mir2/shared/protocol/idents';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { createRng } from '@mir2/shared/util/rng';
import { EXTRA_STD_ITEMS, VAMPIRE_BRACELET } from '../data/customItems';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { SCARECROW, STD_SWORD } from '../testing/monsterDefs';
import { lifesteal } from './attack';
import type { CharacterState } from './player';
import { World } from './world';

const BRACELET = EXTRA_STD_ITEMS.find((i) => i.name === VAMPIRE_BRACELET)!;
const item = (index: number, makeIndex: number) => ({ makeIndex, index, dura: 7000, duraMax: 7000, desc: [] }) as never;

function setup(wear: boolean) {
  const data = makeGameData({ monsters: [SCARECROW], stdItems: [STD_SWORD, BRACELET], exp: TEST_EXP });
  const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(5), data });
  const useItems = new Array(13).fill(null);
  if (wear) useItems[U_ARMRINGL] = item(BRACELET.index, 1);
  const ch: CharacterState = { name: 'Vamp', account: 'a', job: 0, sex: 0, hair: 1, level: 30, useItems };
  const sent: GameMessage[] = [];
  const p = w.enter(ch, { map: '0', x: 10, y: 10, dir: 2 }, (m) => sent.push(m), 0);
  return { w, p, sent, ctx: w as never };
}

describe('吸血手镯 lifesteal (not Delphi)', () => {
  it('is a level-30 bracelet with the 骑士手镯 art', () => {
    expect(BRACELET).toMatchObject({ index: 10001, stdMode: 26, looks: 209, needLevel: 30, dc: 1, dc2: 2 });
  });

  it('heals by the HP taken, capped at max HP, and tells the client', () => {
    const { p, sent, ctx } = setup(true);
    p.hp = p.maxHp - 10;
    lifesteal(ctx, p, 4);
    expect(p.hp).toBe(p.maxHp - 6);
    expect(sent.at(-1)!.ident).toBe(SM_HEALTHSPELLCHANGED);
    lifesteal(ctx, p, 50);
    expect(p.hp).toBe(p.maxHp);
  });

  it('does nothing without the bracelet, for no damage, or when dead', () => {
    const { p, ctx } = setup(false);
    p.hp = 5;
    lifesteal(ctx, p, 20);
    expect(p.hp).toBe(5);
    const worn = setup(true);
    worn.p.hp = 5;
    lifesteal(worn.ctx, worn.p, 0);
    expect(worn.p.hp).toBe(5);
    worn.p.death = true;
    lifesteal(worn.ctx, worn.p, 20);
    expect(worn.p.hp).toBe(5);
  });

  it('a real melee hit heals the wearer by exactly what the monster lost', () => {
    const { w, p } = setup(true);
    const m = w.spawnTestMonster('稻草人', '0', 11, 10, 0, { hp: 10_000 })!;
    p.hp = 10;
    let now = 100;
    for (let i = 0; i < 40 && m.hp === 10_000; i++) {
      p.enqueue(CM_HIT, p.x, p.y, 2, now);
      for (let t = 0; t < 100; t++) w.tick((now += 10));
    }
    const taken = 10_000 - m.hp;
    expect(taken).toBeGreaterThan(0);
    expect(p.hp).toBe(Math.min(p.maxHp, 10 + taken));
  });
});
