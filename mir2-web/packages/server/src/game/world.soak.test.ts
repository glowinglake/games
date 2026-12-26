// Soak test: a whole World runs for many game minutes with mongen spawns and bot players that walk, fight, pick up,
// drop items, die, and log out and in again through the real (in-memory) database. After every few ticks the shared
// invariants must hold. Longer run: MIR2_SOAK_MINUTES=60 MIR2_SOAK_SEED=7 npx vitest run world.soak
import { describe, expect, it } from 'vitest';
import { parseMonGen, parseMonItems } from '@mir2/shared/game/spawns';
import type { MapCell } from '@mir2/shared/map/mapFile';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { CM_HIT, CM_PICKUP, CM_WALK } from '@mir2/shared/protocol/idents';
import { createRng, type Rng } from '@mir2/shared/util/rng';
import { TICK_MS } from '../config';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { HALF_ORC, HEN, SCARECROW, STD_POTION_HP, STD_SWORD } from '../testing/monsterDefs';
import { clientDropItem, HUMAN_MAX_GOLD } from './drops';
import type { Player } from './player';
import { World } from './world';

const MINUTES = Number(process.env.MIR2_SOAK_MINUTES ?? 10);
const SEED = Number(process.env.MIR2_SOAK_SEED ?? 1);
const SIZE = 50;
const BOTS = 6;
const CHECK_EVERY_TICKS = 10;
/** Strong enough to win most fights here, so loot piles up in bags; half-orcs still kill a bot now and then. */
const BOT_LEVEL = 12;

const DX = [0, 1, 1, 1, 0, -1, -1, -1];
const DY = [-1, -1, 0, 1, 1, 1, 0, -1];

/** A map with a few wall lines, so monsters and bots have to go around things. */
function soakMap(): Record<string, Partial<MapCell>> {
  const cells: Record<string, Partial<MapCell>> = {};
  for (let i = 8; i < 40; i++) {
    if (i % 9 !== 0) cells[`${i},15`] = { bkImg: 0x8000 };
    if (i % 7 !== 0) cells[`30,${i}`] = { bkImg: 0x8000 };
  }
  return cells;
}

interface Bot {
  name: string;
  p: Player | null;
  nextActAt: number;
  backAt: number;
}

describe(`soak: ${MINUTES} game minutes, seed ${SEED}`, () => {
  it('keeps the world invariants with spawns and busy bot players', () => {
    const errors: string[] = [];
    const data = makeGameData({
      monsters: [HEN, SCARECROW, HALF_ORC],
      stdItems: [STD_SWORD, STD_POTION_HP],
      exp: TEST_EXP,
      monGen: parseMonGen('0 25 25 鸡 20 12 1\n0 25 25 稻草人 20 10 1\n0 25 25 半兽人 20 8 1\n'),
      monItems: new Map([
        ['半兽人', parseMonItems('1/2 木剑\n1/2 金创药(小量)\n1/1 金币 40\n')],
        ['稻草人', parseMonItems('1/3 金创药(小量)\n1/1 金币 15\n')],
      ]),
    });
    const db = new Database(':memory:');
    const map = parseMap(buildMapBytes(SIZE, SIZE, soakMap()));
    const w = new World({
      loadMap: () => map, home: { map: '0', x: 25, y: 25 }, rng: createRng(SEED), data, spawnMaps: ['0'],
      autoPickup: SEED % 2 === 0,
      reserveMakeIndexes: (n) => db.reserveMakeIndexes(n),
      save: (name, s) => db.saveCharacter(name, s),
      log: (line) => {
        if (/error/i.test(line)) errors.push(line);
      },
    });
    const rng: Rng = createRng(SEED + 1000);

    const login = (b: Bot, now: number): void => {
      const ch = db.getCharacter('soak', b.name)!;
      b.p = w.enter(
        {
          name: ch.name, account: ch.account, job: ch.job, sex: ch.sex, hair: ch.hair, level: Math.max(ch.level, BOT_LEVEL), exp: ch.exp,
          gold: ch.gold, hp: ch.hp, mp: ch.mp, incHealth: ch.incHealth, incSpell: ch.incSpell, bag: db.listBag(ch.name),
          useItems: db.listUseItems(ch.name), magics: db.listMagics(ch.name), storage: db.listStorage(ch.name),
          questFlags: ch.questFlags, allowGroup: ch.allowGroup, pkPoint: ch.pkPoint, attackMode: ch.attackMode,
          allowGuild: ch.allowGuild, allowDeal: ch.allowDeal, banGuildChat: ch.banGuildChat,
        },
        { map: ch.map, x: ch.x, y: ch.y, dir: ch.dir },
        () => {},
        now,
      );
    };

    const bots: Bot[] = [];
    db.createAccount('soak', new Uint8Array(16), new Uint8Array(32), 0);
    for (let i = 0; i < BOTS; i++) {
      const name = `Bot${i}`;
      db.createCharacter({ name, account: 'soak', job: 0, sex: i % 2, hair: 1 }, 0);
      const b: Bot = { name, p: null, nextActAt: 0, backAt: 0 };
      login(b, 0);
      bots.push(b);
    }

    /** One bot decision: hit a monster next to it, else pick up, sometimes drop, else walk (toward a monster). */
    const act = (b: Bot, now: number): void => {
      const p = b.p!;
      if (p.death) return;
      const near = [...w.monsters()].filter((m) => !m.death && m.envir === p.envir && Math.max(Math.abs(m.x - p.x), Math.abs(m.y - p.y)) <= 8);
      const adj = near.find((m) => Math.max(Math.abs(m.x - p.x), Math.abs(m.y - p.y)) === 1);
      if (adj) {
        const dir = DX.findIndex((dx, d) => p.x + dx === adj.x && p.y + DY[d]! === adj.y);
        p.enqueue(CM_HIT, p.x, p.y, dir, now);
        return;
      }
      if (p.envir.itemAt(p.x, p.y) && rng.random(2) === 0) {
        p.enqueue(CM_PICKUP, p.x, p.y, 0, now);
        return;
      }
      if (p.bag.length > 0 && rng.random(40) === 0) {
        const ui = p.bag[rng.random(p.bag.length)]!;
        clientDropItem(w, p, ui.makeIndex, data.stdByIndex.get(ui.index)!.name, now);
        return;
      }
      let dir = rng.random(8);
      if (near.length > 0 && rng.random(4) !== 0) {
        const t = near[0]!;
        dir = DX.findIndex((dx, d) => dx === Math.sign(t.x - p.x) && DY[d] === Math.sign(t.y - p.y));
        if (dir < 0) dir = rng.random(8);
      }
      p.enqueue(CM_WALK, p.x + DX[dir]!, p.y + DY[dir]!, dir, now);
    };

    const fail = (now: number, what: string): never => {
      throw new Error(`soak seed ${SEED}, t=${(now / 1000).toFixed(2)} s: ${what}`);
    };

    /** Shared invariants: one owner per MakeIndex, sane numbers, every object filed on its own walkable cell. */
    const check = (now: number): void => {
      const owners = new Map<number, string>();
      const own = (makeIndex: number, where: string): void => {
        const before = owners.get(makeIndex);
        if (before) fail(now, `MakeIndex ${makeIndex} is in ${before} and in ${where}`);
        owners.set(makeIndex, where);
      };
      for (const b of bots) {
        const p = b.p;
        if (!p) continue;
        for (const ui of p.bag) own(ui.makeIndex, `${p.name} bag`);
        for (const ui of p.useItems) if (ui) own(ui.makeIndex, `${p.name} worn`);
        if (!Number.isInteger(p.gold) || p.gold < 0 || p.gold > HUMAN_MAX_GOLD) fail(now, `${p.name} gold ${p.gold}`);
        if (p.bag.length > 46) fail(now, `${p.name} bag has ${p.bag.length} items`);
      }
      const env = w.envir('0');
      for (const it of env.allItems()) {
        if (it.item) own(it.item.makeIndex, `floor ${it.x},${it.y}`);
        else if (!(it.count > 0)) fail(now, `gold pile of ${it.count} at ${it.x},${it.y}`);
      }
      const live = [...w.monsters()];
      const perLine = new Map<number, number>();
      for (const c of [...live, ...bots.flatMap((b) => (b.p ? [b.p] : []))]) {
        for (const v of [c.hp, c.maxHp, c.x, c.y]) if (!Number.isFinite(v)) fail(now, `${c.name} has a non-number field`);
        if (c.hp < 0 || c.hp > c.maxHp) fail(now, `${c.name} hp ${c.hp}/${c.maxHp}`);
        if (c.ghost) continue;
        if (!c.envir.objectsAt(c.x, c.y).includes(c)) fail(now, `${c.name} is not filed on its cell ${c.x},${c.y}`);
        if (!map.cell(c.x, c.y) || (map.cell(c.x, c.y).bkImg & 0x8000) !== 0) fail(now, `${c.name} stands in a wall at ${c.x},${c.y}`);
      }
      for (const m of live) if (m.death) killed.add(m.id);
      for (const m of live) if (!m.ghost && !m.death && m.genLine !== null) perLine.set(m.genLine, (perLine.get(m.genLine) ?? 0) + 1);
      for (const e of data.monGen) {
        const n = perLine.get(e.line) ?? 0;
        if (n > e.count) fail(now, `mongen line ${e.line} (${e.monName}) has ${n} > ${e.count} monsters`);
      }
      if (errors.length > 0) fail(now, `world logged: ${errors[0]}`);
    };

    const end = MINUTES * 60_000;
    const killed = new Set<number>();
    let relogins = 0;
    let ticks = 0;
    for (let now = TICK_MS; now <= end; now += TICK_MS) {
      w.tick(now);
      for (const b of bots) {
        if (!b.p) {
          if (now >= b.backAt) {
            login(b, now);
            relogins++;
          }
          continue;
        }
        if (now < b.nextActAt) continue;
        b.nextActAt = now + 150 + rng.random(250);
        // Log out now and then (and always when dead): World.leave -> save -> log in again from the database.
        if (b.p.death || rng.random(400) === 0) {
          db.saveCharacter(b.name, w.leave(b.p));
          b.p = null;
          b.backAt = now + 1000 + rng.random(3000);
          continue;
        }
        act(b, now);
      }
      if (++ticks % CHECK_EVERY_TICKS === 0) check(now);
    }
    check(end);
    const stats = {
      ticks, relogins, kills: killed.size, monstersNow: [...w.monsters()].filter((m) => !m.death).length,
      exp: bots.reduce((a, b) => a + (b.p?.exp ?? 0) + (b.p?.level ?? 0) * 1000, 0),
      gold: bots.reduce((a, b) => a + (b.p?.gold ?? 0), 0), bag: bots.reduce((a, b) => a + (b.p?.bag.length ?? 0), 0),
      floor: w.envir('0').allItems().length,
    };
    console.log('soak stats', JSON.stringify(stats));
    expect(relogins).toBeGreaterThan(0);
    expect(killed.size).toBeGreaterThan(10);
    db.close();
  }, 600_000);
});
