import { describe, expect, it } from 'vitest';
import { SABUK_DOOR_POS, SABUK_HOME, SABUK_MAP, SABUK_PALACE_MAP, SABUK_WALLS, WOMA_HORN_NAME, ZUMA_PIECE_NAME } from '@mir2/shared/game/social';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { parseNpcScript } from '@mir2/shared/game/npcScript';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { SM_BUILDGUILD_OK, SM_GOLDCHANGED, SM_MERCHANTSAY } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData, type MonsterDef } from '../data/gameData';
import { Database } from '../db/database';
import { fakeContext } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, stdRow } from '../testing/monsterDefs';
import { CastleManager } from './castle';
import type { Creature } from './creature';
import { Envir } from './envir';
import { GuildManager } from './guild';
import type { Monster } from './monster';
import { createNpcSessionState, Npc } from './npc';
import { Player } from './player';
import { clickNpc, selectNpcLabel, type ScriptHost } from './scriptRunner';

const STD_HORN = stdRow({ index: 300, name: WOMA_HORN_NAME, stdMode: 31, weight: 1, price: 1000 });
const STD_ZUMA = stdRow({ index: 301, name: ZUMA_PIECE_NAME, stdMode: 31, weight: 1, price: 1000 });

const MON_BASE: Omit<MonsterDef, 'name' | 'race' | 'raceImg' | 'appr' | 'hp'> = {
  level: 50, undead: false, coolEye: 0, exp: 0, mp: 0, ac: 0, mac: 0, dc: 10, dcMax: 10,
  speed: 10, hit: 10, walkSpeed: 1000, walkStep: 1, walkWait: 0, attackSpeed: 1000,
};

const CASTLE_MONS: MonsterDef[] = [
  { ...MON_BASE, name: 'SabukDoor', race: 110, raceImg: 99, appr: 900, hp: 10_000 },
  { ...MON_BASE, name: 'SabukW1', race: 111, raceImg: 98, appr: 901, hp: 5000 },
  { ...MON_BASE, name: 'SabukW2', race: 111, raceImg: 98, appr: 902, hp: 5000 },
  { ...MON_BASE, name: 'SabukW3', race: 111, raceImg: 98, appr: 903, hp: 5000 },
  { ...MON_BASE, name: '弓箭守卫', race: 112, raceImg: 45, appr: 71, hp: 2000 },
];

function setupCastle(clock?: { now: number }) {
  const db = new Database(':memory:');
  const envSabuk = new Envir<Creature>(SABUK_MAP, walkGridFromMap(parseMap(buildMapBytes(700, 360))));
  const envPalace = new Envir<Creature>(SABUK_PALACE_MAP, walkGridFromMap(parseMap(buildMapBytes(30, 30))));
  const envKing = new Envir<Creature>('0122', walkGridFromMap(parseMap(buildMapBytes(30, 30))));
  const envirs = new Map([[SABUK_MAP, envSabuk], [SABUK_PALACE_MAP, envPalace], ['0122', envKing]]);

  const exp = parseExpsIni('Level1=100\nLevel2=200\n');
  const data = makeGameData({ monsters: CASTLE_MONS, stdItems: [...ALL_TEST_ITEMS, STD_HORN, STD_ZUMA], exp });
  const ctx = fakeContext(createRng(1), data);
  const players = new Set<Player>();
  const sentMap = new WeakMap<Player, ReturnType<typeof Array>>();
  const broadcasts: string[] = [];

  const mkPlayer = (name: string, env = envKing, x = 10, y = 10) => {
    const msgs: unknown[] = [];
    const p = new Player(players.size + 1, { name, account: name, job: 0, sex: 0, hair: 1, level: 35 }, env, x, y, 0, (m) => msgs.push(m), 0,
      (idx) => data.stdByIndex.get(idx), (id) => data.magics.get(id));
    players.add(p);
    env.add(p);
    sentMap.set(p, msgs as never);
    return { p, msgs: msgs as { ident: number; recog: number; body: Uint8Array }[] };
  };

  let nextId = 100;
  let castle!: CastleManager;
  const guildMgr = new GuildManager({
    players,
    findPlayer: (n) => [...players].find((p) => p.name.toLowerCase() === n.toLowerCase()) ?? null,
    notifyMemberUpdate: () => {},
    castleOwnerGuild: () => castle.ownGuild,
    castleName: () => castle.castleName,
    db,
  });
  const structures: Monster[] = [];
  castle = new CastleManager({
    players,
    data,
    guildMgr,
    rng: ctx.rng,
    tryEnvir: (m) => envirs.get(m),
    newId: () => ++nextId,
    registerStructure: (m) => structures.push(m),
    sendRef: (c, msg, inc) => ctx.sendRef(c, msg, inc),
    broadcast: (t) => broadcasts.push(t),
    refreshPlayerAppearance: () => {},
    refreshAreaState: () => {},
    db,
    ...(clock ? { wallNow: () => clock.now } : {}),
  }, () => ctx);
  castle.initStructures(0);
  return { db, envSabuk, envPalace, envKing, data, ctx, players, broadcasts, guildMgr, castle, mkPlayer, structures };
}

describe('CastleManager (Sabuk siege, NPC hooks, shop tax/discount, persistence)', () => {
  it('spawns SabukDoor + SabukW1..3, gates walkability, applies 80% member discount and 5% shop tax', () => {
    const s = setupCastle();
    expect(s.castle.mainDoor).toBeTruthy();
    expect([s.envSabuk.canWalk(SABUK_DOOR_POS.x, SABUK_DOOR_POS.y), s.envSabuk.canWalk(SABUK_WALLS[0].x, SABUK_WALLS[0].y)]).toEqual([false, false]);
    expect(s.castle.walls.map((w) => w?.stoneMode)).toEqual([true, true, true]);

    s.castle.openDoor();
    expect(s.envSabuk.canWalk(SABUK_DOOR_POS.x, SABUK_DOOR_POS.y)).toBe(true);
    s.castle.closeDoor();
    expect(s.envSabuk.canWalk(SABUK_DOOR_POS.x, SABUK_DOOR_POS.y)).toBe(false);

    const { p: lord } = s.mkPlayer('Lord');
    s.guildMgr.testAssignGuild(lord, '沙城盟', true);
    s.castle.setOwnerGuild('沙城盟');
    expect(s.castle.priceFor(true, lord, 1000)).toBe(800);
    expect(s.castle.priceFor(false, lord, 1000)).toBe(1000);

    s.castle.onShopIncome(true, 1000);
    expect([s.castle.todayIncome, s.castle.totalGold]).toEqual([50, 50]);
    expect(s.db.getCastleState(0)?.totalGold).toBe(50);
    s.db.close();
  });

  it('King builds guild + registers siege; Official manages gate/treasury; uncontested 0150 capture transfers castle', () => {
    const s = setupCastle();
    const { p: kingMaker, msgs: kingMsgs } = s.mkPlayer('Founder', s.envKing, 10, 10);
    kingMaker.gold = 2_000_000;
    kingMaker.bag.push({ makeIndex: 1, index: STD_HORN.index, dura: 1, duraMax: 1 }, { makeIndex: 2, index: STD_ZUMA.index, dura: 1, duraMax: 1 });

    const kingNpc = new Npc(900, '国王', s.envKing, 10, 11, 0, 8,
      parseNpcScript('[@main]\n欢迎光临。\n <创建行会./@@buildguildnow>\n[~@request_ok]\n已登记攻城。\n', false), false, 0, 1);
    s.envKing.add(kingNpc);

    const states = new WeakMap<Player, ReturnType<typeof createNpcSessionState>>();
    const scriptHost: ScriptHost = {
      getQuestFlag: () => 0,
      setQuestFlag: () => {},
      npcState: (pl) => {
        let st = states.get(pl);
        if (!st) { st = createNpcSessionState(); states.set(pl, st); }
        return st;
      },
      npcRenderMain: (n, _p, say) => s.castle.npcRenderMain(n, say),
      handleBuiltInNpc: (c, h, n, pl, lower, raw, now) => s.castle.handleBuiltInNpc(c, h, n, pl, lower, raw, now),
      resolveExtraVar: (tag) => s.castle.resolveVar(tag),
      getPkPoint: (pl) => pl.pkPoint,
      setPkPoint: (pl, val) => { pl.pkPoint = val; },
    };

    expect(clickNpc(s.ctx, scriptHost, kingNpc, kingMaker, 0)).toBe(true);
    const mainSay = decodeString(kingMsgs.find((m) => m.ident === SM_MERCHANTSAY)!.body);
    expect(mainSay).toContain('@requestcastlewar');

    expect(selectNpcLabel(s.ctx, scriptHost, kingNpc, kingMaker, '@@buildguildnow\r征战天下', 10)).toBe(true);
    expect(kingMsgs.some((m) => m.ident === SM_BUILDGUILD_OK)).toBe(true);
    expect(kingMaker.gold).toBe(1_000_000);

    expect(selectNpcLabel(s.ctx, scriptHost, kingNpc, kingMaker, '@requestcastlewarnow', 20)).toBe(true);
    expect(s.castle.attackers.map((a) => a.guildName)).toEqual(['征战天下']);

    // Start war and place attacker alone inside 0150 palace -> ownership transfers.
    s.castle.startWar(1000, { captureDelayMs: 0 });
    expect(s.castle.underWar).toBe(true);
    expect(s.castle.walls.map((w) => w?.stoneMode)).toEqual([false, false, false]);
    s.envKing.remove(kingMaker);
    kingMaker.envir = s.envPalace;
    s.envPalace.add(kingMaker);
    s.castle.tick(2000);
    expect(s.castle.ownGuild).toBe('征战天下');
    expect(s.broadcasts.some((b) => b.includes('已被 征战天下 占领'))).toBe(true);

    // Non-lord cannot withdraw; lord deposits & withdraws via Castle Official (type 2).
    const official = new Npc(901, '沙巴克城堡官员', s.envPalace, 10, 11, 0, 8,
      parseNpcScript('[@main]\n资金:<$CASTLEGOLD> <提取/@@withdrawal> <存/@@receipts>\n', false), false, 0, 2);
    s.envPalace.add(official);
    const { p: outsider, msgs: outMsgs } = s.mkPlayer('Outsider', s.envPalace, 10, 10);
    expect(selectNpcLabel(s.ctx, scriptHost, official, outsider, '@@withdrawal\r100', 2100)).toBe(true);
    expect(decodeString(outMsgs.at(-1)!.body)).toContain('只有沙巴克城主');

    kingMsgs.length = 0;
    expect(selectNpcLabel(s.ctx, scriptHost, official, kingMaker, '@@receipts\r500000', 2200)).toBe(true);
    expect([kingMaker.gold, s.castle.totalGold]).toEqual([500_000, 500_000]);
    expect(selectNpcLabel(s.ctx, scriptHost, official, kingMaker, '@@withdrawal\r200000', 2300)).toBe(true);
    expect([kingMaker.gold, s.castle.totalGold]).toEqual([700_000, 300_000]);
    expect(kingMsgs.some((m) => m.ident === SM_GOLDCHANGED)).toBe(true);

    // End war & repair gate/wall via script check.
    s.castle.stopWar(3000);
    expect(s.castle.underWar).toBe(false);
    expect(s.castle.resolveVar('$CASTLEGOLD')).toBe('300000');
    expect(s.castle.inWarArea(SABUK_MAP, SABUK_HOME.x, SABUK_HOME.y)).toBe(true);
    s.db.close();
  });

  it('the war starts at 20:00 on the sign-up day, warns 5 min before the end, and stops after 30 min', () => {
    const clock = { now: new Date(2026, 10, 26, 19, 0).getTime() };
    const s = setupCastle(clock);
    // Before 20:00: today; at or after 20:00: tomorrow.
    expect(s.castle.registerAttacker('甲行会')).toBe(true);
    clock.now = new Date(2026, 10, 26, 20, 30).getTime();
    expect(s.castle.registerAttacker('乙行会')).toBe(true);
    expect([s.castle.attackersOn('2026-11-26'), s.castle.attackersOn('2026-11-27')]).toEqual([['甲行会'], ['乙行会']]);

    clock.now = new Date(2026, 10, 26, 19, 59).getTime();
    s.castle.tick(1_000);
    expect(s.castle.underWar).toBe(false);
    clock.now = new Date(2026, 10, 26, 20, 0, 5).getTime();
    s.castle.tick(2_000);
    expect([s.castle.underWar, s.castle.activeAttackerNames]).toEqual([true, ['甲行会']]);
    expect(s.castle.attackersOn('2026-11-27')).toEqual(['乙行会']);

    s.castle.tick(2_000 + 30 * 60_000 - 4 * 60_000);
    expect(s.broadcasts.at(-1)).toBe('[沙巴克 攻城战离结束还有5分钟]');
    s.castle.tick(2_000 + 30 * 60_000);
    expect(s.castle.underWar).toBe(false);
    // Once a day: the same hour does not start it again; the next day starts 乙行会.
    s.castle.tick(30 * 60_000 + 10_000);
    expect(s.castle.underWar).toBe(false);
    clock.now = new Date(2026, 10, 27, 20, 1).getTime();
    s.castle.tick(30 * 3600_000);
    expect([s.castle.underWar, s.castle.activeAttackerNames]).toEqual([true, ['乙行会']]);
  });

  it('no war at 20:00 without a sign-up for today', () => {
    const clock = { now: new Date(2026, 10, 26, 20, 0).getTime() };
    const s = setupCastle(clock);
    s.castle.tick(1_000);
    expect(s.castle.underWar).toBe(false);
  });
});
