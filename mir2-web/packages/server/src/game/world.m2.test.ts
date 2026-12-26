import { describe, expect, it } from 'vitest';
import { parseMonGen } from '@mir2/shared/game/spawns';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_HIT, CM_PICKUP, CM_WALK, SM_DEATH, SM_DISAPPEAR, SM_GOLDCHANGED, SM_ITEMHIDE, SM_ITEMSHOW, SM_LOGON, SM_NEWMAP,
  SM_NOWDEATH, SM_TURN, SM_WINEXP,
} from '@mir2/shared/protocol/idents';
import { decodeTurn } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { HALF_ORC, HEN, SCARECROW, STD_SWORD } from '../testing/monsterDefs';
import { SAVE_INTERVAL_MS, SWEEP_INTERVAL_MS } from '../config';
import { Database } from '../db/database';
import { CLEAR_FLOOR_ITEM_MS } from './drops';
import type { CharacterSave } from '../db/database';
import { MAKE_GHOST_MS } from './life';
import type { CharacterState } from './player';
import { World } from './world';

const ann: CharacterState = { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 };

function makeWorld(mongen = '', seed = 4, save?: (name: string, s: CharacterSave) => void): World {
  const data = makeGameData({
    monsters: [HEN, SCARECROW, HALF_ORC], stdItems: [STD_SWORD], monGen: parseMonGen(mongen), exp: TEST_EXP,
  });
  return new World({
    loadMap: () => parseMap(buildMapBytes(80, 80)), home: { map: '0', x: 20, y: 20 }, rng: createRng(seed), data,
    spawnMaps: ['0'], save,
  });
}

function inbox(): { list: GameMessage[]; send: (m: GameMessage) => void } {
  const list: GameMessage[] = [];
  return { list, send: (m) => list.push(m) };
}

/** Ticks every 10 ms from `from` to `to` (inclusive); returns `to`. */
function run(w: World, from: number, to: number): number {
  for (let t = from; t <= to; t += 10) w.tick(t);
  return to;
}

describe('World spawns (mongen)', () => {
  it('spawns the mongen lines of map 0 one per RegenMonstersTime (10 ms); players see them with names', () => {
    const w = makeWorld('0 30 30 稻草人 3 4 5\n0 30 30 鸡 3 2 5\nD001 1 1 鸡 5 5 5\n');
    const a = inbox();
    w.enter(ann, { map: '0', x: 30, y: 25, dir: 4 }, a.send, 0);
    w.tick(0);
    expect([...w.monsters()].map((m) => m.name)).toEqual(['稻草人', '稻草人', '稻草人', '稻草人']);
    w.tick(10); // not more than 10 ms since the last line
    expect([...w.monsters()].length).toBe(4);
    w.tick(20);
    expect([...w.monsters()].length).toBe(6);
    run(w, 540, 1100);
    const named = a.list.filter((m) => m.ident === SM_TURN && decodeTurn(m.body).name !== '');
    expect(new Set(named.map((m) => decodeTurn(m.body).name))).toEqual(new Set(['稻草人', '鸡']));
  });
});

describe('World spawn pace after a start (UsrEngn.pas:3062-3065)', () => {
  it('fills 100 mongen lines in about 2 s (one per tick > 10 ms apart = every 20 ms), not one per 250 ms', () => {
    const lines = Array.from({ length: 100 }, (_, i) => `0 ${5 + (i % 70)} ${5 + Math.floor(i / 70) * 10} 鸡 2 1 5`).join('\n');
    const w = makeWorld(lines);
    run(w, 0, 1000);
    expect([...w.monsters()].length).toBe(51);
    run(w, 1010, 2000);
    expect([...w.monsters()].length).toBe(100);
  });
});

describe('World fight (end to end without sockets)', () => {
  it('a player kills a test monster, gets exp, sees the drop and picks up the gold', () => {
    const w = makeWorld();
    const a = inbox();
    const p = w.enter(ann, { map: '0', x: 20, y: 20, dir: 2 }, a.send, 0);
    const m = w.spawnTestMonster('稻草人', '0', 21, 20, 0, { hp: 1, gold: 60 })!;
    expect([m.x, m.y, m.hp, m.gold]).toEqual([21, 20, 1, 60]);
    let now = 0;
    for (let i = 0; i < 40 && !m.death; i++) {
      p.enqueue(CM_HIT, 20, 20, 2, now);
      now = run(w, now + 10, now + 600);
    }
    expect(m.death).toBe(true);
    const idents = a.list.map((x) => x.ident);
    expect(idents).toContain(SM_NOWDEATH);
    expect(idents).toContain(SM_WINEXP);
    expect(p.exp).toBe(15);
    const show = a.list.find((x) => x.ident === SM_ITEMSHOW)!;
    expect(show.series).toBe(113);
    a.list.length = 0;
    p.enqueue(CM_WALK, show.param, show.tag, 0, now);
    now = run(w, now + 10, now + 700);
    expect([p.x, p.y]).toEqual([show.param, show.tag]);
    p.enqueue(CM_PICKUP, p.x, p.y, 0, now);
    now = run(w, now + 10, now + 20);
    expect(p.gold).toBe(60);
    expect(a.list.map((x) => x.ident)).toEqual(expect.arrayContaining([SM_ITEMHIDE, SM_GOLDCHANGED]));
  });

  it('a corpse shows as SM_DEATH to a new viewer and disappears after 3 minutes', () => {
    const w = makeWorld();
    const m = w.spawnTestMonster('鸡', '0', 40, 40, 0)!;
    m.hp = 0;
    run(w, 0, 1000);
    expect(m.death).toBe(true);
    const b = inbox();
    w.enter({ ...ann, name: 'Bob' }, { map: '0', x: 42, y: 40, dir: 0 }, b.send, 1000);
    run(w, 1010, 2100);
    expect(b.list.filter((x) => x.ident === SM_DEATH).map((x) => x.recog)).toEqual([m.id]);
    b.list.length = 0;
    w.tick(m.deathTick + MAKE_GHOST_MS + 260);
    w.tick(m.deathTick + MAKE_GHOST_MS + 520);
    expect(m.ghost).toBe(true);
    expect(b.list.filter((x) => x.ident === SM_DISAPPEAR).map((x) => x.recog)).toEqual([m.id]);
  });

  it('a half-orc kills a weak player; the corpse stays (no respawn) and the save says HP 0', () => {
    const w = makeWorld('', 11);
    const a = inbox();
    const p = w.enter({ ...ann, hp: 1 }, { map: '0', x: 50, y: 50, dir: 0 }, a.send, 0);
    w.spawnTestMonster('半兽人', '0', 51, 50, 0);
    let now = 0;
    while (!p.death && now < 120_000) now = run(w, now + 10, now + 10);
    expect(p.death).toBe(true);
    expect(a.list.some((x) => x.ident === SM_NOWDEATH && x.recog === p.id)).toBe(true);
    a.list.length = 0;
    now = run(w, now + 10, now + 10_000);
    expect([p.death, p.hp, a.list.some((x) => x.ident === SM_LOGON)]).toEqual([true, 0, false]);
    expect(w.snapshot(p).hp).toBe(0);
  });

  it('items vanish after ClearDropOnFloorItemTime at the next scan', () => {
    const w = makeWorld();
    const a = inbox();
    const p = w.enter(ann, { map: '0', x: 20, y: 20, dir: 2 }, a.send, 0);
    const m = w.spawnTestMonster('稻草人', '0', 25, 20, 0, { gold: 10 })!;
    m.setLastHiter(p, 0);
    m.hp = 0;
    run(w, 0, 1100);
    const show = a.list.find((x) => x.ident === SM_ITEMSHOW)!;
    a.list.length = 0;
    w.tick(CLEAR_FLOOR_ITEM_MS + 2000);
    expect(a.list.filter((x) => x.ident === SM_ITEMHIDE).map((x) => x.recog)).toEqual([show.recog]);
    expect(p.envir.itemAt(show.param, show.tag)).toBeNull();
  });
});

function dbWithAnn(): Database {
  const db = new Database(':memory:');
  db.createAccount('a', new Uint8Array(1), new Uint8Array(1), 0);
  db.createCharacter({ name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3 }, 0);
  return db;
}

describe('World saves', () => {
  it('saves every player each SAVE_INTERVAL_MS in one transaction (stats, gold, bag)', () => {
    const db = dbWithAnn();
    const w = makeWorld('', 4, (n, s) => db.saveCharacter(n, s));
    const p = w.enter(ann, { map: '0', x: 20, y: 20, dir: 2 }, inbox().send, 0);
    p.exp = 7;
    p.gold = 55;
    p.bag.push({ makeIndex: 9, index: 6, dura: 1, duraMax: 2 });
    run(w, 10, 1000);
    expect(db.getCharacter('a', 'Ann')!.exp).toBe(0);
    w.tick(SAVE_INTERVAL_MS + 10);
    const row = db.getCharacter('a', 'Ann')!;
    expect([row.exp, row.gold]).toEqual([7, 55]);
    expect(db.listBag('Ann').map((b) => b.makeIndex)).toEqual([9]);
    p.gold = 56;
    w.tick(SAVE_INTERVAL_MS + 20);
    expect(db.getCharacter('a', 'Ann')!.gold).toBe(55);
    w.tick(2 * SAVE_INTERVAL_MS + 20);
    expect(db.getCharacter('a', 'Ann')!.gold).toBe(56);
  });

  it('saves at once after a level-up', () => {
    const db = dbWithAnn();
    const w = makeWorld('', 4, (n, s) => db.saveCharacter(n, s));
    const p = w.enter(ann, { map: '0', x: 20, y: 20, dir: 2 }, inbox().send, 0);
    const m = w.spawnTestMonster('稻草人', '0', 21, 20, 0, { hp: 1 })!;
    m.setLastHiter(p, 0);
    p.exp = p.maxExp - 1;
    m.hp = 0;
    run(w, 10, 1100);
    expect(p.level).toBe(2);
    expect(db.getCharacter('a', 'Ann')!.level).toBe(2);
  });
});

describe('World floor item sweep', () => {
  it('removes expired items on every map with no player nearby; a viewer is told at its next scan', () => {
    const w = makeWorld();
    const far = w.spawnTestMonster('稻草人', '0', 60, 60, 0, { gold: 10 })!;
    far.hp = 0;
    const a = inbox();
    w.enter(ann, { map: '0', x: 20, y: 20, dir: 2 }, a.send, 0);
    run(w, 10, 1100);
    expect(w.envir('0').itemAt(60, 60) ?? w.envir('0').itemsInRange(60, 60, 3)[0]).toBeTruthy();
    const near = w.spawnTestMonster('稻草人', '0', 22, 20, 1100, { gold: 10 })!;
    near.hp = 0;
    run(w, 1110, 2200);
    const shown = a.list.filter((x) => x.ident === SM_ITEMSHOW).at(-1)!;
    a.list.length = 0;
    w.tick(CLEAR_FLOOR_ITEM_MS + 2 * SWEEP_INTERVAL_MS);
    expect(w.envir('0').itemsInRange(60, 60, 3)).toEqual([]);
    expect(w.envir('0').itemsInRange(22, 20, 3)).toEqual([]);
    w.tick(CLEAR_FLOOR_ITEM_MS + 2 * SWEEP_INTERVAL_MS + 1000);
    expect(a.list.filter((x) => x.ident === SM_ITEMHIDE).map((x) => x.recog)).toEqual([shown.recog]);
  });
});

describe('World test monsters (test hook only)', () => {
  it('clearTestMonsters removes live test monsters and corpses; viewers get SM_DISAPPEAR', () => {
    const w = makeWorld();
    const a = inbox();
    w.enter(ann, { map: '0', x: 20, y: 20, dir: 2 }, a.send, 0);
    const live = w.spawnTestMonster('稻草人', '0', 22, 20, 0)!;
    const dead = w.spawnTestMonster('鸡', '0', 18, 20, 0)!;
    dead.hp = 0;
    run(w, 10, 1100);
    a.list.length = 0;
    expect(w.clearTestMonsters(1200)).toBe(2);
    expect(w.extraMonsters.size).toBe(0);
    expect(live.ghost).toBe(true);
    expect(w.envir('0').objectsInRange(20, 20, 12).filter((o) => o !== [...w.players][0])).toEqual([]);
    expect(a.list.filter((x) => x.ident === SM_DISAPPEAR).map((x) => x.recog).sort()).toEqual([live.id, dead.id].sort());
  });
});
