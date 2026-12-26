import { describe, expect, it } from 'vitest';
import { decodeGoodsList, encodeGoodsList, type GoodsEntry } from './bodies';
import { ProtocolError } from './codec';

describe('M5 bodies', () => {
  it('round-trips SM_SENDGOODSLIST entries', () => {
    const goods: GoodsEntry[] = [
      { name: '木剑', subMenu: 1, price: 55, stock: 50 },
      { name: '金创药(小量)', subMenu: 0, price: 44, stock: 200 },
    ];
    expect(decodeGoodsList(encodeGoodsList(goods))).toEqual(goods);
    expect(decodeGoodsList(encodeGoodsList([]))).toEqual([]);
  });

  it('rejects extra bytes in SM_SENDGOODSLIST', () => {
    const b = encodeGoodsList([{ name: '蜡烛', subMenu: 0, price: 22, stock: 10 }]);
    const longer = new Uint8Array(b.length + 1);
    longer.set(b);
    expect(() => decodeGoodsList(longer)).toThrow(ProtocolError);
  });
});
