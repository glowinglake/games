// HERO_LUCK (not Delphi, user decision 2026-12-11): 屠夫 has +9 luck on top of the worn items, kept over every
// recalculation; other players and bots do not. Luck 9 makes every damage roll the maximum (attackPower).
import { describe, expect, it } from 'vitest';
import { attackPower } from '@mir2/shared/game/combat';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { SCARECROW, STD_SWORD } from '../testing/monsterDefs';
import { World } from './world';

function enter(name: string, bot = false) {
  const data = makeGameData({ monsters: [SCARECROW], stdItems: [STD_SWORD], exp: TEST_EXP });
  const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(7), data });
  return w.enter({ name, account: 'a', job: 1, sex: 0, hair: 1, level: 36 }, { map: '0', x: 10, y: 10, dir: 2 }, () => {}, 0, bot);
}

describe('hero luck', () => {
  it('屠夫 has luck 9, also after a recalculation; others and bots have 0', () => {
    const p = enter('屠夫');
    expect(p.luck).toBe(9);
    p.recalcAbility();
    expect(p.luck).toBe(9);
    expect(enter('Other').luck).toBe(0);
    expect(enter('屠夫', true).luck).toBe(0);
  });

  it('luck 9 gives the maximum of the damage range on every roll', () => {
    const rng = createRng(3);
    const rolls = new Set(Array.from({ length: 200 }, () => attackPower(rng, { lo: 5, hi: 40 }, 9)));
    expect(rolls).toEqual(new Set([40]));
  });
});
