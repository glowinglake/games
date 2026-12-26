import { describe, expect, it } from 'vitest';
import { dressOf, hairOf, weaponOf } from '@mir2/shared/game/feature';
import { U_DRESS, U_RIGHTHAND, U_WEAPON } from '@mir2/shared/game/items';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeAbility, decodeUseItems } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ABILITY, SM_ADDITEM, SM_CHARSTATUSCHANGED, SM_FEATURECHANGED, SM_SENDUSEITEMS, SM_SUBABILITY, SM_SYSMESSAGE,
  SM_TAKEOFF_FAIL, SM_TAKEOFF_OK, SM_TAKEON_FAIL, SM_TAKEON_OK, SM_WEIGHTCHANGED,
} from '@mir2/shared/protocol/idents';
import { decodeClientItem } from '@mir2/shared/protocol/bodies';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { MSG_LEVEL, MSG_NOT_FOR_MEN, U_HELMET } from '@mir2/shared/game/items';
import { hiWord, makeLong } from '@mir2/shared/util/delphi';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, STD_BRONZE_SWORD, STD_CANDLE, STD_CLOTH_F, STD_CLOTH_M, STD_POTION_HP, STD_SWORD, stdRow } from '../testing/monsterDefs';
import type { Creature } from './creature';
import { abilityMessage, subAbilityMessage } from './death';
import { Envir } from './envir';
import {
  charStatusMessage, clientTakeOffItems, clientTakeOnItems, featureChangedMessage, MSG_CANNOT_TAKE_OFF, useItemsMessage,
  weightChanged,
} from './equipment';
import { Player, type CharacterState } from './player';

const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
const item = (makeIndex: number, std: { index: number; duraMax: number }) => ({ makeIndex, index: std.index, dura: std.duraMax, duraMax: std.duraMax });

function player(ch: Partial<CharacterState> = {}): { p: Player; sent: GameMessage[] } {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(20, 20))));
  const sent: GameMessage[] = [];
  const p = new Player(3, { name: 'Ann', account: 'a', job: 0, sex: 0, hair: 4, level: 1, ...ch }, envir, 5, 5, 0, (m) => sent.push(m), 0,
    (i) => data.stdByIndex.get(i));
  return { p, sent };
}

describe('Player with worn items (RecalcAbilitys, GetFeature)', () => {
  it('a level-1 man with the wooden sword and cloth: DC 3-6, AC 2-2, MAC 0-1, hand 4, wear 5; feature dress 2, weapon 2', () => {
    const use = [item(1, STD_CLOTH_M), item(2, STD_SWORD)];
    const { p } = player({ useItems: use, bag: [item(3, STD_POTION_HP), item(4, STD_CANDLE)] });
    expect([p.dc, p.ac, p.mac]).toEqual([{ lo: 3, hi: 6 }, { lo: 2, hi: 2 }, { lo: 0, hi: 1 }]);
    expect([p.weight, p.wearWeight, p.handWeight, p.maxHandWeight, p.antiMagic]).toEqual([2, 5, 4, 12, 1]);
    const f = p.feature();
    expect([dressOf(f), weaponOf(f), hairOf(f)]).toEqual([2, 2, 4]);
  });

  it('a naked woman has dress 1 and weapon 1 (Shape 0 * 2 + gender)', () => {
    const { p } = player({ sex: 1 });
    expect([dressOf(p.feature()), weaponOf(p.feature())]).toEqual([1, 1]);
  });

  it('a candle in the right hand gives light 3 and hand weight', () => {
    const use = [null, null, item(5, STD_CANDLE)];
    const { p } = player({ useItems: use });
    expect([p.light, p.handWeight, p.useItems[U_RIGHTHAND]?.makeIndex]).toEqual([3, 1, 5]);
  });
});

describe('equipment messages', () => {
  it('SM_SENDUSEITEMS lists the worn items with their slots; SM_ABILITY carries the item stats and weights', () => {
    const { p } = player({ useItems: [item(1, STD_CLOTH_M), item(2, STD_SWORD)] });
    const m = useItemsMessage(p);
    expect(m.ident).toBe(SM_SENDUSEITEMS);
    expect(decodeUseItems(m.body).map((u) => [u.slot, u.item.name, u.item.dc])).toEqual([
      [U_DRESS, '布衣(男)', { lo: 0, hi: 0 }], [U_WEAPON, '木剑', { lo: 2, hi: 5 }],
    ]);
    const a = decodeAbility(abilityMessage(p).body);
    expect([a.dc, a.ac, a.wearWeight, a.handWeight]).toEqual([{ lo: 3, hi: 6 }, { lo: 2, hi: 2 }, 5, 4]);
    expect(subAbilityMessage(p).recog).toBe(1);
  });

  it('SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED (hit speed in Series) and SM_FEATURECHANGED', () => {
    const { p, sent } = player({ bag: [item(3, STD_POTION_HP)] });
    p.weight = 0;
    weightChanged(p);
    expect(sent.map((m) => [m.ident, m.recog, m.param, m.tag])).toEqual([[SM_WEIGHTCHANGED, 1, 0, 0]]);
    p.hitSpeed = -3;
    const cs = charStatusMessage(p);
    expect([cs.ident, cs.recog, cs.series]).toEqual([SM_CHARSTATUSCHANGED, 3, 0xfffd]);
    const fc = featureChangedMessage(p);
    expect([fc.ident, fc.recog, makeLong(fc.param, fc.tag) >>> 0, hiWord(p.feature())]).toEqual([SM_FEATURECHANGED, 3, p.feature(), fc.tag]);
  });
});

describe('clientTakeOnItems (ObjBase.pas:17072-17219)', () => {
  it('wears the sword from the bag: SM_TAKEON_OK with the feature, new stats, SM_FEATURECHANGED to everyone in view', () => {
    const ctx = fakeContext(createRng(1), data);
    const { p, sent } = player({ bag: [item(1, STD_POTION_HP), item(2, STD_SWORD)] });
    clientTakeOnItems(ctx, p, U_WEAPON, 2, '木剑');
    expect(p.useItems[U_WEAPON]?.makeIndex).toBe(2);
    expect(p.bag.map((u) => u.makeIndex)).toEqual([1]);
    expect(sent.map((m) => m.ident)).toEqual([SM_TAKEON_OK, SM_CHARSTATUSCHANGED, SM_ABILITY, SM_SUBABILITY]);
    expect(sent[0].recog >>> 0).toBe(p.feature());
    expect(weaponOf(p.feature())).toBe(2);
    expect(decodeAbility(sent[2].body).dc).toEqual({ lo: 3, hi: 6 });
    expect(ctx.refs.map((r) => [r.m.ident, r.from, r.includeSelf])).toEqual([[SM_FEATURECHANGED, p, true]]);
  });

  it('a dead player cannot wear anything: SM_TAKEON_FAIL -1', () => {
    const ctx = fakeContext(createRng(1), data);
    const { p, sent } = player({ bag: [item(2, STD_SWORD)] });
    p.death = true;
    clientTakeOnItems(ctx, p, U_WEAPON, 2, '木剑');
    expect([p.useItems[U_WEAPON], p.bag.length]).toEqual([null, 1]);
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_TAKEON_FAIL, -1]]);
  });

  it('swaps: the old item goes back to the bag with SM_ADDITEM (sent before SM_TAKEON_OK) and SM_WEIGHTCHANGED', () => {
    const ctx = fakeContext(createRng(1), data);
    const { p, sent } = player({ level: 5, bag: [item(3, STD_BRONZE_SWORD)], useItems: [null, item(2, STD_SWORD)] });
    clientTakeOnItems(ctx, p, U_WEAPON, 3, '青铜剑');
    expect([p.useItems[U_WEAPON]?.makeIndex, p.bag.map((u) => u.makeIndex)]).toEqual([3, [2]]);
    expect(sent.map((m) => m.ident)).toEqual([SM_ADDITEM, SM_TAKEON_OK, SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED, SM_ABILITY, SM_SUBABILITY]);
    expect(decodeClientItem(sent[0].body).name).toBe('木剑');
    expect(sent[2].recog).toBe(4);
  });

  it('fails with 0 for an unknown item or name, -1 for a wrong slot and for a requirement (with its text)', () => {
    const ctx = fakeContext(createRng(1), data);
    const { p, sent } = player({ bag: [item(2, STD_SWORD), item(3, STD_BRONZE_SWORD), item(4, STD_CLOTH_F)] });
    clientTakeOnItems(ctx, p, U_WEAPON, 99, '木剑');
    clientTakeOnItems(ctx, p, U_WEAPON, 2, '长剑');
    clientTakeOnItems(ctx, p, U_DRESS, 2, '木剑');
    clientTakeOnItems(ctx, p, U_WEAPON, 3, '青铜剑');
    clientTakeOnItems(ctx, p, U_DRESS, 4, '布衣(女)');
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([
      [SM_TAKEON_FAIL, 0], [SM_TAKEON_FAIL, 0], [SM_TAKEON_FAIL, -1], [SM_SYSMESSAGE, 3], [SM_TAKEON_FAIL, -1],
      [SM_SYSMESSAGE, 3], [SM_TAKEON_FAIL, -1],
    ]);
    expect([decodeString(sent[3].body), decodeString(sent[5].body)]).toEqual([MSG_LEVEL, MSG_NOT_FOR_MEN]);
    expect(p.bag).toHaveLength(3);
    expect(ctx.refs).toEqual([]);
  });

  it('refuses -4 when the worn item is locked (Reserved bit 4)', () => {
    const ctx = fakeContext(createRng(1), data);
    const cursed = stdRow({ index: 901, name: '诅咒头盔', stdMode: 15, reserved: 4 });
    const helmet2 = stdRow({ index: 902, name: '头盔2', stdMode: 15 });
    const all = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS, cursed, helmet2], exp: TEST_EXP });
    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(20, 20))));
    const sent: GameMessage[] = [];
    const ch: CharacterState = {
      name: 'Lok', account: 'a', job: 0, sex: 0, hair: 3, level: 1, useItems: [null, null, null, null, item(7, cursed)],
      bag: [item(8, helmet2)],
    };
    const p = new Player(4, ch, envir, 5, 5, 0, (m) => sent.push(m), 0, (i) => all.stdByIndex.get(i));
    clientTakeOnItems(ctx, p, U_HELMET, 8, '头盔2');
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_SYSMESSAGE, 4], [SM_TAKEON_FAIL, -4]]);
    expect(decodeString(sent[0].body)).toBe(MSG_CANNOT_TAKE_OFF);
    expect(p.useItems[U_HELMET]?.makeIndex).toBe(7);
  });
});

describe('clientTakeOffItems (ObjBase.pas:17221-17298)', () => {
  it('puts the worn item into the bag: SM_ADDITEM, SM_TAKEOFF_OK, weight, stats, SM_FEATURECHANGED', () => {
    const ctx = fakeContext(createRng(1), data);
    const { p, sent } = player({ useItems: [item(1, STD_CLOTH_M), item(2, STD_SWORD)] });
    clientTakeOffItems(ctx, p, U_DRESS, 1, '布衣(男)');
    expect([p.useItems[U_DRESS], p.bag.map((u) => u.makeIndex), dressOf(p.feature())]).toEqual([null, [1], 0]);
    expect(sent.map((m) => m.ident)).toEqual([SM_ADDITEM, SM_TAKEOFF_OK, SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED, SM_ABILITY, SM_SUBABILITY]);
    expect(sent[1].recog >>> 0).toBe(p.feature());
    expect(decodeAbility(sent[4].body).ac).toEqual({ lo: 0, hi: 0 });
    expect(ctx.refs.map((r) => r.m.ident)).toEqual([SM_FEATURECHANGED]);
  });

  it('fails -1 for slot 13, -2 for an empty slot, 0 for a wrong MakeIndex or name, -3 when the bag is full', () => {
    const ctx = fakeContext(createRng(1), data);
    const full = Array.from({ length: 46 }, (_, k) => item(100 + k, STD_POTION_HP));
    const { p, sent } = player({ useItems: [item(1, STD_CLOTH_M)], bag: full });
    clientTakeOffItems(ctx, p, 13, 1, '布衣(男)');
    clientTakeOffItems(ctx, p, U_WEAPON, 1, '布衣(男)');
    clientTakeOffItems(ctx, p, U_DRESS, 2, '布衣(男)');
    clientTakeOffItems(ctx, p, U_DRESS, 1, '木剑');
    clientTakeOffItems(ctx, p, U_DRESS, 1, '布衣(男)');
    expect(sent.map((m) => [m.ident, m.recog])).toEqual([
      [SM_TAKEOFF_FAIL, -1], [SM_TAKEOFF_FAIL, -2], [SM_TAKEOFF_FAIL, 0], [SM_TAKEOFF_FAIL, 0], [SM_TAKEOFF_FAIL, -3],
    ]);
    expect(p.useItems[U_DRESS]?.makeIndex).toBe(1);
  });
});
