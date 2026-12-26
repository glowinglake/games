import { describe, expect, it } from 'vitest';
import { MAX_BAG_ITEMS, U_DRESS, U_NECKLACE, U_RINGL, U_WEAPON } from '@mir2/shared/game/items';
import { parseNpcScript } from '@mir2/shared/game/npcScript';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { GOLD_NAME, type UserItem } from '@mir2/shared/game/spawns';
import { decodeClientMagic } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { decodeString } from '@mir2/shared/protocol/messages';
import {
  SM_ADDMAGIC, SM_DELITEMS, SM_DELMAGIC, SM_GOLDCHANGED, SM_LEVELUP, SM_MENU_OK, SM_MERCHANTDLGCLOSE, SM_MERCHANTSAY,
  SM_SYSMESSAGE,
} from '@mir2/shared/protocol/idents';
import { createRng, type Rng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { ALL_MAGICS } from '../testing/magicDefs';
import {
  ALL_TEST_ITEMS, SCARECROW, STD_BRONZE_SWORD, STD_CLOTH_M, STD_MEAT, STD_POTION_HP, STD_SWORD,
} from '../testing/monsterDefs';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Monster } from './monster';
import { Npc } from './npc';
import { Player, type CharacterState } from './player';
import { clickNpc, createMemoryScriptHost, gotoLabel, MAX_SCRIPT_VAR_TAGS, markFreeTeleports, MSG_LINK_NOT_OPEN, MSG_MAP_NOT_OPEN, replaceScriptVars, selectNpcLabel } from './scriptRunner';

const data = makeGameData({
  monsters: [SCARECROW],
  stdItems: [...ALL_TEST_ITEMS],
  exp: TEST_EXP,
  magics: [...ALL_MAGICS],
});

const item = (makeIndex: number, std: { index: number; duraMax: number }, dura = std.duraMax): UserItem => ({
  makeIndex, index: std.index, dura, duraMax: std.duraMax,
});

function scriptedRng(values: number[]): Rng {
  let idx = 0;
  return {
    next: () => 0,
    random: (n: number) => (n <= 0 ? 0 : (values[idx++] ?? 0) % n),
  };
}

function makeEnvir(name = '0'): Envir<Creature> {
  return new Envir<Creature>(name, walkGridFromMap(parseMap(buildMapBytes(50, 50))));
}

function setupPlayer(envir: Envir<Creature>, ch: Partial<CharacterState> = {}, x = 10, y = 10) {
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Hero', account: 'acc', job: 0, sex: 0, hair: 1, level: 10, ...ch }, envir, x, y, 0,
    (m) => sent.push(m), 0, (i) => data.stdByIndex.get(i), (id) => data.magics.get(id));
  envir.add(p);
  return { p, sent };
}

function makeNpc(id: number, name: string, envir: Envir<Creature>, rawScript: string, isMerchant = false, x = 12, y = 12) {
  return new Npc(id, name, envir, x, y, 2, 15, parseNpcScript(rawScript, isMerchant), isMerchant);
}

const sayTexts = (sent: GameMessage[]): string[] =>
  sent.filter((m) => m.ident === SM_MERCHANTSAY).map((m) => decodeString(m.body));

describe('replaceScriptVars (ObjNpc.pas:5864-6805)', () => {
  it('substitutes all 18 required tags and caps replacement at 101 tags', () => {
    const envir = makeEnvir('0');
    const useItems = new Array<UserItem | null>(10).fill(null);
    useItems[U_WEAPON] = item(1, STD_BRONZE_SWORD);
    useItems[U_DRESS] = item(2, STD_CLOTH_M);
    const { p } = setupPlayer(envir, { gold: 12345, exp: 50, level: 2, useItems });
    const ctx = fakeContext(createRng(1), data);
    const host = createMemoryScriptHost({ serverName: 'MirTest', envirs: [envir] });
    host.pkPoints.set(p, 250);
    host.nowDate = new Date(2026, 4, 3, 9, 5, 7);
    host.ownerGuild = 'SabukGuild';
    host.castleLord = 'KingZed';
    const st = host.npcState(p);
    st.pVars[2] = 77;
    st.nVars.set(12, 88);
    st.sVars.set(3, 'Alice');
    host.setGlobalVar?.(5, 99);

    const npc = makeNpc(10, '老兵', envir, '%120\n[@main]\nhi', true);
    const tpl = [
      '<$USERNAME>', '<$LEVEL>', '<$HP>', '<$MAXHP>', '<$MP>', '<$MAXMP>',
      '<$GOLDCOUNT>', '<$PKPOINT>', '<$EXP>', '<$MAXEXP>', '<$SERVERNAME>', '<$DATETIME>',
      '<$PRICERATE>', '<$USERWEAPON>', '<$DRESS>',
      '<$STR(P2)>', '<$STR(N12)>', '<$STR(S3)>', '<$STR(G5)>',
      '<$OWNERGUILD>', '<$LORD>',
    ].join('|');

    const rendered = replaceScriptVars(ctx, host, npc, p, tpl);
    expect(rendered).toBe([
      'Hero', '2', String(p.hp), String(p.maxHp), String(p.mp), String(p.maxMp),
      '12345/200000000', '250', '50', String(p.maxExp), 'MirTest', '2026-05-03 09:05:07',
      '120', '青铜剑', '布衣(男)', '77', '88', 'Alice', '99', 'SabukGuild', 'KingZed',
    ].join('|'));

    // Empty weapon/dress fallback differs for merchant ('Weapon') vs non-merchant ('')
    const nakedNpc = makeNpc(11, '向导', envir, '[@main]\nhi', false);
    const { p: p2 } = setupPlayer(envir, { name: 'Bare' });
    expect(replaceScriptVars(ctx, host, npc, p2, '<$USERWEAPON>|<$DRESS>')).toBe('Weapon|');
    expect(replaceScriptVars(ctx, host, nakedNpc, p2, '<$USERWEAPON>|<$DRESS>')).toBe('|');

    // Stops substituting after MAX_SCRIPT_VAR_TAGS (101)
    const many = Array.from({ length: MAX_SCRIPT_VAR_TAGS + 3 }, () => '<$USERNAME>').join(',');
    const parts = replaceScriptVars(ctx, host, npc, p, many).split(',');
    expect(parts.slice(0, MAX_SCRIPT_VAR_TAGS).every((s) => s === 'Hero')).toBe(true);
    expect(parts.slice(MAX_SCRIPT_VAR_TAGS)).toEqual(['<$USERNAME>', '<$USERNAME>', '<$USERNAME>']);
  });
});

describe('SUPPORTED_CONDITIONS (ObjNpc.pas:6969-7739)', () => {
  it('evaluates all 23 conditions accurately', () => {
    const envir = makeEnvir('0');
    const dungeon = makeEnvir('D001');
    const ctx = fakeContext(scriptedRng([0, 1]), data);
    const host = createMemoryScriptHost({ envirs: [envir, dungeon] });

    const useItems = new Array<UserItem | null>(10).fill(null);
    useItems[U_WEAPON] = item(1, STD_SWORD);
    useItems[U_NECKLACE] = item(2, STD_CLOTH_M);
    useItems[U_RINGL] = item(3, STD_MEAT);

    const { p, sent } = setupPlayer(envir, {
      sex: 1,
      job: 1, // Wizard
      level: 20,
      gold: 5000,
      useItems,
      bag: [
        item(10, STD_MEAT, 8000),
        item(11, STD_MEAT, 10000),
      ],
    });
    const slave = new Monster(600, SCARECROW, envir, 11, 10, 0, 0);
    slave.master = p;
    p.slaves.push(slave);
    envir.add(slave);
    const mob = new Monster(601, SCARECROW, dungeon, 15, 15, 0, 0);
    dungeon.add(mob);
    const pDungeon = new Player(2, { name: 'Ally', account: 'b', job: 0, sex: 0, hair: 1, level: 5 }, dungeon, 10, 10, 0, () => {});
    dungeon.add(pDungeon);

    host.setQuestFlag(p, 200, 1);
    host.gameTime = 3; // NIGHT
    host.pkPoints.set(p, 250); // CHECKPKPOINT = floor(250/100) = 2
    host.nowDate = new Date(2026, 4, 6, 14, 30, 0); // Wed (May 6 2026 is Wed)
    const st = host.npcState(p);
    st.pVars[1] = 10;
    st.nVars.set(2, 5);
    st.sVars.set(1, 'ok');

    // Assert every single condition independently, then all 23 combined
    const all23 = [
      'CHECK [200] 1',
      'CHECK [201] 0',
      'RANDOM 5',          // rng[0]=0 -> true
      'GENDER WOMAN',      // sex=1
      'DAYTIME NIGHT',     // gameTime=3
      'CHECKLEVEL 20',
      'CHECKLEVELEX = 20',
      'CHECKJOB Wizard',
      'CHECKITEM 肉 2',
      'CHECKITEMW 木剑 1',
      'CHECKITEMW [NECKLACE]',
      'CHECKITEMW [RING]',
      'CHECKGOLD 5000',
      'CHECKPKPOINT 2',
      'CHECKBAGGAGE 石头',
      'EQUAL P1 10',
      'LARGE P1 N2',
      'SMALL N2 P1',
      'EQUAL S1 ok',
      'CHECKSLAVECOUNT = 1',
      'CHECKDURA 肉 10',
      'CHECKDURAEVA 肉 9',
      'CHECKHUM D001 1',
      'CHECKMONMAP D001 1',
      'DAYOFWEEK WED',
      'HOUR 14 15',
      'MIN 20 35',
    ];
    for (const cond of all23) {
      const cNpc = makeNpc(20, '校验官', envir, `[@main]\n#IF\n${cond}\n#SAY\nPASS\n#ELSESAY\nFAIL\n`);
      host.npcState(p).npcId = cNpc.id;
      st.pVars[1] = 10;
      sent.length = 0;
      clickNpc(ctx, host, cNpc, p, 0);
      expect(sayTexts(sent), `condition failed: ${cond}`).toEqual(['校验官/PASS']);
    }

    const script = [
      '[@main]',
      '#IF',
      ...all23,
      '#SAY',
      'ALL_PASSED',
      '#ELSESAY',
      'FAILED',
    ].join('\n');

    // Reset rng stream so first RANDOM 5 in combined gets 0 and second gets 1
    const ctx2 = fakeContext(scriptedRng([0, 1]), data);
    const npc = makeNpc(20, '校验官', envir, script);
    host.npcState(p).npcId = npc.id;
    st.pVars[1] = 10;
    sent.length = 0;
    expect(clickNpc(ctx2, host, npc, p, 0)).toBe(true);
    expect(sayTexts(sent)).toEqual(['校验官/ALL_PASSED']);

    // Negative path: second RANDOM rolls 1 -> fails RANDOM 5; full bag fails CHECKBAGGAGE
    sent.length = 0;
    expect(clickNpc(ctx2, host, npc, p, 0)).toBe(true);
    expect(sayTexts(sent)).toEqual(['校验官/FAILED']);

    // Exact MAX_BAG_ITEMS fails CHECKBAGGAGE even without item param
    const bagScript = '[@main]\n#IF\nCHECKBAGGAGE\n#SAY\nROOM\n#ELSESAY\nFULL\n';
    const bagNpc = makeNpc(21, '包检', envir, bagScript);
    const fullBag = Array.from({ length: MAX_BAG_ITEMS }, (_, idx) => item(100 + idx, STD_POTION_HP));
    const { p: pFull, sent: sentFull } = setupPlayer(envir, { bag: fullBag });
    clickNpc(ctx, host, bagNpc, pFull, 0);
    expect(sayTexts(sentFull)).toEqual(['包检/FULL']);
  });
});

describe('SUPPORTED_ACTIONS (ObjNpc.pas:7740-8427)', () => {
  it('executes flag, inventory, warp, variable, skill, level/exp, currency, recall, monster and messaging actions', () => {
    const envir = makeEnvir('0');
    const dungeon = makeEnvir('D002');
    const ctx = fakeContext(scriptedRng([0, 0, 0, 0, 0, 0]), data);
    const host = createMemoryScriptHost({ envirs: [envir, dungeon] });
    const useItems = new Array<UserItem | null>(10).fill(null);
    useItems[U_WEAPON] = item(5, STD_SWORD);
    const { p, sent } = setupPlayer(envir, {
      level: 5,
      gold: 300,
      bag: [item(1, STD_MEAT), item(2, STD_MEAT)],
      useItems,
    });
    const wildMob = new Monster(700, SCARECROW, dungeon, 18, 18, 0, 0);
    dungeon.add(wildMob);
    const pSlave = new Monster(701, SCARECROW, envir, 11, 11, 0, 0);
    pSlave.master = p;
    p.slaves.push(pSlave);
    envir.add(pSlave);

    const script = [
      '[@main]',
      '#ACT',
      'SET [300] 1',
      'SET [301] 1',
      'SET [302] 1',
      'RESET [301] 2',
      `GIVE ${GOLD_NAME} 500`,
      'GIVE 青铜剑 1',
      `TAKE ${GOLD_NAME} 100`,
      'TAKE 肉 1',
      'TAKEW [WEAPON]',
      'MOV P0 10',
      'MOV P1 20',
      'MOV S1 hello<$USERNAME>',
      'MOVR N1 1',
      'INC P0 5',
      'DEC P1 3',
      'SUM P0 P1',
      'ADDSKILL 火球术 2',
      'ADDSKILL 治愈术 1',
      'DELSKILL 治愈术',
      'CHANGELEVEL + 2',
      'CHANGEEXP + 50',
      'GAMEGOLD + 15',
      'CREDITPOINT = 12',
      'TIMERECALL 3',
      'RECALLMOB 稻草人 2',
      'PARAM1 D002',
      'PARAM2 20',
      'PARAM3 20',
      'PARAM4 1',
      'MONGEN 稻草人 1 1',
      'MONGENEX D002 25 25 稻草人 1 1',
      'SENDMSG 0 系统:%s-%d',
      'SENDMSG 6 <$STR(S1)>',
      'MESSAGEBOX 弹窗:<$STR(P9)>',
      'MAPMOVE D002 15 16',
      'MAP D002',
      'GOTO @done',
      '#SAY',
      'BEFORE_BREAK',
      '[@done]',
      '#IF',
      'CHECK [300] 1',
      '#ACT',
      'BREAKTIMERECALL',
      'MONCLEAR D002',
      'KILLSLAVE',
      'CLOSE',
      'BREAK',
      '#IF',
      '#SAY',
      'UNREACHABLE',
    ].join('\n');

    const npc = makeNpc(30, '总管', envir, script);
    clickNpc(ctx, host, npc, p, 1000);

    // Flags
    expect(host.getQuestFlag(p, 300)).toBe(1);
    expect(host.getQuestFlag(p, 301)).toBe(0);
    expect(host.getQuestFlag(p, 302)).toBe(0);

    // Inventory & gold
    expect(p.gold).toBe(700);
    expect(p.bag.filter((u) => u.index === STD_BRONZE_SWORD.index)).toHaveLength(1);
    expect(p.bag.filter((u) => u.index === STD_MEAT.index)).toHaveLength(1);
    expect(p.useItems[U_WEAPON]).toBeNull();
    expect(sent.some((m) => m.ident === SM_GOLDCHANGED)).toBe(true);
    expect(sent.some((m) => m.ident === SM_DELITEMS)).toBe(true);

    // Variables
    const st = host.npcState(p);
    expect(st.pVars[0]).toBe(15);
    expect(st.pVars[1]).toBe(17);
    expect(st.pVars[9]).toBe(32);
    expect(st.sVars.get(1)).toBe('helloHero');
    expect(st.nVars.get(1)).toBe(0);

    // Skills
    expect(p.magics).toHaveLength(1);
    expect(p.magics[0].id).toBe(1);
    expect(p.magics[0].level).toBe(2);
    expect(decodeClientMagic(sent.find((m) => m.ident === SM_ADDMAGIC)!.body).def.name).toBe('火球术');
    expect(sent.some((m) => m.ident === SM_DELMAGIC)).toBe(true);

    // Level, exp, currencies
    expect(p.level).toBe(7);
    expect(p.exp).toBe(50);
    expect(sent.some((m) => m.ident === SM_LEVELUP)).toBe(true);
    expect(host.getGameGold?.(p)).toBe(15);
    expect(host.getCreditPoint?.(p)).toBe(12);

    // Map moves & clears & recall
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([
      ['D002', 15, 16],
      ['D002', null, null],
    ]);
    expect(host.timeRecalls.has(p)).toBe(false); // cleared by BREAKTIMERECALL
    expect(host.recalled).toEqual([{ player: p, name: '稻草人', count: 2 }]);
    expect(ctx.spawned).toHaveLength(2);
    expect(wildMob.hp).toBe(0); // cleared by MONCLEAR D002
    expect(pSlave.hp).toBe(0); // killed by KILLSLAVE

    // Messages: SENDMSG 0 broadcast, SENDMSG 6 SM_SYSMESSAGE, MESSAGEBOX SM_MENU_OK, CLOSE SM_MERCHANTDLGCLOSE, BREAK suppresses UNREACHABLE
    expect(host.broadcasts).toEqual(['系统:Hero-总管']);
    const sysMsg = sent.find((m) => m.ident === SM_SYSMESSAGE);
    expect(decodeString(sysMsg!.body)).toBe('helloHero');
    const menuOk = sent.find((m) => m.ident === SM_MENU_OK);
    expect(decodeString(menuOk!.body)).toBe('弹窗:32');
    expect(sent.some((m) => m.ident === SM_MERCHANTDLGCLOSE)).toBe(true);
    expect(sayTexts(sent)).toEqual(['总管/BEFORE_BREAK']);
  });

  it('drops GIVE item to the ground when bag is full and guards infinite GOTO loops (>30)', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = createMemoryScriptHost({ envirs: [envir] });
    const fullBag = Array.from({ length: MAX_BAG_ITEMS }, (_, i) => item(100 + i, STD_POTION_HP));
    const { p } = setupPlayer(envir, { bag: fullBag });

    const dropNpc = makeNpc(31, '掉落试炼', envir, '[@main]\n#ACT\nGIVE 木剑 1\n');
    clickNpc(ctx, host, dropNpc, p, 50);
    expect(p.bag).toHaveLength(MAX_BAG_ITEMS);
    expect(envir.allItems()).toHaveLength(1);

    const loopNpc = makeNpc(32, '死循环', envir, '[@main]\n#ACT\nGOTO @loop\n[@loop]\n#ACT\nGOTO @loop\n');
    clickNpc(ctx, host, loopNpc, p, 100);
    expect(host.logs.some((l) => l.includes('脚本死循环'))).toBe(true);
    expect(host.npcState(p).gotoCount).toBe(31);
  });

  it('logs unknown conditions and actions at most once per command name and skips cleanly', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = createMemoryScriptHost({ envirs: [envir] });
    const { p, sent } = setupPlayer(envir);

    const npc = makeNpc(33, '未知试炼', envir, [
      '[@main]',
      '#IF',
      'FUTURESUPERCOND 1',
      'FUTURESUPERCOND 2',
      '#ACT',
      'FUTURESUPERACT foo',
      'FUTURESUPERACT bar',
      '#SAY',
      'STILL_WORKS',
    ].join('\n'));

    clickNpc(ctx, host, npc, p, 0);
    clickNpc(ctx, host, npc, p, 10);
    expect(sayTexts(sent)).toEqual(['未知试炼/STILL_WORKS', '未知试炼/STILL_WORKS']);
    expect(host.logs).toEqual([
      'script: unknown condition command FUTURESUPERCOND',
      'script: unknown action command FUTURESUPERACT',
    ]);
  });
});

describe('clickNpc & selectNpcLabel (传送员 flow, @exit, @back, extJmp, pVar isolation)', () => {
  it('answers a link with no section with MSG_LINK_NOT_OPEN', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = createMemoryScriptHost({ envirs: [envir] });
    const { p, sent } = setupPlayer(envir, {}, 20, 20);
    const npc = makeNpc(41, '老兵', envir, ['[@main]', '<去/@j> <关闭/@exit>\\'].join('\n'), false, 22, 22);
    clickNpc(ctx, host, npc, p, 0);
    sent.length = 0;
    expect(selectNpcLabel(ctx, host, npc, p, '@j', 10)).toBe(true);
    expect(sayTexts(sent)).toEqual([`老兵/${MSG_LINK_NOT_OPEN}`]);
  });

  it('runs a GeeM2 传送员 teleport flow and enforces canJumpLabels/extJmp/@back/@exit/pVars', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = createMemoryScriptHost({ envirs: [envir] });
    const { p, sent } = setupPlayer(envir, { gold: 3000 }, 20, 20);

    const transporter = makeNpc(40, '老兵', envir, [
      '[@main]',
      '想去哪儿?\\',
      '<比奇城外/@outside> <关闭/@exit>\\',
      '[@outside]',
      '#IF',
      'checkpkpoint 2',
      '#SAY',
      '红名禁止传送\\<返回/@back>',
      '#ELSEACT',
      'GOTO @moveCheck',
      '[@moveCheck]',
      '#IF',
      'checkgold 2000',
      '#ACT',
      'take 金币 2000',
      'mapmove 3 330 330',
      '#ELSESAY',
      '金币不足2000\\<返回/@back>',
      '[@hidden]',
      'SECRET',
      '[@extOpen] TRUE',
      'PUBLIC_ENTRY',
    ].join('\n'), false, 22, 22);

    // Clicking opens @main and seeds canJumpLabels
    expect(clickNpc(ctx, host, transporter, p, 0)).toBe(true);
    expect(sayTexts(sent)).toEqual(['老兵/想去哪儿?\\<比奇城外/@outside> <关闭/@exit>\\']);

    // Unauthorized hidden label (no link, not TRUE extJmp) is rejected
    expect(selectNpcLabel(ctx, host, transporter, p, '@hidden', 10)).toBe(false);

    // Public TRUE label succeeds even without link in @main
    expect(selectNpcLabel(ctx, host, transporter, p, '@extOpen', 20)).toBe(true);
    expect(sayTexts(sent).at(-1)).toBe('老兵/PUBLIC_ENTRY');

    // Back returns to @main, re-allowing @outside
    expect(selectNpcLabel(ctx, host, transporter, p, '@back', 30)).toBe(true);
    expect(sayTexts(sent).at(-1)).toBe('老兵/想去哪儿?\\<比奇城外/@outside> <关闭/@exit>\\');

    // Red PK player hits #SAY branch and <返回/@back> works
    host.pkPoints.set(p, 200);
    expect(selectNpcLabel(ctx, host, transporter, p, '@outside', 40)).toBe(true);
    expect(sayTexts(sent).at(-1)).toBe('老兵/红名禁止传送\\<返回/@back>');
    expect(p.gold).toBe(3000);
    expect(ctx.moves).toHaveLength(0);

    // @exit closes dialog before player leaves range
    expect(selectNpcLabel(ctx, host, transporter, p, '@exit', 45)).toBe(true);
    expect(sent.at(-1)!.ident).toBe(SM_MERCHANTDLGCLOSE);

    // Non-PK player gets warped and pays 2000 gold
    host.pkPoints.set(p, 0);
    expect(selectNpcLabel(ctx, host, transporter, p, '@back', 50)).toBe(true);
    expect(selectNpcLabel(ctx, host, transporter, p, '@outside', 60)).toBe(true);
    expect(p.gold).toBe(1000);
    expect(ctx.moves).toEqual([{ p, map: '3', x: 330, y: 330, effect: true }]);

    // Out-of-range (>15) click fails; switching NPC resets P-vars
    host.npcState(p).pVars[4] = 99;
    const otherNpc = makeNpc(41, '其他', envir, '[@main]\nHI', false, 332, 332);
    expect(clickNpc(ctx, host, otherNpc, p, 80)).toBe(true);
    expect(host.npcState(p).pVars[4]).toBe(0);

    const farNpc = makeNpc(42, '远方', envir, '[@main]\nFAR', false, 330 + 16, 330);
    expect(clickNpc(ctx, host, farNpc, p, 90)).toBe(false);
  });
});

describe('free teleport (server option MIR2_FREE_TELEPORT, not Delphi)', () => {
  const script = [
    '[@main]',
    '<盟重土城(2000元)/@go> <买药/@buy>\\',
    '[@go]',
    '#IF',
    'checkgold 2000',
    '#ACT',
    'take 金币 2000',
    'mapmove 3 330 330',
    '#ELSESAY',
    '金钱不足!',
    '[@buy]',
    '#IF',
    'checkgold 500',
    '#ACT',
    'take 金币 500',
    '#ELSESAY',
    'NOGOLD',
  ].join('\n');

  it('a block that moves the player skips its gold check and gold take; other gold costs stay', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = Object.assign(createMemoryScriptHost({ envirs: [envir] }), { freeTeleport: true });
    const { p } = setupPlayer(envir, { gold: 100 }, 20, 20);
    const npc = makeNpc(40, '传送员', envir, script, false, 22, 22);
    expect(clickNpc(ctx, host, npc, p, 0)).toBe(true);
    expect(selectNpcLabel(ctx, host, npc, p, '@go', 10)).toBe(true);
    expect(ctx.moves).toEqual([{ p, map: '3', x: 330, y: 330, effect: true }]);
    expect(p.gold).toBe(100);
  });

  it('is off by default: the teleport still needs and takes the gold', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = createMemoryScriptHost({ envirs: [envir] });
    const { p } = setupPlayer(envir, { gold: 100 }, 20, 20);
    const npc = makeNpc(40, '传送员', envir, script, false, 22, 22);
    clickNpc(ctx, host, npc, p, 0);
    selectNpcLabel(ctx, host, npc, p, '@go', 10);
    expect(ctx.moves).toEqual([]);
  });

  it('keeps gold checks in blocks without a move (shops, quests)', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = Object.assign(createMemoryScriptHost({ envirs: [envir] }), { freeTeleport: true });
    const { p, sent } = setupPlayer(envir, { gold: 100 }, 20, 20);
    const npc = makeNpc(40, '传送员', envir, script, false, 22, 22);
    clickNpc(ctx, host, npc, p, 0);
    selectNpcLabel(ctx, host, npc, p, '@buy', 10);
    expect(sayTexts(sent).at(-1)).toBe('传送员/NOGOLD');
    expect(p.gold).toBe(100);
  });
});

describe('teleport into a map the client does not ship (M10, not Delphi)', () => {
  const script = [
    '[@main]',
    '<骨魔洞/@go> <雷炎洞穴/@item> <盟重/@open>\\',
    '[@go]',
    '#IF',
    'checkgold 2000',
    '#ACT',
    'take 金币 2000',
    'mapmove D2064 124 80',
    '#ELSESAY',
    '金钱不足!',
    '[@item]',
    '#IF',
    '#ACT',
    'close',
    'mapmove <$USERNAME>E602 30 40',
    '[@open]',
    '#IF',
    'checkgold 2000',
    '#ACT',
    'take 金币 2000',
    'mapmove 3 330 330',
  ].join('\n');
  const shipped = (map: string) => map === '0' || map === '3';

  it('runs none of the block: no gold taken, no move, and the dialog says the place is not open', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = Object.assign(createMemoryScriptHost({ envirs: [envir] }), { canEnterMap: shipped });
    const { p, sent } = setupPlayer(envir, { gold: 5000 }, 20, 20);
    const npc = makeNpc(40, '比奇老兵', envir, script, false, 22, 22);
    clickNpc(ctx, host, npc, p, 0);
    expect(selectNpcLabel(ctx, host, npc, p, '@go', 10)).toBe(true);
    clickNpc(ctx, host, npc, p, 15);
    expect(selectNpcLabel(ctx, host, npc, p, '@item', 20)).toBe(true);
    expect(ctx.moves).toEqual([]);
    expect(p.gold).toBe(5000);
    expect(sayTexts(sent).filter((t) => t.includes('还未开放'))).toEqual([`比奇老兵/${MSG_MAP_NOT_OPEN}`, `比奇老兵/${MSG_MAP_NOT_OPEN}`]);
  });

  it('still runs a teleport into a shipped map, and the refusal only applies when the block would run', () => {
    const envir = makeEnvir('0');
    const ctx = fakeContext(createRng(1), data);
    const host = Object.assign(createMemoryScriptHost({ envirs: [envir] }), { canEnterMap: shipped });
    const { p, sent } = setupPlayer(envir, { gold: 100 }, 20, 20);
    const npc = makeNpc(40, '比奇老兵', envir, script, false, 22, 22);
    clickNpc(ctx, host, npc, p, 0);
    selectNpcLabel(ctx, host, npc, p, '@go', 10);
    expect(sayTexts(sent).at(-1)).toBe('比奇老兵/金钱不足!');
    p.gold = 5000;
    clickNpc(ctx, host, npc, p, 15);
    selectNpcLabel(ctx, host, npc, p, '@open', 20);
    expect(ctx.moves).toEqual([{ p, map: '3', x: 330, y: 330, effect: true }]);
    expect(p.gold).toBe(3000);
  });
});

describe('markFreeTeleports (MIR2_FREE_TELEPORT)', () => {
  it('says 免费 only on lines whose link leads to a paid map move', () => {
    const script = parseNpcScript([
      '[@main]', 'x', '[@a]', '#IF', 'checkgold 2000', '#ACT', 'take 金币 2000', 'mapmove 3 1 1',
      '[@b]', '#IF', 'checkgold 9', '#ACT', 'goto @a', '[@c]', '#IF', 'checkgold 9', '#ACT', 'give 金创药',
    ].join('\n'), false);
    expect(markFreeTeleports(script, '<比奇城(2000元)/@a>\\<支付2000元乘船/@b>\\<买药(2000元)/@c>\\<x/@d> (需要2万元)'))
      .toBe('<比奇城(免费)/@a>\\<免费乘船/@b>\\<买药(2000元)/@c>\\<x/@d> (需要2万元)');
  });
});
