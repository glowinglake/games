// A bot's AI state is saved with each periodic character save, so a server that stops without the shutdown save (a
// kill, a crash) restarts the bots with their mode and spot.
import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { World } from '../game/world';
import { BotManager } from './botManager';

describe('BotManager.saveState', () => {
  it('writes an online bot state (mode, spot) and skips a dead bot and an unknown name', () => {
    const data = makeGameData({ monsters: [], stdItems: [], exp: TEST_EXP });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(3), data, db,
      spawnMaps: [], safeZones: [{ map: '0', x: 30, y: 30 }], save: (name, s) => db.saveCharacter(name, s),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 2, wallClock: () => 0 });
    for (let now = 0; now < 300; now += 10) {
      bots.tick(now);
      world.tick(now);
    }
    const [a, b] = [...world.players].filter((p) => p.bot);
    expect(db.getBotState(a.name)).toBeUndefined();
    bots.saveState(a.name);
    expect(JSON.parse(db.getBotState(a.name)!).mode).toBe(bots.brainOf(a)!.mode);
    b.death = true;
    bots.saveState(b.name);
    expect(db.getBotState(b.name)).toBeUndefined();
    bots.saveState('nobody');
  });

  it('persists spotAgeMs across restart and staggers legacy snapshots without spotAgeMs', () => {
    const hen = {
      name: '鸡', race: 50, raceImg: 19, appr: 0, level: 1, undead: false, coolEye: 0, exp: 5,
      hp: 15, mp: 0, ac: 0, mac: 0, dc: 1, dcMax: 2, speed: 5, hit: 5, walkSpeed: 1000, walkStep: 1, walkWait: 0, attackSpeed: 1000,
    };
    const data = makeGameData({
      monsters: [hen],
      monGen: [{ line: 1, map: '0', x: 30, y: 30, monName: '鸡', range: 10, count: 20, zenMs: 60_000, missionRate: 0 }],
      stdItems: [],
      exp: TEST_EXP,
    });
    const db = new Database(':memory:');
    const mk = (seed: number) => {
      const world = new World({
        loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(seed), data, db,
        spawnMaps: [], safeZones: [{ map: '0', x: 30, y: 30 }], save: (name, s) => db.saveCharacter(name, s),
      });
      const bots = new BotManager({ world, db, speed: 1, defaultTarget: 2, wallClock: () => 0 });
      return { world, bots };
    };

    const run1 = mk(7);
    for (let now = 0; now < 60_000; now += 100) {
      run1.bots.tick(now);
      run1.world.tick(now);
    }
    const [a, b] = [...run1.world.players].filter((p) => p.bot);
    run1.bots.shutdown();

    const savedA = JSON.parse(db.getBotState(a.name)!);
    expect(savedA.spot).toBe('0:30:30:鸡');
    expect(savedA.spotAgeMs).toBeGreaterThanOrEqual(50_000);

    // Strip spotAgeMs on bot B to simulate a legacy snapshot: restore must stagger its age rather than resetting to 0.
    const legacyB = JSON.parse(db.getBotState(b.name)!);
    delete legacyB.spotAgeMs;
    db.setBotState(b.name, JSON.stringify(legacyB));

    const run2 = mk(11);
    for (let now = 0; now < 500; now += 50) {
      run2.bots.tick(now);
      run2.world.tick(now);
    }
    const a2 = [...run2.world.players].find((p) => p.name === a.name)!;
    const b2 = [...run2.world.players].find((p) => p.name === b.name)!;
    const snapA2 = run2.bots.brainOf(a2)!.snapshot(500);
    const snapB2 = run2.bots.brainOf(b2)!.snapshot(500);
    expect(snapA2.spotAgeMs).toBeGreaterThanOrEqual(50_000);
    expect(snapB2.spotAgeMs).toBeGreaterThan(1_000);
  });
});
