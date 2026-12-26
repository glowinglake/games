// Pure M6 constants, validation and math: guilds, player-to-player trade, PK, name colours and Sabuk Castle siege.
// Sources: M2Server/Guild.pas, Castle.pas, ObjBase.pas, ObjNpc.pas, ObjMon2.pas, M2Share.pas, MirClient/HerbActor.pas.
import type { GuildRankEntry } from '../protocol/bodies';
import { gbkByteLength } from './shop';

// ---- Guilds (Guild.pas, M2Share.pas, ObjBase.pas:18012-18300, ObjNpc.pas:11261-11383) ----

export const BUILD_GUILD_GOLD = 1_000_000;
export const GUILD_WAR_GOLD = 30_000;
export const GUILD_WAR_MS = 3 * 60 * 60 * 1000;
export const WOMA_HORN_NAME = '沃玛号角';
export const ZUMA_PIECE_NAME = '祖玛头像';
export const GUILD_NAME_MAX_BYTES = 16;
export const GUILD_RANK_NAME_MAX_LEN = 30;
export const GUILD_MAX_MEMBERS = 200;
export const GUILD_CHIEF_RANK = 1;
export const GUILD_MEMBER_RANK = 99;
export const DEFAULT_GUILD_CHIEF_TITLE = '行会掌门人';
export const DEFAULT_GUILD_MEMBER_TITLE = '行会成员';

const FORBIDDEN_GUILD_CHARS = new Set(['/', '\\', ':', '*', ' ', '"', "'", '<', '|', '?', '>']);

/** M2Share.pas:3581-3608: guild name 1..16 GBK bytes, no char < '0' (0x30) and no forbidden path/markup char. */
export function isValidGuildName(name: string): boolean {
  if (name === '' || gbkByteLength(name) > GUILD_NAME_MAX_BYTES) return false;
  for (const ch of name) {
    const code = ch.charCodeAt(0);
    if (code < 0x30 || FORBIDDEN_GUILD_CHARS.has(ch)) return false;
  }
  return true;
}

/** Formats rank list for DGuildEditNotice memo (`#<no> <<title>>` followed by member lines, ClMain.pas:6451-6488). */
export function encodeRankEditText(ranks: readonly GuildRankEntry[]): string {
  const lines: string[] = [];
  for (const r of ranks) {
    lines.push(`#${r.rankNo} <${r.rankName}>`);
    if (r.members.length > 0) lines.push(r.members.join(' '));
  }
  return lines.join('\r');
}

export type RankEditResult = { ok: true; ranks: GuildRankEntry[] } | { ok: false; code: number };

function sameRanks(a: readonly GuildRankEntry[], b: readonly GuildRankEntry[]): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) {
    if (a[i].rankNo !== b[i].rankNo || a[i].rankName !== b[i].rankName) return false;
    if (a[i].members.length !== b[i].members.length) return false;
    for (let j = 0; j < a[i].members.length; j++) {
      if (a[i].members[j] !== b[i].members[j]) return false;
    }
  }
  return true;
}

/**
 * Guild.pas:911-1174 UpdateRankFile: parses `#rankNo <rankName>` and member lines, returning Delphi's error codes:
 * -1 unchanged, -2 first rank != 1, -3 empty chief rank name, -4 > 2 chiefs, -5 chief offline,
 * -6 member added/removed/unknown, -7 duplicate or invalid rank number (outside 1..99).
 */
export function parseAndValidateRankEdit(
  rawText: string,
  oldRanks: readonly GuildRankEntry[],
  isOnline: (charName: string) => boolean,
): RankEditResult {
  const normalized = rawText.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  const parsed: GuildRankEntry[] = [];
  let current: GuildRankEntry | null = null;

  for (const rawLine of normalized.split('\n')) {
    const line = rawLine.trim();
    if (line === '') continue;
    if (line.startsWith('#')) {
      const lt = line.indexOf('<');
      const gt = lt >= 0 ? line.indexOf('>', lt + 1) : -1;
      const numPart = (lt >= 0 ? line.slice(1, lt) : line.slice(1)).trim().split(/\s+/)[0] ?? '';
      const rankNo = /^\d+$/.test(numPart) ? Number.parseInt(numPart, 10) : GUILD_MEMBER_RANK;
      const rankName = (lt >= 0 && gt > lt ? line.slice(lt + 1, gt) : '').trim().slice(0, GUILD_RANK_NAME_MAX_LEN);
      current = { rankNo, rankName, members: [] };
      parsed.push(current);
      continue;
    }
    if (!current) continue;
    const tokens = line.split(/[\s,]+/).filter((t) => t.length > 0).slice(0, 10);
    current.members.push(...tokens);
  }

  if (parsed.length === 0 || parsed[0].rankNo !== GUILD_CHIEF_RANK) return { ok: false, code: -2 };
  if (parsed[0].rankName === '') return { ok: false, code: -3 };
  if (parsed[0].members.length > 2 || parsed[0].members.length === 0) return { ok: false, code: -4 };
  if (!parsed[0].members.every((m) => isOnline(m))) return { ok: false, code: -5 };

  const seenRankNos = new Set<number>();
  for (const r of parsed) {
    if (r.rankNo < 1 || r.rankNo > 99 || seenRankNos.has(r.rankNo)) return { ok: false, code: -7 };
    seenRankNos.add(r.rankNo);
  }

  const oldSet = new Map<string, string>();
  for (const r of oldRanks) for (const m of r.members) oldSet.set(m.toLowerCase(), m);
  const newSeen = new Set<string>();
  for (const r of parsed) {
    for (let i = 0; i < r.members.length; i++) {
      const k = r.members[i].toLowerCase();
      const canonical = oldSet.get(k);
      if (!canonical || newSeen.has(k)) return { ok: false, code: -6 };
      newSeen.add(k);
      r.members[i] = canonical;
    }
  }
  if (newSeen.size !== oldSet.size) return { ok: false, code: -6 };
  if (sameRanks(parsed, oldRanks)) return { ok: false, code: -1 };
  return { ok: true, ranks: parsed };
}

// ---- Deal / Trade (ObjBase.pas:17647-18000, M2Share.pas:1825-1828, FState.pas:5834) ----

export const DEAL_MAX_ITEMS = 10;
export const DEAL_TRY_COOLDOWN_MS = 3_000;
export const DEAL_OK_DELAY_MS = 1_000;

// ---- PK & Name Colours (ObjBase.pas:2234-2432, 19091-19240, 21220-21590, M2Share.pas:1693-1715, 2039-2044) ----

export const PK_PER_MURDER = 100;
export const PK_MAX_POINTS = 10_000;
export const PK_DECAY_MS = 2 * 60 * 1000;
/**
 * Not Delphi (user decision 2026-12-09): a human player's name stays red (PK level 2) for this long after the last
 * murder, then yellow (level 1) for this long, then normal. A murder sets at most HUMAN_PK_MAX_POINTS (red).
 * Bots keep the Delphi decay (1 point per PK_DECAY_MS).
 */
export const HUMAN_PK_STEP_MS = 3 * 60 * 1000;
export const HUMAN_PK_MAX_POINTS = 2 * PK_PER_MURDER;
export const PK_FLAG_MS = 60 * 1000;
export const PK_LUCK_PENALTY = 500;
export const MAP_MOVE_PROTECT_MS = 3_000;
export const SAFE_ZONE_RADIUS = 10;
export const SAFE_AREA_RADIUS = 60;
export const RED_PK_PROTECT_LEVEL = 10;
export const RED_HOME = { map: '3', x: 845, y: 674 } as const;
export const SABUK_HOME = { map: '3', x: 644, y: 290 } as const;

export const NAME_COLOR_WHITE = 0xff;
export const NAME_COLOR_PK_FLAG = 0x2f;
export const NAME_COLOR_WAR_GUILD = 0x45;
export const NAME_COLOR_ALLY_GUILD = 0xb4;
export const NAME_COLOR_FREEPK = 0xdd;
export const NAME_COLOR_PK2 = 0xf9;
export const NAME_COLOR_PK1 = 0xfb;

/** ObjBase.pas:2234-2237 PKLevel. */
export function pkLevel(pkPoint: number): number {
  return Math.floor(Math.max(0, pkPoint) / PK_PER_MURDER);
}

export type GuildRelKind = 0 | 1 | 2 | 3; // 0 none, 1 same, 2 war, 3 ally

/** ObjBase.pas:19091-19201 GetNamecolor / GetCharColor. */
export function computeCharNameColor(opts: {
  targetPkPoint: number;
  targetPkFlag: boolean;
  viewerInFreePk: boolean;
  targetInFreePk: boolean;
  sameOrAllyGuild: boolean;
  warGuild: boolean;
  fight3SameGuild?: boolean | null;
}): number {
  const lv = pkLevel(opts.targetPkPoint);
  if (lv >= 2) return NAME_COLOR_PK2;
  if (opts.viewerInFreePk && opts.targetInFreePk) {
    if (opts.sameOrAllyGuild) return NAME_COLOR_ALLY_GUILD;
    if (opts.warGuild) return NAME_COLOR_WAR_GUILD;
    return NAME_COLOR_FREEPK;
  }
  if (opts.fight3SameGuild !== undefined && opts.fight3SameGuild !== null) {
    return opts.fight3SameGuild ? NAME_COLOR_ALLY_GUILD : NAME_COLOR_WAR_GUILD;
  }
  if (opts.sameOrAllyGuild) return NAME_COLOR_ALLY_GUILD;
  if (opts.warGuild) return NAME_COLOR_WAR_GUILD;
  if (opts.targetPkFlag) return NAME_COLOR_PK_FLAG;
  if (lv === 1) return NAME_COLOR_PK1;
  return NAME_COLOR_WHITE;
}

/** M2Share.pas:3197-3210 stock `name\guild[rank]` and `name\(<castle>)guild[rank]` (decision D1). */
export function formatShowName(
  charName: string,
  guildName: string | null,
  rankName: string | null,
  castleName: string | null,
  isCastleOwner: boolean,
): string {
  if (!guildName) return charName;
  const tag = isCastleOwner && castleName ? `(${castleName})${guildName}` : guildName;
  const rank = rankName ? `[${rankName}]` : '';
  return `${charName}\\${tag}${rank}`;
}

/** Splits `SM_USERNAME` `name\desc` into char name + guild desc line (ClMain.pas:4944-4953). */
export function splitShowName(raw: string): { name: string; desc: string } {
  const idx = raw.indexOf('\\');
  if (idx < 0) return { name: raw, desc: '' };
  return { name: raw.slice(0, idx), desc: raw.slice(idx + 1) };
}

// ---- Sabuk Castle Siege (Castle.pas, ObjMon2.pas:997-1200, MirClient/HerbActor.pas:366-560) ----

export const SABUK_MAP = '3';
export const SABUK_PALACE_MAP = '0150';
export const SABUK_SECRET_MAP = 'D701';
export const SABUK_CASTLE_NAME = '沙巴克';
export const CASTLE_WAR_RANGE_X = 100;
export const CASTLE_WAR_RANGE_Y = 100;
export const CASTLE_MAX_GOLD = 10_000_000;
export const CASTLE_DAILY_GOLD = 2_000_000;
export const REPAIR_DOOR_GOLD = 2_000_000;
export const REPAIR_WALL_GOLD = 500_000;
export const HIRE_GUARD_GOLD = 300_000;
export const CASTLE_TAX_RATE = 0.05;
export const CASTLE_MEMBER_PRICE_RATE = 80;
export const CASTLE_WAR_HOUR = 20;
export const CASTLE_START_DAYS = 4;
/** Not Delphi: 30 min siege duration (original Delphi: 3 h), with 5 min capture delay and 5 min end warning. */
export const CASTLE_WAR_MS = 30 * 60 * 1000;
export const CASTLE_WARN_MS = 5 * 60 * 1000;
export const CASTLE_GET_MIN_MS = 5 * 60 * 1000;

export const SABUK_DOOR_POS = { x: 672, y: 330, name: 'SabukDoor' } as const;
export const SABUK_WALLS = [
  { key: 'left', x: 624, y: 278, name: 'SabukW1' },
  { key: 'center', x: 627, y: 278, name: 'SabukW2' },
  { key: 'right', x: 634, y: 271, name: 'SabukW3' },
] as const;

export const SABUK_ARCHER_SLOTS: readonly { x: number; y: number }[] = [
  { x: 662, y: 333 }, { x: 664, y: 331 }, { x: 666, y: 329 }, { x: 676, y: 319 },
  { x: 678, y: 317 }, { x: 681, y: 314 }, { x: 628, y: 271 }, { x: 632, y: 267 },
  { x: 670, y: 335 }, { x: 671, y: 334 }, { x: 675, y: 330 }, { x: 676, y: 329 },
];

export const SABUK_GUARD_SLOTS: readonly { x: number; y: number }[] = [
  { x: 671, y: 334 }, { x: 675, y: 330 }, { x: 630, y: 277 }, { x: 633, y: 274 },
];

/** ObjMon2.pas:1013-1037 / HerbActor.pas:374-399: all 9 footprint offsets around TCastleDoor. */
export const CASTLE_DOOR_FOOTPRINT: readonly [number, number][] = [
  [0, 0], [0, -1], [0, -2], [1, -1], [1, -2], [-1, 0], [-2, 0], [-1, -1], [-1, 1],
];

/** Cells remaining blocked when the Sabuk main door is open (`SetMapXYFlag(0)`). */
export const CASTLE_DOOR_OPEN_BLOCKED: readonly [number, number][] = [
  [0, -2], [1, -1], [1, -2],
];

/** Returns whether cell `(cx, cy)` relative to door `(doorX, doorY)` is walkable for state `'closed' | 'open' | 'broken'`. */
export function castleDoorBlockedOffsets(state: 'closed' | 'open' | 'broken'): readonly [number, number][] {
  if (state === 'closed') return CASTLE_DOOR_FOOTPRINT;
  if (state === 'open') return CASTLE_DOOR_OPEN_BLOCKED;
  return [];
}
