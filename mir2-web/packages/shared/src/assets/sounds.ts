// Sound ids of the 1.76 client: SoundUtil.pas (constants 1-145, LoadSoundList, PlaySound) and Actor.pas SetSound /
// RunSound / RunActSound (2236-2470): skill sounds 10000 + id * 10 + k, monster sounds 200 + Appearance * 10 + k, human
// weapon, struck, scream and die sounds. Ids index wav\sound.lst; the converted files are listed in
// assets/sounds/manifest.json (packages/assets/src/fetchSounds.ts). No background music (decision 15).

/** SoundUtil.pas:36-39: footsteps on plain ground (left / right foot; run = + 2). */
export const S_WALK_GROUND_L = 1;
export const S_WALK_GROUND_R = 2;
export const S_RUN_GROUND_L = 3;
export const S_RUN_GROUND_R = 4;
/** SoundUtil.pas:70-77: the weapon swing of a human hit. */
export const S_HIT_SHORT = 50;
export const S_HIT_WOODEN = 51;
export const S_HIT_SWORD = 52;
export const S_HIT_DO = 53;
export const S_HIT_AXE = 54;
export const S_HIT_CLUB = 55;
export const S_HIT_LONG = 56;
export const S_HIT_FIST = 57;
/** SoundUtil.pas:79-84: the weapon that hits (struck weapon sound). */
export const S_STRUCK_SHORT = 60;
export const S_STRUCK_WOODEN = 61;
export const S_STRUCK_SWORD = 62;
export const S_STRUCK_DO = 63;
export const S_STRUCK_AXE = 64;
export const S_STRUCK_CLUB = 65;
/** SoundUtil.pas:86-94: the body / armour that is hit. */
export const S_STRUCK_BODY_SWORD = 70;
export const S_STRUCK_BODY_AXE = 71;
export const S_STRUCK_BODY_LONGSTICK = 72;
export const S_STRUCK_BODY_FIST = 73;
export const S_STRUCK_ARMOR_SWORD = 80;
export const S_STRUCK_ARMOR_AXE = 81;
export const S_STRUCK_ARMOR_LONGSTICK = 82;
export const S_STRUCK_ARMOR_FIST = 83;
/** SoundUtil.pas:118-119: Teleport out / in. */
export const S_SPACEMOVE_OUT = 109;
export const S_SPACEMOVE_IN = 110;
/** SoundUtil.pas:130-137: warrior skill shouts and swings. */
export const S_YEDO_MAN = 130;
export const S_YEDO_WOMAN = 131;
export const S_LONGHIT = 132;
export const S_WIDEHIT = 133;
export const S_FIREHIT = 137;
/** SoundUtil.pas:139-145 (interface section): human scream and death. */
export const S_MAN_STRUCK = 138;
export const S_WOM_STRUCK = 139;
export const S_MAN_DIE = 144;
export const S_WOM_DIE = 145;

/** Every fixed human / skill sound id above. */
export const HUMAN_SOUND_IDS: readonly number[] = [
  S_WALK_GROUND_L, S_WALK_GROUND_R, S_RUN_GROUND_L, S_RUN_GROUND_R,
  S_HIT_SHORT, S_HIT_WOODEN, S_HIT_SWORD, S_HIT_DO, S_HIT_AXE, S_HIT_CLUB, S_HIT_LONG, S_HIT_FIST,
  S_STRUCK_SHORT, S_STRUCK_WOODEN, S_STRUCK_SWORD, S_STRUCK_DO, S_STRUCK_AXE, S_STRUCK_CLUB,
  S_STRUCK_BODY_SWORD, S_STRUCK_BODY_AXE, S_STRUCK_BODY_LONGSTICK, S_STRUCK_BODY_FIST,
  S_STRUCK_ARMOR_SWORD, S_STRUCK_ARMOR_AXE, S_STRUCK_ARMOR_LONGSTICK, S_STRUCK_ARMOR_FIST,
  S_SPACEMOVE_OUT, S_SPACEMOVE_IN, S_YEDO_MAN, S_YEDO_WOMAN, S_LONGHIT, S_WIDEHIT, S_FIREHIT,
  S_MAN_STRUCK, S_WOM_STRUCK, S_MAN_DIE, S_WOM_DIE,
];

/** Actor.pas:2299-2301: k = 0 cast start (SM_SPELL), 1 flight, 2 explosion. */
export function magicSound(magicId: number, k: 0 | 1 | 2): number {
  return 10000 + magicId * 10 + k;
}

/** Actor.pas:2325-2331: k = 0 appear, 1 normal, 2 attack, 3 weapon, 4 scream, 5 die, 6 die 2. */
export function monsterSound(appearance: number, k: number): number {
  return 200 + appearance * 10 + k;
}

/** Actor.pas:2252-2262: the swing sound of a human hit by weapon look (feature weapon byte div 2). */
export function weaponHitSound(weaponLook: number): number {
  switch (weaponLook) {
    case 6: case 20: return S_HIT_SHORT;
    case 1: return S_HIT_WOODEN;
    case 2: case 13: case 9: case 5: case 14: case 22: return S_HIT_SWORD;
    case 4: case 17: case 10: case 15: case 16: case 23: return S_HIT_DO;
    case 3: case 7: case 11: return S_HIT_AXE;
    case 24: return S_HIT_CLUB;
    case 8: case 12: case 18: case 21: return S_HIT_LONG;
    default: return S_HIT_FIST;
  }
}

/**
 * Actor.pas:2268-2290: the sound of a body hit by a human weapon (hitter weapon look); armour = the struck human wears
 * dress look 3 (heavy armour). A monster struck by a human always uses the body table (2306-2318).
 */
export function struckBodySound(hitterWeaponLook: number, armour: boolean): number {
  const w = hitterWeaponLook;
  const kind = w === 6 || [1, 2, 4, 5, 9, 10, 13, 14, 15, 16, 17].includes(w) ? 0 : [3, 7, 11].includes(w) ? 1 : [8, 12, 18].includes(w) ? 2 : 3;
  return (armour ? S_STRUCK_ARMOR_SWORD : S_STRUCK_BODY_SWORD) + kind;
}

/**
 * LoadSoundList (SoundUtil.pas:150-178): lines "id:<tab>wav\file.wav"; blank lines and ';' comments skip; the id ends at
 * ':', ' ' or a tab; an id must be larger than every id before it (others are ignored); an id without a file is silent.
 * Returns id -> file path as written (backslashes kept).
 */
export function parseSoundList(text: string): Map<number, string> {
  const out = new Map<number, string>();
  let last = 0;
  for (const raw of text.split(/\r?\n/)) {
    if (raw === '' || raw.startsWith(';')) continue;
    const m = /^([^: \t]*)[: \t]?(.*)$/.exec(raw)!;
    const n = /^-?\d+$/.test(m[1]) ? Number(m[1]) : 0;
    if (n <= last) continue;
    last = n;
    const file = m[2].replace(/^[: \t]+/, '').trim();
    if (file !== '') out.set(n, file);
  }
  return out;
}
