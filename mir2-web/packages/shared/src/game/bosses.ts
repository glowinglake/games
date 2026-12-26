// Not Delphi: the boss spawn areas drawn on the minimap and the full map (the user asked for them). The GeeM2 data has
// no boss flag, and HP or respawn time do not separate bosses from elite spawns (the "0" monsters), so the bosses are
// named here: the classic dungeon bosses of mongen.txt plus the guards around them (虹魔猪卫 / 虹魔蝎卫).
import type { MonGenEntry } from './spawns';

export const BOSS_NAMES: ReadonlySet<string> = new Set([
  '半兽勇士', '半兽统领', '骷髅精灵', '尸王', '石墓尸王', '巨型多角虫', '沃玛教主', '触龙神', '千年树妖', '白野猪',
  '邪恶毒蛇', '邪恶钳虫', '祖玛教主', '祖玛击雷将', '赤月恶魔', '双头金刚', '双头血魔', '神石毒魔蛛', '虹魔教主',
  '虹魔猪卫', '虹魔蝎卫', '封魔沃玛教主', '封魔祖玛教主', '黄泉教主', '牛魔王', '魔龙教主', '火龙教主',
  '南蛮野兽王', '南蛮丹墨', '狐月天珠', '红洞怨恶',
]);

/** A boss spawn area of one map: mongen centre (x, y) and range (cells), the monster name and how many spawn there. */
export interface BossArea {
  x: number;
  y: number;
  range: number;
  name: string;
  count: number;
  /** Live state (GET /api/bots/dots): how many of `count` are alive. Absent when the server does not spawn here. */
  alive?: number;
  /** Time until the missing ones come back; absent when all are alive. */
  respawnMs?: number;
}

/** The boss spawn areas of `map`; mongen lines of one boss on the same centre become one area (counts added). */
export function bossAreas(monGen: readonly MonGenEntry[], map: string): BossArea[] {
  const out: BossArea[] = [];
  for (const e of monGen) {
    if (e.map !== map || !BOSS_NAMES.has(e.monName)) continue;
    const same = out.find((a) => a.name === e.monName && a.x === e.x && a.y === e.y);
    if (same) {
      same.count += e.count;
      same.range = Math.max(same.range, e.range);
    } else {
      out.push({ x: e.x, y: e.y, range: e.range, name: e.monName, count: e.count });
    }
  }
  return out;
}
