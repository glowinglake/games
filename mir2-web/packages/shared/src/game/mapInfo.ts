// GeeM2 MapInfo.txt, Merchant.txt, Npcs.txt and UnbindList.txt parsers.
// Ported from M2Server/LocalDB.pas:445-1006 LoadMapInfo, 1088-1150 LoadMerchant, 1429-1481 LoadNpcs, 1617-1649 LoadUnbindList.

export interface MapFlags {
  safe: boolean;
  dark: boolean;
  fight: boolean;
  fight3: boolean;
  day: boolean;
  quiz: boolean;
  noRecall: boolean;
  noRandomMove: boolean;
  noDrug: boolean;
  noThrowItem: boolean;
  noDropItem: boolean;
  noPositionMove: boolean;
  noChat: boolean;
  mine: boolean;
  noReconnectMap: string | null;
}

export interface MapDef {
  id: string;
  /** Reused .map file name (mapId|fileId in MapInfo.txt, LocalDB.pas:544-553). */
  fileId: string;
  title: string;
  flags: MapFlags;
  /** Not Delphi: kill exp multiplier on this map (幻境 = 2). Absent = 1. */
  expRate?: number;
}

export interface MapGate {
  srcMap: string;
  sx: number;
  sy: number;
  dstMap: string;
  dx: number;
  dy: number;
}

export interface MapInfoData {
  maps: Map<string, MapDef>;
  gates: Map<string, MapGate>;
}

export interface MerchantEntry {
  script: string;
  map: string;
  x: number;
  y: number;
  name: string;
  flag: number;
  appr: number;
  isCastle: boolean;
}

export interface NpcEntry {
  name: string;
  /** 0 = pure script NPC (TMerchant in QuestNPCList), 1 = TGuildOfficial, 2 = TCastleOfficial. */
  type: number;
  map: string;
  x: number;
  y: number;
  flag: number;
  appr: number;
}

export function defaultMapFlags(): MapFlags {
  return {
    safe: false,
    dark: false,
    fight: false,
    fight3: false,
    day: false,
    quiz: false,
    noRecall: false,
    noRandomMove: false,
    noDrug: false,
    noThrowItem: false,
    noDropItem: false,
    noPositionMove: false,
    noChat: false,
    mine: false,
    noReconnectMap: null,
  };
}

export function emptyMapInfo(): MapInfoData {
  return { maps: new Map(), gates: new Map() };
}

export function gateKey(map: string, x: number, y: number): string {
  return `${map}:${x},${y}`;
}

/** Splits whitespace/tab fields, keeping `"quoted"` spans as a single unquoted token (GetValidStrCap). */
export function splitQuotedFields(line: string): string[] {
  const out: string[] = [];
  let i = 0;
  const n = line.length;
  while (i < n) {
    while (i < n && (line[i] === ' ' || line[i] === '\t' || line[i] === '\r')) i++;
    if (i >= n) break;
    if (line[i] === '"') {
      i++;
      const start = i;
      while (i < n && line[i] !== '"') i++;
      out.push(line.slice(start, i));
      if (i < n && line[i] === '"') i++;
    } else {
      const start = i;
      while (i < n && line[i] !== ' ' && line[i] !== '\t' && line[i] !== '\r') i++;
      out.push(line.slice(start, i));
    }
  }
  return out;
}

function stripComment(line: string): string {
  let inQuotes = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') inQuotes = !inQuotes;
    else if (ch === ';' && !inQuotes) return line.slice(0, i);
  }
  return line;
}

function parseMapFlags(tokens: readonly string[]): MapFlags {
  const f = defaultMapFlags();
  for (const raw of tokens) {
    const up = raw.toUpperCase();
    if (up === 'SAFE') f.safe = true;
    else if (up === 'DARK') f.dark = true;
    else if (up === 'FIGHT') f.fight = true;
    else if (up === 'FIGHT3') f.fight3 = true;
    else if (up === 'DAY') f.day = true;
    else if (up === 'QUIZ') f.quiz = true;
    else if (up === 'NORECALL') f.noRecall = true;
    else if (up === 'NORANDOMMOVE') f.noRandomMove = true;
    else if (up === 'NODRUG') f.noDrug = true;
    else if (up === 'NOTHROWITEM') f.noThrowItem = true;
    else if (up === 'NODROPITEM') f.noDropItem = true;
    else if (up === 'NOPOSITIONMOVE' || up === 'NOHORSE') f.noPositionMove = true;
    else if (up === 'NOCHAT') f.noChat = true;
    else if (up === 'MINE' || up === 'MINE2') f.mine = true;
    else if (up.startsWith('NORECONNECT(') && up.endsWith(')')) {
      f.noReconnectMap = raw.slice('NORECONNECT('.length, -1).trim();
    }
  }
  return f;
}

/**
 * LocalDB.pas:445-1006 LoadMapInfo:
 * `[mapId(|fileId) title serverIdx] FLAGS...` headers and `srcMap sx,sy -> dstMap dx,dy` gate routes.
 */
export function parseMapInfo(text: string): MapInfoData {
  const maps = new Map<string, MapDef>();
  const gates = new Map<string, MapGate>();

  for (const rawLine of text.split('\n')) {
    const line = stripComment(rawLine).trim();
    if (line === '') continue;

    if (line.startsWith('[')) {
      const close = line.indexOf(']');
      if (close < 0) continue;
      const inside = splitQuotedFields(line.slice(1, close));
      if (inside.length === 0) continue;
      const idPart = inside[0];
      const bar = idPart.indexOf('|');
      const id = bar >= 0 ? idPart.slice(0, bar) : idPart;
      const fileId = bar >= 0 ? idPart.slice(bar + 1) : id;
      const title = inside[1] ?? id;
      const rest = splitQuotedFields(line.slice(close + 1));
      maps.set(id, { id, fileId, title, flags: parseMapFlags(rest) });
      continue;
    }

    // Gate line: `srcMap sx,sy -> dstMap dx,dy` (LocalDB.pas:855-880).
    const parts = line.split(/[\s,>\-]+/).filter((s) => s.length > 0);
    if (parts.length < 6) continue;
    const [srcMap, sxStr, syStr, dstMap, dxStr, dyStr] = parts;
    const sx = Number.parseInt(sxStr, 10);
    const sy = Number.parseInt(syStr, 10);
    const dx = Number.parseInt(dxStr, 10);
    const dy = Number.parseInt(dyStr, 10);
    if ([sx, sy, dx, dy].some((n) => !Number.isFinite(n))) continue;
    gates.set(gateKey(srcMap, sx, sy), { srcMap, sx, sy, dstMap, dx, dy });
  }

  return { maps, gates };
}

/**
 * LocalDB.pas:1088-1150 LoadMerchant:
 * `script map x y name flag appr [isCastle]`.
 */
export function parseMerchantTxt(text: string): MerchantEntry[] {
  const list: MerchantEntry[] = [];
  for (const rawLine of text.split('\n')) {
    const trimmed = rawLine.trim();
    if (trimmed === '' || trimmed.startsWith(';')) continue;
    const cols = splitQuotedFields(trimmed);
    if (cols.length < 7) continue;
    const [script, map, xStr, yStr, name, flagStr, apprStr, castleStr] = cols;
    if (!script || !map || !apprStr) continue;
    list.push({
      script,
      map,
      x: Number.parseInt(xStr, 10) || 0,
      y: Number.parseInt(yStr, 10) || 0,
      name: name ?? '',
      flag: Number.parseInt(flagStr, 10) || 0,
      appr: Number.parseInt(apprStr, 10) || 0,
      isCastle: (Number.parseInt(castleStr ?? '0', 10) || 0) !== 0,
    });
  }
  return list;
}

/**
 * LocalDB.pas:1429-1481 LoadNpcs:
 * `name type map x y flag appr`.
 */
export function parseNpcsTxt(text: string): NpcEntry[] {
  const list: NpcEntry[] = [];
  for (const rawLine of text.split('\n')) {
    const trimmed = rawLine.trim();
    if (trimmed === '' || trimmed.startsWith(';')) continue;
    const cols = splitQuotedFields(trimmed);
    if (cols.length < 7) continue;
    const [name, typeStr, map, xStr, yStr, flagStr, apprStr] = cols;
    if (!name || !map || !apprStr) continue;
    list.push({
      name,
      type: Number.parseInt(typeStr, 10) || 0,
      map,
      x: Number.parseInt(xStr, 10) || 0,
      y: Number.parseInt(yStr, 10) || 0,
      flag: Number.parseInt(flagStr, 10) || 0,
      appr: Number.parseInt(apprStr, 10) || 0,
    });
  }
  return list;
}

/** LocalDB.pas:1617-1649 LoadUnbindList: `shape itemName` (shape > 0). */
export function parseUnbindList(text: string): Map<number, string> {
  const out = new Map<number, string>();
  for (const rawLine of text.split('\n')) {
    const trimmed = rawLine.trim();
    if (trimmed === '' || trimmed.startsWith(';')) continue;
    const cols = splitQuotedFields(trimmed);
    if (cols.length < 2) continue;
    const shape = Number.parseInt(cols[0], 10);
    if (shape > 0 && cols[1]) out.set(shape, cols[1]);
  }
  return out;
}

/** LocalDB.pas / Envir.pas:777 LoadMinMap: `mapName miniMapIndex` (1-based index into mmap.wil). */
export function parseMiniMapTxt(text: string): Map<string, number> {
  const out = new Map<string, number>();
  for (const rawLine of text.split('\n')) {
    const trimmed = stripComment(rawLine).trim();
    if (trimmed === '') continue;
    const cols = splitQuotedFields(trimmed);
    if (cols.length < 2) continue;
    const idx = Number.parseInt(cols[1], 10);
    if (cols[0] && Number.isFinite(idx) && idx > 0) out.set(cols[0], idx);
  }
  return out;
}
