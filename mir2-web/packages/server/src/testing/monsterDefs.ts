// GeeM2 Monster rows used by tests (values from GEEM2.db, LoadMonsterDB minimums applied).
import type { MonsterDef, StdItemDef } from '../data/gameData';

const base = { mp: 0, mac: 0, coolEye: 0, walkStep: 1, walkWait: 0 };

export const HEN: MonsterDef = {
  ...base, name: '鸡', race: 51, raceImg: 11, appr: 160, level: 2, undead: false, exp: 9, hp: 5, ac: 0, dc: 1, dcMax: 1,
  speed: 10, hit: 3, walkSpeed: 1400, attackSpeed: 3000,
};

export const SCARECROW: MonsterDef = {
  ...base, name: '稻草人', race: 83, raceImg: 18, appr: 27, level: 10, undead: true, exp: 15, hp: 20, ac: 0, dc: 1, dcMax: 2,
  speed: 10, hit: 5, walkSpeed: 1500, attackSpeed: 2500,
};

export const HALF_ORC: MonsterDef = {
  ...base, name: '半兽人', race: 83, raceImg: 19, appr: 100, level: 15, undead: false, exp: 30, hp: 30, ac: 1, dc: 4, dcMax: 9,
  speed: 15, hit: 6, walkSpeed: 1500, attackSpeed: 2500,
};

/** GeeM2 summon rows (decision 7): Race 100 skeleton, Race 113 shinsu (both Undead = 1 in GeeM2). */
export const SKELETON: MonsterDef = {
  ...base, name: '变异骷髅', race: 100, raceImg: 23, appr: 37, level: 16, undead: true, exp: 1, hp: 60, ac: 10, mac: 10, dc: 10,
  dcMax: 25, speed: 22, hit: 15, walkSpeed: 1000, attackSpeed: 2800,
};

export const SHINSU: MonsterDef = {
  ...base, name: '神兽', race: 113, raceImg: 54, appr: 170, level: 32, undead: true, exp: 1, hp: 100, ac: 8, mac: 6, dc: 6,
  dcMax: 20, speed: 10, hit: 10, walkSpeed: 200, attackSpeed: 200,
};

/** A StdItems row with zeros, then the given fields. */
export function stdRow(f: Partial<StdItemDef> & Pick<StdItemDef, 'index' | 'name' | 'stdMode'>): StdItemDef {
  return {
    shape: 0, weight: 0, aniCount: 0, source: 0, reserved: 0, looks: 0, duraMax: 1, ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 0,
    dc2: 0, mc: 0, mc2: 0, sc: 0, sc2: 0, need: 0, needLevel: 0, price: 0, ...f,
  };
}

/** GeeM2 StdItems rows used by tests (Idx, Name, Stdmode, Shape, Weight, Anicount, Looks, DuraMax, stats, Need). */
export const STD_POTION_HP = stdRow({ index: 1, name: '金创药(小量)', stdMode: 0, weight: 1, aniCount: 102, looks: 398, ac: 30, price: 40 });
export const STD_POTION_MP = stdRow({ index: 2, name: '魔法药(小量)', stdMode: 0, weight: 1, aniCount: 103, looks: 394, mac: 40, price: 40 });
export const STD_MEAT = stdRow({ index: 3, name: '肉', stdMode: 40, weight: 3, looks: 1, duraMax: 10000, price: 200 });
export const STD_CLOTH_M = stdRow({
  index: 4, name: '布衣(男)', stdMode: 10, shape: 1, weight: 5, looks: 60, duraMax: 5000, ac: 2, ac2: 2, mac2: 1, needLevel: 1, price: 120,
});
export const STD_CLOTH_F = stdRow({
  index: 5, name: '布衣(女)', stdMode: 11, shape: 1, weight: 5, looks: 80, duraMax: 5000, ac: 2, ac2: 2, mac2: 1, needLevel: 1, price: 120,
});
export const STD_SWORD = stdRow({ index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, looks: 30, duraMax: 4000, dc: 2, dc2: 5, needLevel: 1, price: 50 });
export const STD_BRONZE_SWORD = stdRow({
  index: 8, name: '青铜剑', stdMode: 5, shape: 2, weight: 7, looks: 31, duraMax: 6000, dc: 3, dc2: 7, needLevel: 5, price: 900,
});
export const STD_BOOK = stdRow({ index: 16, name: '基本剑术', stdMode: 4, weight: 1, duraMax: 7, price: 500 });
export const STD_CANDLE = stdRow({ index: 17, name: '蜡烛', stdMode: 30, weight: 1, looks: 130, duraMax: 8000, price: 10 });
export const STD_HEAVY_ARMOR_M = stdRow({
  index: 24, name: '重盔甲(男)', stdMode: 10, shape: 3, weight: 23, looks: 62, duraMax: 25000, ac: 4, ac2: 7, mac: 2, mac2: 3,
  needLevel: 22, price: 12000,
});
export const STD_HELMET = stdRow({ index: 47, name: '青铜头盔', stdMode: 15, weight: 4, looks: 100, duraMax: 8000, ac2: 1, needLevel: 10, price: 1000 });
export const STD_ESCAPE_SCROLL = stdRow({ index: 80, name: '地牢逃脱卷', stdMode: 3, shape: 1, weight: 1, aniCount: 106, looks: 408, needLevel: 1, price: 100 });
export const STD_HOME_SCROLL = stdRow({ index: 134, name: '回城卷', stdMode: 3, shape: 3, weight: 1, aniCount: 108, looks: 402, price: 500 });
export const STD_SUN_POTION = stdRow({ index: 159, name: '太阳水', stdMode: 0, shape: 1, weight: 2, looks: 16, ac: 70, mac: 110, needLevel: 1, price: 1000 });
export const STD_RANDOM_SCROLL = stdRow({ index: 163, name: '随机传送卷', stdMode: 3, shape: 2, weight: 1, aniCount: 107, looks: 404, needLevel: 1, price: 100 });
// M4: skill books (StdMode 4, Shape = job, DuraMax = NeedL1), poison powders and amulets (StdMode 25).
export const STD_BOOK_FIREBALL = stdRow({ index: 14, name: '火球术', stdMode: 4, shape: 1, weight: 1, duraMax: 7, price: 500 });
export const STD_BOOK_HEALING = stdRow({ index: 15, name: '治愈术', stdMode: 4, shape: 2, weight: 1, duraMax: 7, price: 500 });
export const STD_POISON_GREY = stdRow({ index: 44, name: '灰色药粉(少量)', stdMode: 25, shape: 1, weight: 1, looks: 251, duraMax: 5000, price: 5000 });
export const STD_POISON_YELLOW = stdRow({ index: 45, name: '黄色药粉(少量)', stdMode: 25, shape: 2, weight: 1, looks: 250, duraMax: 5000, price: 5000 });
export const STD_AMULET = stdRow({ index: 104, name: '护身符', stdMode: 25, shape: 5, weight: 1, looks: 270, duraMax: 10000, price: 500 });
export const STD_BOOK_SKELETON = stdRow({ index: 150, name: '召唤骷髅', stdMode: 4, shape: 2, weight: 1, duraMax: 19, price: 2000 });

/** Not a GeeM2 row: a heavy test item. */
export const STD_ROCK = stdRow({ index: 900, name: '石头', stdMode: 44, weight: 60, price: 1 });

/** Every test row above. */
export const ALL_TEST_ITEMS: readonly StdItemDef[] = [
  STD_POTION_HP, STD_POTION_MP, STD_MEAT, STD_CLOTH_M, STD_CLOTH_F, STD_SWORD, STD_BRONZE_SWORD, STD_BOOK, STD_CANDLE,
  STD_HEAVY_ARMOR_M, STD_HELMET, STD_ESCAPE_SCROLL, STD_HOME_SCROLL, STD_SUN_POTION, STD_RANDOM_SCROLL, STD_ROCK,
  STD_BOOK_FIREBALL, STD_BOOK_HEALING, STD_POISON_GREY, STD_POISON_YELLOW, STD_AMULET, STD_BOOK_SKELETON,
];
