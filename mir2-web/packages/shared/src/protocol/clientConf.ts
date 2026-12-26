// TClientConf (Common/Grobal2.pas:1684-1706): the SM_SERVERCONFIG body. Delphi record layout with default alignment:
// bytes 0..5 = 5 booleans + btDieColor, words at 6, 8, 10, btItemSpeed at 12, 11 booleans at 13..23 (24 bytes, no pad).
import { BodyReader, BodyWriter } from './codec';

export interface ClientConf {
  boClientCanSet: boolean;
  boRunHuman: boolean;
  boRunMon: boolean;
  boRunNpc: boolean;
  boWarRunAll: boolean;
  btDieColor: number;
  wSpellTime: number;
  /** Delphi spells it wHitIime. */
  wHitTime: number;
  wItemFlashTime: number;
  btItemSpeed: number;
  boCanStartRun: boolean;
  boParalyCanRun: boolean;
  boParalyCanWalk: boolean;
  boParalyCanHit: boolean;
  boParalyCanSpell: boolean;
  /** A red HP bar over every actor (DrawScrn.pas:305). */
  boShowRedHPLable: boolean;
  /** "HP/MaxHP" over every actor (DrawScrn.pas:299-304). */
  boShowHPNumber: boolean;
  boShowJobLevel: boolean;
  boDuraAlert: boolean;
  boMagicLock: boolean;
  boAutoPuckUpItem: boolean;
}

export const CLIENT_CONF_SIZE = 24;

/**
 * Not Delphi: SM_SERVERCONFIG Series bit 0 = auto Flaming Sword (server MIR2_AUTO_FIRE_SWORD). The 烈火剑法 key is then a
 * toggle, so the client uses the 500 ms skill key gap instead of the 10 s Flaming Sword gap. Delphi sends 0.
 */
export const SERVER_CONFIG_AUTO_FIRE_SWORD = 1;

/** M2Server g_Config.ClientConf defaults (M2Share.pas:2160-2181). */
export const DELPHI_CLIENT_CONF: Readonly<ClientConf> = {
  boClientCanSet: true,
  boRunHuman: false,
  boRunMon: false,
  boRunNpc: false,
  boWarRunAll: false,
  btDieColor: 5,
  wSpellTime: 500,
  wHitTime: 1400,
  wItemFlashTime: 500,
  btItemSpeed: 25,
  boCanStartRun: false,
  boParalyCanRun: false,
  boParalyCanWalk: false,
  boParalyCanHit: false,
  boParalyCanSpell: false,
  boShowRedHPLable: false,
  boShowHPNumber: false,
  boShowJobLevel: true,
  boDuraAlert: true,
  boMagicLock: false,
  boAutoPuckUpItem: false,
};

const BOOLS_A = ['boClientCanSet', 'boRunHuman', 'boRunMon', 'boRunNpc', 'boWarRunAll'] as const;
const BOOLS_B = [
  'boCanStartRun', 'boParalyCanRun', 'boParalyCanWalk', 'boParalyCanHit', 'boParalyCanSpell', 'boShowRedHPLable',
  'boShowHPNumber', 'boShowJobLevel', 'boDuraAlert', 'boMagicLock', 'boAutoPuckUpItem',
] as const;

export function encodeClientConf(c: ClientConf): Uint8Array {
  const w = new BodyWriter();
  for (const k of BOOLS_A) w.u8(c[k] ? 1 : 0);
  w.u8(c.btDieColor).u16(c.wSpellTime).u16(c.wHitTime).u16(c.wItemFlashTime).u8(c.btItemSpeed);
  for (const k of BOOLS_B) w.u8(c[k] ? 1 : 0);
  return w.finish();
}

export function decodeClientConf(b: Uint8Array): ClientConf {
  const r = new BodyReader(b);
  const a = BOOLS_A.map(() => r.u8() !== 0);
  const btDieColor = r.u8();
  const wSpellTime = r.u16();
  const wHitTime = r.u16();
  const wItemFlashTime = r.u16();
  const btItemSpeed = r.u8();
  const bb = BOOLS_B.map(() => r.u8() !== 0);
  r.end();
  const c = { btDieColor, wSpellTime, wHitTime, wItemFlashTime, btItemSpeed } as ClientConf;
  BOOLS_A.forEach((k, i) => (c[k] = a[i]!));
  BOOLS_B.forEach((k, i) => (c[k] = bb[i]!));
  return c;
}
