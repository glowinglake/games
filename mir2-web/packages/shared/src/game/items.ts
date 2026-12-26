// Items, equipment slots and the character stat formula (M2Server/ObjBase.pas TBaseObject.RecalcAbilitys 2818-3530,
// M2Server/ItmUnit.pas TItem.ApplyItemParameters 556-650 and GetItemAddValue 117-190, M2Share.pas CheckUserItems
// 3513-3529, MirClient/ClFunc.pas GetTakeOnPosition 620-637). Pure functions shared by the server and the client.
import type { Range } from './combat';
import { hitSpeedPoints, levelAbility } from './levels';

/** Common/Grobal2.pas:70 MAXBAGITEM: bag slots including the 6 belt slots. */
export const MAX_BAG_ITEMS = 46;
/** The client shows bag slots 0-5 as the belt (keys 1-6, FState.pas:1368-1400). */
export const BELT_SLOTS = 6;
/** THumItems = array[0..12] (Common/Grobal2.pas:797-798). Only 0-9 are used in 1.76 (CheckUserItems). */
export const USE_ITEM_SLOTS = 13;

// Common/Grobal2.pas:43-55.
export const U_DRESS = 0;
export const U_WEAPON = 1;
export const U_RIGHTHAND = 2;
export const U_NECKLACE = 3;
export const U_HELMET = 4;
export const U_ARMRINGL = 5;
export const U_ARMRINGR = 6;
export const U_RINGL = 7;
export const U_RINGR = 8;
export const U_BUJUK = 9;

/** One StdItems row (LocalDB.pas:271-300 reads these columns). index = StdItems.Idx (Delphi wIndex = Idx + 1). */
export interface StdItem {
  index: number;
  name: string;
  stdMode: number;
  shape: number;
  weight: number;
  aniCount: number;
  /** ShortInt: weapons -1..-50 holy, armour lo/hi byte luck/curse. */
  source: number;
  reserved: number;
  looks: number;
  duraMax: number;
  ac: number;
  ac2: number;
  mac: number;
  mac2: number;
  dc: number;
  dc2: number;
  mc: number;
  mc2: number;
  sc: number;
  sc2: number;
  need: number;
  needLevel: number;
  price: number;
}

export type ItemType = 'weapon' | 'armor' | 'accessory' | 'etc';

/** LocalDB.pas:305-311. */
export function itemType(stdMode: number): ItemType {
  if (stdMode === 5 || stdMode === 6) return 'weapon';
  if (stdMode === 10 || stdMode === 11) return 'armor';
  if ([15, 19, 20, 21, 22, 23, 24, 26, 51, 52, 53, 54, 62, 63, 64].includes(stdMode)) return 'accessory';
  return 'etc';
}

/** M2Share.pas:3513-3529 CheckUserItems: may an item with this StdMode go into slot `where`? Slots 10-12 never. */
export function checkUserItems(where: number, stdMode: number): boolean {
  switch (where) {
    case U_DRESS:
      return stdMode === 10 || stdMode === 11;
    case U_WEAPON:
      return stdMode === 5 || stdMode === 6;
    case U_RIGHTHAND:
      return stdMode === 28 || stdMode === 29 || stdMode === 30;
    case U_NECKLACE:
      return stdMode === 19 || stdMode === 20 || stdMode === 21;
    case U_HELMET:
      return stdMode === 15;
    case U_ARMRINGL:
      return stdMode === 24 || stdMode === 25 || stdMode === 26;
    case U_ARMRINGR:
      return stdMode === 24 || stdMode === 26;
    case U_RINGL:
    case U_RINGR:
      return stdMode === 22 || stdMode === 23;
    case U_BUJUK:
      return stdMode === 25 || stdMode === 51;
    default:
      return false;
  }
}

/**
 * ClFunc.pas:620-637 GetTakeOnPosition: the default slot for a StdMode (-1 = not wearable). The state window decides
 * left/right rings and bracelets (FState.pas:3380-3420); an amulet (25) goes into the left bracelet slot there.
 */
export function takeOnPosition(stdMode: number): number {
  switch (stdMode) {
    case 5:
    case 6:
      return U_WEAPON;
    case 10:
    case 11:
      return U_DRESS;
    case 15:
    case 16:
      return U_HELMET;
    case 19:
    case 20:
    case 21:
      return U_NECKLACE;
    case 22:
    case 23:
      return U_RINGL;
    case 24:
    case 26:
      return U_ARMRINGR;
    case 28:
    case 29:
    case 30:
      return U_RIGHTHAND;
    case 25:
    case 51:
      return U_BUJUK;
    default:
      return -1;
  }
}

/** The client slot for a double-click take-on (FState.pas:3410-3420: an amulet goes into the left bracelet slot). */
export function clientTakeOnSlot(stdMode: number): number {
  const where = takeOnPosition(stdMode);
  return where === U_BUJUK ? U_ARMRINGL : where;
}

/** A worn item for RecalcAbilitys: the StdItems row, instance durability, and optional btValue[0..13]. */
export interface WornItem {
  std: StdItem;
  dura: number;
  values?: readonly number[];
}

/** TAddAbility (Common/Grobal2.pas): the sum of the worn items. */
interface AddAbility {
  ac: Range;
  mac: Range;
  dc: Range;
  mc: Range;
  sc: Range;
  hp: number;
  mp: number;
  hitPoint: number;
  speedPoint: number;
  hitSpeed: number;
  luck: number;
  unLuck: number;
  antiMagic: number;
  antiPoison: number;
  poisonRecover: number;
  healthRecover: number;
  spellRecover: number;
  weight: number;
  wearWeight: number;
  handWeight: number;
  undead: number;
}

const addRange = (r: Range, lo: number, hi: number): void => {
  r.lo += lo;
  r.hi += hi;
};

/**
 * ItmUnit.pas:556-650 TItem.ApplyItemParameters (with btValue = 0: this tree never adds upgrades to the wearer).
 * DEVIATION (M3 decision 3): helmets (15), rings (22) and bracelets (26) fall into no case in this tree (the generic
 * `else` is commented out, ItmUnit.pas:641-662), so they would give no AC/MAC. The real game adds their AC/MAC; we
 * follow the real game.
 */
/**
 * ItmUnit.pas:117-170 GetItemAddValue: the StdItems row with an item's btValue added. Weapon: DC2/MC2/SC2 + v0..v2,
 * AC/MAC + v3/v4 (luck / curse), AC2/MAC2 + v5/v6 (accuracy / speed), v7 1..10 = Source (holy). Armour and
 * accessories: AC2/MAC2/DC2/MC2/SC2 + v0..v4. Other items have no added values.
 */
export function withAddValues(s: StdItem, v: readonly number[]): StdItem {
  const at = (i: number): number => v[i] ?? 0;
  switch (itemType(s.stdMode)) {
    case 'weapon': {
      const holy = at(7);
      return {
        ...s, dc2: s.dc2 + at(0), mc2: s.mc2 + at(1), sc2: s.sc2 + at(2), ac: s.ac + at(3), mac: s.mac + at(4),
        ac2: s.ac2 + at(5), mac2: s.mac2 + at(6), source: holy >= 1 && holy <= 10 ? holy : s.source,
      };
    }
    case 'armor':
    case 'accessory':
      return { ...s, ac2: s.ac2 + at(0), mac2: s.mac2 + at(1), dc2: s.dc2 + at(2), mc2: s.mc2 + at(3), sc2: s.sc2 + at(4) };
    default:
      return s;
  }
}

function applyItemParameters(a: AddAbility, s: StdItem): void {
  switch (itemType(s.stdMode)) {
    case 'weapon':
      a.hitPoint += s.ac2;
      if (s.mac2 > 10) a.hitSpeed += s.mac2 - 10;
      else a.hitSpeed -= s.mac2;
      a.luck += s.ac;
      a.unLuck += s.mac;
      break;
    case 'armor':
      addRange(a.ac, s.ac, s.ac2);
      addRange(a.mac, s.mac, s.mac2);
      a.luck += s.source & 0xff;
      a.unLuck += (s.source >> 8) & 0xff;
      break;
    case 'accessory':
      switch (s.stdMode) {
        case 19:
          a.antiMagic += s.ac2;
          a.unLuck += s.mac;
          a.luck += s.mac2;
          break;
        case 63:
          a.hp += s.ac;
          a.mp += s.ac2;
          a.unLuck += s.mac;
          a.luck += s.mac2;
          break;
        case 20:
        case 24:
          a.hitPoint += s.ac2;
          a.speedPoint += s.mac2;
          break;
        case 62:
          a.handWeight += s.ac2;
          a.weight += s.mac;
          a.wearWeight += s.mac2;
          break;
        case 21:
        case 64:
          a.healthRecover += s.ac2;
          a.spellRecover += s.mac2;
          a.hitSpeed += s.ac - s.mac;
          break;
        case 23:
          a.antiPoison += s.ac2;
          a.poisonRecover += s.mac2;
          a.hitSpeed += s.ac - s.mac;
          break;
        case 15:
        case 22:
        case 26:
          // DEVIATION (decision 3): the real game's AC/MAC for helmets, rings and bracelets.
          addRange(a.ac, s.ac, s.ac2);
          addRange(a.mac, s.mac, s.mac2);
          break;
        default:
          // 52, 53, 54: only with boAddUserItemNewValue (off), else AC/MAC; 51: nothing. Not wearable in 1.76.
          break;
      }
      break;
    default:
      break;
  }
  addRange(a.dc, s.dc, s.dc2);
  addRange(a.mc, s.mc, s.mc2);
  addRange(a.sc, s.sc, s.sc2);
}

/** m_WAbil and the other values that RecalcAbilitys sets. */
export interface Abilities {
  maxHp: number;
  maxMp: number;
  ac: Range;
  mac: Range;
  dc: Range;
  mc: Range;
  sc: Range;
  /** Bag weight (RecalcBagWeight). */
  weight: number;
  maxWeight: number;
  wearWeight: number;
  maxWearWeight: number;
  handWeight: number;
  maxHandWeight: number;
  /** m_btHitPoint (accuracy) and m_btSpeedPoint (agility). */
  hitPoint: number;
  speedPoint: number;
  luck: number;
  /** m_nHitSpeed: attack speed from items (ClientHitXY: interval - hitSpeed * ItemSpeed). */
  hitSpeed: number;
  antiMagic: number;
  antiPoison: number;
  poisonRecover: number;
  healthRecover: number;
  spellRecover: number;
  /** m_AddAbil.btUndead from a holy weapon (GetHitStruckDamage on undead targets). */
  undeadBonus: number;
  /** m_nLight: 3 while a right-hand item with durability is worn. */
  light: number;
}

/**
 * ObjBase.pas:2818-3530 RecalcAbilitys for a player (suites, special rings and status buffs are not ported):
 * level stats (RecalcLevelAbilitys) plus every worn slot with Dura > 0. Weights: dress -> wear, weapon and right
 * hand -> hand, the others -> wear (2949-2961, 3093-3095). Bag weight = the sum of the bag (3360). Accuracy and agility
 * from RecalcHitSpeed (18556-18568) plus the items. antiMagic starts at 1 (2840).
 */
export function recalcAbility(job: number, level: number, worn: readonly (WornItem | null)[], bagWeight: number): Abilities {
  const base = levelAbility(job, level);
  const a: AddAbility = {
    ac: { lo: 0, hi: 0 }, mac: { lo: 0, hi: 0 }, dc: { lo: 0, hi: 0 }, mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 },
    hp: 0, mp: 0, hitPoint: 0, speedPoint: 0, hitSpeed: 0, luck: 0, unLuck: 0, antiMagic: 0, antiPoison: 0,
    poisonRecover: 0, healthRecover: 0, spellRecover: 0, weight: 0, wearWeight: 0, handWeight: 0, undead: 0,
  };
  let wearWeight = 0;
  let handWeight = 0;
  let light = 0;
  worn.forEach((w, i) => {
    if (!w || w.dura <= 0) return;
    const std = w.values ? withAddValues(w.std, w.values) : w.std;
    applyItemParameters(a, std);
    if (i === U_WEAPON || i === U_RIGHTHAND) handWeight += w.std.weight;
    else wearWeight += w.std.weight;
    if (i === U_WEAPON) {
      const src = std.source;
      if (src <= -1 && src >= -50) a.undead += -src;
      if (src <= -51 && src >= -100) a.undead += src + 50;
    }
    if (i === U_RIGHTHAND) light = 3;
  });
  const hs = hitSpeedPoints(job);
  const sum = (x: Range, y: Range): Range => ({ lo: x.lo + y.lo, hi: x.hi + y.hi });
  return {
    maxHp: Math.min(65535, base.maxHp + a.hp),
    maxMp: Math.min(65535, base.maxMp + a.mp),
    ac: sum(base.ac, a.ac),
    mac: sum(base.mac, a.mac),
    dc: sum(base.dc, a.dc),
    mc: sum(base.mc, a.mc),
    sc: sum(base.sc, a.sc),
    weight: bagWeight,
    maxWeight: base.maxWeight + a.weight,
    wearWeight,
    maxWearWeight: base.maxWearWeight + a.wearWeight,
    handWeight,
    maxHandWeight: base.maxHandWeight + a.handWeight,
    hitPoint: hs.hit + a.hitPoint,
    speedPoint: hs.speed + a.speedPoint,
    luck: a.luck - a.unLuck,
    hitSpeed: a.hitSpeed,
    antiMagic: 1 + a.antiMagic,
    antiPoison: a.antiPoison,
    poisonRecover: a.poisonRecover,
    healthRecover: a.healthRecover,
    spellRecover: a.spellRecover,
    undeadBonus: a.undead,
    light,
  };
}

/** M2Share.pas:2977-2991: the red hint texts of CheckTakeOnItems. */
export const MSG_NOT_FOR_WOMEN = '非女性用品.';
export const MSG_NOT_FOR_MEN = '非男性用品.';
export const MSG_HAND_WEIGHT = '腕力不够.';
export const MSG_WEAR_WEIGHT = '负重力不够.';
export const MSG_LEVEL = '等级不够.';
export const MSG_DC = '攻击力不够.';
export const MSG_MC = '魔法力不够.';
export const MSG_SC = '道术不够.';
export const MSG_JOB_OR_LEVEL = '职业不对或等级不够.';
export const MSG_JOB_OR_DC = '职业不对或攻击力不够.';
export const MSG_JOB_OR_MC = '职业不对或魔法力不够.';
export const MSG_JOB_OR_SC = '职业不对或道术不够.';

/** What CheckTakeOnItems reads from the wearer. */
export interface Wearer {
  /** 0 male, 1 female. */
  sex: number;
  job: number;
  level: number;
  /** m_WAbil (with the items worn now). */
  dc: Range;
  mc: Range;
  sc: Range;
  maxHandWeight: number;
  maxWearWeight: number;
  /** The StdItems weight of each worn slot (0 = empty), 13 entries. */
  wornWeights: readonly number[];
}

/** ObjBase.pas:23306-23323 GetUserItemWeitht: worn weight without the target slot, the weapon and the right hand. */
export function userItemWeight(wornWeights: readonly number[], where: number): number {
  let n = 0;
  wornWeights.forEach((w, i) => {
    if (where === -1 || (i !== where && i !== U_WEAPON && i !== U_RIGHTHAND)) n += w;
  });
  return n;
}

const hi = (r: Range): number => r.hi;
const lo16 = (n: number): number => n & 0xffff;
const hi16 = (n: number): number => (n >>> 16) & 0xffff;

/**
 * ObjBase.pas:22970-23250 CheckTakeOnItems. Returns null when the item may be worn, else the hint text (the client
 * gets it as a red system message); '' = refused without a text. Order: gender, weight, Need. Need 0-3 (level, DC,
 * MC, SC) and 10-13 (class + level/DC/MC/SC) are ported; the other codes (rebirth, credit, guild, castle, member)
 * need M5/M6 systems and refuse the item. GeeM2 equipment uses Need 0-3 only.
 */
export function checkTakeOn(where: number, s: StdItem, w: Wearer): string | null {
  if (s.stdMode === 10 && w.sex !== 0) return MSG_NOT_FOR_WOMEN;
  if (s.stdMode === 11 && w.sex !== 1) return MSG_NOT_FOR_MEN;
  if (where === U_WEAPON || where === U_RIGHTHAND) {
    if (s.weight > w.maxHandWeight) return MSG_HAND_WEIGHT;
  } else if (s.weight + userItemWeight(w.wornWeights, where) > w.maxWearWeight) {
    return MSG_WEAR_WEIGHT;
  }
  switch (s.need) {
    case 0:
      return w.level >= s.needLevel ? null : MSG_LEVEL;
    case 1:
      return hi(w.dc) >= s.needLevel ? null : MSG_DC;
    case 2:
      return hi(w.mc) >= s.needLevel ? null : MSG_MC;
    case 3:
      return hi(w.sc) >= s.needLevel ? null : MSG_SC;
    case 10:
      return w.job === lo16(s.needLevel) && w.level >= hi16(s.needLevel) ? null : MSG_JOB_OR_LEVEL;
    case 11:
      return w.job === lo16(s.needLevel) && hi(w.dc) >= hi16(s.needLevel) ? null : MSG_JOB_OR_DC;
    case 12:
      return w.job === lo16(s.needLevel) && hi(w.mc) >= hi16(s.needLevel) ? null : MSG_JOB_OR_MC;
    case 13:
      return w.job === lo16(s.needLevel) && hi(w.sc) >= hi16(s.needLevel) ? null : MSG_JOB_OR_SC;
    default:
      return '';
  }
}

/** The stat ranges an item shows on the wire (TStdItem after GetItemAddValue). */
export interface ItemStats {
  ac: Range;
  mac: Range;
  dc: Range;
  mc: Range;
  sc: Range;
}

const r16 = (lo: number, hiv: number): Range => ({ lo: lo & 0xffff, hi: hiv & 0xffff });

/**
 * ItmUnit.pas:117-190 GetItemAddValue with btValue = 0: weapons, armour and accessories show (Ac, Ac2), (Mac, Mac2),
 * (Dc, Dc2), (Mc, Mc2), (Sc, Sc2); every other item shows zeros.
 * DEVIATION: potions (StdMode 0) keep (Ac, Ac2) and (Mac, Mac2), so the client hint can print "恢复 30生命值"
 * (the 1.76 client has that hint code, FState.pas:4150-4180, but the server zeroes the values).
 */
export function itemStats(s: StdItem): ItemStats {
  const zero = { lo: 0, hi: 0 };
  const type = itemType(s.stdMode);
  if (type === 'etc') {
    if (s.stdMode === 0) return { ac: r16(s.ac, s.ac2), mac: r16(s.mac, s.mac2), dc: zero, mc: zero, sc: zero };
    return { ac: zero, mac: zero, dc: zero, mc: zero, sc: zero };
  }
  return { ac: r16(s.ac, s.ac2), mac: r16(s.mac, s.mac2), dc: r16(s.dc, s.dc2), mc: r16(s.mc, s.mc2), sc: r16(s.sc, s.sc2) };
}

/** ObjBase.pas:3780-3790: heal-over-time step interval: 600 - min(400, Level * 10) ms. */
export function incHealthSpellInterval(level: number): number {
  return 600 - Math.min(400, level * 10);
}

/** ObjBase.pas:3838-3839: HP and MP per heal-over-time step after the first: Level div 10 + 5 (the first step: 5). */
export function perHealthSpell(level: number): number {
  return Math.floor(level / 10) + 5;
}

/**
 * ObjBase.pas:9810-9830 MapRandomMove: a random cell inside the map edge (edge 2 below height 30, 20 below 150, else 50),
 * then SpaceMove's GetRandXY. Returns null when no walkable cell is found.
 */
export function mapRandomXY(
  random: (n: number) => number, width: number, height: number, canWalk: (x: number, y: number) => boolean,
): { x: number; y: number } | null {
  const edge = height < 150 ? (height < 30 ? 2 : 20) : 50;
  const x = random(width - edge - 1) + edge;
  const y = random(height - edge - 1) + edge;
  return getRandXY(random, width, height, x, y, canWalk);
}

/**
 * ObjBase.pas:4360-4390 SpaceMove.GetRandXY: walk right in steps (3 below width 80, else 10) until a walkable cell; at
 * the right edge jump to a random x and step down (or a random y). At most 201 tries.
 */
export function getRandXY(
  random: (n: number) => number, width: number, height: number, x: number, y: number,
  canWalk: (x: number, y: number) => boolean,
): { x: number; y: number } | null {
  const step = width < 80 ? 3 : 10;
  const edge = height < 150 ? (height < 50 ? 2 : 15) : 50;
  for (let n = 0; n < 201; n++) {
    if (canWalk(x, y)) return { x, y };
    if (x < width - edge - 1) {
      x += step;
    } else {
      x = random(width);
      if (y < height - edge - 1) y += step;
      else y = random(height);
    }
  }
  return null;
}

/** The town of a 传送石 (StdMode 2, Shape 1) by AniCount: 比奇传送石 17, 盟重传送石 18 (the 传送员 scripts' 比奇城 / 盟重). */
export const TELEPORT_STONE_TOWNS: ReadonlyMap<number, { map: string; x: number; y: number }> = new Map([
  [17, { map: '0', x: 333, y: 268 }],
  [18, { map: '3', x: 333, y: 333 }],
]);

/**
 * Not Delphi (Delphi eats every StdMode 2 item without effect; the user asked for this): a 传送石 is used without
 * limit and stays in the bag. 'town' = 比奇传送石 / 盟重传送石, 'random' = 随机传送石 (StdMode 2, Shape 2): a random
 * cell of the current map. 'escape' = 地牢逃脱石 (StdMode 2, Shape 3; server/data/customItems.ts): a random cell of the
 * home map, like 地牢逃脱卷 (EatUseItems shape 1).
 */
export function teleportStoneKind(it: { stdMode: number; shape: number; aniCount: number }): 'town' | 'random' | 'escape' | null {
  if (it.stdMode !== 2) return null;
  if (it.shape === 1 && TELEPORT_STONE_TOWNS.has(it.aniCount)) return 'town';
  if (it.shape === 2) return 'random';
  if (it.shape === 3) return 'escape';
  return null;
}
