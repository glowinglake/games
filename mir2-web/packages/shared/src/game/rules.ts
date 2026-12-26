// Account and character rules from the Delphi login and DB servers.

/** M2Share.pas:130-132. */
export const JOB_WARRIOR = 0;
export const JOB_WIZARD = 1;
export const JOB_TAOIST = 2;

/**
 * DBServer/UsrSoc.pas:812: ChrCountOfAccount(sAccount) < 2. Not Delphi (user decision 2026-12-05): 4 characters, shown
 * on the select screen as 2 pages of 2 (selectScene.ts).
 */
export const MAX_CHARACTERS_PER_ACCOUNT = 4;
/** Not Delphi: the select screen shows this many characters per page (the 2 pedestals of the background art). */
export const CHARACTERS_PER_PAGE = 2;

/** Common/Grobal2.pas:16 ActorNameLen (bytes in GBK). */
export const ACTOR_NAME_LEN = 14;

/** LoginSrv/LSShare.pas:169-191 CheckAccountName: every char in '0'..'z' (GBK pairs are not supported here); String[10]. */
export function isValidAccountName(s: string): boolean {
  if (s.length < 1 || s.length > 10) return false;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c < 0x30 || c > 0x7a) return false;
  }
  return true;
}

/** TUserEntry.sPassword String[10] (Common/Grobal2.pas:594); printable ASCII only. */
export function isValidPassword(s: string): boolean {
  if (s.length < 1 || s.length > 10) return false;
  for (let i = 0; i < s.length; i++) {
    const c = s.charCodeAt(i);
    if (c < 0x21 || c > 0x7e) return false;
  }
  return true;
}

/** DBServer/UsrSoc.pas:758-791: characters a new name must not contain. */
const FORBIDDEN = new Set(' /@?\'"\\.,:;`~!#$%^&*()-_+=|[{]}');

/** Name length in GBK bytes: ASCII 1, other 2. */
export function charNameWidth(s: string): number {
  let n = 0;
  for (const ch of s) n += ch.codePointAt(0)! < 0x80 ? 1 : 2;
  return n;
}

/**
 * UsrSoc.pas:782-813: trimmed, 3..ActorNameLen bytes, no forbidden character. GBK lead byte $A1
 * (full-width punctuation and the ideographic space) maps to U+3000..U+303F.
 */
export function isValidCharName(s: string): boolean {
  if (s !== s.trim()) return false;
  const width = charNameWidth(s);
  if (width < 3 || width > ACTOR_NAME_LEN) return false;
  for (const ch of s) {
    const c = ch.codePointAt(0)!;
    if (c < 0x20 || c === 0x7f || FORBIDDEN.has(ch) || (c >= 0x3000 && c <= 0x303f)) return false;
  }
  return true;
}
