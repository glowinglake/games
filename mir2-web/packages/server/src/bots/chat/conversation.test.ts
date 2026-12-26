// Bots hear lines and answer (user request 2026-12-02): a human's question near bots gets an answer in 1-4 s, a
// whisper to a bot gets a whisper back, and a bot's route question gets the real route from the gate data.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../../data/gameData';
import { Database } from '../../db/database';
import { TEST_EXP } from '../../testing/fakeContext';
import { HEN } from '../../testing/monsterDefs';
import { World } from '../../game/world';
import { BotManager } from '../botManager';

function setup() {
  const data = makeGameData({
    monsters: [HEN], stdItems: [], exp: TEST_EXP,
    mapInfo: parseMapInfo('[0 比奇省 0]\n[D1 鸡窝 0]\n0 50,50 -> D1 10,10\nD1 11,11 -> 0 50,51\n'),
  });
  data.monGen.push({ line: 1, map: 'D1', x: 20, y: 20, monName: HEN.name, range: 10, count: 20, zenMs: 60_000, missionRate: 0 });
  const db = new Database(':memory:');
  const world = new World({
    loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(2), data, db,
    spawnMaps: [], safeZones: [{ map: '0', x: 30, y: 30 }], save: (name, s) => db.saveCharacter(name, s),
  });
  const heard: { from: string; text: string; channel: string }[] = [];
  const human = world.enter({ name: 'Hero', account: 'h', job: 0, sex: 0, hair: 1, level: 20 }, { map: '0', x: 30, y: 30, dir: 0 }, () => {}, 0);
  world.chatListeners.push((p, text, channel) => heard.push({ from: p.name, text, channel }));
  const bots = new BotManager({ world, db, speed: 1, defaultTarget: 3, wallClock: () => 0 });
  let now = 0;
  const run = (ms: number): void => {
    for (const end = now + ms; now < end;) {
      now += 20;
      bots.tick(now);
      world.tick(now);
    }
  };
  run(400);
  const all = [...world.players].filter((p) => p.bot);
  for (const [i, b] of all.entries()) world.spaceMove(b, '0', 31 + i, 31, now);
  heard.length = 0;
  return { world, bots, human, heard, run, now: () => now, all };
}

describe('bot conversations', () => {
  it('a human asking for a party near bots gets an answer within a few seconds', () => {
    const { world, human, heard, run, now } = setup();
    world.say(human, '有人组队吗', now());
    run(5000);
    expect(heard.some((h) => h.from !== 'Hero' && h.channel === 'say')).toBe(true);
  });

  it('a human asking the way to a map gets the route by map titles', () => {
    const { world, human, heard, run, now } = setup();
    world.say(human, '鸡窝怎么走', now());
    run(5000);
    const answer = heard.find((h) => h.from !== 'Hero');
    expect(answer?.text).toMatch(/比奇省→鸡窝/);
  });

  it('a whisper to a bot gets a whisper back', () => {
    const { world, human, heard, run, now, all } = setup();
    world.say(human, `/${all[0].name} 你好`, now());
    run(5000);
    expect(heard.some((h) => h.from === all[0].name && h.channel === 'whisper')).toBe(true);
  });
});
