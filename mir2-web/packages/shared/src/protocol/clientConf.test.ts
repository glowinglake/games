import { describe, expect, it } from 'vitest';
import { CLIENT_CONF_SIZE, decodeClientConf, DELPHI_CLIENT_CONF, encodeClientConf } from './clientConf';

describe('TClientConf (SM_SERVERCONFIG body, Grobal2.pas:1684-1706)', () => {
  it('uses the Delphi record layout: 24 bytes, words at 6, 8, 10, booleans at 13..23', () => {
    const b = encodeClientConf({ ...DELPHI_CLIENT_CONF, wSpellTime: 0x0102, wHitTime: 0x0304, boShowRedHPLable: true, boAutoPuckUpItem: true });
    expect(b.length).toBe(CLIENT_CONF_SIZE);
    expect(CLIENT_CONF_SIZE).toBe(24);
    expect([b[6], b[7], b[8], b[9]]).toEqual([0x02, 0x01, 0x04, 0x03]);
    expect(b[5]).toBe(5); // btDieColor
    expect(b[12]).toBe(25); // btItemSpeed
    expect(b[18]).toBe(1); // boShowRedHPLable
    expect(b[19]).toBe(0); // boShowHPNumber
    expect(b[23]).toBe(1); // boAutoPuckUpItem
  });

  it('round-trips every field', () => {
    const c = { ...DELPHI_CLIENT_CONF, boRunHuman: true, wItemFlashTime: 777, boShowHPNumber: true, boMagicLock: true };
    expect(decodeClientConf(encodeClientConf(c))).toEqual(c);
  });

  it('has the Delphi M2Server defaults (M2Share.pas:2160-2181): HP bar and HP number off', () => {
    expect(DELPHI_CLIENT_CONF.boShowRedHPLable).toBe(false);
    expect(DELPHI_CLIENT_CONF.boShowHPNumber).toBe(false);
    expect(DELPHI_CLIENT_CONF.wHitTime).toBe(1400);
  });
});
