import { describe, expect, it } from 'vitest';
import { BodyReader, BodyWriter, decodeBatch, encodeBatch, makeMessage, ProtocolError } from './codec';
import * as I from './idents';

describe('idents', () => {
  it('keep the Delphi numbers and put custom idents at 60000+', () => {
    expect([I.CM_IDPASSWORD, I.CM_WALK, I.CM_RUN, I.CM_TURN]).toEqual([2001, 3011, 3013, 3010]);
    expect([I.SM_TURN, I.SM_WALK, I.SM_RUN, I.SM_DISAPPEAR, I.SM_LOGON, I.SM_NEWMAP]).toEqual([10, 11, 13, 30, 50, 51]);
    expect(I.SM_ACTION_GOOD).toBeGreaterThanOrEqual(I.CUSTOM_IDENT_MIN);
    expect(I.SM_ACTION_FAIL).toBeGreaterThanOrEqual(I.CUSTOM_IDENT_MIN);
  });
});

describe('encodeBatch / decodeBatch', () => {
  it('writes the 12-byte header, the body length and the body, little-endian', () => {
    const m = makeMessage(I.SM_WALK, { recog: -2, param: 289, tag: 618, series: 0x0102 }, new Uint8Array([9, 8]));
    expect([...encodeBatch([m])]).toEqual([
      0xfe, 0xff, 0xff, 0xff, 0x0b, 0x00, 0x21, 0x01, 0x6a, 0x02, 0x02, 0x01, 0x02, 0x00, 0x09, 0x08,
    ]);
  });

  it('round-trips several messages in one batch', () => {
    const msgs = [
      makeMessage(I.CM_WALK, { recog: 123456, tag: 3 }),
      makeMessage(I.SM_USERNAME, { recog: 7, param: 255 }, new Uint8Array([1, 2, 3])),
      makeMessage(I.SM_ACTION_GOOD),
    ];
    expect(decodeBatch(encodeBatch(msgs))).toEqual(msgs);
  });

  it('rejects empty and truncated batches', () => {
    expect(() => decodeBatch(new Uint8Array(0))).toThrow(ProtocolError);
    const bytes = encodeBatch([makeMessage(I.SM_WALK, {}, new Uint8Array([1, 2, 3]))]);
    expect(() => decodeBatch(bytes.subarray(0, 10))).toThrow(ProtocolError);
    expect(() => decodeBatch(bytes.subarray(0, bytes.length - 1))).toThrow(ProtocolError);
  });

  it('refuses header values outside u16', () => {
    expect(() => encodeBatch([makeMessage(I.SM_WALK, { param: 70000 })])).toThrow(RangeError);
  });
});

describe('BodyWriter / BodyReader', () => {
  it('round-trips u8, u16, u32, i32 and UTF-8 strings', () => {
    const body = new BodyWriter().u8(200).u16(65535).u32(0xffffffff).i32(-5).str('张三 abc').finish();
    const r = new BodyReader(body);
    expect([r.u8(), r.u16(), r.u32(), r.i32(), r.str()]).toEqual([200, 65535, 0xffffffff, -5, '张三 abc']);
    r.end();
  });

  it('throws ProtocolError on short bodies, extra bytes and bad UTF-8', () => {
    expect(() => new BodyReader(new Uint8Array([1])).u16()).toThrow(ProtocolError);
    const r = new BodyReader(new Uint8Array([1, 2]));
    r.u8();
    expect(() => r.end()).toThrow(ProtocolError);
    expect(() => new BodyReader(new Uint8Array([1, 0, 0xff])).str()).toThrow(ProtocolError);
  });

  it('refuses values outside the field range', () => {
    expect(() => new BodyWriter().u8(256)).toThrow(RangeError);
    expect(() => new BodyWriter().u32(-1)).toThrow(RangeError);
  });
});
