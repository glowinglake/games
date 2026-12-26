import { describe, expect, it } from 'vitest';
import { CS_HIDE, POISON_DECHEALTH, STATE_TRANSPARENT } from '@mir2/shared/game/magic';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap, type MapCell } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_WALK, SM_ABILITY, SM_ACTION_GOOD, SM_BAGITEMS, SM_CHARSTATUSCHANGED, SM_SENDUSEITEMS, SM_DISAPPEAR, SM_LOGON, SM_MAPDESCRIPTION, SM_NEWMAP, SM_SERVERCONFIG, SM_SENDMYMAGIC, SM_SUBABILITY, SM_TURN, SM_USERNAME, SM_WALK,
} from '@mir2/shared/protocol/idents';
import { decodeString, decodeTurn } from '@mir2/shared/protocol/messages';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { decodeClientConf, SERVER_CONFIG_AUTO_FIRE_SWORD } from '@mir2/shared/protocol/clientConf';
import { createRng } from '@mir2/shared/util/rng';
import { SAVE_INTERVAL_MS } from '../config';
import type { Player } from './player';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { HEN } from '../testing/monsterDefs';
import type { CharacterState } from './player';
import { magHealing, makePoison, openHealth } from './status';
import { REVIVE_HP, World } from './world';

const ann: CharacterState = { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 };
const bob: CharacterState = { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 4, level: 1 };
const NEW = { map: '', x: 0, y: 0, dir: 0 };

function makeWorld(cells: Record<string, Partial<MapCell>> = {}): World {
  return new World({ loadMap: () => parseMap(buildMapBytes(60, 60, cells)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1) });
}

function inbox(): { list: GameMessage[]; send: (m: GameMessage) => void } {
  const list: GameMessage[] = [];
  return { list, send: (m) => list.push(m) };
}

describe('World.enter', () => {
  it('spawns a new character near the home point and sends NEWMAP, LOGON, USERNAME', () => {
    const w = makeWorld();
    const a = inbox();
    const p = w.enter(ann, NEW, a.send);
    expect(p.x).toBeGreaterThanOrEqual(18);
    expect(p.x).toBeLessThanOrEqual(20);
    expect(p.y).toBeGreaterThanOrEqual(18);
    expect(p.y).toBeLessThanOrEqual(20);
    expect(a.list.map((m) => m.ident)).toEqual([SM_NEWMAP, SM_LOGON, SM_USERNAME, SM_ABILITY, SM_SUBABILITY, SM_CHARSTATUSCHANGED, SM_SENDUSEITEMS, SM_BAGITEMS, SM_SENDMYMAGIC, SM_SERVERCONFIG, SM_MAPDESCRIPTION]);
    expect(decodeString(a.list[0].body)).toBe('0');
    expect([a.list[1].recog, a.list[1].param, a.list[1].tag]).toEqual([p.id, p.x, p.y]);
    expect([a.list[2].param, decodeString(a.list[2].body)]).toEqual([255, 'Ann']);
  });

  it('sends SM_MAPDESCRIPTION with the MapInfo title after logon (ObjBase.pas:5625, 16316-16324)', () => {
    const data = makeGameData({ monsters: [], stdItems: [], exp: parseExpsIni('Level1=100\n'), mapInfo: parseMapInfo('[0 比奇省 0]\n') });
    const w = new World({ loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data });
    const a = inbox();
    w.enter(ann, NEW, a.send);
    const desc = a.list.filter((m) => m.ident === SM_MAPDESCRIPTION);
    expect(desc).toHaveLength(1);
    expect([desc[0].recog, decodeString(desc[0].body)]).toEqual([-1, '比奇省']);
  });

  it('sends SM_SERVERCONFIG (TClientConf) after logon: HP bar and HP number off by default (ObjBase.pas:16803-16844)', () => {
    const a = inbox();
    makeWorld().enter(ann, NEW, a.send);
    const msgs = a.list.filter((m) => m.ident === SM_SERVERCONFIG);
    expect(msgs).toHaveLength(1);
    const conf = decodeClientConf(msgs[0].body);
    expect([msgs[0].recog, msgs[0].param, msgs[0].series]).toEqual([0, 5, 0]);
    expect([conf.boShowRedHPLable, conf.boShowHPNumber, conf.wHitTime, conf.wSpellTime]).toEqual([false, false, 520 + 500, 450 + 300]);
  });

  it('not Delphi: SM_SERVERCONFIG Series bit 0 tells the client that auto Flaming Sword is on (MIR2_AUTO_FIRE_SWORD)', () => {
    const a = inbox();
    const w = new World({ loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), autoFireSword: true });
    w.enter(ann, NEW, a.send);
    expect(a.list.find((m) => m.ident === SM_SERVERCONFIG)!.series).toBe(SERVER_CONFIG_AUTO_FIRE_SWORD);
  });

  it('sends the HP bar and HP number switches from the world options (MIR2_SHOW_HP_BAR, MIR2_SHOW_HP_NUMBER)', () => {
    const a = inbox();
    const w = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), showHpBar: true, showHpNumber: true,
    });
    w.enter(ann, NEW, a.send);
    const conf = decodeClientConf(a.list.find((m) => m.ident === SM_SERVERCONFIG)!.body);
    expect([conf.boShowRedHPLable, conf.boShowHPNumber]).toEqual([true, true]);
  });

  it('falls back to the exact home point when the area is blocked (UsrEngn.pas:629-652)', () => {
    const cells: Record<string, Partial<MapCell>> = {};
    for (let x = 0; x < 60; x++) for (let y = 0; y < 60; y++) if (x !== 20 || y !== 20) cells[`${x},${y}`] = { bkImg: 0x8000 };
    const p = makeWorld(cells).enter(ann, NEW, () => {});
    expect([p.x, p.y]).toEqual([20, 20]);
  });

  it('keeps a saved position', () => {
    const p = makeWorld().enter(ann, { map: '0', x: 30, y: 31, dir: 6 }, () => {});
    expect([p.x, p.y, p.dir]).toEqual([30, 31, 6]);
  });

  it('revives a dead character at home with REVIVE_HP and clean status, openHealth, and regen/healing pools', () => {
    const w = makeWorld();
    const p = w.enter({ ...ann, level: 10 }, { map: '0', x: 35, y: 35, dir: 2 }, () => {});
    makePoison(w, p, POISON_DECHEALTH, 30, 4, 0);
    openHealth(w, p);
    p.hideMode = true;
    p.statusTimes[STATE_TRANSPARENT] = 15;
    p.incHealth = 25;
    p.incSpell = 15;
    magHealing(p, 40);

    w.die(p, 500);
    expect([p.incHealth, p.incSpell, p.incHealing]).toEqual([0, 0, 0]);
    const saved = w.leave(p);
    expect([saved.hp, saved.incHealth, saved.incSpell]).toEqual([0, 0, 0]);

    // Even if a stale DB row had non-zero incHealth/incSpell alongside hp: 0, revival clears them and starts clean.
    const revived = w.enter(
      { ...ann, level: saved.level, hp: 0, mp: saved.mp, incHealth: 30, incSpell: 20 },
      { map: saved.map, x: saved.x, y: saved.y, dir: saved.dir },
      () => {},
      1000,
    );
    expect(revived.hp).toBe(REVIVE_HP);
    expect([revived.incHealth, revived.incSpell, revived.incHealing]).toEqual([0, 0, 0]);
    expect([revived.charStatus, revived.charStatusEx, revived.showHp, revived.hideMode, revived.greenPoisonPoint])
      .toEqual([0, 0, false, false, 0]);
    expect(revived.statusTimes.every((t) => t === 0)).toBe(true);
    expect(revived.x).toBeGreaterThanOrEqual(18);
    expect(revived.x).toBeLessThanOrEqual(22);
  });

  it('spaceMove preserves Hide (ObjBase.pas:4359-4460), while leave clears it (TPlayObject.Disappear 15473)', () => {
    const w = makeWorld();
    const p = w.enter(ann, { map: '0', x: 10, y: 10, dir: 0 }, () => {});
    p.hideMode = true;
    p.statusTimes[STATE_TRANSPARENT] = 20;
    p.charStatus = CS_HIDE;

    expect(w.spaceMove(p, '0', 25, 25, 100, true)).toBe(true);
    expect([p.hideMode, p.statusTimes[STATE_TRANSPARENT], p.charStatus]).toEqual([true, 20, CS_HIDE]);

    w.leave(p);
    expect([p.hideMode, p.statusTimes[STATE_TRANSPARENT]]).toEqual([false, 0]);
  });
});

describe('World.findPlayer', () => {
  it('finds an online player by name in any letter case, and not after it leaves', () => {
    const world = makeWorld();
    const p = world.enter(ann, { map: '0', x: 30, y: 31, dir: 6 }, () => {});
    expect(world.findPlayer('ann')).toBe(p);
    expect(world.findPlayer('ANN')).toBe(p);
    expect(world.findPlayer('Bob')).toBeNull();
    world.leave(p);
    expect(world.findPlayer('Ann')).toBeNull();
  });
});

describe('World.tick player loop', () => {
  it('a player whose run throws still saves, and the other players still run and save', () => {
    const saved: string[] = [];
    const logs: string[] = [];
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1),
      save: (name) => saved.push(name), log: (l) => logs.push(l),
    });
    const a = world.enter(ann, { map: '0', x: 30, y: 31, dir: 6 }, () => {});
    const b = world.enter({ ...ann, name: 'Bob' }, { map: '0', x: 32, y: 31, dir: 6 }, () => {});
    const w = world as unknown as { runPlayer: (p: Player, now: number) => void };
    const run = w.runPlayer.bind(world);
    let bRuns = 0;
    w.runPlayer = (p, now) => {
      if (p === a) throw new Error('boom');
      if (p === b) bRuns++;
      run(p, now);
    };
    for (let t = 0; t <= SAVE_INTERVAL_MS + 1000; t += 250) world.tick(t);
    expect(saved).toEqual(expect.arrayContaining(['Ann', 'Bob']));
    expect(bRuns).toBeGreaterThan(100);
    expect(logs.some((l) => l.includes('boom'))).toBe(true);
  });
});

describe('World.tick monster buckets', () => {
  it('runs one monster bucket per 20 ms of game time, so a long tick does not slow the monsters', () => {
    const data = makeGameData({
      monsters: [HEN], stdItems: [], exp: TEST_EXP,
      monGen: Array.from({ length: 12 }, (_, i) => ({ line: i + 1, map: '0', x: 10 + i * 3, y: 30, monName: HEN.name, range: 2, count: 1, zenMs: 1000, missionRate: 0 })),
    });
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1), data, spawnMaps: ['0'],
    });
    const bucket = (): number => (world as unknown as { monsterBucket: number }).monsterBucket;
    world.tick(0);
    world.tick(20);
    const b0 = bucket();
    world.tick(40); // a normal 20 ms tick: one bucket
    expect((bucket() - b0 + 12) % 12).toBe(1);
    const b1 = bucket();
    world.tick(100); // a 60 ms tick: three buckets
    expect((bucket() - b1 + 12) % 12).toBe(3);
    const b2 = bucket();
    world.tick(110); // a 10 ms tick still runs one
    expect((bucket() - b2 + 12) % 12).toBe(1);
  });
});

describe('World.spaceMove with clientMaps (M10)', () => {
  it('refuses a gate or script move into a map the client does not ship, and allows a shipped one', () => {
    const w = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60, {})),
      home: { map: '0', x: 20, y: 20 },
      rng: createRng(1),
      clientMaps: ['0', 'd2001'],
    });
    const p = w.enter(ann, { map: '0', x: 10, y: 10, dir: 0 }, () => {});
    expect(w.spaceMove(p, '6', 25, 25, 100, true)).toBe(false);
    expect([p.envir.name, p.x, p.y]).toEqual(['0', 10, 10]);
    expect(w.spaceMove(p, 'D2001', 25, 25, 200, true)).toBe(true);
    expect(p.envir.name).toBe('D2001');
  });
});

describe('World visibility', () => {
  it('sends SM_TURN without name at enter, and with name after the 1 s scan', () => {
    const w = makeWorld();
    const a = inbox();
    const b = inbox();
    const pa = w.enter(ann, { map: '0', x: 10, y: 10, dir: 4 }, a.send);
    w.tick(0);
    a.list.length = 0;
    const pb = w.enter(bob, { map: '0', x: 12, y: 10, dir: 4 }, b.send);
    expect(a.list.map((m) => [m.ident, m.recog])).toEqual([[SM_TURN, pb.id]]);
    expect(decodeTurn(a.list[0].body).name).toBe('');
    a.list.length = 0;
    w.tick(1000);
    const named = a.list.find((m) => m.ident === SM_TURN && m.recog === pb.id)!;
    expect(decodeTurn(named.body).name).toBe('Bob');
    expect(b.list.some((m) => m.ident === SM_TURN && m.recog === pa.id && decodeTurn(m.body).name === 'Ann')).toBe(true);
  });

  it('sends SM_DISAPPEAR when an actor leaves the range (next scan) or the game (at once)', () => {
    const w = makeWorld();
    const a = inbox();
    w.enter(ann, { map: '0', x: 10, y: 10, dir: 4 }, a.send);
    const pb = w.enter(bob, { map: '0', x: 12, y: 10, dir: 4 }, () => {});
    w.tick(0);
    a.list.length = 0;
    pb.x = 30;
    w.tick(1000);
    expect(a.list.filter((m) => m.ident === SM_DISAPPEAR).map((m) => m.recog)).toEqual([pb.id]);
    pb.x = 12;
    w.tick(2000);
    a.list.length = 0;
    expect(w.leave(pb)).toMatchObject({ map: '0', x: 12, y: 10, dir: 4 });
    expect(a.list.map((m) => [m.ident, m.recog])).toEqual([[SM_DISAPPEAR, pb.id]]);
    expect(w.players.has(pb)).toBe(false);
  });
});

describe('World.tick queue', () => {
  it('answers moves, broadcasts them, and runs a too-early walk after the interval', () => {
    const w = makeWorld();
    const a = inbox();
    const b = inbox();
    const pa = w.enter(ann, { map: '0', x: 10, y: 10, dir: 4 }, a.send);
    w.enter(bob, { map: '0', x: 12, y: 10, dir: 4 }, b.send);
    w.tick(0);
    a.list.length = 0;
    b.list.length = 0;
    pa.enqueue(CM_WALK, 10, 11, 4, 5000);
    w.tick(5000);
    expect(a.list.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    expect(b.list.map((m) => [m.ident, m.recog, m.param, m.tag])).toEqual([[SM_WALK, pa.id, 10, 11]]);
    a.list.length = 0;
    pa.enqueue(CM_WALK, 10, 12, 4, 5100);
    w.tick(5100);
    w.tick(5399);
    expect(a.list).toEqual([]);
    w.tick(5400);
    expect(a.list.map((m) => m.ident)).toEqual([SM_ACTION_GOOD]);
    expect([pa.x, pa.y]).toEqual([10, 12]);
  });
});

describe('World ghost actors', () => {
  it('sends SM_DISAPPEAR when an actor that entered the range leaves before the viewer scans', () => {
    const w = makeWorld();
    const a = inbox();
    w.enter(ann, { map: '0', x: 10, y: 10, dir: 4 }, a.send);
    w.tick(0);
    a.list.length = 0;
    const pb = w.enter(bob, { map: '0', x: 12, y: 10, dir: 4 }, () => {});
    w.leave(pb);
    expect(a.list.map((m) => [m.ident, m.recog])).toEqual([[SM_TURN, pb.id], [SM_DISAPPEAR, pb.id]]);
  });

  it('sends SM_DISAPPEAR at the next scan when an actor walked into the range and out again', () => {
    const w = makeWorld();
    const a = inbox();
    w.enter(ann, { map: '0', x: 10, y: 10, dir: 4 }, a.send);
    const pb = w.enter(bob, { map: '0', x: 23, y: 10, dir: 6 }, () => {});
    w.tick(0);
    a.list.length = 0;
    pb.enqueue(CM_WALK, 22, 10, 6, 100);
    w.tick(100);
    expect([pb.x, pb.y]).toEqual([22, 10]);
    expect(a.list.some((m) => m.ident === SM_WALK && m.recog === pb.id)).toBe(true);
    pb.x = 40;
    a.list.length = 0;
    w.tick(1000);
    expect(a.list.map((m) => [m.ident, m.recog])).toEqual([[SM_DISAPPEAR, pb.id]]);
    a.list.length = 0;
    w.tick(2000);
    expect(a.list).toEqual([]);
  });
});
