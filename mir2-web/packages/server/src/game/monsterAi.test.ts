import { describe, expect, it } from 'vitest';
import { POISON_STONE, STATE_STONE_MODE, STATE_TRANSPARENT } from '@mir2/shared/game/magic';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import {
  ET_DIGOUTZOMBI, ET_SCULPEICE, SM_716, SM_ALIVE, SM_DIGDOWN, SM_DIGUP, SM_FLYAXE, SM_HIT, SM_LIGHTING, SM_STRUCK,
} from '@mir2/shared/protocol/idents';
import { createRng, type Rng } from '@mir2/shared/util/rng';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { parseNpcScript } from '@mir2/shared/game/npcScript';
import { makeGameData, type MonsterDef } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { SHINSU } from '../testing/monsterDefs';
import { isProperTarget } from './attack';
import type { Creature } from './creature';
import { die } from './death';
import { Envir } from './envir';
import { Monster } from './monster';
import { Npc } from './npc';
import { closeCastleDoor, openCastleDoor } from './monsterAi';
import type { LifeHost } from './life';
import { Player } from './player';

const defBase: Omit<MonsterDef, 'name' | 'race' | 'raceImg' | 'appr'> = {
  level: 20, undead: false, coolEye: 0, exp: 100, hp: 200, mp: 0, ac: 0, mac: 0, dc: 10, dcMax: 10,
  speed: 10, hit: 10, walkSpeed: 200, walkStep: 1, walkWait: 0, attackSpeed: 200,
};

const def = (name: string, race: number, raceImg: number, appr = 0, o: Partial<MonsterDef> = {}): MonsterDef => ({
  ...defBase, name, race, raceImg, appr, ...o,
});

function envSetup(monsters: MonsterDef[] = [], rng: Rng = createRng(1)) {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40, {}))));
  const ghosts: Creature[] = [];
  const host: LifeHost = {
    die: (c, now) => die(ctx, c, now, () => {}),
    makeGhost: (c) => { c.ghost = true; ghosts.push(c); envir.remove(c); },
  };
  const data = makeGameData({ monsters, stdItems: [], exp: TEST_EXP });
  const ctx = fakeContext(rng, data);
  const player = new Player(1, { name: 'Hero', account: 'a', job: 0, sex: 0, hair: 1, level: 30 }, envir, 10, 10, 0, () => {});
  envir.add(player);
  return { envir, host, ghosts, ctx, player };
}

describe('M6 monster & guard AI', () => {
  it('Trainer (55) never moves or attacks and heals back to full HP', () => {
    const { envir, host, ctx, player } = envSetup();
    const tr = new Monster(2, def('练功师', 55, 19, 72, { hp: 9999 }), envir, 11, 10, 2, 0);
    envir.add(tr);
    tr.hp = 5000;
    tr.searchViewRange();
    tr.run(ctx, host, 1000);
    expect([tr.hp, tr.x, tr.y, player.hp]).toEqual([9999, 11, 10, player.maxHp]);
  });

  it('SuperGuard (11) & ArcherGuard (112) strike red PK players and non-castle monsters, Archer uses SM_FLYAXE', () => {
    const { envir, host, ctx, player } = envSetup();
    player.pkPoint = 250; // red name >= PKLevel 2
    player.hp = player.maxHp = 500;
    const sg = new Monster(2, def('大刀卫士', 11, 12, 0, { dc: 50, dcMax: 50 }), envir, 15, 15, 4, 0);
    const ag = new Monster(3, def('弓箭守卫', 112, 45, 71, { dc: 20, dcMax: 20 }), envir, 16, 10, 6, 0);
    envir.add(sg);
    envir.add(ag);
    sg.searchViewRange();
    ag.searchViewRange();
    sg.run(ctx, host, 500);
    ag.run(ctx, host, 500);
    ctx.runDue(2000);
    expect([sg.x, sg.y]).toEqual([15, 15]);
    expect(ctx.refs.some((r) => r.from === ag && r.m.ident === SM_FLYAXE)).toBe(true);
    expect(ctx.refs.some((r) => r.from === sg && r.m.ident === SM_HIT)).toBe(true);
    expect(player.hp).toBeLessThan(500);
  });

  it('town ArcherGuards (112) do not shoot each other or plain monsters (ObjMon2.pas:828-890)', () => {
    const { envir, host, ctx } = envSetup();
    const a1 = new Monster(3, def('弓箭守卫', 112, 45, 71, { dc: 20, dcMax: 20 }), envir, 16, 10, 6, 0);
    const a2 = new Monster(4, def('弓箭守卫', 112, 45, 71, { dc: 20, dcMax: 20 }), envir, 20, 10, 2, 0);
    const hen = new Monster(5, def('鸡', 81, 10, 160, { hp: 50 }), envir, 18, 12, 0, 0);
    for (const m of [a1, a2, hen]) envir.add(m);
    for (const m of [a1, a2]) {
      m.searchViewRange();
      m.run(ctx, host, 500);
    }
    expect([a1.target?.id ?? null, a2.target?.id ?? null]).toEqual([null, null]);
    expect(ctx.refs.some((r) => r.m.ident === SM_FLYAXE)).toBe(false);
    // A monster that attacks an archer guard becomes a target of every archer guard; so does the last hitter.
    hen.target = a2;
    a1.run(ctx, host, 2000);
    expect(a1.target?.id).toBe(hen.id);
    hen.target = null;
    a2.lastHiter = hen;
    a2.run(ctx, host, 4000);
    expect(a2.target?.id).toBe(hen.id);
  });

  it('SpitSpider (82), DualAxeMonster (87), GasMothMonster (105) & LightingZombi (94) use special attacks', () => {
    const { envir, host, ctx, player } = envSetup([], scriptedRng(Array(20).fill(0)));
    player.hp = player.maxHp = 500;
    player.statusTimes[STATE_TRANSPARENT] = 20;
    player.hideMode = true;

    const moth = new Monster(2, def('楔蛾', 105, 52, 39, { dc: 10, dcMax: 10 }), envir, 11, 10, 6, 0);
    const axe = new Monster(3, def('掷斧骷髅', 87, 19, 32, { dc: 15, dcMax: 15 }), envir, 14, 10, 6, 0);
    const zom = new Monster(4, def('电僵尸', 94, 40, 50, { dc: 12, dcMax: 12 }), envir, 14, 14, 7, 0);
    const spit = new Monster(5, def('剧毒蜘蛛', 82, 19, 163, { dc: 8, dcMax: 8 }), envir, 12, 10, 6, 0);
    for (const m of [moth, axe, zom, spit]) {
      envir.add(m);
      m.searchViewRange();
      m.target = player;
      m.run(ctx, host, 1000);
    }
    ctx.runDue(3000);
    expect(player.statusTimes[POISON_STONE]).toBe(5);
    expect(ctx.refs.some((r) => r.from === axe && r.m.ident === SM_FLYAXE)).toBe(true);
    expect(ctx.refs.some((r) => r.from === zom && r.m.ident === SM_LIGHTING)).toBe(true);
    expect(ctx.refs.some((r) => r.from === spit && r.m.ident === SM_HIT)).toBe(true);
    expect(ctx.refs.some((r) => r.from === player && r.m.ident === SM_STRUCK)).toBe(true);
  });

  it('StickMonster (85), DigOutZombi (95), ScultureMonster (101) & ZumaKing (102) emerge/melt and spawn events', () => {
    const zumaAdd = def('祖玛雕像', 101, 47, 61);
    const { envir, host, ctx, player } = envSetup([zumaAdd]);
    const stick = new Monster(2, def('食人花', 85, 29, 25), envir, 11, 10, 0, 0);
    const dig = new Monster(3, def('爬行僵尸', 95, 41, 50), envir, 12, 10, 0, 0);
    const statueA = new Monster(4, zumaAdd, envir, 11, 11, 0, 0);
    const statueB = new Monster(5, zumaAdd, envir, 15, 11, 0, 0);
    const king = new Monster(6, def('祖玛教主', 102, 49, 63, { hp: 1000 }), envir, 10, 12, 0, 0);

    for (const m of [stick, dig, statueA, statueB, king]) {
      envir.add(m);
      m.searchViewRange();
    }
    expect(isProperTarget(player, stick, 0, ctx)).toBe(false);
    expect(isProperTarget(player, statueA, 0, ctx)).toBe(false);
    expect((statueA.charStatusEx & STATE_STONE_MODE) !== 0).toBe(true);

    for (const m of [stick, dig, statueA, king]) m.run(ctx, host, 1000);
    expect([stick.fixedHideMode, dig.fixedHideMode, statueA.stoneMode, statueB.stoneMode, king.stoneMode]).toEqual([
      false, false, false, false, false,
    ]);
    expect(ctx.events.map((e) => e.type)).toEqual([ET_DIGOUTZOMBI, ET_SCULPEICE]);
    expect(ctx.refs.filter((r) => r.m.ident === SM_DIGUP).length).toBeGreaterThanOrEqual(4);

    // King summons Zuma adds when damaged past a 20% threshold.
    king.hp = 700;
    king.run(ctx, host, 2000);
    expect(ctx.spawned.length).toBeGreaterThan(0);

    // StickMonster retreats underground when player moves away.
    envir.relocate(player, 30, 30);
    stick.target = null;
    stick.searchViewRange();
    stick.run(ctx, host, 2000);
    expect(stick.fixedHideMode).toBe(true);
    expect(ctx.refs.some((r) => r.from === stick && r.m.ident === SM_DIGDOWN)).toBe(true);
  });

  it('a melting ScultureMonster (101) skips an NPC in range (it has no monster def)', () => {
    const zumaAdd = def('祖玛雕像', 101, 47, 61);
    const { envir, host, ctx } = envSetup([zumaAdd]);
    const npc = new Npc(9, '老兵', envir, 13, 11, 0, 0, parseNpcScript('[@main]\nhi', false), false);
    envir.add(npc);
    const statue = new Monster(4, zumaAdd, envir, 11, 11, 0, 0);
    const other = new Monster(5, zumaAdd, envir, 15, 11, 0, 0);
    for (const m of [statue, other]) {
      envir.add(m);
      m.searchViewRange();
    }
    expect(() => statue.run(ctx, host, 1000)).not.toThrow();
    expect([statue.stoneMode, other.stoneMode]).toEqual([false, false]);
  });

  it('ZilKinZombi (96) delays ghosting while dead and revives once at half maxHP and exp', () => {
    const { envir, host, ghosts, ctx, player } = envSetup([], scriptedRng([0, 0, 0, 0, 0, 0, 0, 0]));
    const z = Monster.create(ctx, 2, def('僵尸3', 96, 42, 51, { hp: 200, exp: 100 }), envir, 11, 10, 0);
    expect(z.reviveCount).toBe(1);
    envir.add(z);
    z.searchViewRange();
    z.lastHiter = player;
    z.hp = 0;
    host.die(z, 1000);
    expect(z.death).toBe(true);

    // Beyond normal MAKE_GHOST_MS (5s), should NOT ghost while revive is pending (4 + 0 = 4s here, wait before 5s).
    z.reviveAt = 80_000;
    z.run(ctx, host, 15_000);
    expect(ghosts).toEqual([]);
    expect(z.death).toBe(true);

    z.run(ctx, host, 80_000);
    expect([z.death, z.maxHp, z.hp, z.exp, z.reviveCount]).toEqual([false, 100, 100, 50, 0]);
    expect(ctx.refs.some((r) => r.from === z && r.m.ident === SM_ALIVE)).toBe(true);
  });

  it('BeeQueen (103), CentipedeKing (107), BigHeart (115) & ExplosionSpider (117)', () => {
    const bat = def('蝙蝠', 81, 31, 42);
    const { envir, host, ctx, player } = envSetup([bat]);
    player.hp = player.maxHp = 500;
    const queen = new Monster(2, def('角蝇', 103, 43, 41), envir, 12, 12, 0, 0);
    const cent = new Monster(3, def('触龙神', 107, 33, 140, { dc: 20, dcMax: 20 }), envir, 11, 11, 0, 0);
    const heart = new Monster(4, def('赤月恶魔', 115, 34, 131, { dc: 25, dcMax: 25 }), envir, 20, 10, 0, 0);
    const boom = new Monster(5, def('爆裂蜘蛛', 117, 36, 133, { dc: 30, dcMax: 30 }), envir, 10, 11, 0, 0);
    for (const m of [queen, cent, heart, boom]) {
      envir.add(m);
      m.searchViewRange();
    }
    queen.run(ctx, host, 1000);
    cent.run(ctx, host, 1000); // emerge
    cent.run(ctx, host, 5000); // AoE breath
    heart.run(ctx, host, 1000);
    boom.target = player;
    boom.run(ctx, host, 1000);
    ctx.runDue(10_000);
    expect(ctx.spawned.map((s) => s.name)).toContain('蝙蝠');
    expect(cent.fixedHideMode).toBe(false);
    expect(ctx.refs.some((r) => r.from === heart && r.m.ident === SM_716)).toBe(true);
    expect(boom.death).toBe(true);
    expect(player.hp).toBeLessThan(500);
  });

  it('Shinsu (113) morphs into Warrior Shinsu (114) in combat and reverts after 60s idle, keeping summon speed and DC scaling', () => {
    const sh1 = def('神兽1', 114, 55, 171, { dc: 12, dcMax: 30, hp: 300 });
    const { envir, host, ctx, player } = envSetup([SHINSU, sh1]);
    (ctx as { taoist?: { maxSummons: number; summonsPerCast: number; speed: number; summonAttackSpeed: number; summonDcMult: number } }).taoist = {
      maxSummons: 10,
      summonsPerCast: 2,
      speed: 2,
      summonAttackSpeed: 3,
      summonDcMult: 5,
    };
    const sh = new Monster(2, SHINSU, envir, 11, 10, 0, 0);
    sh.master = player;
    sh.slaveMakeLevel = 3;
    sh.slaveDcMult = 5;
    sh.recalcAbility();
    sh.applySlaveSpeeds(ctx.taoist);
    player.slaves.push(sh);
    envir.add(sh);

    const enemy = new Monster(3, def('稻草人', 83, 18, 27), envir, 12, 10, 0, 0);
    envir.add(enemy);
    sh.target = enemy;
    sh.run(ctx, host, 1000);
    const war = player.slaves[0] as Monster;
    expect(war.def.race).toBe(114);
    expect(ctx.spawned[0]?.name).toBe('神兽1');
    // lv 3 base: hit 1200 / 3 = 400 ms, walk 350 / 2 = 175 ms; DC lo 12 * 5 = 60, hi 30 * 5 = 150.
    expect([war.nextHitTime, war.walkSpeed]).toEqual([400, 175]);
    expect(war.dc).toEqual({ lo: 60, hi: 150 });

    war.target = null;
    war.run(ctx, host, 65_000);
    const idle = player.slaves[0] as Monster;
    expect(idle.def.race).toBe(113);
    expect([idle.nextHitTime, idle.walkSpeed]).toEqual([400, 175]);
    expect(idle.dc).toEqual({ lo: 30, hi: 100 });
  });

  it('SabukDoor (110) & SabukW1 (111) block/free cells on open, close and destruction', () => {
    const { envir, host, ctx } = envSetup();
    const door = new Monster(2, def('SabukDoor', 110, 99, 900, { hp: 1000 }), envir, 20, 20, 0, 0);
    const wall = new Monster(3, def('SabukW1', 111, 98, 901, { hp: 500 }), envir, 15, 15, 0, 0);
    envir.add(door);
    envir.add(wall);

    // Closed door blocks gate cell (20,20) and pillars; alive wall blocks (15,15) and starts stoneMode=true.
    expect([envir.canWalk(20, 20), envir.canWalk(20, 18), envir.canWalk(15, 15), wall.stoneMode]).toEqual([false, false, false, true]);

    openCastleDoor(ctx, door);
    expect([door.doorOpen, door.dir, envir.canWalk(20, 20), envir.canWalk(20, 18)]).toEqual([true, 7, true, false]);

    closeCastleDoor(ctx, door);
    expect([door.doorOpen, door.dir, envir.canWalk(20, 20)]).toEqual([false, 0, false]);

    // Destroying gate frees ALL 9 cells including pillars, and corpse does not ghost.
    door.hp = 0;
    host.die(door, 1000);
    door.run(ctx, host, 10_000);
    expect([door.ghost, envir.canWalk(20, 20), envir.canWalk(20, 18)]).toEqual([false, true, true]);

    wall.hp = 0;
    host.die(wall, 1000);
    wall.run(ctx, host, 10_000);
    expect([wall.ghost, envir.canWalk(15, 15)]).toEqual([false, true]);
  });
});
