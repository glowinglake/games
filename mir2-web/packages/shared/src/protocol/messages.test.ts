import { describe, expect, it } from 'vitest';
import { ProtocolError } from './codec';
import { CM_WALK } from './idents';
import {
  actionMessage, actorHeader, decodeCharDesc, decodeCharList, decodeCredentials, decodeEmpty, decodeLogon,
  decodeNewChar, decodeString, decodeTurn, encodeCharDesc, encodeCharList, encodeCredentials, encodeLogon,
  encodeNewChar, encodeString, encodeTurn, readAction,
} from './messages';

describe('body codecs round-trip', () => {
  it('credentials', () => {
    const c = { account: 'ann01', password: 'pw!' };
    expect(decodeCredentials(encodeCredentials(c))).toEqual(c);
  });

  it('character list', () => {
    const list = [
      { name: '张三丰', job: 2, hair: 3, level: 1, sex: 1, selected: true },
      { name: 'Bob', job: 0, hair: 10, level: 65535, sex: 0, selected: false },
    ];
    expect(decodeCharList(encodeCharList(list))).toEqual(list);
    expect(decodeCharList(encodeCharList([]))).toEqual([]);
  });

  it('new character', () => {
    const n = { name: 'Ann', hair: 4, job: 1, sex: 1 };
    expect(decodeNewChar(encodeNewChar(n))).toEqual(n);
  });

  it('single string, char desc, logon and turn bodies', () => {
    expect(decodeString(encodeString('0'))).toBe('0');
    expect(decodeCharDesc(encodeCharDesc({ feature: 0xffffffff, status: 0 }))).toEqual({ feature: 0xffffffff, status: 0 });
    const logon = { feature: 16974080, status: 0, featureEx: 0 };
    expect(decodeLogon(encodeLogon(logon))).toEqual(logon);
    const turn = { feature: 1, status: 2, name: 'Ann', nameColor: 255, slow: false, level: 0, job: 0, botState: 0 };
    expect(decodeTurn(encodeTurn(turn))).toEqual(turn);
    expect(decodeTurn(encodeTurn({ ...turn, slow: true, botState: 2 }))).toMatchObject({ slow: true, botState: 2 });
  });

  it('rejects extra bytes and non-empty bodies where none is expected', () => {
    const bytes = new Uint8Array([...encodeString('x'), 0]);
    expect(() => decodeString(bytes)).toThrow(ProtocolError);
    expect(() => decodeEmpty(new Uint8Array([1]))).toThrow(ProtocolError);
    decodeEmpty(new Uint8Array(0));
  });
});

describe('header helpers', () => {
  it('actionMessage packs MakeLong(x, y) into Recog and dir into Tag (ClMain.pas:3575-3583)', () => {
    const m = actionMessage(CM_WALK, 289, 618, 3);
    expect([m.ident, m.recog, m.tag, m.param, m.series]).toEqual([CM_WALK, 618 * 65536 + 289, 3, 0, 0]);
    expect(readAction(m)).toEqual({ x: 289, y: 618, dir: 3 });
  });

  it('actorHeader puts MakeWord(dir, light) in Series', () => {
    expect(actorHeader(5, 289, 618, 3, 2)).toEqual({ recog: 5, param: 289, tag: 618, series: 0x0203 });
  });
});
