// Spawns and drops: GeeM2 text formats and the pure parts of the Delphi spawn and drop code.
// mongen.txt: TFrmDB.LoadMonGen (M2Server/LocalDB.pas:1152-1285). MonItems/<name>.txt: LoadMonitems (LocalDB.pas:1366-1409).
import { bankersRound } from '../util/delphi';
import type { Rng } from '../util/rng';

/** Common/Grobal2.pas:1084 sSTRING_GOLDNAME. */
export const GOLD_NAME = '金币';

export interface MonGenEntry {
  /** 1-based line number in mongen.txt (for logs and the skipped-spawn list). */
  line: number;
  map: string;
  x: number;
  y: number;
  monName: string;
  range: number;
  count: number;
  /** Minutes * 60 * 1000 (LocalDB.pas:1237). */
  zenMs: number;
  /** Percent chance that a whole batch spawns around one centre (LocalDB.pas:1240). */
  missionRate: number;
}

/** GetValidStr3: the next token, skipping leading dividers. Returns [token, rest]. */
function nextToken(s: string, dividers: string): [string, string] {
  let i = 0;
  while (i < s.length && dividers.includes(s[i])) i++;
  let j = i;
  while (j < s.length && !dividers.includes(s[j])) j++;
  return [s.slice(i, j), s.slice(j)];
}

/** Str_ToInt: the number, or def when the text is not an integer. */
function toInt(s: string, def: number): number {
  return /^-?\d+$/.test(s) ? Number(s) : def;
}

/** A name in double quotes may contain spaces (GetValidStrCap + ArrestStringEx). */
function nextName(s: string, dividers: string): [string, string] {
  const t = s.replace(/^[ \t]+/, '');
  if (t.startsWith('"')) {
    const end = t.indexOf('"', 1);
    if (end > 0) return [t.slice(1, end), t.slice(end + 1)];
  }
  return nextToken(t, dividers);
}

/**
 * LocalDB.pas:1209-1250. Lines that are empty or start with ';' are skipped. An entry is kept only with a map name,
 * a monster name and zen time <> 0 (the map-exists check is the caller's job). `loadgen` lines (extra files) are
 * not used by GeeM2 and are skipped.
 */
export function parseMonGen(text: string): MonGenEntry[] {
  const out: MonGenEntry[] = [];
  const lines = text.split(/\r?\n/);
  const D = ' \t';
  lines.forEach((raw, idx) => {
    if (raw === '' || raw[0] === ';' || raw.toLowerCase().startsWith('loadgen')) return;
    let rest = raw;
    let tok: string;
    [tok, rest] = nextToken(rest, D);
    const map = tok;
    [tok, rest] = nextToken(rest, D);
    const x = toInt(tok, 0);
    [tok, rest] = nextToken(rest, D);
    const y = toInt(tok, 0);
    let monName: string;
    [monName, rest] = nextName(rest, D);
    [tok, rest] = nextToken(rest, D);
    const range = toInt(tok, 0);
    [tok, rest] = nextToken(rest, D);
    const count = toInt(tok, 0);
    [tok, rest] = nextToken(rest, D);
    const zenMs = toInt(tok, -1) * 60 * 1000;
    [tok, rest] = nextToken(rest, D);
    const missionRate = toInt(tok, 0);
    if (map === '' || monName === '' || zenMs === 0) return;
    out.push({ line: idx + 1, map, x, y, monName, range, count, zenMs, missionRate });
  });
  return out;
}

/** TMonItem: drop chance (SelPoint + 1) / MaxPoint, i.e. the file's N/M (Grobal2.pas TMonItem). */
export interface MonItem {
  selPoint: number;
  maxPoint: number;
  name: string;
  count: number;
}

/** LocalDB.pas:1397-1409: "N/M name [count]"; dividers ' ', '/', TAB for N and M; count defaults to 1. */
export function parseMonItems(text: string): MonItem[] {
  const out: MonItem[] = [];
  for (const raw of text.split(/\r?\n/)) {
    if (raw === '' || raw[0] === ';') continue;
    let rest = raw;
    let tok: string;
    [tok, rest] = nextToken(rest, ' /\t');
    const n = toInt(tok, -1);
    [tok, rest] = nextToken(rest, ' /\t');
    const m = toInt(tok, -1);
    let name: string;
    [name, rest] = nextName(rest, ' \t');
    [tok, rest] = nextToken(rest, ' \t');
    const count = toInt(tok, 1);
    if (n > 0 && m > 0 && name !== '') out.push({ selPoint: n - 1, maxPoint: m, name, count });
  }
  return out;
}

/** The parts of a StdItems row that drops need. */
export interface DropStdItem {
  index: number;
  duraMax: number;
}

/** TUserItem subset: wIndex (StdItems.Idx), MakeIndex, Dura, DuraMax, optional 14-byte btValue (luck [3], curse [4]). */
export interface UserItem {
  makeIndex: number;
  index: number;
  dura: number;
  duraMax: number;
  values?: number[];
}

export interface RolledDrops {
  gold: number;
  items: UserItem[];
}

/**
 * UsrEngn.pas:1536-1607 MonGetRandomItems, called once at spawn. For each line: Random(MaxPoint) <= SelPoint.
 * Gold: Count div 2 + Random(Count). Item: Dura = Round(DuraMax / 100 * (20 + Random(80))).
 * Not ported (M3): RandomUpgradeItem (Random(MonRandomAddValue) = 0) and the unknown-ring roll; unknown item names
 * are skipped like CopyToUserItemFromName failing.
 */
export function rollMonItems(
  rng: Rng,
  lines: readonly MonItem[],
  stdItem: (name: string) => DropStdItem | undefined,
  nextMakeIndex: () => number,
): RolledDrops {
  let gold = 0;
  const items: UserItem[] = [];
  for (const line of lines) {
    if (rng.random(line.maxPoint) > line.selPoint) continue;
    if (line.name === GOLD_NAME) {
      gold += Math.floor(line.count / 2) + rng.random(line.count);
      continue;
    }
    const std = stdItem(line.name);
    if (!std) continue;
    const dura = bankersRound((std.duraMax / 100) * (20 + rng.random(80)));
    items.push({ makeIndex: nextMakeIndex(), index: std.index, dura, duraMax: std.duraMax });
  }
  return { gold, items };
}

/** M2Share.pas:3568-3578 GetGoldShape: the DnItems look of a gold pile. */
export function goldShape(gold: number): number {
  if (gold >= 1000) return 116;
  if (gold >= 300) return 115;
  if (gold >= 70) return 114;
  if (gold >= 30) return 113;
  return 112;
}

/** M2Share.pas:1959 nMonOneDropGoldCount (GeeM2 !setup.txt:753): the largest pile ScatterGolds makes. */
export const MON_ONE_DROP_GOLD = 2000;
/** ObjBase.pas:20683: ScatterGolds stops after 17 piles. */
export const MAX_GOLD_PILES = 17;

/** ObjBase.pas:20655-20687 ScatterGolds: the pile sizes (the caller stops early if a pile cannot be placed). */
export function goldPiles(gold: number): number[] {
  const piles: number[] = [];
  let left = gold;
  // Not Delphi: a pile grows past MON_ONE_DROP_GOLD when 17 piles would not hold it (x100 monster gold, user decision
  // 2026-11-27), so no gold is lost.
  const size = Math.max(MON_ONE_DROP_GOLD, Math.ceil(gold / MAX_GOLD_PILES));
  while (left > 0 && piles.length < MAX_GOLD_PILES) {
    const n = Math.min(left, size);
    piles.push(n);
    left -= n;
  }
  return piles;
}

/** One cell as GetItemEx sees it (Envir.pas:1276-1314). */
export interface DropCell {
  /** bo2C: map flag 0, no gate, no living moving object (corpses are fine). */
  free: boolean;
  /** Items on the cell. */
  items: number;
}

/**
 * ObjBase.pas:1534-1584 GetDropPosition: squares of radius 1..range around (x, y), rows top to bottom, cells left to
 * right; the first free cell without items wins. Else the free cell with the fewest items if that is < 8, else (x, y).
 */
export function dropPosition(x: number, y: number, range: number, cell: (x: number, y: number) => DropCell): { x: number; y: number } {
  let fewest = 999;
  let best = { x: 0, y: 0 };
  for (let i = 1; i <= range; i++) {
    for (let dy = -i; dy <= i; dy++) {
      for (let dx = -i; dx <= i; dx++) {
        const c = cell(x + dx, y + dy);
        if (c.items === 0) {
          if (c.free) return { x: x + dx, y: y + dy };
        } else if (c.free && fewest > c.items) {
          fewest = c.items;
          best = { x: x + dx, y: y + dy };
        }
      }
    }
  }
  return fewest < 8 ? best : { x, y };
}

/**
 * UsrEngn.pas:2006-2051 RegenMonsters: the spawn cell of each monster in a batch of n. If Random(100) < missionRate,
 * one centre in the square is rolled and each monster lands at centre - 10 + Random(20) per axis; else each monster
 * gets its own cell in the square centre +- range.
 */
export function spawnCells(rng: Rng, e: MonGenEntry, n: number): { x: number; y: number }[] {
  const out: { x: number; y: number }[] = [];
  const inSquare = (c: number): number => c - e.range + rng.random(e.range * 2 + 1);
  if (rng.random(100) < e.missionRate) {
    const cx = inSquare(e.x);
    const cy = inSquare(e.y);
    for (let i = 0; i < n; i++) out.push({ x: cx - 10 + rng.random(20), y: cy - 10 + rng.random(20) });
  } else {
    for (let i = 0; i < n; i++) {
      const x = inSquare(e.x);
      const y = inSquare(e.y);
      out.push({ x, y });
    }
  }
  return out;
}

/**
 * UsrEngn.pas:1955-1995 (AddBaseObject): while the cell is not walkable, shift x by n20 (2 on maps narrower than 50,
 * else 3); past the right margin n24 (2/20/50 by map height < 30 / < 250 / else) roll a new x and shift or roll y.
 * At most 31 tries; null = the monster is not created.
 */
export function placeMonster(
  rng: Rng,
  x: number,
  y: number,
  width: number,
  height: number,
  canWalk: (x: number, y: number) => boolean,
): { x: number; y: number } | null {
  const n20 = width < 50 ? 2 : 3;
  const n24 = height < 250 ? (height < 30 ? 2 : 20) : 50;
  let cx = x;
  let cy = y;
  for (let tries = 0; tries < 31; tries++) {
    if (canWalk(cx, cy)) return { x: cx, y: cy };
    if (width - n24 - 1 > cx) {
      cx += n20;
    } else {
      cx = rng.random(Math.floor(width / 2)) + n24;
      if (height - n24 - 1 > cy) cy += n20;
      else cy = rng.random(Math.floor(height / 2)) + n24;
    }
  }
  return null;
}
