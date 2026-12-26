import { describe, expect, it } from 'vitest';
import { scriptedRng } from '../util/scriptedRng';
import {
  checkTakeOn, checkUserItems, clientTakeOnSlot, getRandXY, incHealthSpellInterval, itemStats, itemType, mapRandomXY,
  MSG_DC, MSG_HAND_WEIGHT, MSG_JOB_OR_LEVEL, MSG_LEVEL, MSG_NOT_FOR_MEN, MSG_NOT_FOR_WOMEN, MSG_WEAR_WEIGHT,
  perHealthSpell, recalcAbility, takeOnPosition, U_ARMRINGL, U_ARMRINGR, U_DRESS, U_HELMET, U_NECKLACE, U_RIGHTHAND,
  U_RINGL, U_WEAPON, userItemWeight, type StdItem, type Wearer, type WornItem,
} from './items';
import { JOB_TAOIST, JOB_WARRIOR } from './rules';

/** A StdItems row with zeros, then the given fields. */
function std(f: Partial<StdItem>): StdItem {
  return {
    index: 0, name: 'x', stdMode: 0, shape: 0, weight: 0, aniCount: 0, source: 0, reserved: 0, looks: 0, duraMax: 1000,
    ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 0, dc2: 0, mc: 0, mc2: 0, sc: 0, sc2: 0, need: 0, needLevel: 0, price: 0, ...f,
  };
}

// GeeM2 StdItems rows (Idx 4, 5, 6, 17, 47).
const CLOTH_M = std({ index: 4, name: '布衣(男)', stdMode: 10, shape: 1, weight: 5, ac: 2, ac2: 2, mac2: 1, needLevel: 1, duraMax: 5000 });
const CLOTH_F = std({ index: 5, name: '布衣(女)', stdMode: 11, shape: 1, weight: 5, ac: 2, ac2: 2, mac2: 1, needLevel: 1, duraMax: 5000 });
const SWORD = std({ index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, dc: 2, dc2: 5, needLevel: 1, duraMax: 4000 });
const CANDLE = std({ index: 17, name: '蜡烛', stdMode: 30, weight: 1, duraMax: 8000 });
const HELMET = std({ index: 47, name: '青铜头盔', stdMode: 15, weight: 4, ac2: 1, needLevel: 10, duraMax: 8000 });

function worn(slots: Record<number, StdItem>, dura = 1000): (WornItem | null)[] {
  const out: (WornItem | null)[] = new Array(13).fill(null);
  for (const [k, s] of Object.entries(slots)) out[Number(k)] = { std: s, dura };
  return out;
}

describe('item kinds and slots (LocalDB.pas:305-311, M2Share.pas:3513-3529, ClFunc.pas:620-637)', () => {
  it('derives the item type from StdMode', () => {
    expect([itemType(5), itemType(11), itemType(15), itemType(26), itemType(25), itemType(0), itemType(30)])
      .toEqual(['weapon', 'armor', 'accessory', 'accessory', 'etc', 'etc', 'etc']);
  });

  it('accepts StdModes per slot; slots 10-12 accept nothing', () => {
    expect([checkUserItems(U_DRESS, 10), checkUserItems(U_DRESS, 5), checkUserItems(U_WEAPON, 6), checkUserItems(U_RIGHTHAND, 30)])
      .toEqual([true, false, true, true]);
    expect([checkUserItems(U_ARMRINGL, 25), checkUserItems(U_ARMRINGR, 25), checkUserItems(U_RINGL, 23), checkUserItems(U_HELMET, 16)])
      .toEqual([true, false, true, false]);
    expect([checkUserItems(10, 54), checkUserItems(11, 62), checkUserItems(12, 63)]).toEqual([false, false, false]);
  });

  it('gives the default take-on slot; an amulet goes to the left bracelet slot from the client', () => {
    expect([takeOnPosition(5), takeOnPosition(11), takeOnPosition(16), takeOnPosition(21), takeOnPosition(23)])
      .toEqual([U_WEAPON, U_DRESS, U_HELMET, U_NECKLACE, U_RINGL]);
    expect([takeOnPosition(26), takeOnPosition(29), takeOnPosition(0), clientTakeOnSlot(25), clientTakeOnSlot(24)])
      .toEqual([U_ARMRINGR, U_RIGHTHAND, -1, U_ARMRINGL, U_ARMRINGR]);
  });
});

describe('recalcAbility (ObjBase.pas:2818-3530, ItmUnit.pas:556-650)', () => {
  it('a naked level-1 warrior: level stats, antiMagic 1, no weight', () => {
    const a = recalcAbility(JOB_WARRIOR, 1, worn({}), 0);
    expect([a.maxHp, a.maxMp, a.dc, a.ac, a.mac, a.hitPoint, a.speedPoint, a.antiMagic, a.light])
      .toEqual([19, 15, { lo: 1, hi: 1 }, { lo: 0, hi: 0 }, { lo: 0, hi: 0 }, 5, 15, 1, 0]);
    expect([a.weight, a.maxWeight, a.wearWeight, a.maxWearWeight, a.handWeight, a.maxHandWeight]).toEqual([0, 50, 0, 15, 0, 12]);
  });

  it('wooden sword + cloth: DC 3-6, AC 2-2, MAC 0-1, hand 4, wear 5 (research 3.1 worked example)', () => {
    const a = recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: SWORD, [U_DRESS]: CLOTH_M }), 6);
    expect([a.dc, a.ac, a.mac]).toEqual([{ lo: 3, hi: 6 }, { lo: 2, hi: 2 }, { lo: 0, hi: 1 }]);
    expect([a.weight, a.wearWeight, a.handWeight, a.hitPoint, a.speedPoint, a.hitSpeed, a.luck]).toEqual([6, 5, 4, 5, 15, 0, 0]);
  });

  it('a candle counts as hand weight and gives light 3; a helmet adds AC (decision 3) and wear weight', () => {
    const a = recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: SWORD, [U_RIGHTHAND]: CANDLE, [U_HELMET]: HELMET }), 0);
    expect([a.handWeight, a.wearWeight, a.light, a.ac]).toEqual([5, 4, 3, { lo: 0, hi: 1 }]);
  });

  it('adds the item values as GetItemAddValue (ItmUnit.pas:117-170): weapon DC2 + v0, luck from v3', () => {
    const v = [2, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    const w = worn({ [U_WEAPON]: SWORD });
    w[U_WEAPON] = { ...w[U_WEAPON]!, values: v };
    const a = recalcAbility(JOB_WARRIOR, 1, w, 0);
    expect([a.dc, a.luck]).toEqual([{ lo: 3, hi: 8 }, 1]);
  });

  it('skips items with durability 0', () => {
    const a = recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: SWORD }, 0), 0);
    expect([a.dc, a.handWeight]).toEqual([{ lo: 1, hi: 1 }, 0]);
  });

  it('weapon: AC2 accuracy, MAC2 attack speed (> 10 adds, else subtracts), AC luck, MAC curse, holy Source', () => {
    const fast = std({ stdMode: 5, ac: 2, ac2: 3, mac: 1, mac2: 12, source: -2 });
    const a = recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: fast }), 0);
    expect([a.hitPoint, a.hitSpeed, a.luck, a.undeadBonus]).toEqual([8, 2, 1, 2]);
    const slow = std({ stdMode: 6, mac2: 3 });
    expect(recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: slow }), 0).hitSpeed).toBe(-3);
  });

  it('necklaces and bracelets by StdMode: 20/24 accuracy and agility, 19 anti-magic and luck, 21 recovery', () => {
    const n20 = std({ stdMode: 20, ac2: 2, mac2: 1, weight: 1 });
    const b24 = std({ stdMode: 24, ac2: 1, weight: 1 });
    const a = recalcAbility(JOB_TAOIST, 1, worn({ [U_NECKLACE]: n20, [U_ARMRINGR]: b24 }), 0);
    expect([a.hitPoint, a.speedPoint, a.wearWeight]).toEqual([8, 19, 2]);
    const n19 = std({ stdMode: 19, ac2: 3, mac: 1, mac2: 2 });
    const b = recalcAbility(JOB_WARRIOR, 1, worn({ [U_NECKLACE]: n19 }), 0);
    expect([b.antiMagic, b.luck]).toEqual([4, 1]);
    const n21 = std({ stdMode: 21, ac: 1, ac2: 2, mac: 0, mac2: 3 });
    const c = recalcAbility(JOB_WARRIOR, 1, worn({ [U_NECKLACE]: n21 }), 0);
    expect([c.healthRecover, c.spellRecover, c.hitSpeed]).toEqual([2, 3, 1]);
  });

  it('a ring adds AC/MAC (decision 3) and DC/MC/SC like every item', () => {
    const ring = std({ stdMode: 22, ac: 1, ac2: 2, mac2: 1, dc2: 1, sc: 1, sc2: 2 });
    const a = recalcAbility(JOB_TAOIST, 10, worn({ [U_RINGL]: ring }), 0);
    // Taoist L10 base: DC 0-1, SC 0-1, AC 0-0, MAC 1-3.
    expect([a.ac, a.mac, a.dc, a.sc]).toEqual([{ lo: 1, hi: 2 }, { lo: 1, hi: 4 }, { lo: 0, hi: 2 }, { lo: 1, hi: 3 }]);
  });
});

const wearer = (o: Partial<Wearer> = {}): Wearer => ({
  sex: 0, job: JOB_WARRIOR, level: 1, dc: { lo: 1, hi: 1 }, mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 }, maxHandWeight: 12,
  maxWearWeight: 15, wornWeights: new Array(13).fill(0), ...o,
});

describe('checkTakeOn (ObjBase.pas:22970-23250)', () => {
  it('lets a level-1 man wear the starter sword and cloth', () => {
    expect(checkTakeOn(U_WEAPON, SWORD, wearer())).toBeNull();
    expect(checkTakeOn(U_DRESS, CLOTH_M, wearer())).toBeNull();
  });

  it('checks the gender of clothes first', () => {
    expect(checkTakeOn(U_DRESS, CLOTH_F, wearer())).toBe(MSG_NOT_FOR_MEN);
    expect(checkTakeOn(U_DRESS, CLOTH_M, wearer({ sex: 1 }))).toBe(MSG_NOT_FOR_WOMEN);
  });

  it('weapon and right hand: weight <= MaxHandWeight; others: weight + other worn weight <= MaxWearWeight', () => {
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, weight: 13 }), wearer())).toBe(MSG_HAND_WEIGHT);
    const weights = [5, 4, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    expect(userItemWeight(weights, U_HELMET)).toBe(5);
    expect(userItemWeight(weights, -1)).toBe(10);
    expect(checkTakeOn(U_HELMET, std({ stdMode: 15, weight: 10 }), wearer({ wornWeights: weights }))).toBeNull();
    expect(checkTakeOn(U_HELMET, std({ stdMode: 15, weight: 11 }), wearer({ wornWeights: weights }))).toBe(MSG_WEAR_WEIGHT);
  });

  it('Need 0 level, 1 max DC; 10 class and level; other codes refuse without a text', () => {
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, needLevel: 5 }), wearer())).toBe(MSG_LEVEL);
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, need: 1, needLevel: 2 }), wearer())).toBe(MSG_DC);
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, need: 1, needLevel: 2 }), wearer({ dc: { lo: 1, hi: 2 } }))).toBeNull();
    const need10 = std({ stdMode: 5, need: 10, needLevel: (5 << 16) | JOB_TAOIST });
    expect(checkTakeOn(U_WEAPON, need10, wearer({ level: 5 }))).toBe(MSG_JOB_OR_LEVEL);
    expect(checkTakeOn(U_WEAPON, need10, wearer({ level: 5, job: JOB_TAOIST }))).toBeNull();
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, need: 200 }), wearer())).toBe('');
  });
});

describe('itemStats (ItmUnit.pas:117-190 GetItemAddValue)', () => {
  it('shows the stat pairs of equipment, zeros for other items, and the HP/MP of potions (deviation)', () => {
    expect(itemStats(SWORD)).toEqual({ ac: { lo: 0, hi: 0 }, mac: { lo: 0, hi: 0 }, dc: { lo: 2, hi: 5 }, mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 } });
    expect(itemStats(CLOTH_M).mac).toEqual({ lo: 0, hi: 1 });
    expect(itemStats(std({ stdMode: 0, ac: 30 })).ac).toEqual({ lo: 30, hi: 0 });
    expect(itemStats(std({ stdMode: 3, ac: 30, dc: 4 }))).toEqual({
      ac: { lo: 0, hi: 0 }, mac: { lo: 0, hi: 0 }, dc: { lo: 0, hi: 0 }, mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 },
    });
  });
});

describe('potion timing (ObjBase.pas:3780-3840)', () => {
  it('steps every 600 - min(400, Level * 10) ms with Level div 10 + 5 points', () => {
    expect([incHealthSpellInterval(1), incHealthSpellInterval(20), incHealthSpellInterval(45)]).toEqual([590, 400, 200]);
    expect([perHealthSpell(1), perHealthSpell(30)]).toEqual([5, 8]);
  });
});

describe('teleport cells (ObjBase.pas:4360-4390 GetRandXY, 9810-9830 MapRandomMove)', () => {
  it('returns the cell itself when it is walkable, else steps right by 10 on a wide map', () => {
    const rng = scriptedRng([]);
    expect(getRandXY(rng.random, 700, 700, 100, 100, () => true)).toEqual({ x: 100, y: 100 });
    expect(getRandXY(rng.random, 700, 700, 100, 100, (x) => x >= 125)).toEqual({ x: 130, y: 100 });
  });

  it('at the right edge jumps to a random x and steps down; gives up after 201 tries', () => {
    const rng = scriptedRng([7]);
    expect(getRandXY(rng.random, 700, 700, 645, 100, (x, y) => y === 110)).toEqual({ x: 7, y: 110 });
    expect(getRandXY(() => 0, 40, 40, 0, 0, () => false)).toBeNull();
  });

  it('MapRandomMove picks x = Random(w - edge - 1) + edge with edge 50 on a 700-row map', () => {
    const rng = scriptedRng([10, 20]);
    expect(mapRandomXY(rng.random, 700, 700, () => true)).toEqual({ x: 60, y: 70 });
  });
});
