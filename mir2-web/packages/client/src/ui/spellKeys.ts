// Skill hotkeys. Delphi stores one key char per skill (TClientMagic.Key) and knows only '1'..'8' (F1..F8). Not Delphi:
// a skill can also take a letter key ('A'..'Z', stored as the upper-case char code in the same byte, so the server
// saves it with the skill), because a Mac keyboard needs fn for the function keys. Letters that the play screen
// already uses are not free.

/** Letters with a play-screen action: G guild, M minimap, S group, T / W trade, Z pick up. */
export const RESERVED_LETTERS = 'GMSTWZ';

/** '1'..'8': the F1..F8 slots. */
export function isFKeySlot(key: number): boolean {
  return key >= 0x31 && key <= 0x38;
}

/** 'A'..'Z' without the reserved letters. */
export function isLetterKey(key: number): boolean {
  return key >= 0x41 && key <= 0x5a && !RESERVED_LETTERS.includes(String.fromCharCode(key));
}

export function isBindableKey(key: number): boolean {
  return isFKeySlot(key) || isLetterKey(key);
}

/** Text for a bound key: 'F1'..'F8', 'A'..'Z', or '' for none. */
export function keyLabel(key: number): string {
  if (isFKeySlot(key)) return `F${key - 0x30}`;
  if (isLetterKey(key)) return String.fromCharCode(key);
  return '';
}

/** KeyboardEvent.key (or physical KeyA..KeyZ code fallback for Chinese IME) -> upper-case char code, else null. */
export function letterCode(eventKey: string, eventCode?: string): number | null {
  if (/^[a-zA-Z]$/.test(eventKey)) return eventKey.toUpperCase().charCodeAt(0);
  if (typeof eventCode === 'string') {
    const m = /^Key([A-Z])$/.exec(eventCode);
    if (m) return m[1].charCodeAt(0);
  }
  return null;
}

/** The skill hotkey of a key press: F1..F8 -> '1'..'8', a free letter -> its code, else null. */
export function spellKeyOf(eventKey: string, eventCode?: string): number | null {
  const f = /^F([1-8])$/.exec(eventKey);
  if (f) return 0x30 + Number(f[1]);
  const code = letterCode(eventKey, eventCode);
  return code !== null && isLetterKey(code) ? code : null;
}
