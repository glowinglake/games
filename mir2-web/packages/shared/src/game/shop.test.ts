import { describe, expect, it } from 'vitest';
import {
  execRepairCost, gbkByteLength, parseDialogLines, parseMakeDrugList, queryRepairCost, refillBasePrice, repairedDuraMax, sellItemPrice,
  splitGroupExp, truncateSayMsg, userItemPrice, userPrice,
} from './shop';

describe('M5 shop, repair, group, chat & dialog helpers', () => {
  it('computes +10% refill price, rate-adjusted user price and wear-scaled sell/repair prices', () => {
    expect(refillBasePrice(40)).toBe(44);
    expect(refillBasePrice(50)).toBe(55);
    expect(userPrice(55, 80)).toBe(44);
    expect(userPrice(-1, 100)).toBe(-1);

    const sword = { stdMode: 5, duraMax: 4000 };
    expect(userItemPrice(4000, 4000, sword, 55)).toBe(55);
    expect(userItemPrice(2000, 4000, sword, 55)).toBe(41);
    expect(sellItemPrice(55, 5, 4000)).toBe(28);
    expect(sellItemPrice(10, 30, 3999)).toBe(0);

    expect(queryRepairCost(60, 5, 2000, 4000, false)).toBe(10);
    expect(queryRepairCost(60, 5, 2000, 4000, true)).toBe(30);
    expect(execRepairCost(50, 5, 2000, 4000, true)).toBe(25);
    expect(queryRepairCost(60, 43, 2000, 4000, false)).toBe(-1);
    expect(repairedDuraMax(1000, 4000, false)).toBe(3900);
    expect(repairedDuraMax(1000, 4000, true)).toBe(4000);
  });

  it('splits group kill XP with the Delphi member bonus table', () => {
    expect(splitGroupExp(100, [10])).toEqual([100]);
    expect(splitGroupExp(100, [10, 10])).toEqual([65, 65]);
    expect(splitGroupExp(100, [10, 20])).toEqual([43, 87]);
    expect(splitGroupExp(100, [10, 10], true)).toEqual([65, 65]);
  });

  it('truncates chat messages at 80 GBK bytes without breaking CJK chars', () => {
    const fortyCjk = '中'.repeat(40);
    expect(gbkByteLength(fortyCjk)).toBe(80);
    expect(truncateSayMsg(fortyCjk + 'a')).toBe(fortyCjk);
    expect(truncateSayMsg('a' + '中'.repeat(40))).toBe('a' + '中'.repeat(39));
  });

  it('parses merchant dialog markup lines, links and centering tags', () => {
    const lines = parseDialogLines('<C>欢迎</C>\\ <买/@buy> 武器\\<退出/@exit>');
    expect(lines).toEqual([
      [{ text: '欢迎', cmd: null }],
      [{ text: ' ', cmd: null }, { text: '买', cmd: '@buy' }, { text: ' 武器', cmd: null }],
      [{ text: '退出', cmd: '@exit' }],
    ]);
  });
});

describe('parseMakeDrugList (ClMain.pas ClientGetSendMakeDrugList)', () => {
  it('reads name/subMenu/price/stock groups and stops at a broken group', () => {
    expect(parseMakeDrugList('灰色药粉(少量)/0/100/1/黄色药粉(少量)/0/100/1/')).toEqual([
      { name: '灰色药粉(少量)', subMenu: 0, price: 100, stock: 1 },
      { name: '黄色药粉(少量)', subMenu: 0, price: 100, stock: 1 },
    ]);
    expect(parseMakeDrugList('a/0//1/b/0/1/1/')).toEqual([]);
  });
});
