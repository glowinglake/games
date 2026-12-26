// 武器修炼 (upgradeWeapon.ts): ObjNpc.pas UpgradeWapon / GetBackupgWeapon and ObjBase.pas CheckWeaponUpgrade.
import { describe, expect, it } from 'vitest';
import { U_WEAPON } from '@mir2/shared/game/items';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { parseNpcScript } from '@mir2/shared/game/npcScript';
import type { UserItem } from '@mir2/shared/game/spawns';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_BREAKWEAPON, SM_DELITEMS, SM_MERCHANTSAY } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng, type Rng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, STD_HELMET, STD_SWORD, stdRow } from '../testing/monsterDefs';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Merchant, merchantUserSelect } from './merchant';
import { Player } from './player';
import { clickNpc, createMemoryScriptHost, gotoLabel } from './scriptRunner';
import {
  BLACK_STONE, checkWeaponUpgrade, consumeMaterials, getBackUpgradedWeapon, L_GETBACK_BAGFULL, L_GETBACK_FAIL,
  L_GETBACK_ING, L_GETBACK_OK, L_UPGRADE_FAIL, L_UPGRADE_ING, L_UPGRADE_OK, memoryUpgradeStore, rollUpgrade,
  UPGRADE_GET_BACK_MS, UPGRADE_WEAPON_PRICE, upgradeWeapon, type UpgradeHost, type UpgradeRecord,
} from './upgradeWeapon';

const STD_STONE = stdRow({ index: 230, name: BLACK_STONE, stdMode: 43, weight: 5, duraMax: 20000 });
const STD_RING = stdRow({ index: 231, name: '戒指', stdMode: 22, weight: 1, dc: 1, dc2: 3, mc: 0, mc2: 1 });
const STD_BRACELET = stdRow({ index: 232, name: '手镯', stdMode: 26, weight: 1, sc: 1, sc2: 2 });
const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS, STD_STONE, STD_RING, STD_BRACELET], exp: TEST_EXP });

const ui = (makeIndex: number, std: { index: number; duraMax: number }, dura = std.duraMax): UserItem => ({
  makeIndex, index: std.index, dura, duraMax: std.duraMax,
});

/** Delphi Random(n) answers taken in order (0 when the list is empty). */
const fixedRng = (answers: number[]): Rng => ({ next: () => 0, random: (n) => Math.min(answers.shift() ?? 0, Math.max(0, n - 1)) });

function setup(rng: Rng = createRng(1)) {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Smith', account: 'a', job: 0, sex: 0, hair: 1, level: 30, gold: 20000 },
    envir, 10, 10, 0, (m) => sent.push(m), 0, (i) => data.stdByIndex.get(i), (id) => data.magics.get(id));
  envir.add(p);
  const npc = new Merchant(90, '兵器店老板', envir, 11, 11, 2, 1, parseNpcScript([
    '(@upgradenow @getbackupgnow)',
    '[@main]', '<修炼/@upgradenow> <取回/@getbackupgnow>\\',
    `[${L_UPGRADE_OK}]`, 'OK\\', `[${L_UPGRADE_FAIL}]`, 'FAIL\\', `[${L_UPGRADE_ING}]`, 'ING\\',
    `[${L_GETBACK_OK}]`, 'BACK_OK\\', `[${L_GETBACK_FAIL}]`, 'BACK_FAIL\\', `[${L_GETBACK_ING}]`, 'BACK_ING\\',
    `[${L_GETBACK_BAGFULL}]`, 'BAGFULL\\',
  ].join('\n'), true), 0);
  npc.scriptKey = '9Aup-0151';
  envir.add(npc);
  const ctx = fakeContext(rng, data);
  const scriptHost = createMemoryScriptHost({ envirs: [envir] });
  let wall = 1_000_000;
  const labels: string[] = [];
  const saved: string[] = [];
  const up: UpgradeHost = {
    store: memoryUpgradeStore(),
    wallNow: () => wall,
    gotoLabel: (n, pl, label) => { labels.push(label); gotoLabel(ctx, scriptHost, n, pl, label, false, 0); },
    savePlayer: (pl) => saved.push(pl.name),
  };
  const host = { ...scriptHost, getStorage: () => [], upgrade: up };
  return { p, sent, npc, ctx, up, host, labels, saved, advance: (ms: number) => { wall += ms; } };
}

describe('consumeMaterials (ObjNpc.pas:1035-1158 sub_4A0218)', () => {
  it('eats 黑铁矿石 and every accessory (helmets too); DC/SC/MC from the two best rings, Dura from the purity', () => {
    const { p, sent } = setup();
    p.bag.push(ui(1, STD_STONE, 15000), ui(2, STD_STONE, 5000), ui(3, STD_RING), ui(4, STD_BRACELET), ui(5, STD_HELMET), ui(6, STD_SWORD));
    const m = consumeMaterials(p);
    // stones 15, 5 -> Round(2 + 2 * (10 / 5)) = 6; ring DC 1+3 = 4 -> 4 div 5 = 0, bracelet SC 1+2+1 = 4 -> 0.
    expect(m).toEqual({ dc: 0, sc: 0, mc: 0, dura: 6 });
    expect(p.bag.map((u) => u.makeIndex)).toEqual([6]);
    expect(sent.find((s) => s.ident === SM_DELITEMS)?.series).toBe(5);
  });
});

describe('upgradeWeapon / getBackUpgradedWeapon (ObjNpc.pas:1160-1395)', () => {
  it('takes the weapon, 10000 gold and the materials; the weapon comes back after one hour, not before', () => {
    const { p, ctx, up, npc, labels, saved, advance } = setup();
    p.useItems[U_WEAPON] = ui(50, STD_SWORD);
    p.bag.push(ui(51, STD_STONE, 20000));
    upgradeWeapon(ctx, up, npc, p);
    expect(labels).toEqual([L_UPGRADE_OK]);
    expect([p.useItems[U_WEAPON], p.gold, p.bag.length, saved]).toEqual([null, 20000 - UPGRADE_WEAPON_PRICE, 0, ['Smith']]);
    expect(up.store.find('9Aup-0151', 'smith')?.item.makeIndex).toBe(50);

    upgradeWeapon(ctx, up, npc, p);
    expect(labels.at(-1)).toBe(L_UPGRADE_ING);
    getBackUpgradedWeapon(ctx, up, npc, p);
    expect(labels.at(-1)).toBe(L_GETBACK_ING);
    advance(UPGRADE_GET_BACK_MS + 1);
    getBackUpgradedWeapon(ctx, up, npc, p);
    expect(labels.at(-1)).toBe(L_GETBACK_OK);
    expect(p.bag.map((u) => u.makeIndex)).toEqual([50]);
    expect(p.bag[0].values?.[10]).toBeGreaterThan(0);
    getBackUpgradedWeapon(ctx, up, npc, p);
    expect(labels.at(-1)).toBe(L_GETBACK_FAIL);
  });

  it('fails without a weapon, gold or 黑铁矿石, and says bag full before the get-back', () => {
    const { p, ctx, up, npc, labels } = setup();
    p.bag.push(ui(51, STD_STONE));
    upgradeWeapon(ctx, up, npc, p);
    p.useItems[U_WEAPON] = ui(50, STD_SWORD);
    p.gold = UPGRADE_WEAPON_PRICE - 1;
    upgradeWeapon(ctx, up, npc, p);
    expect(labels).toEqual([L_UPGRADE_FAIL, L_UPGRADE_FAIL]);
    expect(p.useItems[U_WEAPON]?.makeIndex).toBe(50);
    for (let i = 0; i < 46; i++) p.bag.push(ui(100 + i, STD_SWORD));
    getBackUpgradedWeapon(ctx, up, npc, p);
    expect(labels.at(-1)).toBe(L_GETBACK_BAGFULL);
  });

  it('the @upgradenow link runs it through merchantUserSelect', () => {
    const { p, sent, npc, ctx, host } = setup();
    p.useItems[U_WEAPON] = ui(50, STD_SWORD);
    p.bag.push(ui(51, STD_STONE));
    clickNpc(ctx, host, npc, p, 0);
    sent.length = 0;
    expect(merchantUserSelect(ctx, host, npc, p, '@upgradenow', 10)).toBe(true);
    expect(sent.some((m) => m.ident === SM_MERCHANTSAY && decodeString(m.body).endsWith('/OK\\'))).toBe(true);
  });
});

describe('rollUpgrade (ObjNpc.pas:1267-1362)', () => {
  const rec = (dc: number, sc: number, mc: number, dura: number): UpgradeRecord => ({
    npcKey: 'k', owner: 'o', item: ui(1, STD_SWORD), dc, sc, mc, dura, startedAt: 0,
  });

  it('low Dura cuts DuraMax by 3000; a good DC roll gives 10, and 12 with the two extra rolls', () => {
    const { ctx } = setup(fixedRng([0]));
    // dura 6: DuraMax 4000 -> 1000. DC best: n90 = 5 -> n10 = 45; Random(100) = 0 < 45 -> 10.
    const a = rollUpgrade(ctx, rec(5, 0, 0, 6), 0);
    expect([a.duraMax, a.values?.[10]]).toEqual([1000, 10]);
    const { ctx: ctx2 } = setup(fixedRng([0, 0, 0]));
    // dc 11 -> n10 = 87 capped 85 > 63: Random(30) = 0 -> 11; > 79: Random(200) = 0 -> 12.
    expect(rollUpgrade(ctx2, rec(11, 0, 0, 16), 0).values?.[10]).toBe(12);
  });

  it('a three-way tie runs all three rolls (every >= holds), so the SC roll decides', () => {
    const { ctx } = setup(fixedRng([0, 0, 0, 0]));
    expect(rollUpgrade(ctx, rec(0, 0, 0, 16), 0).values?.[10]).toBe(30);
  });

  it('a failed roll leaves 1 (the weapon will break)', () => {
    const { ctx } = setup(fixedRng([99]));
    expect(rollUpgrade(ctx, rec(0, 0, 5, 16), 0).values?.[10]).toBe(1);
  });
});

describe('checkWeaponUpgrade (ObjBase.pas:18700-18760)', () => {
  it('adds the DC point on the first hit, or breaks the weapon', () => {
    const { p, ctx, sent } = setup();
    const v = new Array<number>(14).fill(0);
    v[10] = 12;
    p.useItems[U_WEAPON] = { ...ui(50, STD_SWORD), values: v };
    p.recalcAbility();
    const before = p.dc.hi;
    checkWeaponUpgrade(ctx, p);
    expect(p.useItems[U_WEAPON]?.values?.slice(0, 3)).toEqual([3, 0, 0]);
    expect(p.useItems[U_WEAPON]?.values?.[10]).toBe(0);
    expect(p.dc.hi).toBe(before + 3);

    const broken = new Array<number>(14).fill(0);
    broken[10] = 1;
    p.useItems[U_WEAPON] = { ...ui(51, STD_SWORD), values: broken };
    checkWeaponUpgrade(ctx, p);
    expect(p.useItems[U_WEAPON]).toBeNull();
    expect(ctx.refs.some((r) => r.m.ident === SM_BREAKWEAPON && r.m.recog === p.id && r.includeSelf)).toBe(true);
  });
});
