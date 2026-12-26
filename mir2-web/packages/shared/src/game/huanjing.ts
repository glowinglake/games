// Not Delphi data: 幻境 (H001–H010). GeeM2 turned it off (no MapInfo, no mongen, NPC lines commented out), so the
// port rebuilds it. The Shanda client's H001–H009 map files are exact copies of the maps below ("twins"); H010 has no
// file, and D2073 is its likely twin (the same minimap 184 in MiniMap.txt). The floor order and exits follow a player
// walkthrough (sohu.com/a/872052274_122317256); the server data is in packages/server/src/data/huanjing.ts.

export interface HuanjingFloor {
  /** Map id (MapInfo, map file name). */
  id: string;
  title: string;
  /** The shipped map whose file and spawns the floor copies. */
  twin: string;
}

export const HUANJING_FLOORS: readonly HuanjingFloor[] = [
  { id: 'H001', title: '幻境一层', twin: 'E602' },
  { id: 'H002', title: '幻境二层', twin: 'D711' },
  { id: 'H003', title: '幻境三层', twin: 'D024' },
  { id: 'H004', title: '幻境四层', twin: 'D606' },
  { id: 'H005', title: '幻境五层', twin: 'D2053' },
  { id: 'H006', title: '幻境六层', twin: 'D717' },
  { id: 'H007', title: '幻境七层', twin: 'D505' },
  { id: 'H008', title: '幻境八层', twin: 'D2013' },
  { id: 'H009', title: '幻境九层', twin: 'D10031' },
  { id: 'H010', title: '幻境十层', twin: 'D2073' },
];

/** Map id -> the map file it copies (the asset pipeline writes `<id>.map` from `<twin>.map`). */
export const MAP_FILE_COPIES: ReadonlyMap<string, string> = new Map(HUANJING_FLOORS.map((f) => [f.id, f.twin]));

/**
 * The 幻境 merchants of GeeM2's Merchant.txt (lines commented out there; their Market_Def scripts exist), plus
 * 圣域引路人 on H010 with the GeeM2 script Hsender10-H010 at the walkthrough's 圣域之门 (370,374). Columns as in
 * Merchant.txt: script, map, x, y, name, flag, appr.
 */
export const HUANJING_MERCHANTS: readonly {
  script: string; map: string; x: number; y: number; name: string; flag: number; appr: number; isCastle: boolean;
}[] = [
  { script: 'hsender01', map: 'H001', x: 72, y: 68, name: '神秘老人', flag: 0, appr: 1, isCastle: false },
  { script: 'H1H3', map: 'H003', x: 89, y: 79, name: '幻境小贩', flag: 0, appr: 3, isCastle: false },
  { script: 'H6H3', map: 'H003', x: 80, y: 87, name: '仓库管理员', flag: 0, appr: 9, isCastle: false },
  { script: 'Hsender03', map: 'H003', x: 83, y: 83, name: '幻境向导', flag: 0, appr: 15, isCastle: false },
  { script: 'H1H7', map: 'H007', x: 170, y: 170, name: '幻境小贩', flag: 0, appr: 3, isCastle: false },
  { script: 'H6H7', map: 'H007', x: 160, y: 180, name: '仓库管理员', flag: 0, appr: 9, isCastle: false },
  { script: 'Hsender07', map: 'H007', x: 55, y: 75, name: '沙巴克密使', flag: 0, appr: 12, isCastle: false },
  { script: 'Hmaker08', map: 'H008', x: 28, y: 21, name: '升级师', flag: 0, appr: 15, isCastle: false },
  { script: 'Hsender10', map: 'H010', x: 370, y: 374, name: '圣域引路人', flag: 0, appr: 1, isCastle: false },
];

/** Twin spawns whose monster art is in neither client (尸魔洞 D2053) become 尸王 (same frame table, RaceImg 19). */
export const HUANJING_MONSTER_SWAPS: ReadonlyMap<string, string> = new Map([
  ['恶灵僵尸', '尸王'],
  ['恶灵尸王', '尸王'],
]);
