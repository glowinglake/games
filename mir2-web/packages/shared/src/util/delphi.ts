// Small Delphi helpers used by ported code.

/**
 * Delphi Round: banker's rounding (x.5 goes to the even integer).
 * Used by TActor.Shift (MirClient/Actor.pas:1779-1884) and CXYfromMouseXY (MirClient/PlayScn.pas:1859-1868).
 */
export function bankersRound(x: number): number {
  const f = Math.floor(x);
  const d = x - f;
  if (d < 0.5) return f + 0;
  if (d > 0.5) return f + 1;
  return f % 2 === 0 ? f + 0 : f + 1;
}

/** MakeLong (Common/Grobal2.pas): lo word in bits 0-15, hi word in bits 16-31, as a signed int32 (TDefaultMessage.Recog). */
export function makeLong(lo: number, hi: number): number {
  return ((hi & 0xffff) << 16) | (lo & 0xffff);
}

export function loWord(n: number): number {
  return n & 0xffff;
}

export function hiWord(n: number): number {
  return (n >>> 16) & 0xffff;
}

/** MakeWord: lo byte in bits 0-7, hi byte in bits 8-15. */
export function makeWord(lo: number, hi: number): number {
  return ((hi & 0xff) << 8) | (lo & 0xff);
}

export function loByte(n: number): number {
  return n & 0xff;
}

export function hiByte(n: number): number {
  return (n >>> 8) & 0xff;
}
