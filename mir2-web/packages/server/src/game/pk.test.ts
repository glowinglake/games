import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import {
  NAME_COLOR_PK1, NAME_COLOR_PK2, NAME_COLOR_PK_FLAG, NAME_COLOR_WHITE, HUMAN_PK_MAX_POINTS, HUMAN_PK_STEP_MS, PK_DECAY_MS, PK_FLAG_MS, PK_PER_MURDER,
  RED_HOME,
} from '@mir2/shared/game/social';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  AREA_SAFE, HAM_ALL, HAM_GROUP, HAM_GUILD, HAM_PEACE, HAM_PKATTACK, SM_AREASTATE, SM_CHANGENAMECOLOR,
  SM_SYSMESSAGE,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { STD_CANDLE, STD_SWORD } from '../testing/monsterDefs';
import { actorNameColorFor, changeAttackMode, inSafeZone, isProperFriend, isProperTarget, pkRun, syncAreaState } from './pk';
import type { Creature } from './creature';
import { die } from './death';
import { dropUseItemsOnDeath, scatterBagItems } from './drops';
import { Envir } from './envir';
import { clientCreateGroup, resetGroupState, setAllowGroup } from './group';
import { Player } from './player';
import { World } from './world';

function setup(mapName = '0', opts: { levelA?: number; levelB?: number; safe?: boolean } = {}) {
  const mapInfo = parseMapInfo(opts.safe ? `[${mapName} 安全图 0] SAFE\n` : '');
  const data = Object.assign(makeGameData({ monsters: [], stdItems: [STD_SWORD, STD_CANDLE], exp: TEST_EXP }), { mapInfo });
  const envir = new Envir<Creature>(mapName, walkGridFromMap(parseMap(buildMapBytes(50, 50))));
  const sentA: GameMessage[] = [];
  const sentB: GameMessage[] = [];
  const a = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: opts.levelA ?? 20 }, envir, 10, 10, 0,
    (m) => sentA.push(m), 0, (i) => data.stdByIndex.get(i));
  const b = new Player(2, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: opts.levelB ?? 20 }, envir, 11, 10, 4,
    (m) => sentB.push(m), 0, (i) => data.stdByIndex.get(i));
  envir.add(a);
  envir.add(b);
  const ctx = fakeContext(createRng(1), data);
  return { envir, a, b, sentA, sentB, ctx };
}

describe('PK modes, safe zones and protection rules', () => {
  it('detects safe zone via SAFE map flag and town StartPoint circles', () => {
    const { a, envir, ctx } = setup('0');
    expect(inSafeZone(a, ctx)).toBe(false);
    // Bikou safe zone (333, 268) radius 10
    const wide = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(400, 400))));
    const townPlayer = new Player(3, { name: 'Town', account: 't', job: 0, sex: 0, hair: 3, level: 1 }, wide, 333, 268, 0, () => {});
    expect(inSafeZone(townPlayer, ctx)).toBe(true);
    townPlayer.x = 344;
    expect(inSafeZone(townPlayer, ctx)).toBe(false);

    const safeMap = setup('0162', { safe: true });
    expect(inSafeZone(safeMap.a, safeMap.ctx)).toBe(true);
    syncAreaState(safeMap.ctx, safeMap.a);
    expect(safeMap.sentA.at(-1)).toMatchObject({ ident: SM_AREASTATE, recog: AREA_SAFE });
    void envir;
  });

  it('cycles @AttackMode and gates PVP targeting per mode and protection rules', () => {
    const { a, b, sentA, ctx } = setup();
    expect(a.attackMode).toBe(HAM_ALL);
    expect(isProperTarget(a, b, 0, ctx)).toBe(true);

    changeAttackMode(a); // -> PEACE
    expect(a.attackMode).toBe(HAM_PEACE);
    expect(decodeString(sentA.at(-1)!.body)).toBe('[攻击模式: 和平攻击]');
    expect(isProperTarget(a, b, 0, ctx)).toBe(false);

    changeAttackMode(a); // -> GROUP
    expect(a.attackMode).toBe(HAM_GROUP);
    setAllowGroup(b, true);
    clientCreateGroup((n) => (n === 'Bob' ? b : null), a, 'Bob');
    expect(isProperTarget(a, b, 0, ctx)).toBe(false);
    expect(isProperFriend(a, b, ctx)).toBe(true);
    resetGroupState(a);

    changeAttackMode(a); // -> GUILD
    expect(a.attackMode).toBe(HAM_GUILD);
    const gCtx = Object.assign(fakeContext(createRng(1), ctx.data), {
      guildRelation: () => 1 as const,
    });
    expect(isProperTarget(a, b, 0, gCtx)).toBe(false);
    expect(isProperFriend(a, b, gCtx)).toBe(true);

    changeAttackMode(a); // -> PKATTACK
    expect(a.attackMode).toBe(HAM_PKATTACK);
    expect(isProperTarget(a, b, 0, ctx)).toBe(false); // white vs white blocked
    b.pkPoint = 200;
    expect(isProperTarget(a, b, 0, ctx)).toBe(true); // white vs red allowed
    a.pkPoint = 200;
    expect(isProperTarget(a, b, 0, ctx)).toBe(false); // red vs red blocked

    changeAttackMode(a); // wraps to ALL
    expect(a.attackMode).toBe(HAM_ALL);
  });

  it('enforces level 10 newbie red-PK shield and 3s map-move grace', () => {
    const { a, b, ctx } = setup('0', { levelA: 25, levelB: 10 });
    a.pkPoint = 200;
    expect(isProperTarget(a, b, 5000, ctx)).toBe(false);
    expect(isProperTarget(b, a, 5000, ctx)).toBe(false);

    a.pkPoint = 0;
    b.mapMoveTick = 5000;
    expect(isProperTarget(a, b, 6500, ctx)).toBe(false);
    expect(isProperTarget(a, b, 8000, ctx)).toBe(true);
  });
});

describe('Self-defence flag, murder PK points, weapon curse and red drops', () => {
  it('flags an innocent attacker for 60s and clears flag on expiry; self-defence does not flag victim', () => {
    const { a, b, sentA, ctx } = setup();
    b.onStruck(ctx, a, 1000);
    expect(a.pkFlag).toBe(true);
    expect(actorNameColorFor(b, a, ctx)).toBe(NAME_COLOR_PK_FLAG);
    expect(sentA.some((m) => m.ident === SM_CHANGENAMECOLOR && m.param === NAME_COLOR_PK_FLAG)).toBe(true);

    // Self-defence back from flagged b does NOT flag b? Wait: b hits a AFTER a became flagged -> b stays unflagged!
    a.onStruck(ctx, b, 1500);
    expect(b.pkFlag).toBe(false);

    // Murdering flagged a incurs no PK point
    a.hp = 0;
    a.lastHiter = b;
    die(ctx, a, 2000, () => {});
    expect(b.pkPoint).toBe(0);

    // Flag expires after 60s on a if revived/checked
    pkRun(ctx, a, 1000 + PK_FLAG_MS + 1);
    expect(a.pkFlag).toBe(false);
    expect(actorNameColorFor(b, a, ctx)).toBe(NAME_COLOR_WHITE);
  });

  it('adds +100 PK points per murder, turns red at 200, decays 1/2m, curses weapon 1/5, and drops full bag on red death', () => {
    const data = makeGameData({ monsters: [], stdItems: [STD_SWORD, STD_CANDLE], exp: TEST_EXP });
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(50, 50))));
    const ctx = fakeContext(scriptedRng([0, 0, 0, 0, 0]), data);
    const killerSent: GameMessage[] = [];
    const killer = new Player(
      1,
      {
        name: 'Killer', account: 'a', job: 0, sex: 1, hair: 3, level: 25,
        useItems: [null, { makeIndex: 99, index: STD_SWORD.index, dura: 4000, duraMax: 4000, values: [0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0] }],
      },
      envir, 10, 10, 0, (m) => killerSent.push(m), 0, (i) => data.stdByIndex.get(i),
    );
    const v1 = new Player(2, {
      name: 'Vic1', account: 'b', job: 0, sex: 0, hair: 3, level: 20,
      bag: [
        { makeIndex: 1, index: STD_CANDLE.index, dura: 10, duraMax: 10 },
        { makeIndex: 2, index: STD_CANDLE.index, dura: 10, duraMax: 10 },
        { makeIndex: 3, index: STD_CANDLE.index, dura: 10, duraMax: 10 },
      ],
    }, envir, 11, 10, 0, () => {}, 0, (i) => data.stdByIndex.get(i));
    v1.lastHiter = killer;
    die(ctx, v1, 100, () => {}, (p, now) => scatterBagItems(ctx, p, now), (p, now) => dropUseItemsOnDeath(ctx, p, now));
    expect(killer.pkPoint).toBe(PK_PER_MURDER);
    expect(actorNameColorFor(v1, killer, ctx)).toBe(NAME_COLOR_PK1);
    expect(killerSent.some((m) => m.ident === SM_SYSMESSAGE && decodeString(m.body).includes('谋杀罪'))).toBe(true);
    // Curse stripped +1 luck down to 0
    expect(killer.useItems[1]!.values![3]).toBe(0);

    // Second murder hits 200 (Red name) and red death scatters 100% of bag even with 1/3 rate
    const v2 = new Player(3, {
      name: 'Vic2', account: 'c', job: 0, sex: 0, hair: 3, level: 20, pkPoint: 200,
      bag: [
        { makeIndex: 4, index: STD_CANDLE.index, dura: 10, duraMax: 10 },
        { makeIndex: 5, index: STD_CANDLE.index, dura: 10, duraMax: 10 },
      ],
    }, envir, 12, 10, 0, () => {}, 0, (i) => data.stdByIndex.get(i));
    v2.lastHiter = killer;
    // rng.random(3) = 1 would spare white-name items, but red v2 drops all bag items unconditionally!
    const redCtx = Object.assign(fakeContext(scriptedRng([1, 1]), data), { dieScatterBagRate: 3 });
    die(redCtx, v2, 200, () => {}, (p, now) => scatterBagItems(redCtx, p, now));
    expect(killer.pkPoint).toBe(200);
    expect(actorNameColorFor(v1, killer, ctx)).toBe(NAME_COLOR_PK2);
    expect(v2.bag).toEqual([]);

    // Equipment drop divisor uses 15 when pkLevel > 2 and killByMonstDropUseItem is enabled (decision D7)
    const v3 = new Player(4, {
      name: 'Vic3', account: 'd', job: 0, sex: 0, hair: 3, level: 20, pkPoint: 300,
      useItems: [null, { makeIndex: 98, index: STD_SWORD.index, dura: 4000, duraMax: 4000 }],
    }, envir, 13, 10, 0, () => {}, 0, (i) => data.stdByIndex.get(i));
    const equipCtx = Object.assign(fakeContext(scriptedRng([0]), data), { killByMonstDropUseItem: true });
    die(equipCtx, v3, 250, () => {}, null, (p, now) => dropUseItemsOnDeath(equipCtx, p, now));
    expect(v3.useItems[1]).toBeNull();

    // Not Delphi: a human's name is red for HUMAN_PK_STEP_MS after the last murder (v2 died at 200), then yellow for
    // HUMAN_PK_STEP_MS, then normal; a murder sets at most HUMAN_PK_MAX_POINTS.
    expect(killer.pkDecayTick).toBe(200);
    pkRun(ctx, killer, 200 + HUMAN_PK_STEP_MS - 1);
    expect(killer.pkPoint).toBe(200);
    pkRun(ctx, killer, 200 + HUMAN_PK_STEP_MS);
    expect([killer.pkPoint, actorNameColorFor(v1, killer, ctx)]).toEqual([100, NAME_COLOR_PK1]);
    pkRun(ctx, killer, 200 + 2 * HUMAN_PK_STEP_MS);
    expect(killer.pkPoint).toBe(0);
    killer.pkPoint = HUMAN_PK_MAX_POINTS;
    const v4 = new Player(5, { name: 'Vic4', account: 'e', job: 0, sex: 0, hair: 3, level: 20 }, envir, 14, 10, 0, () => {}, 0, (i) => data.stdByIndex.get(i));
    v4.lastHiter = killer;
    die(ctx, v4, 300, () => {}, null);
    expect(killer.pkPoint).toBe(HUMAN_PK_MAX_POINTS);

    // A bot keeps the Delphi decay: 1 point every 2 minutes.
    killer.bot = true;
    killer.pkDecayTick = 0;
    pkRun(ctx, killer, PK_DECAY_MS);
    expect(killer.pkPoint).toBe(199);
  });

  it('credits murder PK points when a lethal melee swing kills before delayed RM_STRUCK fires', async () => {
    const { attackDir } = await import('./attack');
    const data = makeGameData({ monsters: [], stdItems: [STD_SWORD], exp: TEST_EXP });
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(50, 50))));
    const killerSent: GameMessage[] = [];
    const ctx = fakeContext(scriptedRng([0, 0, 0, 0, 0, 0]), data);
    const killer = new Player(
      10,
      { name: 'OneShot', account: 'o', job: 0, sex: 0, hair: 3, level: 30, pkPoint: 100 },
      envir, 10, 10, 4, (m) => killerSent.push(m), 0, (i) => data.stdByIndex.get(i),
    );
    killer.dc = { lo: 30, hi: 30 };
    killer.hitPoint = 30;
    const victim = new Player(
      11,
      { name: 'Glass', account: 'g', job: 0, sex: 0, hair: 3, level: 15, hp: 5 },
      envir, 10, 11, 0, () => {}, 0, (i) => data.stdByIndex.get(i),
    );
    victim.ac = { lo: 0, hi: 0 };
    victim.speedPoint = 0;

    attackDir(ctx, killer, victim, 0, 4, 5000);
    expect(victim.hp).toBe(0);
    expect(victim.lastHiter).toBe(killer);
    die(ctx, victim, 5050, () => {});
    expect(killer.pkPoint).toBe(200);
    expect(killerSent.some((m) => m.ident === SM_SYSMESSAGE && decodeString(m.body).includes('谋杀罪'))).toBe(true);
    expect(killerSent.some((m) => m.ident === SM_CHANGENAMECOLOR && m.recog === killer.id && m.param === NAME_COLOR_PK2)).toBe(true);
  });

  it('respawns dead red-name players at RedHome map 3 (845, 674) when map 3 is large enough', () => {
    const w = new World({
      loadMap: () => parseMap(buildMapBytes(900, 700)),
      home: { map: '0', x: 50, y: 50 },
      rng: createRng(1),
    });
    const red = w.enter(
      { name: 'Red', account: 'r', job: 0, sex: 0, hair: 3, level: 20, hp: 0, pkPoint: 200 },
      { map: '0', x: 100, y: 100, dir: 0 },
      () => {},
    );
    expect(red.envir.name).toBe(RED_HOME.map);
    expect(Math.abs(red.x - RED_HOME.x)).toBeLessThanOrEqual(6);
    expect(Math.abs(red.y - RED_HOME.y)).toBeLessThanOrEqual(6);
  });
});
