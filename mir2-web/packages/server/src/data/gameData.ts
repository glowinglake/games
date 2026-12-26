// GeeM2 game data for the server: monsters, items and skills (Magic) from GEEM2.db (read-only, node:sqlite), spawns from
// Envir/mongen.txt, drops from Envir/MonItems/<name>.txt, the exp table from Exps.ini, and M5 map info / NPCs / scripts.
// Files are UTF-8.
// Loader rules: M2Server/LocalDB.pas:445-1006 LoadMapInfo, 1088-1150 LoadMerchant, 1288-1364 LoadMonsterDB,
// 1366-1409 LoadMonitems, 1429-1481 LoadNpcs, 1617-1649 LoadUnbindList; UsrEngn.pas:2578-2611 MonInitialize.
import { EXTRA_STD_ITEMS } from './customItems';
import { EXTRA_MAGICS } from './customMagics';
import { parseMakeItems, type MakeMaterial } from '@mir2/shared/game/makeItem';
import { addHuanjing } from './huanjing';
import {
  addBookshopBooks, addCityTeleports, addMarketLinks, addClassicBossDrops, addDeadEndVendors, addTaoyuanSpawns,
  applyClassicMonsterPatches, applyScriptLinkFixes,
} from './scriptFixes';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { parseExpsIni, type ExpConfig } from '@mir2/shared/game/levels';
import type { StdItem } from '@mir2/shared/game/items';
import { LAST_SKILL_ID, type MagicDef } from '@mir2/shared/game/magic';
import {
  emptyMapInfo, parseMapInfo, parseMerchantTxt, parseMiniMapTxt, parseNpcsTxt, parseUnbindList,
  type MapInfoData, type MerchantEntry, type NpcEntry,
} from '@mir2/shared/game/mapInfo';
import { parseMonGen, parseMonItems, type MonGenEntry, type MonItem } from '@mir2/shared/game/spawns';
import { BOSS_NAMES } from '@mir2/shared/game/bosses';
import { boostMonItems } from './dropBoost';

/** Post-1.76 hero / auction / recycle NPC names skipped on load (m5-delphi-facts.md sections 1.4 & 3.4). */
export const SKIP_NPC_NAMES: ReadonlySet<string> = new Set([
  '英雄使者', '雇佣商人', '回收商人', '拍卖师', '宝玉专家', '公告板', '垃圾收购员',
]);

export interface MonsterDef {
  name: string;
  race: number;
  raceImg: number;
  appr: number;
  level: number;
  /** Undead = 1: LA_UNDEAD (m_btLifeAttrib). */
  undead: boolean;
  coolEye: number;
  exp: number;
  hp: number;
  mp: number;
  /** AC and MAC are MakeLong(x, x): lo = hi (UsrEngn.pas:2593-2594). */
  ac: number;
  mac: number;
  dc: number;
  dcMax: number;
  speed: number;
  hit: number;
  /** max(200, WALK_SPD) ms between actions (LocalDB.pas:1348). */
  walkSpeed: number;
  /** max(1, WalkStep). */
  walkStep: number;
  walkWait: number;
  /** max(200, ATTACK_SPD) ms between attacks (LocalDB.pas:1356). */
  attackSpeed: number;
}

/** A StdItems row (shared/game/items.ts StdItem). */
export type StdItemDef = StdItem;

export interface GameData {
  monsters: Map<string, MonsterDef>;
  stdItems: Map<string, StdItemDef>;
  stdByIndex: Map<number, StdItemDef>;
  monItems: Map<string, MonItem[]>;
  monGen: MonGenEntry[];
  exp: ExpConfig;
  /** The 1.76 skills (Magic ids 1..33) by id and by name (FindMagic(StdItem.Name), ObjBase.pas:23443-23477). */
  magics: Map<number, MagicDef>;
  magicByName: Map<string, MagicDef>;
  mapInfo: MapInfoData;
  merchants: MerchantEntry[];
  npcs: NpcEntry[];
  /** Lowercase `${script}-${map}` -> raw script text. */
  marketScripts: Map<string, string>;
  /** Lowercase `${name}-${map}` -> raw script text. */
  npcScripts: Map<string, string>;
  /** Shape -> item name (UnbindList.txt). */
  unbind: Map<number, string>;
  /** Map id -> 1-based MiniMap index (Envir/MiniMap.txt). */
  miniMaps: Map<string, number>;
  /** 炼药 recipes: item name -> materials (Envir/MakeItem.txt). */
  makeItems: Map<string, MakeMaterial[]>;
}

type Row = Record<string, unknown>;
const num = (r: Row, k: string): number => Number(r[k] ?? 0);

export function monsterFromRow(r: Row): MonsterDef {
  return {
    name: String(r.Name),
    race: num(r, 'Race'),
    raceImg: num(r, 'RaceImg'),
    appr: num(r, 'Appr'),
    level: num(r, 'Lvl'),
    undead: num(r, 'Undead') === 1,
    coolEye: num(r, 'CoolEye'),
    exp: num(r, 'Exp'),
    hp: num(r, 'HP'),
    mp: num(r, 'MP'),
    ac: num(r, 'AC'),
    mac: num(r, 'MAC'),
    dc: num(r, 'DC'),
    dcMax: num(r, 'DCMAX'),
    speed: num(r, 'SPEED'),
    hit: num(r, 'HIT'),
    walkSpeed: Math.max(200, num(r, 'WALK_SPD')),
    walkStep: Math.max(1, num(r, 'WalkStep')),
    walkWait: num(r, 'WalkWait'),
    attackSpeed: Math.max(200, num(r, 'ATTACK_SPD')),
  };
}

/** LocalDB.pas:271-300 LoadItemsDB: DuraMax is cut to a Word (:283); ItemsACPowerRate/ItemsPowerRate are 10 (x1) in GeeM2. */
export function stdItemFromRow(r: Row): StdItemDef {
  return {
    index: num(r, 'Idx'),
    name: String(r.Name),
    stdMode: num(r, 'Stdmode'),
    shape: num(r, 'Shape'),
    weight: num(r, 'Weight'),
    aniCount: num(r, 'Anicount'),
    source: num(r, 'Source'),
    reserved: num(r, 'Reserved'),
    looks: num(r, 'Looks'),
    duraMax: num(r, 'DuraMax') & 0xffff,
    ac: num(r, 'Ac'),
    ac2: num(r, 'Ac2'),
    mac: num(r, 'Mac'),
    mac2: num(r, 'Mac2'),
    dc: num(r, 'Dc'),
    dc2: num(r, 'Dc2'),
    mc: num(r, 'Mc'),
    mc2: num(r, 'Mc2'),
    sc: num(r, 'Sc'),
    sc2: num(r, 'Sc2'),
    need: num(r, 'Need'),
    needLevel: num(r, 'NeedLevel'),
    price: num(r, 'Price'),
  };
}

/** One Magic row (LocalDB.pas:338-410; NeedL1..3 = TrainLevel, L1Train..L3Train = MaxTrain; MaxTrainLv is ignored). */
export function magicFromRow(r: Row): MagicDef {
  return {
    id: num(r, 'MagID'),
    name: String(r.MagName),
    effectType: num(r, 'EffectType'),
    effect: num(r, 'Effect'),
    spell: num(r, 'Spell'),
    power: num(r, 'Power'),
    maxPower: num(r, 'MaxPower'),
    defSpell: num(r, 'DefSpell'),
    defPower: num(r, 'DefPower'),
    defMaxPower: num(r, 'DefMaxPower'),
    job: num(r, 'Job'),
    needLevel: [num(r, 'NeedL1'), num(r, 'NeedL2'), num(r, 'NeedL3')],
    maxTrain: [num(r, 'L1Train'), num(r, 'L2Train'), num(r, 'L3Train')],
    delay: num(r, 'Delay'),
  };
}

/**
 * Decision 1: the 1.76 set = MagIDs 1..33. Rows whose name starts with 英雄 are hero copies with the same MagID and
 * are skipped; the first row of an id wins (table order, like FindMagic).
 */
export function selectMagics(rows: readonly MagicDef[]): MagicDef[] {
  const out = new Map<number, MagicDef>();
  for (const m of rows) {
    if (m.id < 1 || m.id > LAST_SKILL_ID || m.name.startsWith('英雄') || out.has(m.id)) continue;
    out.set(m.id, m);
  }
  return [...out.values()].sort((a, b) => a.id - b.id);
}

export function makeGameData(parts: {
  monsters: MonsterDef[];
  stdItems: StdItemDef[];
  monItems?: Map<string, MonItem[]>;
  monGen?: MonGenEntry[];
  exp: ExpConfig;
  magics?: MagicDef[];
  mapInfo?: MapInfoData;
  merchants?: MerchantEntry[];
  npcs?: NpcEntry[];
  marketScripts?: Map<string, string>;
  npcScripts?: Map<string, string>;
  unbind?: Map<number, string>;
  miniMaps?: Map<string, number>;
  makeItems?: Map<string, MakeMaterial[]>;
}): GameData {
  const magics = parts.magics ?? [];
  return {
    monsters: new Map(parts.monsters.map((m) => [m.name, m])),
    stdItems: new Map(parts.stdItems.map((i) => [i.name, i])),
    stdByIndex: new Map(parts.stdItems.map((i) => [i.index, i])),
    monItems: parts.monItems ?? new Map(),
    monGen: parts.monGen ?? [],
    exp: parts.exp,
    magics: new Map(magics.map((m) => [m.id, m])),
    magicByName: new Map(magics.map((m) => [m.name, m])),
    mapInfo: parts.mapInfo ?? emptyMapInfo(),
    merchants: parts.merchants ?? [],
    npcs: parts.npcs ?? [],
    marketScripts: parts.marketScripts ?? new Map(),
    npcScripts: parts.npcScripts ?? new Map(),
    unbind: parts.unbind ?? new Map(),
    miniMaps: parts.miniMaps ?? new Map(),
    makeItems: parts.makeItems ?? new Map(),
  };
}

/** Resolves a path inside `dir` against candidate names (case-insensitive fallback for Linux). */
export function resolveEnvirPath(dir: string, ...names: string[]): string | null {
  for (const name of names) {
    const p = path.join(dir, name);
    if (existsSync(p)) return p;
  }
  if (!existsSync(dir)) return null;
  const wanted = new Set(names.map((n) => n.toLowerCase()));
  for (const entry of readdirSync(dir)) {
    if (wanted.has(entry.toLowerCase())) return path.join(dir, entry);
  }
  return null;
}

function loadScriptDir(rootDir: string | null): Map<string, string> {
  const out = new Map<string, string>();
  if (!rootDir || !existsSync(rootDir)) return out;
  const walk = (dir: string, prefix: string): void => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      if (entry.name.endsWith('.part')) continue;
      const rel = prefix ? `${prefix}/${entry.name}` : entry.name;
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full, rel);
      } else if (entry.isFile() && entry.name.toLowerCase().endsWith('.txt')) {
        out.set(rel.slice(0, -4).toLowerCase(), readFileSync(full, 'utf8'));
      }
    }
  };
  walk(rootDir, '');
  return out;
}

/** Loads everything from a GeeM2 folder laid out like packages/assets/source/geem2 (see assets fetchSources.ts). */
export function loadGameData(dir: string): GameData {
  const dbPath = path.join(dir, 'GEEM2.db');
  if (!existsSync(dbPath)) throw new Error(`${dbPath} not found: run npm run assets:fetch`);
  const db = new DatabaseSync(dbPath, { readOnly: true });
  let monsters: MonsterDef[];
  let stdItems: StdItemDef[];
  let magics: MagicDef[];
  try {
    monsters = (db.prepare('SELECT * FROM Monster').all() as Row[]).map(monsterFromRow);
    stdItems = (db.prepare('SELECT * FROM StdItems ORDER BY Idx').all() as Row[]).map(stdItemFromRow);
    magics = selectMagics((db.prepare('SELECT * FROM Magic ORDER BY rowid').all() as Row[]).map(magicFromRow));
  } finally {
    db.close();
  }
  const envirDir = path.join(dir, 'Envir');
  const monGen = parseMonGen(readFileSync(path.join(envirDir, 'mongen.txt'), 'utf8'));
  const monItems = new Map<string, MonItem[]>();
  const monByName = new Map(monsters.map((m) => [m.name, m]));
  const stdByName = new Map(stdItems.map((i) => [i.name, i]));
  for (const name of new Set(monGen.map((e) => e.monName))) {
    const file = path.join(envirDir, 'MonItems', `${name}.txt`);
    const lines = existsSync(file) ? parseMonItems(readFileSync(file, 'utf8')) : [];
    // Not Delphi: more drops from low and mid level monsters (dropBoost.ts); monsters without exp (guards) keep theirs.
    const m = monByName.get(name);
    const boosted = m && m.exp > 0 ? boostMonItems(lines, m.level, (n) => stdByName.get(n), BOSS_NAMES.has(name)) : lines;
    if (boosted.length > 0) monItems.set(name, boosted);
  }
  const exp = parseExpsIni(readFileSync(path.join(dir, 'Exps.ini'), 'utf8'));

  const mapInfoFile = resolveEnvirPath(envirDir, 'MapInfo.txt', 'mapinfo.txt');
  const mapInfo = mapInfoFile && existsSync(mapInfoFile) ? parseMapInfo(readFileSync(mapInfoFile, 'utf8')) : emptyMapInfo();

  const merchantFile = resolveEnvirPath(envirDir, 'Merchant.txt', 'merchant.txt');
  const merchants = merchantFile && existsSync(merchantFile)
    ? parseMerchantTxt(readFileSync(merchantFile, 'utf8')).filter((m) => !SKIP_NPC_NAMES.has(m.name) && !SKIP_NPC_NAMES.has(m.script))
    : [];

  const npcsFile = resolveEnvirPath(envirDir, 'Npcs.txt', 'npcs.txt');
  const npcs = npcsFile && existsSync(npcsFile)
    ? parseNpcsTxt(readFileSync(npcsFile, 'utf8')).filter((n) => !SKIP_NPC_NAMES.has(n.name))
    : [];

  // Canonicalize Merchant.txt / Npcs.txt map IDs to MapInfo.txt casing (e.g. GeeM2's lowercase b342..b347 -> B342..B347)
  // so indoor merchants spawn inside the same Envir that gates enter instead of an unreachable duplicate map.
  const mapByLower = new Map<string, string>();
  for (const id of mapInfo.maps.keys()) mapByLower.set(id.toLowerCase(), id);
  for (const m of merchants) {
    const canon = mapByLower.get(m.map.toLowerCase());
    if (canon) m.map = canon;
  }
  for (const n of npcs) {
    const canon = mapByLower.get(n.map.toLowerCase());
    if (canon) n.map = canon;
  }

  const unbindFile = resolveEnvirPath(envirDir, 'UnbindList.txt', 'unbindlist.txt');
  const unbind = unbindFile && existsSync(unbindFile) ? parseUnbindList(readFileSync(unbindFile, 'utf8')) : new Map<number, string>();

  const miniMapFile = resolveEnvirPath(envirDir, 'MiniMap.txt', 'minimap.txt');
  const miniMaps = miniMapFile && existsSync(miniMapFile) ? parseMiniMapTxt(readFileSync(miniMapFile, 'utf8')) : new Map<string, number>();

  const makeItemFile = resolveEnvirPath(envirDir, 'MakeItem.txt', 'makeitem.txt');
  const makeItems = makeItemFile && existsSync(makeItemFile) ? parseMakeItems(readFileSync(makeItemFile, 'utf8')) : new Map<string, MakeMaterial[]>();

  const marketDir = resolveEnvirPath(envirDir, 'Market_Def', 'market_def');
  const npcDir = resolveEnvirPath(envirDir, 'Npc_def', 'npc_def');
  const marketScripts = loadScriptDir(marketDir);
  const npcScripts = loadScriptDir(npcDir);
  // Not Delphi data: links with a typo in the GeeM2 scripts (scriptFixes.ts).
  applyScriptLinkFixes(marketScripts);
  addBookshopBooks(marketScripts);
  addMarketLinks(marketScripts);
  addCityTeleports(npcScripts);

  // Not Delphi data: 幻境 maps, gates, spawns and NPCs (huanjing.ts).
  addHuanjing({ mapInfo, monGen, merchants, marketScripts });
  // Not Delphi data: dead-end dungeon escape-scroll vendor (Q004 尸王殿), R001 桃源之门 wild spawns,
  // mon15 skeleton art remaps (尸魔洞/骨魔洞/黄泉教主), missing classic bosses/pets, and iconic boss drops.
  addDeadEndVendors({ mapInfo, merchants, marketScripts });
  applyClassicMonsterPatches({ monsters, monGen, mapInfo });
  for (const m of monsters) monByName.set(m.name, m);
  addTaoyuanSpawns({ mapInfo, monGen, monItems, monsters: monByName });
  addClassicBossDrops({ monItems, monsters: monByName, stdItems: new Set(stdByName.keys()) });

  // Not Delphi: items and skills that GeeM2 does not have (customItems.ts / customMagics.ts).
  const extras = EXTRA_STD_ITEMS.filter((e) => !stdItems.some((i) => i.name === e.name || i.index === e.index));
  const extraMagics = EXTRA_MAGICS.filter((e) => !magics.some((m) => m.id === e.id || m.name === e.name));
  return makeGameData({
    monsters, stdItems: [...stdItems, ...extras], monItems, monGen, exp, magics: [...magics, ...extraMagics],
    mapInfo, merchants, npcs, marketScripts, npcScripts, unbind, miniMaps, makeItems,
  });
}
