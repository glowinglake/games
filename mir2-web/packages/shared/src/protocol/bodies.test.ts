import { describe, expect, it } from 'vitest';
import { ProtocolError } from './codec';
import {
  decodeAbility, decodeClientItem, decodeItemList, decodeStruck, decodeUseItems, decodeUserState, encodeAbility, encodeClientItem,
  encodeItemList, encodeStruck, encodeUseItems, encodeUserState, type Ability, type ClientItem,
} from './bodies';

const ability: Ability = {
  level: 7,
  ac: { lo: 0, hi: 1 },
  mac: { lo: 0, hi: 0 },
  dc: { lo: 1, hi: 1 },
  mc: { lo: 0, hi: 0 },
  sc: { lo: 0, hi: 0 },
  hp: 60,
  mp: 35,
  maxHp: 60,
  maxMp: 35,
  exp: 350_000_000,
  maxExp: 1200,
  weight: 9,
  maxWeight: 66,
  wearWeight: 0,
  maxWearWeight: 17,
  handWeight: 0,
  maxHandWeight: 15,
};

const sword: ClientItem = {
  makeIndex: 4_000_000_000, index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, aniCount: 0, source: -3, reserved: 1,
  looks: 30, dura: 3100, duraMax: 4000, ac: { lo: 0, hi: 2 }, mac: { lo: 1, hi: 12 }, dc: { lo: 2, hi: 5 },
  mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 }, need: 1, needLevel: (5 << 16) | 2, price: 50,
};

describe('M2 bodies round-trip', () => {
  it('ability', () => {
    expect(decodeAbility(encodeAbility(ability))).toEqual(ability);
  });

  it('struck body', () => {
    const s = { feature: 0xa0010012, status: 0, attackerId: 77, magic: false };
    expect(decodeStruck(encodeStruck(s))).toEqual(s);
  });

  it('client item and item list', () => {
    expect(decodeClientItem(encodeClientItem(sword))).toEqual(sword);
    expect(decodeItemList(encodeItemList([sword, { ...sword, makeIndex: 2, name: '肉' }]))).toEqual([sword, { ...sword, makeIndex: 2, name: '肉' }]);
    expect(decodeItemList(encodeItemList([]))).toEqual([]);
  });

  it('use items (SM_SENDUSEITEMS) keep the slot and a negative Source', () => {
    const list = [{ slot: 1, item: sword }, { slot: 0, item: { ...sword, makeIndex: 9, name: '布衣(男)', source: 0 } }];
    expect(decodeUseItems(encodeUseItems(list))).toEqual(list);
    expect(decodeUseItems(encodeUseItems([]))).toEqual([]);
  });

  it('user state (SM_SENDUSERSTATE): feature, name, colour, guild, rank and worn items', () => {
    const st = { feature: 0x01020304, name: '张三', nameColor: 255, guildName: '沙城', rankName: '掌门人', useItems: [{ slot: 1, item: sword }] };
    expect(decodeUserState(encodeUserState(st))).toEqual(st);
    expect(decodeUserState(encodeUserState({ ...st, guildName: '', rankName: '', useItems: [] })).useItems).toEqual([]);
  });

  it('rejects extra bytes', () => {
    expect(() => decodeStruck(new Uint8Array([...encodeStruck({ feature: 1, status: 0, attackerId: 1, magic: true }), 0]))).toThrow(ProtocolError);
  });
});
