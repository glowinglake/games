import { describe, expect, it } from 'vitest';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { parseMonGen } from '@mir2/shared/game/spawns';
import { makeGameData, type MonsterDef } from './gameData';
import { spawnPlan } from './spawnPlan';

const mon = (name: string, race: number, raceImg: number): MonsterDef => ({
  name, race, raceImg, appr: 0, level: 1, undead: false, coolEye: 0, exp: 1, hp: 1, mp: 0, ac: 0, mac: 0, dc: 1, dcMax: 1,
  speed: 10, hit: 5, walkSpeed: 1500, walkStep: 1, walkWait: 0, attackSpeed: 2500,
});

describe('spawnPlan', () => {
  it('keeps supported lines of the given maps and lists the skipped ones with a reason', () => {
    const data = makeGameData({
      monsters: [mon('鹿', 52, 11), mon('南蛮兵', 156, 19), mon('未知怪', 81, 250)],
      stdItems: [],
      monGen: parseMonGen('0 1 1 鹿 5 5 4\n0 1 1 南蛮兵 5 5 9\n0 1 1 未知怪 5 1 60\n0 1 1 无名 5 1 1\nD001 1 1 鹿 5 5 4\n'),
      exp: parseExpsIni('Level1=100\n'),
    });
    const p = spawnPlan(data, new Set(['0']));
    expect(p.active.map((a) => a.entry.line)).toEqual([1]);
    expect(p.skipped.map((s) => [s.entry.line, s.reason])).toEqual([
      [2, 'race 156 not ported'],
      [3, 'RaceImg 250 has no client frame table'],
      [4, 'not in the Monster table'],
    ]);
  });
});
