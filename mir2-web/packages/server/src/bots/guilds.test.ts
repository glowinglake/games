// Bot guilds: the errand rules, and on a small world a leader founds a guild at the 国王 NPC and a bot joins it.
import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { SABUK_DOOR_POS } from '@mir2/shared/game/social';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData, type MonsterDef } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS } from '../testing/monsterDefs';
import { World } from '../game/world';
import { BotManager } from './botManager';
import {
  BOT_GUILD_COST, BOT_SIEGE_GOLD, KING_NPC, guildSavings, makeGuildName, nextErrand, willJoin, type GuildFacts,
} from './guilds';
import type { Personality } from './personality';

const pers = (o: Partial<Personality> = {}): Personality => ({ focus: 'level', brawler: false, talk: 'normal', leader: false, ...o });
const facts = (o: Partial<GuildFacts> = {}): GuildFacts => ({
  name: '张三', pers: pers(), level: 30, gold: 0, guild: null, isChief: false, members: 0, castleOwner: '', underWar: false,
  warGuilds: new Set(), signedUp: false, atWarWith: 0, rivals: [], chiefNear: null, pick: () => 0, ...o,
});

describe('bot guild errands', () => {
  it('a leader founds a guild at level 25 with the bot cost; others do not', () => {
    expect(nextErrand(facts({ pers: pers({ leader: true }), level: 25, gold: BOT_GUILD_COST.gold }))).toEqual({ kind: 'build' });
    expect(nextErrand(facts({ pers: pers({ leader: true }), level: 24, gold: 99_999 }))).toBeNull();
    expect(nextErrand(facts({ level: 40, gold: 99_999 }))).toBeNull();
    expect(guildSavings(facts({ pers: pers({ leader: true }), level: 20 }))).toBe(BOT_GUILD_COST.gold);
  });

  it('a chief with 5 members signs up for the siege; a 好战 chief declares war; a siege comes first', () => {
    const chief = { guild: '龙虎盟', isChief: true, members: 5, level: 30, gold: BOT_SIEGE_GOLD };
    expect(nextErrand(facts(chief))).toEqual({ kind: 'signup' });
    expect(nextErrand(facts({ ...chief, signedUp: true }))).toBeNull();
    expect(nextErrand(facts({ ...chief, castleOwner: '龙虎盟' }))).toBeNull();
    expect(nextErrand(facts({ ...chief, signedUp: true, pers: pers({ brawler: true }), rivals: ['青云阁'] }))).toEqual({ kind: 'war', guild: '青云阁' });
    expect(nextErrand(facts({ ...chief, underWar: true, warGuilds: new Set(['龙虎盟']) }))).toEqual({ kind: 'siege' });
    expect(nextErrand(facts({ guild: '龙虎盟', level: 21, underWar: true, warGuilds: new Set(['龙虎盟']) }))).toBeNull();
  });

  it('a guild-less bot joins a chief near it unless it is a loner', () => {
    const names = Array.from({ length: 40 }, (_, i) => `机${i}`);
    const joiners = names.filter((n) => nextErrand(facts({ name: n, chiefNear: '王五' }))?.kind === 'join');
    expect(joiners.length).toBeGreaterThan(20);
    expect(joiners.length).toBeLessThan(40);
    expect(willJoin('任何', pers({ leader: true }))).toBe(false);
  });

  it('guild names are free and valid', () => {
    const taken = new Set<string>();
    const rng = createRng(5);
    for (let i = 0; i < 30; i++) {
      const n = makeGuildName(rng, (x) => taken.has(x))!;
      expect(taken.has(n)).toBe(false);
      taken.add(n);
    }
  });
});

describe('bot guilds in a world', () => {
  it('a leader walks to the 国王 NPC, founds a guild; a bot near the chief walks to it and joins', () => {
    const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: KING_NPC.map, x: 20, y: 40 }, rng: createRng(3), data, db,
      spawnMaps: [], save: (name, s) => db.saveCharacter(name, s),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 2, wallClock: () => 0 });
    let now = 0;
    const run = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 10;
        bots.tick(now);
        world.tick(now);
      }
    };
    run(500);
    const [a, b] = [...world.players].filter((p) => p.bot);
    const brainA = bots.brainOf(a)!;
    const brainB = bots.brainOf(b)!;
    Object.assign(brainA.pers, { leader: true });
    Object.assign(brainB.pers, { leader: false });
    for (const p of [a, b]) {
      p.level = p === a ? 26 : 22;
      p.gold = p === a ? 20_000 : 100;
    }
    run(45_000);
    const gm = world.guildMgr;
    const ga = gm.guildOfPlayer(a.name);
    expect(ga?.rankNo).toBe(1);
    // A bot with spare gold also buys levels on its town visits (brain.ts buyGoldLevel).
    expect(a.gold).toBe(20_000 - BOT_GUILD_COST.gold - bots.stats().goldLevels.gold);
    expect(willJoin(b.name, brainB.pers)).toBe(true); // seed 3 makes a joiner
    run(60_000);
    expect(gm.guildOfPlayer(b.name)?.guild.name).toBe(ga!.guild.name);
  });

  it('in a siege, bots of the owner and an attacking guild go to the palace and fight each other', () => {
    const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0150', x: 30, y: 40 }, rng: createRng(4), data, db,
      spawnMaps: [], save: (name, s2) => db.saveCharacter(name, s2),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 2, wallClock: () => 0 });
    let now = 0;
    const run = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 10;
        bots.tick(now);
        world.tick(now);
      }
    };
    run(500);
    const [a, b] = [...world.players].filter((p) => p.bot);
    for (const p of [a, b]) p.level = 30;
    world.guildMgr.testAssignGuild(a, '甲盟', true);
    world.guildMgr.testAssignGuild(b, '乙盟', true);
    world.castleMgr.setOwnerGuild('甲盟');
    world.castleMgr.startWar(now, { guilds: ['乙盟'], captureDelayMs: 600_000 });
    const hp = [a.hp, b.hp];
    run(60_000);
    expect([bots.brainOf(a)!.mode, bots.brainOf(b)!.mode].some((m) => m === 'siege')).toBe(true);
    expect(a.hp < hp[0] || b.hp < hp[1] || a.death || b.death).toBe(true);
  });

  it('when SabukDoor is closed on map 3, attackers go straight to SabukDoor without blacklisting palace gates', () => {
    const sabukDoorDef: MonsterDef = {
      name: 'SabukDoor', race: 110, raceImg: 99, appr: 900, level: 99, undead: false, coolEye: 0, exp: 1,
      hp: 500, mp: 0, ac: 0, mac: 0, dc: 0, dcMax: 0, speed: 15, hit: 10, walkSpeed: 1000, walkStep: 1, walkWait: 0, attackSpeed: 1000,
    };
    const data = Object.assign(makeGameData({ monsters: [sabukDoorDef], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP }), {
      mapInfo: parseMapInfo(['[3 盟重省 0]', '[0150 沙城皇宫 0]', '3 670,320 -> 0150 13,19'].join('\n')),
    });
    const db = new Database(':memory:');
    const world = new World({
      loadMap: (m) => parseMap(m === '3' ? buildMapBytes(700, 360) : buildMapBytes(40, 40)),
      home: { map: '3', x: 672, y: 360 }, rng: createRng(5), data, db,
      spawnMaps: [], save: (name, s2) => db.saveCharacter(name, s2),
    });
    const bots = new BotManager({ world, db, speed: 1, defaultTarget: 1, wallClock: () => 0 });
    let now = 0;
    const run = (ms: number): void => {
      for (const end = now + ms; now < end;) {
        now += 20;
        bots.tick(now);
        world.tick(now);
      }
    };
    run(200);
    const [a] = [...world.players].filter((p) => p.bot);
    a.level = 30;
    world.guildMgr.testAssignGuild(a, '攻城盟', true);
    world.castleMgr.setOwnerGuild('守城盟');
    world.castleMgr.startWar(now, { guilds: ['攻城盟'], captureDelayMs: 600_000 });
    const door = world.castleMgr.mainDoor!;
    expect(door).toBeTruthy();
    expect(door.doorOpen).toBe(false);
    const hpBefore = door.hp;
    run(10_000);
    expect(bots.brainOf(a)!.mode).toBe('siege');
    expect(Math.max(Math.abs(a.x - SABUK_DOOR_POS.x), Math.abs(a.y - SABUK_DOOR_POS.y))).toBeLessThanOrEqual(4);
    expect(door.hp).toBeLessThan(hpBefore);
  });
});
