// Not Delphi data: 幻境 (H001–H010), rebuilt because GeeM2 turned it off (shared/game/huanjing.ts has the floors and
// why). Each floor copies its twin map's file, MapInfo flags and mongen spawns. Gates: the floor's forward exit is the
// walkthrough's exit (on the twin's gate cells there); its way back is the twin's stairs at the arrival point. Kill exp
// is doubled (the 幻境 text of the GeeM2 shop scripts: 双倍经验). The 7 -> 迷宫 -> 重装使者 -> 8 maze is left out:
// floor 7 leads straight to floor 8. tasks/todo.md has the table.
import {
  HUANJING_FLOORS, HUANJING_MERCHANTS, HUANJING_MONSTER_SWAPS,
} from '@mir2/shared/game/huanjing';
import { gateKey, type MapGate, type MapInfoData, type MerchantEntry } from '@mir2/shared/game/mapInfo';
import type { MonGenEntry } from '@mir2/shared/game/spawns';

export const HUANJING_EXP_RATE = 2;

/** The entrance NPC of the walkthrough: 盟重 幻境使者 (344,337). Its script is ours (GeeM2 has none). */
export const HUANJING_ENVOY: MerchantEntry = {
  script: 'HJenvoy', map: '3', x: 344, y: 337, name: '幻境使者', flag: 0, appr: 15, isCastle: false,
};

/** Script of 幻境使者 (wording from the GeeM2 shops' [@h1] 幻境 text, without the time charge). */
export const HUANJING_ENVOY_SCRIPT = [
  '[@main]',
  '曾经不为人知的幻境终于被发现了，\\',
  '幻境内的怪物是双倍经验，但是越往下走，怪物越强大。\\',
  '你想现在就进入幻境吗？\\ \\',
  '<进入幻境/@go>\\',
  '<离开/@exit>',
  '',
  '[@go]',
  '#if',
  '#act',
  'mapmove H001 73 67',
  '',
].join('\n');

type Cell = readonly [number, number];
/** cells on `map` -> `to` (tx, ty). */
const ROUTES: readonly { map: string; cells: readonly Cell[]; to: string; tx: number; ty: number }[] = [
  { map: 'H001', cells: [[72, 65]], to: '3', tx: 343, ty: 338 },
  { map: 'H001', cells: [[10, 9]], to: 'H002', tx: 205, ty: 198 },
  { map: 'H002', cells: [[205, 197]], to: 'H001', tx: 11, ty: 10 },
  { map: 'H002', cells: [[364, 229]], to: 'H003', tx: 16, ty: 19 },
  { map: 'H003', cells: [[16, 18]], to: 'H002', tx: 363, ty: 230 },
  // H003 -> H004: NPC 幻境向导 (83,83), GeeM2 script Hsender03-H003 (mapmove H004 12 27).
  { map: 'H004', cells: [[9, 25]], to: 'H003', tx: 83, ty: 85 },
  { map: 'H004', cells: [[193, 124]], to: 'H005', tx: 12, ty: 155 },
  { map: 'H005', cells: [[12, 154], [11, 155]], to: 'H004', tx: 192, ty: 123 },
  { map: 'H005', cells: [[36, 225], [36, 226]], to: 'H006', tx: 26, ty: 74 },
  { map: 'H006', cells: [[25, 75]], to: 'H005', tx: 37, ty: 228 },
  // The walkthrough's 尸王 tunnel (82,26) is the twin D717's gate 83,25.
  { map: 'H006', cells: [[83, 25]], to: 'H007', tx: 96, ty: 101 },
  { map: 'H007', cells: [[95, 102]], to: 'H006', tx: 82, ty: 26 },
  { map: 'H007', cells: [[123, 10]], to: 'H008', tx: 82, ty: 81 },
  { map: 'H008', cells: [[83, 82], [82, 83], [81, 84], [80, 85]], to: 'H007', tx: 122, ty: 11 },
  // The walkthrough's exit (22,29) is not a gate on D2013: a new gate cell.
  { map: 'H008', cells: [[22, 29]], to: 'H009', tx: 289, ty: 150 },
  { map: 'H009', cells: [[290, 151]], to: 'H008', tx: 24, ty: 30 },
  { map: 'H009', cells: [[149, 103]], to: 'H010', tx: 156, ty: 156 },
  { map: 'H010', cells: [[155, 155], [155, 156]], to: 'H009', tx: 151, ty: 105 },
  // H010 -> 圣域: NPC 圣域引路人 (370,374), GeeM2 script Hsender10-H010 (B101/B102 are not shipped: not open).
];

const boss = (map: string, x: number, y: number, monName: string, minutes: number): MonGenEntry =>
  ({ line: 0, map, x, y, monName, range: 3, count: 1, zenMs: minutes * 60_000, missionRate: 0 });

/**
 * One boss per floor that has none from its twin (floors 3, 4 and 8 keep the twin's 沃玛教主, 触龙神 and 虹魔教主).
 * Floor 6: the walkthrough's 古墓尸王 by the tunnel (the Monster table has no 古墓尸王: 尸王). The others are our
 * choice (no source names them): a boss of the floor's monster family, near the floor's way forward. Floor 9's twin
 * spawn 神石毒魔蛛 cannot show (no client frames): 赤月恶魔 of the 赤月 spiders instead.
 */
const BOSSES: readonly MonGenEntry[] = [
  boss('H001', 15, 16, '尸王', 10),
  boss('H002', 359, 222, '白野猪', 10),
  boss('H005', 43, 228, '黄泉教主', 30),
  boss('H006', 82, 28, '尸王', 10),
  boss('H007', 118, 12, '祖玛教主', 30),
  boss('H009', 156, 106, '赤月恶魔', 30),
  boss('H010', 373, 369, '牛魔王', 30),
];

export interface HuanjingParts {
  mapInfo: MapInfoData;
  monGen: MonGenEntry[];
  merchants: MerchantEntry[];
  marketScripts: Map<string, string>;
}

/**
 * Adds 幻境 to the loaded GeeM2 data: MapInfo maps and gates, spawns, merchants and the 幻境使者 script. Does
 * nothing unless every twin map is in MapInfo (test data, partial downloads).
 */
export function addHuanjing(parts: HuanjingParts): void {
  const { maps, gates } = parts.mapInfo;
  if (!HUANJING_FLOORS.every((f) => maps.has(f.twin))) return;
  for (const f of HUANJING_FLOORS) {
    const twin = maps.get(f.twin)!;
    maps.set(f.id, { id: f.id, fileId: f.id, title: f.title, flags: { ...twin.flags }, expRate: HUANJING_EXP_RATE });
  }
  for (const r of ROUTES) {
    for (const [sx, sy] of r.cells) {
      const g: MapGate = { srcMap: r.map, sx, sy, dstMap: r.to, dx: r.tx, dy: r.ty };
      gates.set(gateKey(r.map, sx, sy), g);
    }
  }
  const twinOf = new Map(HUANJING_FLOORS.map((f) => [f.twin, f.id]));
  const copies = parts.monGen
    .filter((e) => twinOf.has(e.map))
    .map((e) => ({ ...e, map: twinOf.get(e.map)!, monName: HUANJING_MONSTER_SWAPS.get(e.monName) ?? e.monName }));
  parts.monGen.push(...copies, ...BOSSES);
  parts.merchants.push(...HUANJING_MERCHANTS, HUANJING_ENVOY);
  parts.marketScripts.set(`${HUANJING_ENVOY.script}-${HUANJING_ENVOY.map}`.toLowerCase(), HUANJING_ENVOY_SCRIPT);
}

/** The added bosses of 幻境 (tests). */
export function huanjingBosses(): readonly MonGenEntry[] {
  return BOSSES;
}

/** The gate cells of 幻境 (tests). */
export function huanjingRoutes(): typeof ROUTES {
  return ROUTES;
}
