import { describe, expect, it } from 'vitest';
import {
  decodeClientMagic, decodeMagicFire, decodeMagicFireEx, decodeMagicList, decodeSpell, encodeClientMagic, encodeMagicFire, encodeMagicList,
  encodeSpell, type ClientMagic,
} from './bodies';
import { ProtocolError } from './codec';

const FIREBALL: ClientMagic = {
  key: 0x31, level: 2, curTrain: 17,
  def: {
    id: 1, name: '火球术', effectType: 1, effect: 1, spell: 4, power: 8, maxPower: 8, defSpell: 1, defPower: 2, defMaxPower: 2,
    job: 1, needLevel: [7, 9, 11], maxTrain: [20, 35, 70], delay: 60,
  },
};
const HEAL: ClientMagic = { ...FIREBALL, key: 0, level: 0, curTrain: 0, def: { ...FIREBALL.def, id: 2, name: '治愈术', job: 2 } };

describe('M4 bodies', () => {
  it('round-trips one skill and a skill list', () => {
    expect(decodeClientMagic(encodeClientMagic(FIREBALL))).toEqual(FIREBALL);
    expect(decodeMagicList(encodeMagicList([FIREBALL, HEAL]))).toEqual([FIREBALL, HEAL]);
    expect(decodeMagicList(encodeMagicList([]))).toEqual([]);
  });

  it('round-trips SM_SPELL and SM_MAGICFIRE bodies', () => {
    expect(decodeSpell(encodeSpell(33))).toBe(33);
    expect(decodeMagicFire(encodeMagicFire(123456))).toBe(123456);
    expect(decodeMagicFire(encodeMagicFire(0))).toBe(0);
    // Not Delphi: an optional radius byte after the target id (a bigger area spell); absent = 0.
    expect(encodeMagicFire(7)).toHaveLength(4);
    expect(encodeMagicFire(7, 5)).toHaveLength(5);
    expect(decodeMagicFireEx(encodeMagicFire(7, 5))).toEqual({ targetId: 7, radius: 5 });
    expect(decodeMagicFireEx(encodeMagicFire(7))).toEqual({ targetId: 7, radius: 0 });
    expect(decodeMagicFire(encodeMagicFire(7, 5))).toBe(7);
  });

  it('rejects extra bytes', () => {
    const b = encodeSpell(1);
    const longer = new Uint8Array(b.length + 1);
    longer.set(b);
    expect(() => decodeSpell(longer)).toThrow(ProtocolError);
  });
});
