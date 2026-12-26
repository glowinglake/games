import { describe, expect, it } from 'vitest';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import { duraStr, goldStr, itemHint, type HintSelf } from './itemHint';

const zero = { lo: 0, hi: 0 };
function item(f: Partial<ClientItem>): ClientItem {
  return {
    makeIndex: 1, index: 1, name: 'x', stdMode: 0, shape: 0, weight: 1, aniCount: 0, source: 0, reserved: 0, looks: 1,
    dura: 1000, duraMax: 1000, ac: zero, mac: zero, dc: zero, mc: zero, sc: zero, need: 0, needLevel: 0, price: 0, ...f,
  };
}
const me: HintSelf = { job: 0, level: 1, dc: { lo: 1, hi: 1 }, mc: zero, sc: zero };

describe('GetMouseItemInfo (FState.pas:4106-4620)', () => {
  it('wooden sword: weight and dura, attack, level requirement', () => {
    const h = itemHint(item({ name: '木剑', stdMode: 5, weight: 4, dura: 3500, duraMax: 4000, dc: { lo: 2, hi: 5 }, needLevel: 1 }), me);
    expect(h).toEqual({ name: '木剑', line1: ' 重量4 持久4/4', line2: '攻击2-5 ', line3: '需要等级1', useable: true });
    const bronze = itemHint(item({ stdMode: 5, needLevel: 5, ac: { lo: 1, hi: 2 }, mac: { lo: 0, hi: 12 }, source: -3, reserved: 1 }), me);
    expect([bronze.name, bronze.line2, bronze.line3, bronze.useable]).toEqual(['(*)x', '强度+3 ', '准确+2 攻击速度+2 幸运+1 需要等级5', false]);
  });

  it('cloth: defence pairs; a DC requirement uses the max DC', () => {
    const h = itemHint(item({ stdMode: 10, weight: 5, dura: 5000, duraMax: 5000, ac: { lo: 2, hi: 2 }, mac: { lo: 0, hi: 1 }, need: 1, needLevel: 2 }), me);
    expect(h).toEqual({ name: 'x', line1: ' 重量5 持久5/5', line2: '防御2-2 魔御0-1 ', line3: '需要攻击力2', useable: false });
  });

  it('accessories by StdMode: 20 accuracy/agility, 15 helmet defence, 21 recovery', () => {
    expect(itemHint(item({ stdMode: 20, ac: { lo: 0, hi: 2 }, mac: { lo: 0, hi: 1 } }), me).line2).toBe('准确+2 敏捷+1 ');
    expect(itemHint(item({ stdMode: 15, ac: { lo: 0, hi: 1 } }), me).line2).toBe('防御0-1 ');
    expect(itemHint(item({ stdMode: 21, ac: { lo: 1, hi: 3 } }), me).line2).toBe('体力恢复+30% 攻击速度+1 ');
  });

  it('potions show the heal (deviation: the server sends Ac/Mac for StdMode 0); scrolls and candles show the weight', () => {
    expect(itemHint(item({ stdMode: 0, ac: { lo: 30, hi: 0 } }), me).line2).toBe('恢复 30生命值');
    expect(itemHint(item({ stdMode: 0, shape: 1, ac: { lo: 70, hi: 0 }, mac: { lo: 110, hi: 0 } }), me).line2).toBe('立即恢复 70生命值 和 110魔法值');
    expect(itemHint(item({ stdMode: 0, shape: 1, mac: { lo: 40, hi: 0 } }), me).line2).toBe('立即恢复40魔法值');
    expect(itemHint(item({ stdMode: 3, weight: 1 }), me).line1).toBe('重量1');
    expect(itemHint(item({ stdMode: 30, weight: 1, dura: 8000, duraMax: 8000 }), me).line1).toBe(' 重量1 持久8/8');
  });

  it('books: the class text and the level from DuraMax', () => {
    const h = itemHint(item({ stdMode: 4, shape: 0, duraMax: 7 }), me);
    expect([h.line2, h.line3, h.useable]).toEqual(['武士秘籍', '需要等级7', false]);
    expect(itemHint(item({ stdMode: 4, shape: 0, duraMax: 1 }), me).useable).toBe(true);
  });
});

describe('number texts', () => {
  it('GetDuraStr rounds like Delphi; GetGoldStr adds commas', () => {
    expect([duraStr(2500, 4000), duraStr(3500, 4000), duraStr(150, 300, 100)]).toEqual(['2/4', '4/4', '2/3']);
    expect([goldStr(0), goldStr(999), goldStr(1000), goldStr(1234567)]).toEqual(['0', '999', '1,000', '1,234,567']);
  });
});
