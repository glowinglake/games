// The AI bot heroes on a small test map: hunting, potions, death and revive, shops, and the online count.
import { describe, expect, it, vi } from 'vitest';
import { U_WEAPON } from '@mir2/shared/game/items';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { CM_WALK } from '@mir2/shared/protocol/idents';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, HEN, STD_BRONZE_SWORD, STD_MEAT, STD_POTION_HP } from '../testing/monsterDefs';
import { FLOOR_ITEM_OWNER_MS } from '../game/drops';
import { World } from '../game/world';
import { BOT_ACCOUNT, BOT_REVIVE_MS, BotManager, MAX_BOTS, RATE_MIN_MS, summarize } from './botManager';
import { BotBrain } from './brain';

const SHOP = [
  '+0', '+5', '+40', '(@buy @sell)', '[@main]', '欢迎\\<买/@buy>\\', '[goods]', '金创药(小量) 30 1', '青铜剑 3 1',
].join('\n');

function setup(opts: { hens?: number; target?: number; clock?: () => number } = {}) {
  const data = makeGameData({
    monsters: [HEN], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP,
    monGen: opts.hens ? [{ line: 1, map: '0', x: 30, y: 46, monName: HEN.name, range: 6, count: opts.hens, zenMs: 1000, missionRate: 0 }] : [],
    merchants: [{ script: 'shop', map: '0', x: 34, y: 26, name: '小店老板', flag: 0, appr: 0, isCastle: false }],
    marketScripts: new Map([['shop-0', SHOP]]),
  });
  const db = new Database(':memory:');
  const world = new World({
    loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(3), data, db,
    spawnMaps: opts.hens ? ['0'] : [], safeZones: [{ map: '0', x: 30, y: 30 }], autoPickup: true, playerSpeed: 1.5,
    save: (name, s) => db.saveCharacter(name, s),
  });
  const bots = new BotManager({ world, db, speed: 1, defaultTarget: opts.target ?? 1, wallClock: () => 0, clock: opts.clock });
  let now = 0;
  const run = (ms: number): void => {
    for (const end = now + ms; now < end;) {
      now += 10;
      bots.tick(now);
      world.tick(now);
    }
  };
  const bot = () => [...world.players].find((p) => p.bot)!;
  return { world, db, bots, run, bot, now: () => now };
}

describe('BotManager', () => {
  it('makes a level-1 bot (any job) at the start point that wears its starter sword and hunts hens for exp', () => {
    const { run, bot, db } = setup({ hens: 8 });
    run(200);
    const p = bot();
    expect([p.level, p.envir.name]).toEqual([1, '0']);
    expect([0, 1, 2]).toContain(p.job);
    expect(p.speed).toBe(1); // MIR2_PLAYER_SPEED is for the human players; a bot acts at the Delphi rate
    expect(db.listCharacters(BOT_ACCOUNT).map((c) => c.name)).toEqual([p.name]);
    expect(p.useItems[U_WEAPON]).not.toBeNull();
    run(90_000);
    expect(p.level > 1 || p.exp > 0).toBe(true);
  });

  it('drinks a HP potion when HP is low', () => {
    const { run, bot, world } = setup();
    run(200);
    const p = bot();
    world.testGiveItem(p, STD_POTION_HP.name);
    const pots = (): number => p.bag.filter((u) => u.index === STD_POTION_HP.index).length;
    const before = pots(); // the starter potion and this one
    p.hp = 2;
    run(400);
    expect(pots()).toBe(before - 1);
    expect(p.incHealth).toBeGreaterThan(0);
  });

  it('sees bag changes in its potion counts at once, also when the bag length stays the same', () => {
    const { run, bot, bots, world } = setup();
    run(200);
    const p = bot();
    const brain = bots.brainOf(p)! as unknown as { hpPotionCount(): number };
    const before = brain.hpPotionCount();
    world.testGiveItem(p, STD_POTION_HP.name);
    expect(brain.hpPotionCount()).toBe(before + 1);
    // Swap one potion for a piece of meat: same bag length, one potion less.
    const at = p.bag.findIndex((u) => u.index === STD_POTION_HP.index);
    p.bag.splice(at, 1);
    world.testGiveItem(p, STD_MEAT.name);
    expect(brain.hpPotionCount()).toBe(before);
  });

  it('a bot whose last step still waits in its queue does not think again (about one think per step), unless hit', () => {
    const { run, bot, now } = setup();
    run(200);
    const p = bot();
    p.x = 5;
    let thinks = 0;
    const spy = vi.spyOn(BotBrain.prototype, 'think').mockImplementation(function (this: BotBrain, t: number) {
      thinks++;
      this.p.enqueue(CM_WALK, this.p.x + 1, this.p.y, 2, t); // one step east, like a walk on open ground
    });
    run(10_000);
    // A bot step takes 600 ms (BOT_STEP_MS): about 17 steps in 10 s. Before, a bot thought every 150-250 ms (~48).
    expect(thinks).toBeGreaterThanOrEqual(12);
    expect(thinks).toBeLessThanOrEqual(22);
    // A hit wakes it at its next think time even while a step waits.
    thinks = 0;
    p.queue.length = 0;
    p.enqueue(CM_WALK, p.x + 1, p.y, 2, now());
    p.moveTick = now(); // the step must wait 600 ms
    p.struckTick = now() + 1;
    run(300);
    expect(thinks).toBeGreaterThanOrEqual(1);
    spy.mockRestore();
  });

  it('stops bot thinks when the tick time limit is spent and goes on from there next tick (no bot starves)', () => {
    let fake = 0;
    const { run, bots, world } = setup({ target: 60, clock: () => fake });
    run(1_000); // all 60 log in (100 per second)
    expect(bots.stats().online).toBe(60);
    const perTick: number[] = [];
    const seen = new Set<string>();
    let inTick = 0;
    const spy = vi.spyOn(BotBrain.prototype, 'think').mockImplementation(function (this: BotBrain) {
      fake += 1; // each think costs 1 ms
      inTick++;
      seen.add(this.p.name);
    });
    for (let t = 0; t < 50; t++) {
      inTick = 0;
      run(20);
      perTick.push(inTick);
    }
    spy.mockRestore();
    // BOT_THINK_BUDGET_MS = 8, checked every 16 thinks: at most 16 thinks per 20 ms tick.
    expect(Math.max(...perTick)).toBeLessThanOrEqual(16 * 2); // run(20) is two 10 ms ticks
    expect(seen.size).toBe(60);
    expect(world.players.size).toBe(60);
    expect(bots.stats().thinkLagMs).toBeGreaterThan(0);
  });

  it('with A* workers, a bot finds the far way around a long wall (the far search runs in a worker)', async () => {
    const data = makeGameData({
      monsters: [HEN], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP,
      monGen: [{ line: 1, map: '0', x: 170, y: 100, monName: HEN.name, range: 5, count: 20, zenMs: 1000, missionRate: 0 }],
    });
    const wall: Record<string, { bkImg: number }> = {};
    for (let y = 0; y < 190; y++) wall[`100,${y}`] = { bkImg: 0x8000 }; // the way round is at y >= 190
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(200, 200, wall)), home: { map: '0', x: 40, y: 100 }, rng: createRng(2), data, db,
      spawnMaps: ['0'], autoPickup: false, playerSpeed: 1.5, save: (name, st) => db.saveCharacter(name, st),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0, pathWorkers: 2 });
    let now = 0;
    let sawJob = false;
    let startX = -1;
    let ticks = 0;
    try {
      for (let i = 0; i < 6_000; i++) {
        ticks++;
        now += 20;
        bots.tick(now);
        world.tick(now);
        if (bots.pathJobsInFlight > 0) sawJob = true;
        await new Promise((r) => setImmediate(r)); // worker results come in between ticks
        const p = [...world.players].find((o) => o.bot);
        if (p && startX < 0) startX = p.x;
        if (p && p.x > 100) break;
      }
      const p = [...world.players].find((o) => o.bot)!;
      expect(startX).toBeLessThan(100);
      expect(ticks).toBeGreaterThan(1_000); // at least ~150 steps of 600 ms round the wall
      expect(sawJob).toBe(true);
      expect(p.x).toBeGreaterThan(100);
    } finally {
      await bots.stopPathWorkers();
    }
  }, 60_000);

  it('a dead bot logs in again after 10 s, alive at home', () => {
    const { run, bot, world, now } = setup();
    run(200);
    const p = bot();
    p.hp = 0;
    world.die(p, now());
    run(BOT_REVIVE_MS + 500);
    const q = bot();
    expect(q).not.toBe(p);
    expect([q.death, q.hp > 0, Math.abs(q.x - 30) <= 3, Math.abs(q.y - 30) <= 3]).toEqual([false, true, true, true]);
  });

  it('in town it sells loot, buys potions and wears a better sword', () => {
    const { run, bot, world } = setup();
    run(200);
    const p = bot();
    world.testSetLevel(p, 5);
    world.testSetGold(p, 3000);
    world.testGiveItem(p, STD_MEAT.name);
    for (let i = 0; i < 40; i++) world.testGiveItem(p, STD_MEAT.name);
    run(20_000);
    const names = p.bag.map((u) => p.stdItem(u.index)!.name);
    expect(names).not.toContain(STD_MEAT.name);
    expect(names.filter((n) => n === STD_POTION_HP.name).length).toBeGreaterThan(0);
    expect(p.stdItem(p.useItems[U_WEAPON]!.index)?.name).toBe(STD_BRONZE_SWORD.name);
  });

  it('allows up to 20 000 bots (MAX_BOTS), and the top list is the 30 highest bots', () => {
    const { run, bots, world } = setup({ target: 40 });
    expect(MAX_BOTS).toBe(20_000);
    expect(bots.setTarget(20_000)).toBe(20_000);
    expect(bots.setTarget(25_000)).toBe(20_000);
    bots.setTarget(40);
    run(1000);
    const list = [...world.players].filter((p) => p.bot);
    list.forEach((p, i) => { p.level = (i * 7) % 50 + 1; p.exp = i; });
    const want = [...list].sort((a, b) => b.level - a.level || b.exp - a.exp).slice(0, 30).map((p) => p.name);
    expect(bots.stats().top.map((t) => t.name)).toEqual(want);
  });

  it('a lower target logs bots out (saved); a higher one brings the same bots back', () => {
    const { run, bots, world, db } = setup({ target: 3 });
    run(1000);
    expect(world.players.size).toBe(3);
    bots.setTarget(1);
    run(1000);
    expect(world.players.size).toBe(1);
    expect(db.getMeta('bot_target')).toBe(1);
    bots.setTarget(3);
    run(1000);
    expect(world.players.size).toBe(3);
    expect(db.listCharacters(BOT_ACCOUNT)).toHaveLength(3);
    expect(bots.stats()).toMatchObject({ target: 3, total: 3, online: 3 });
    // Aggregates: every online bot in level and gold; gold per hour after RATE_MIN_MS online.
    const st = bots.stats();
    expect(st.agg.level.n).toBe(3);
    expect(st.agg.goldPerHour.n).toBe(0);
    for (const p of world.players) p.gold += 1000;
    run(RATE_MIN_MS);
    const later = bots.stats();
    expect(later.agg.goldPerHour.n).toBe(3);
    expect(later.agg.goldPerHour.p50).toBeGreaterThan(0);
    expect(later.byJob.reduce((n, j) => n + j.count, 0)).toBe(3);
    expect(later.maps[0]).toMatchObject({ count: 3 });
  });

  it('two bots meet head-on in a one-cell corridor: they walk through each other and both get through', () => {
    // A 30x9 map: only row 4 (x 2..27) and one pocket cell (10, 3) are open.
    const cells: Record<string, { frImg: number }> = {};
    for (let x = 0; x < 30; x++) for (let y = 0; y < 9; y++) if (!(y === 4 && x >= 2 && x <= 27) && !(x === 10 && y === 3)) cells[`${x},${y}`] = { frImg: 0x8000 };
    const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(30, 9, cells)), home: { map: '0', x: 5, y: 4 }, rng: createRng(2), data, db, spawnMaps: [],
      save: (name, st) => db.saveCharacter(name, st),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 2, wallClock: () => 0 });
    let now = 0;
    const step = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 10;
        bots.tick(now);
        world.tick(now);
      }
    };
    step(200);
    const [a, b] = [...world.players].filter((p) => p.bot);
    world.spaceMove(a, '0', 4, 4, now);
    world.spaceMove(b, '0', 25, 4, now);
    const goal = new Map([[a, { map: '0', x: 26, y: 4, near: 0 }], [b, { map: '0', x: 3, y: 4, near: 0 }]]);
    for (const p of [a, b]) {
      const brain = bots.brainOf(p)!;
      brain.think = (t: number) => {
        if (p.queue.length === 0) brain.walkTo(goal.get(p)!, t);
      };
    }
    step(60_000);
    expect([a.x, b.x]).toEqual([26, 3]);
  });

  it('many bots entering a wide dungeon floor spread out to distinct off-gate sectors instead of clustering at the entrance', () => {
    const data = makeGameData({
      monsters: [HEN],
      stdItems: [...ALL_TEST_ITEMS],
      exp: TEST_EXP,
      monGen: [{ line: 1, map: 'D001', x: 100, y: 100, monName: HEN.name, range: 100, count: 80, zenMs: 10_000, missionRate: 0 }],
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(200, 200)),
      home: { map: 'D001', x: 12, y: 185 },
      rng: createRng(5),
      data,
      db,
      spawnMaps: ['D001'],
      save: (name, st) => db.saveCharacter(name, st),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 8, wallClock: () => 0 });
    let now = 0;
    for (let i = 0; i < 4_500; i++) {
      now += 10;
      bots.tick(now);
      world.tick(now);
    }
    const list = [...world.players].filter((p) => p.bot);
    expect(list).toHaveLength(8);
    // Bots claim distinct sectors across the 200x200 floor and move well away from the (12, 185) entrance.
    const claimed = new Set(list.map((p) => bots.brainOf(p)?.sector?.id).filter(Boolean));
    expect(claimed.size).toBeGreaterThanOrEqual(5);
    const leftEntrance = list.filter((p) => Math.max(Math.abs(p.x - 12), Math.abs(p.y - 185)) > 30);
    expect(leftEntrance.length).toBeGreaterThanOrEqual(6);
  });

  it('scavenges potions and gear dropped by others once the owner lock expires', () => {
    const data = makeGameData({
      monsters: [HEN],
      stdItems: [...ALL_TEST_ITEMS],
      exp: TEST_EXP,
      monGen: [{ line: 1, map: '0', x: 30, y: 30, monName: HEN.name, range: 8, count: 1, zenMs: 60_000, missionRate: 0 }],
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)),
      home: { map: '0', x: 30, y: 30 },
      rng: createRng(1),
      data,
      db,
      spawnMaps: [],
      save: (name, st) => db.saveCharacter(name, st),
    });
    // A human player whose drop sits on the ground.
    const human = world.enter({ name: 'Hero', account: 'h', job: 0, sex: 0, hair: 1, level: 20 }, { map: '0', x: 10, y: 10, dir: 0 }, () => {}, 0);
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const step = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 10;
        bots.tick(now);
        world.tick(now);
      }
    };
    step(200);
    const b = [...world.players].find((p) => p.bot)!;
    world.spaceMove(b, '0', 30, 30, now);
    const potStd = ALL_TEST_ITEMS.find((i) => i.stdMode === 0 && i.shape === 0)!;
    const dropItem = {
      id: 9999,
      x: 32,
      y: 30,
      name: potStd.name,
      looks: potStd.looks,
      count: 1,
      item: { makeIndex: 8888, index: potStd.index, dura: potStd.duraMax, duraMax: potStd.duraMax },
      owner: human,
      dropper: null,
      dropTick: now,
      addTime: now,
    };
    world.envir('0').addItem(dropItem, 32, 30, now);
    const beforeBag = b.bag.length;
    // Still owner-locked: bot does not steal it.
    step(2_000);
    expect(b.bag.length).toBe(beforeBag);
    // Once FLOOR_ITEM_OWNER_MS expires, bot walks over and scavenges the potion.
    now += FLOOR_ITEM_OWNER_MS + 100;
    step(8_000);
    expect(b.bag.some((u) => u.makeIndex === 8888)).toBe(true);
  });

  it('re-plans immediately when walkTo switches targets while holding a stale path from a previous target', () => {
    const { bots, run } = setup({ hens: 0, target: 1 });
    run(200);
    const entry = [...(bots as unknown as { online: Map<string, { brain: import('./brain').BotBrain }> }).online.values()][0];
    const brain = entry.brain;
    const p = brain.p;
    p.queue.length = 0;
    p.envir.relocate(p, 20, 20);
    // Inject a stale non-empty path pointing far away from a previous target.
    brain.path = [{ x: 38, y: 38 }, { x: 39, y: 39 }];
    const res = brain.walkTo({ map: '0', x: 25, y: 20, near: 0 }, 500);
    expect(res).toBe('moving');
    // Must enqueue a valid step toward (25, 20) instead of freezing on stale (38, 38).
    expect(p.queue.length).toBeGreaterThan(0);
    expect(p.queue[0].x).toBeGreaterThan(20);
    expect(p.queue[0].y).toBe(20);
  });

  it('buys bundled potions when rich enough, keeps them on sales, and unbinds a bundle on low HP', () => {
    const bundleStd = {
      ...STD_POTION_HP,
      index: 250,
      name: '金创药(小)包',
      stdMode: 31,
      shape: 102,
      aniCount: 0,
      weight: 7,
      price: 200,
      ac: 0,
      ac2: 0,
    };
    const bundleShop = [
      '+0', '+31', '(@buy @sell)', '[@main]', '欢迎\\<买/@buy>\\', '[goods]', '金创药(小量) 30 1', '金创药(小)包 30 1',
    ].join('\n');
    const data = makeGameData({
      monsters: [HEN],
      stdItems: [...ALL_TEST_ITEMS, bundleStd],
      exp: TEST_EXP,
      unbind: new Map([[102, STD_POTION_HP.name]]),
      monGen: [{ line: 1, map: '0', x: 30, y: 46, monName: HEN.name, range: 6, count: 1, zenMs: 1000, missionRate: 0 }],
      merchants: [{ script: 'bshop', map: '0', x: 32, y: 30, name: '药店老板', flag: 0, appr: 0, isCastle: false }],
      marketScripts: new Map([['bshop-0', bundleShop]]),
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(5), data, db,
      spawnMaps: ['0'], safeZones: [{ map: '0', x: 30, y: 30 }], autoPickup: false, playerSpeed: 1.5,
      save: (name, s) => db.saveCharacter(name, s),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const step = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 20;
        bots.tick(now);
        world.tick(now);
      }
    };
    step(200);
    const entry = [...(bots as unknown as { online: Map<string, { brain: import('./brain').BotBrain }> }).online.values()][0];
    const p = entry.brain.p;
    p.level = 15;
    p.maxWeight = 200;
    p.gold = 5000;
    p.bag.length = 0;
    entry.brain.mode = 'shop';
    step(4_000);
    // Bought bundled HP potions (6-pack) instead of filling bag with 18 loose bottles.
    const bundlesBought = p.bag.filter((u) => p.stdItem(u.index)?.name === '金创药(小)包').length;
    expect(bundlesBought).toBeGreaterThanOrEqual(2);
    // Drop loose bottles and lower HP: bot must unbind one bundle into 6 bottles and drink one (leaving 5 loose).
    p.bag.splice(0, p.bag.length, ...p.bag.filter((u) => p.stdItem(u.index)?.name === '金创药(小)包'));
    const beforeBundles = p.bag.length;
    p.hp = Math.max(1, Math.floor(p.maxHp * 0.25));
    p.incHealth = 0;
    p.queue.length = 0;
    entry.brain.think(now + 200);
    const afterBundles = p.bag.filter((u) => p.stdItem(u.index)?.name === '金创药(小)包').length;
    const afterLoose = p.bag.filter((u) => p.stdItem(u.index)?.name === STD_POTION_HP.name).length;
    expect(afterBundles).toBe(beforeBundles - 1);
    expect(afterLoose).toBe(5);
    expect(p.incHealth).toBeGreaterThan(0);
  });

  it('walks through tame summons blocking a narrow doorway and picks up gold even under a locked item or stale lastHiter', () => {
    const { world, bots, run } = setup({ hens: 0, target: 1 });
    run(200);
    const entry = [...(bots as unknown as { online: Map<string, { brain: import('./brain').BotBrain }> }).online.values()][0];
    const p = entry.brain.p;
    const env = p.envir;
    p.envir.relocate(p, 20, 20);
    // Place a tame summon right on (21, 20) and target (21, 20) directly so the bot must step through the summon.
    const summon = world.regenMonster(HEN.name, env, 21, 20, 200)!;
    summon.master = p;
    p.queue.length = 0;
    entry.brain.walkTo({ map: '0', x: 21, y: 20, near: 0 }, 1000);
    expect(p.queue.length).toBeGreaterThan(0);
    world.tick(1_700);
    expect([p.x, p.y]).toEqual([21, 20]);

    // Stack another player's locked drop ON TOP of gold on (21, 20), and set a stale lastHiter from 10s ago.
    const other = world.enter({ name: '路人', account: 'a', job: 0, sex: 0, hair: 1, level: 1 }, { map: '0', x: 5, y: 5, dir: 0 }, () => {});
    const lockedDrop = { makeIndex: 9901, index: STD_BRONZE_SWORD.index, dura: STD_BRONZE_SWORD.duraMax, duraMax: STD_BRONZE_SWORD.duraMax };
    env.addItem({ id: 9901, x: 21, y: 20, name: STD_BRONZE_SWORD.name, looks: 0, count: 1, item: lockedDrop, owner: other, dropper: null, dropTick: 1_700, addTime: 1_700 }, 21, 20, 1_700);
    env.addItem({ id: 9902, x: 21, y: 20, name: '金币', looks: 0, count: 500, item: null, owner: p, dropper: null, dropTick: 1_700, addTime: 1_700 }, 21, 20, 1_700);
    const farMon = world.regenMonster(HEN.name, env, 45, 45, 1_700)!;
    p.lastHiter = farMon;
    p.struckTick = 1_700;
    const goldBefore = p.gold;
    p.queue.length = 0;
    entry.brain.think(12_000);
    expect(p.gold).toBe(goldBefore + 500);
  });

  it('buys large/super potion bundles for high-HP funded bots and drops cheap loose junk when bag is full', () => {
    const smallBundle = {
      ...STD_POTION_HP, index: 250, name: '金创药(小)包', stdMode: 31, shape: 102, aniCount: 0, weight: 7, price: 440, ac: 0, ac2: 0,
    };
    const bigPot = {
      ...STD_POTION_HP, index: 251, name: '金创药(特量)', stdMode: 0, shape: 0, weight: 4, price: 250, ac: 150, ac2: 0,
    };
    const bigBundle = {
      ...STD_POTION_HP, index: 252, name: '金创药(特)包', stdMode: 31, shape: 114, aniCount: 0, weight: 25, price: 1700, ac: 0, ac2: 0,
    };
    const priceyGear = { ...STD_BRONZE_SWORD, index: 253, name: '裁决之杖', price: 10_000, dc: 1, dc2: 1 };
    const shop = [
      '+0', '+31', '(@buy @sell)', '[@main]', '欢迎\\<买/@buy>\\', '[goods]', '金创药(小)包 30 1', '金创药(特)包 30 1',
    ].join('\n');
    const data = makeGameData({
      monsters: [HEN],
      stdItems: [...ALL_TEST_ITEMS, smallBundle, bigPot, bigBundle, priceyGear],
      exp: TEST_EXP,
      unbind: new Map([[102, STD_POTION_HP.name], [114, bigPot.name]]),
      monGen: [{ line: 1, map: '0', x: 30, y: 46, monName: HEN.name, range: 6, count: 1, zenMs: 1000, missionRate: 0 }],
      merchants: [{ script: 'lshop', map: '0', x: 32, y: 30, name: '药店老板', flag: 0, appr: 0, isCastle: false }],
      marketScripts: new Map([['lshop-0', shop]]),
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 30, y: 30 }, rng: createRng(9), data, db,
      spawnMaps: ['0'], safeZones: [{ map: '0', x: 30, y: 30 }], autoPickup: false, playerSpeed: 1.5,
      save: (name, s) => db.saveCharacter(name, s),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const step = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 20;
        bots.tick(now);
        world.tick(now);
      }
    };
    step(200);
    const entry = [...(bots as unknown as { online: Map<string, { brain: import('./brain').BotBrain }> }).online.values()][0];
    const p = entry.brain.p;
    p.level = 40;
    p.maxHp = 600;
    p.hp = 600;
    p.maxWeight = 350;
    p.gold = 50_000;
    p.bag.length = 0;
    entry.brain.mode = 'shop';
    step(4_000);
    // High-HP funded bot buys 金创药(特)包 (150 HP/bottle) instead of sticking to 金创药(小)包 (30 HP/bottle).
    expect(p.bag.some((u) => p.stdItem(u.index)?.name === '金创药(特)包')).toBe(true);
    expect(p.bag.some((u) => p.stdItem(u.index)?.name === '金创药(小)包')).toBe(false);

    // Fill bag to 43/46 with cheap meat + 1 pricey item, switch to hunt: trimBag drops cheap meat and keeps pricey gear!
    p.bag.push({ makeIndex: 7001, index: priceyGear.index, dura: priceyGear.duraMax, duraMax: priceyGear.duraMax });
    let mk = 7100;
    while (p.bag.length < 43) {
      p.bag.push({ makeIndex: mk++, index: STD_MEAT.index, dura: STD_MEAT.duraMax, duraMax: STD_MEAT.duraMax });
    }
    entry.brain.mode = 'hunt';
    p.queue.length = 0;
    entry.brain.think(now + 200);
    expect(p.bag.length).toBeLessThan(41);
    expect(p.bag.some((u) => u.makeIndex === 7001)).toBe(true);
    expect(entry.brain.mode).toBe('hunt');
  });

  it('persists and restores bot AI mode and hunting spot across server restart', () => {
    const { world, db, bots, run } = setup({ hens: 4, target: 1 });
    run(200);
    const before = [...(bots as unknown as { online: Map<string, { brain: import('./brain').BotBrain }> }).online.values()][0].brain;
    // Skip any random startup safe-zone idle break and let the bot pick its hunting spot.
    before.mode = 'hunt';
    before.p.queue.length = 0;
    before.think(2_000);
    const savedSpot = before.spot;
    expect(savedSpot).not.toBeNull();
    before.mode = 'travel';
    bots.shutdown();
    expect(db.getBotState(before.p.name)).toBeDefined();

    // New BotManager (simulating server restart) reloads the exact saved mode and hunting spot.
    const bots2 = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 5_000 });
    for (let t = 5_000; t < 5_100; t += 20) {
      bots2.tick(t);
      world.tick(t);
    }
    const after = [...(bots2 as unknown as { online: Map<string, { brain: import('./brain').BotBrain }> }).online.values()][0].brain;
    expect(after.mode).toBe('travel');
    expect(after.spot?.map).toBe(savedSpot!.map);
    expect(after.spot?.monster.name).toBe(savedSpot!.monster.name);
  });

  it('buys a 地牢逃脱卷 from a dead-end room vendor (Q004) and uses it to escape to home', () => {
    const scrollStd = {
      ...STD_POTION_HP, index: 260, name: '地牢逃脱卷', stdMode: 3, shape: 1, weight: 1, price: 100, ac: 0, ac2: 0,
    };
    const vendorScript = [
      '+3', '(@buy @sell)', '%100', '[@main]', '买卷轴\\<买/@buy>\\', '[goods]', '地牢逃脱卷 20 1',
    ].join('\n');
    const data = makeGameData({
      monsters: [HEN],
      stdItems: [...ALL_TEST_ITEMS, scrollStd],
      exp: TEST_EXP,
      monGen: [{ line: 1, map: '0', x: 30, y: 30, monName: HEN.name, range: 6, count: 4, zenMs: 1000, missionRate: 0 }],
      merchants: [{ script: 'Q004vendor', map: 'Q004', x: 14, y: 8, name: '尸王殿小贩', flag: 0, appr: 3, isCastle: false }],
      marketScripts: new Map([['q004vendor-q004', vendorScript]]),
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: (m) => parseMap(buildMapBytes(m === 'Q004' ? 30 : 60, m === 'Q004' ? 30 : 60)),
      home: { map: '0', x: 30, y: 30 }, rng: createRng(11), data, db,
      spawnMaps: ['0'], safeZones: [{ map: '0', x: 30, y: 30 }], autoPickup: false, playerSpeed: 1.5,
      save: (name, s) => db.saveCharacter(name, s),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const step = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 20;
        bots.tick(now);
        world.tick(now);
      }
    };
    step(200);
    const entry = [...(bots as unknown as { online: Map<string, { brain: import('./brain').BotBrain }> }).online.values()][0];
    const p = entry.brain.p;
    // Place the bot inside dead-end Q004 with 0 scrolls and enough gold, wanting to go back to town.
    world.spaceMove(p, 'Q004', 14, 14, now);
    p.gold = 1000;
    p.bag.length = 0;
    entry.brain.mode = 'town';
    step(8_000);
    // Bot walked to 尸王殿小贩 at (14, 8), bought 地牢逃脱卷, read it, and escaped back to map '0'.
    expect(p.envir.name).toBe('0');
  });

  it('a bot that lands on the exit gate of a small room (恶魔监牢 B346) steps off and back on to leave', () => {
    // Like B346: the door from town lands on the room's own exit gate (5,18), and the cell below it is a wall,
    // so the gate fires only after one step off and one step back on.
    const data = makeGameData({
      monsters: [HEN],
      stdItems: [...ALL_TEST_ITEMS],
      exp: TEST_EXP,
      monGen: [{ line: 1, map: '0', x: 30, y: 30, monName: HEN.name, range: 6, count: 4, zenMs: 1000, missionRate: 0 }],
      mapInfo: parseMapInfo(['[0 town 0]', '[R1 room 0]', '0 40,40 -> R1 5,18', 'R1 5,18 -> 0 40,41'].join('\n')),
    });
    const wall: Record<string, { bkImg: number }> = {};
    for (let x = 0; x < 12; x++) wall[`${x},19`] = { bkImg: 0x8000 };
    const db = new Database(':memory:');
    const world = new World({
      loadMap: (m) => parseMap(m === 'R1' ? buildMapBytes(12, 20, wall) : buildMapBytes(60, 60)),
      home: { map: '0', x: 30, y: 30 }, rng: createRng(4), data, db,
      spawnMaps: ['0'], safeZones: [{ map: '0', x: 30, y: 30 }], autoPickup: false, playerSpeed: 1.5,
      save: (name, s) => db.saveCharacter(name, s),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const step = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 20;
        bots.tick(now);
        world.tick(now);
      }
    };
    step(200);
    const p = [...world.players].find((o) => o.bot)!;
    const brain = bots.brainOf(p)! as unknown as { mode: string; nextIdleCheck: number };
    brain.mode = 'hunt';
    brain.nextIdleCheck = Number.POSITIVE_INFINITY; // no break (发呆) in this test
    world.spaceMove(p, 'R1', 5, 18, now);
    expect([p.envir.name, p.x, p.y]).toEqual(['R1', 5, 18]);
    step(3_000);
    expect(p.envir.name).toBe('0');
    // In again a minute later: it steps off and leaves again (the old bounce is over).
    step(60_000);
    world.spaceMove(p, 'R1', 5, 18, now);
    step(3_000);
    expect(p.envir.name).toBe('0');
  });

  it('a bot with no spot to hunt waits a few seconds before it looks for a spot again', () => {
    const { run } = setup(); // no monsters: pickSpot finds nothing
    const proto = BotBrain.prototype as unknown as { respotTaste: (...a: unknown[]) => unknown };
    const spy = vi.spyOn(proto, 'respotTaste');
    run(200);
    spy.mockClear();
    run(10_000);
    // A think comes every 150-250 ms (about 50 in 10 s); with the retry delay of 3-5 s only a few are picks.
    expect(spy.mock.calls.length).toBeLessThanOrEqual(4);
    spy.mockRestore();
  });
});

describe('summarize', () => {
  it('gives the mean and the percentiles', () => {
    expect(summarize([])).toEqual({ n: 0, mean: 0, p10: 0, p50: 0, p90: 0, max: 0 });
    expect(summarize([5, 1, 3, 2, 4, 6, 7, 8, 9, 10])).toEqual({ n: 10, mean: 5.5, p10: 2, p50: 6, p90: 10, max: 10 });
  });
});
