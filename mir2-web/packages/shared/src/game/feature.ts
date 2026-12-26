// Actor feature packing and human library offsets.
// Feature = MakeLong(MakeWord(race, weapon), MakeWord(hair, dress)) (Grobal2.pas:2660-2706).

/** Actor.pas:15 HUMANFRAME: frames per human appearance block. */
export const HUMAN_FRAME = 600;

export function makeHumanFeature(race: number, dress: number, weapon: number, hair: number): number {
  return (((dress & 0xff) << 24) | ((hair & 0xff) << 16) | ((weapon & 0xff) << 8) | (race & 0xff)) >>> 0;
}

export const raceOf = (f: number): number => f & 0xff;
export const weaponOf = (f: number): number => (f >>> 8) & 0xff;
export const hairOf = (f: number): number => (f >>> 16) & 0xff;
export const dressOf = (f: number): number => (f >>> 24) & 0xff;

/** ObjBase.pas:19992-20012 GetFeature without items: dress = 0*2 + gender, weapon = 0*2 + gender. */
export function nakedHumanFeature(sex: number, hair: number): number {
  return makeHumanFeature(0, sex, sex, hair);
}

/** PlayScn.pas:2262: sex = dress mod 2. */
export function sexOfDress(dress: number): number {
  return dress % 2;
}

/** Actor.pas:1903 m_nBodyOffset = HUMANFRAME * dress. */
export function bodyOffset(dress: number): number {
  return HUMAN_FRAME * dress;
}

/** Actor.pas:3752-3768, 3835: weapon drawn only if weapon >= 2; offset HUMANFRAME * weapon. -1 = none. */
export function weaponOffset(weapon: number): number {
  return weapon >= 2 ? HUMAN_FRAME * weapon : -1;
}

/**
 * Hair encoding for mir2-web (we own both ends): the feature hair byte is the style index h, 0 = no hair.
 * Delphi does not agree with itself here: the server packs m_btHair*2+gender (ObjBase.pas:20011), while
 * the client treats the byte as a style and computes HUMANFRAME*(2h+sex) (Actor.pas:3186-3192). We keep
 * the client formula. Library: hair2 from "Legend of mirt" (Shanda hair.wzl is an empty stub):
 * 19200 frames = 16 styles x 2 sexes.
 */
export const HAIR_STYLE_COUNT = 16;

/** Actor.pas:3186-3192: h clamped to haircount-1; offset HUMANFRAME*(2h+sex) if h >= 1, else -1 (no hair). */
export function hairOffset(hair: number, sex: number): number {
  const h = Math.min(hair, HAIR_STYLE_COUNT - 1);
  return h >= 1 ? HUMAN_FRAME * (2 * h + sex) : -1;
}

/** Styles whose 600-frame blocks in hair2 hold a full set for both sexes (probe 2026-11-14). */
export const CREATE_HAIR_STYLES: readonly number[] = [3, 4, 5, 6, 7, 8, 9, 10];
