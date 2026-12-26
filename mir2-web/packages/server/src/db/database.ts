// Accounts, characters and items in SQLite through node:sqlite (no native npm package).
// Account and character names compare without case (COLLATE NOCASE).
// M3 schema (research 6.3): items(make_index PK, owner, place 0 bag / 1 worn / 2 storage, slot, std_index, dura, dura_max, bt_value)
// and meta('item_seq' = the highest MakeIndex handed out; M2Share.pas:3610-3618 GetItemNumber keeps it in !setup.txt).
// M4: magics(owner, magic_id, slot, level, train, key) = the learned skills (TUserMagic, Common/Grobal2.pas:813-819;
// the Delphi save record HumMagic keeps the same fields). CREATE TABLE IF NOT EXISTS migrates an M3 database on open.
// M5: characters gains quest_flags (128-byte TQuestFlag, Grobal2.pas:832) and allow_group (m_boAllowGroup, ObjBase.pas:24920).
import { DatabaseSync, type StatementSync } from 'node:sqlite';
import type { UserMagic } from '@mir2/shared/game/magic';
import { QUEST_FLAG_BYTES } from '@mir2/shared/game/npcScript';

const SCHEMA = `
CREATE TABLE IF NOT EXISTS accounts (
  account TEXT PRIMARY KEY COLLATE NOCASE,
  salt BLOB NOT NULL,
  hash BLOB NOT NULL,
  error_count INTEGER NOT NULL DEFAULT 0,
  error_tick INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS characters (
  name TEXT PRIMARY KEY COLLATE NOCASE,
  account TEXT NOT NULL COLLATE NOCASE REFERENCES accounts(account),
  job INTEGER NOT NULL,
  sex INTEGER NOT NULL,
  hair INTEGER NOT NULL,
  level INTEGER NOT NULL DEFAULT 1,
  map TEXT NOT NULL DEFAULT '',
  x INTEGER NOT NULL DEFAULT 0,
  y INTEGER NOT NULL DEFAULT 0,
  dir INTEGER NOT NULL DEFAULT 0,
  last_selected INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS characters_account ON characters(account);
CREATE TABLE IF NOT EXISTS items (
  make_index INTEGER PRIMARY KEY,
  owner TEXT NOT NULL COLLATE NOCASE,
  place INTEGER NOT NULL,
  slot INTEGER NOT NULL,
  std_index INTEGER NOT NULL,
  dura INTEGER NOT NULL,
  dura_max INTEGER NOT NULL,
  bt_value BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS items_owner ON items(owner);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS magics (
  owner TEXT NOT NULL COLLATE NOCASE,
  magic_id INTEGER NOT NULL,
  slot INTEGER NOT NULL,
  level INTEGER NOT NULL,
  train INTEGER NOT NULL,
  key INTEGER NOT NULL,
  PRIMARY KEY (owner, magic_id)
);
CREATE TABLE IF NOT EXISTS guilds (
  name TEXT PRIMARY KEY COLLATE NOCASE,
  notices TEXT NOT NULL DEFAULT '',
  enable_auth_ally INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS guild_ranks (
  guild_name TEXT NOT NULL COLLATE NOCASE,
  rank_no INTEGER NOT NULL,
  rank_name TEXT NOT NULL,
  PRIMARY KEY (guild_name, rank_no)
);
CREATE TABLE IF NOT EXISTS guild_members (
  char_name TEXT PRIMARY KEY COLLATE NOCASE,
  guild_name TEXT NOT NULL COLLATE NOCASE,
  rank_no INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS guild_allies (
  guild_a TEXT NOT NULL COLLATE NOCASE,
  guild_b TEXT NOT NULL COLLATE NOCASE,
  PRIMARY KEY (guild_a, guild_b)
);
CREATE TABLE IF NOT EXISTS guild_wars (
  guild_a TEXT NOT NULL COLLATE NOCASE,
  guild_b TEXT NOT NULL COLLATE NOCASE,
  remaining_ms INTEGER NOT NULL,
  PRIMARY KEY (guild_a, guild_b)
);
CREATE TABLE IF NOT EXISTS castle_state (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  own_guild TEXT NOT NULL,
  change_date TEXT NOT NULL,
  war_date TEXT NOT NULL,
  total_gold INTEGER NOT NULL,
  today_income INTEGER NOT NULL,
  income_date TEXT NOT NULL,
  door_hp INTEGER NOT NULL,
  door_open INTEGER NOT NULL,
  left_wall_hp INTEGER NOT NULL,
  center_wall_hp INTEGER NOT NULL,
  right_wall_hp INTEGER NOT NULL,
  guards_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS castle_attackers (
  guild_name TEXT PRIMARY KEY COLLATE NOCASE,
  attack_date TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS upgrade_weapons (
  npc_key TEXT NOT NULL COLLATE NOCASE,
  owner TEXT NOT NULL COLLATE NOCASE,
  make_index INTEGER NOT NULL,
  std_index INTEGER NOT NULL,
  dura INTEGER NOT NULL,
  dura_max INTEGER NOT NULL,
  bt_value BLOB NOT NULL,
  bt_dc INTEGER NOT NULL,
  bt_sc INTEGER NOT NULL,
  bt_mc INTEGER NOT NULL,
  bt_dura INTEGER NOT NULL,
  started_at INTEGER NOT NULL,
  PRIMARY KEY (npc_key, owner)
);
CREATE TABLE IF NOT EXISTS bot_state (
  name TEXT PRIMARY KEY COLLATE NOCASE,
  state TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS market_listings (
  make_index INTEGER PRIMARY KEY,
  seller TEXT NOT NULL COLLATE NOCASE,
  price INTEGER NOT NULL,
  std_index INTEGER NOT NULL,
  dura INTEGER NOT NULL,
  dura_max INTEGER NOT NULL,
  bt_value BLOB NOT NULL,
  listed_at INTEGER NOT NULL,
  priced_at INTEGER NOT NULL
);
`;

/** items.place */
export const PLACE_BAG = 0;
export const PLACE_WORN = 1;
export const PLACE_STORAGE = 2;
/** TUserItem.btValue: 14 bytes, all zero in M3 (no upgrades yet). */
const ZERO_VALUES = new Uint8Array(14);
/** THumItems has 13 slots (Common/Grobal2.pas:797-798). */
const WORN_SLOTS = 13;

/** M2 columns, added to an M1 database on open. hp/mp -1 = full. */
const CHARACTER_COLUMNS_M2: readonly [string, string][] = [
  ['exp', 'INTEGER NOT NULL DEFAULT 0'],
  ['gold', 'INTEGER NOT NULL DEFAULT 0'],
  ['hp', 'INTEGER NOT NULL DEFAULT -1'],
  ['mp', 'INTEGER NOT NULL DEFAULT -1'],
];

/** M3 columns: the potion pools m_nIncHealth / m_nIncSpell (MakeSaveRcd btIncHealth/btIncSpell, ObjBase.pas:24916-24918). */
const CHARACTER_COLUMNS_M3: readonly [string, string][] = [
  ['inc_health', 'INTEGER NOT NULL DEFAULT 0'],
  ['inc_spell', 'INTEGER NOT NULL DEFAULT 0'],
];

/** M5 columns: quest flags (128-byte bitset, Grobal2.pas:832) and group opt-in (ObjBase.pas:24920). */
const CHARACTER_COLUMNS_M5: readonly [string, string][] = [
  ['quest_flags', 'BLOB'],
  ['allow_group', 'INTEGER NOT NULL DEFAULT 0'],
];

/** M6 columns: PK points, attack mode, guild/deal opt-ins, and guild chat toggle (ObjBase.pas:24914-24925). */
const CHARACTER_COLUMNS_M6: readonly [string, string][] = [
  ['pk_point', 'INTEGER NOT NULL DEFAULT 0'],
  ['attack_mode', 'INTEGER NOT NULL DEFAULT 0'],
  ['allow_guild', 'INTEGER NOT NULL DEFAULT 0'],
  ['allow_deal', 'INTEGER NOT NULL DEFAULT 1'],
  ['ban_guild_chat', 'INTEGER NOT NULL DEFAULT 1'],
  // HumData.sHomeMap / wHomeX / wHomeY (ObjBase.pas:24901-24903): '' = no own home yet (the world home point).
  ['home_map', "TEXT NOT NULL DEFAULT ''"],
  ['home_x', 'INTEGER NOT NULL DEFAULT 0'],
  ['home_y', 'INTEGER NOT NULL DEFAULT 0'],
];

export interface AccountRow {
  account: string;
  salt: Uint8Array;
  hash: Uint8Array;
  errorCount: number;
  errorTick: number;
}

export interface CharacterRow {
  name: string;
  account: string;
  job: number;
  sex: number;
  hair: number;
  level: number;
  /** '' = never entered the game (spawn at the home point). */
  map: string;
  x: number;
  y: number;
  dir: number;
  lastSelected: number;
  exp: number;
  gold: number;
  hp: number;
  mp: number;
  incHealth: number;
  incSpell: number;
  questFlags: Uint8Array;
  allowGroup: boolean;
  pkPoint: number;
  attackMode: number;
  allowGuild: boolean;
  allowDeal: boolean;
  banGuildChat: boolean;
  /** The character's home point (m_sHomeMap); absent = none saved yet. */
  home?: { map: string; x: number; y: number };
}

/** One bag item row (TUserItem subset). */
export interface BagItemRow {
  makeIndex: number;
  index: number;
  dura: number;
  duraMax: number;
  values?: number[];
}

export interface GuildRow {
  name: string;
  notices: string;
  enableAuthAlly: boolean;
  createdAt: number;
  ranks: { rankNo: number; rankName: string }[];
  members: { charName: string; rankNo: number }[];
  allies: string[];
  wars: { enemy: string; remainingMs: number }[];
}

export interface CastleGuardRow {
  slot: number;
  kind: 'archer' | 'guard';
  hp: number;
}

export interface CastleStateRow {
  id: number;
  name: string;
  ownGuild: string;
  changeDate: string;
  warDate: string;
  totalGold: number;
  todayIncome: number;
  incomeDate: string;
  doorHp: number;
  doorOpen: boolean;
  leftWallHp: number;
  centerWallHp: number;
  rightWallHp: number;
  guards: CastleGuardRow[];
}

export interface UpgradeWeaponRow {
  npcKey: string;
  owner: string;
  item: BagItemRow;
  dc: number;
  sc: number;
  mc: number;
  dura: number;
  startedAt: number;
}

/** Not Delphi: an item on the market 寄售 (game/market.ts); it is in no character's items rows while listed. */
export interface MarketListingRow {
  item: BagItemRow;
  seller: string;
  price: number;
  /** Wall-clock ms. */
  listedAt: number;
  /** Wall-clock ms of the last price change (bots lower a price that does not sell). */
  pricedAt: number;
}

export interface CastleAttackerRow {
  guildName: string;
  attackDate: string;
}

/** Everything saved for a character (position, level, exp, gold, HP/MP, potion pools, bag, worn items, storage, M5/M6 flags). */
export interface CharacterSave extends Position {
  level: number;
  exp: number;
  gold: number;
  /** 0 = dead (the next login goes home with HP 14); -1 = full. */
  hp: number;
  mp: number;
  incHealth: number;
  incSpell: number;
  bag: BagItemRow[];
  /** Index = slot (U_DRESS ..); null = empty. */
  useItems: readonly (BagItemRow | null)[];
  /** The learned skills in learn order (M4). Absent = keep the stored rows (older callers). */
  magics?: readonly UserMagic[];
  /** Stored warehouse items (M5). Absent = keep existing storage rows (M3/M4 callers). */
  storage?: readonly BagItemRow[];
  /** 128-byte quest flag bitset (M5). Absent = keep stored value. */
  questFlags?: Uint8Array;
  /** Group invite opt-in (M5). Absent = keep stored value. */
  allowGroup?: boolean;
  /** PK points (M6). Absent = keep stored value. */
  pkPoint?: number;
  /** Attack mode 0..4 (M6). Absent = keep stored value. */
  attackMode?: number;
  /** Allow guild invite (M6). Absent = keep stored value. */
  allowGuild?: boolean;
  /** Allow trade request (M6). Absent = keep stored value. */
  allowDeal?: boolean;
  /** Guild chat enabled (M6, Delphi m_boBanGuildChat). Absent = keep stored value. */
  banGuildChat?: boolean;
  /** Home point (m_sHomeMap). Absent = keep stored value. */
  home?: { map: string; x: number; y: number };
}

export interface NewCharacter {
  name: string;
  account: string;
  job: number;
  sex: number;
  hair: number;
}

export interface Position {
  map: string;
  x: number;
  y: number;
  dir: number;
}

type Row = Record<string, unknown>;

function toAccount(r: Row): AccountRow {
  return {
    account: String(r.account),
    salt: new Uint8Array(r.salt as Uint8Array),
    hash: new Uint8Array(r.hash as Uint8Array),
    errorCount: Number(r.error_count),
    errorTick: Number(r.error_tick),
  };
}

function normalizeQuestFlags(raw: unknown): Uint8Array {
  const out = new Uint8Array(QUEST_FLAG_BYTES);
  if (raw instanceof Uint8Array) out.set(raw.subarray(0, QUEST_FLAG_BYTES));
  return out;
}

function toCharacter(r: Row): CharacterRow {
  return {
    name: String(r.name),
    account: String(r.account),
    job: Number(r.job),
    sex: Number(r.sex),
    hair: Number(r.hair),
    level: Number(r.level),
    map: String(r.map),
    x: Number(r.x),
    y: Number(r.y),
    dir: Number(r.dir),
    lastSelected: Number(r.last_selected),
    exp: Number(r.exp),
    gold: Number(r.gold),
    hp: Number(r.hp),
    mp: Number(r.mp),
    incHealth: Number(r.inc_health),
    incSpell: Number(r.inc_spell),
    questFlags: normalizeQuestFlags(r.quest_flags),
    allowGroup: Number(r.allow_group ?? 0) !== 0,
    pkPoint: Number(r.pk_point ?? 0),
    attackMode: Number(r.attack_mode ?? 0),
    allowGuild: Number(r.allow_guild ?? 0) !== 0,
    allowDeal: Number(r.allow_deal ?? 1) !== 0,
    banGuildChat: Number(r.ban_guild_chat ?? 1) !== 0,
    ...(r.home_map ? { home: { map: String(r.home_map), x: Number(r.home_x), y: Number(r.home_y) } } : {}),
  };
}

function encodeValues(values?: readonly number[]): Uint8Array {
  if (!values || values.every((v) => v === 0)) return ZERO_VALUES;
  const out = new Uint8Array(14);
  for (let i = 0; i < Math.min(14, values.length); i++) out[i] = (values[i] ?? 0) & 0xff;
  return out;
}

function decodeValues(raw: unknown): number[] | undefined {
  if (!(raw instanceof Uint8Array)) return undefined;
  let anyNonZero = false;
  for (let i = 0; i < Math.min(14, raw.length); i++) {
    if (raw[i] !== 0) { anyNonZero = true; break; }
  }
  if (!anyNonZero) return undefined;
  const out = new Array<number>(14).fill(0);
  for (let i = 0; i < Math.min(14, raw.length); i++) out[i] = raw[i]!;
  return out;
}

function toItem(r: Row): BagItemRow {
  const values = decodeValues(r.bt_value);
  const base: BagItemRow = { makeIndex: Number(r.make_index), index: Number(r.std_index), dura: Number(r.dura), duraMax: Number(r.dura_max) };
  if (values) base.values = values;
  return base;
}

function canonicalPair(a: string, b: string): [string, string] {
  return a.toLowerCase() <= b.toLowerCase() ? [a, b] : [b, a];
}

export class Database {
  private readonly db: DatabaseSync;
  private readonly stmts = new Map<string, StatementSync>();
  private txDepth = 0;

  constructor(file: string) {
    this.db = new DatabaseSync(file);
    // WAL: a crash during a write leaves the last committed state; NORMAL sync is safe with WAL (only the newest commits
    // can be lost on a power cut, never a broken file). A reader (scripts, tests) does not block the server's writes.
    this.db.exec('PRAGMA journal_mode = WAL; PRAGMA synchronous = NORMAL; PRAGMA busy_timeout = 5000;');
    this.db.exec(SCHEMA);
    const have = new Set((this.db.prepare('PRAGMA table_info(characters)').all() as Row[]).map((r) => String(r.name)));
    for (const [col, type] of [...CHARACTER_COLUMNS_M2, ...CHARACTER_COLUMNS_M3, ...CHARACTER_COLUMNS_M5, ...CHARACTER_COLUMNS_M6]) {
      if (!have.has(col)) this.db.exec(`ALTER TABLE characters ADD COLUMN ${col} ${type}`);
    }
    this.transaction(() => {
      // M2 -> M3: the bag rows move into items (place 0, same slot order); the old table goes.
      if (this.db.prepare("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'bag_items'").get()) {
        this.db.prepare(`INSERT OR IGNORE INTO items (make_index, owner, place, slot, std_index, dura, dura_max, bt_value)
          SELECT make_index, character, ${PLACE_BAG}, slot, std_index, dura, dura_max, ? FROM bag_items`).run(ZERO_VALUES);
        this.db.exec('DROP TABLE bag_items');
      }
      const top = this.db.prepare('SELECT MAX(make_index) AS m FROM items').get() as Row;
      this.db.prepare("INSERT OR IGNORE INTO meta (key, value) VALUES ('item_seq', ?)").run(top.m === null ? 0 : Number(top.m));
    });
  }

  private stmt(sql: string): StatementSync {
    let s = this.stmts.get(sql);
    if (!s) {
      s = this.db.prepare(sql);
      this.stmts.set(sql, s);
    }
    return s;
  }

  /** Runs fn in one transaction; nested calls use SQLite SAVEPOINTs so one batch can wrap many saves safely. */
  transaction<T>(fn: () => T): T {
    if (this.txDepth === 0) {
      this.db.exec('BEGIN');
      this.txDepth = 1;
      try {
        const out = fn();
        this.db.exec('COMMIT');
        return out;
      } catch (e) {
        this.db.exec('ROLLBACK');
        throw e;
      } finally {
        this.txDepth = 0;
      }
    }
    const sp = `sp_${this.txDepth}`;
    this.db.exec(`SAVEPOINT ${sp}`);
    this.txDepth++;
    try {
      const out = fn();
      this.db.exec(`RELEASE SAVEPOINT ${sp}`);
      return out;
    } catch (e) {
      this.db.exec(`ROLLBACK TO SAVEPOINT ${sp}`);
      this.db.exec(`RELEASE SAVEPOINT ${sp}`);
      throw e;
    } finally {
      this.txDepth--;
    }
  }

  private insertItem(owner: string, place: number, slot: number, it: BagItemRow, orReplace = false): void {
    this.stmt(`INSERT ${orReplace ? 'OR REPLACE ' : ''}INTO items (make_index, owner, place, slot, std_index, dura, dura_max, bt_value) VALUES (?, ?, ?, ?, ?, ?, ?, ?)`)
      .run(it.makeIndex, owner, place, slot, it.index, it.dura, it.duraMax, encodeValues(it.values));
  }

  getAccount(account: string): AccountRow | undefined {
    const r = this.db.prepare('SELECT * FROM accounts WHERE account = ?').get(account) as Row | undefined;
    return r ? toAccount(r) : undefined;
  }

  createAccount(account: string, salt: Uint8Array, hash: Uint8Array, now: number): void {
    this.db
      .prepare('INSERT INTO accounts (account, salt, hash, error_count, error_tick, created_at) VALUES (?, ?, ?, 0, 0, ?)')
      .run(account, salt, hash, now);
  }

  setLoginErrors(account: string, count: number, tick: number): void {
    this.db.prepare('UPDATE accounts SET error_count = ?, error_tick = ? WHERE account = ?').run(count, tick, account);
  }

  /** The top character level of each job (0 warrior, 1 wizard, 2 taoist) over all accounts. */
  maxLevelByJob(): Map<number, number> {
    const rows = this.db.prepare('SELECT job, MAX(level) AS lv FROM characters GROUP BY job').all() as Row[];
    return new Map(rows.map((r) => [Number(r.job), Number(r.lv)]));
  }

  listCharacters(account: string): CharacterRow[] {
    const rows = this.db.prepare('SELECT * FROM characters WHERE account = ? ORDER BY created_at, rowid').all(account) as Row[];
    return rows.map(toCharacter);
  }

  countCharacters(account: string): number {
    const r = this.db.prepare('SELECT COUNT(*) AS n FROM characters WHERE account = ?').get(account) as Row;
    return Number(r.n);
  }

  characterExists(name: string): boolean {
    return this.db.prepare('SELECT 1 FROM characters WHERE name = ?').get(name) !== undefined;
  }

  getCharacter(account: string, name: string): CharacterRow | undefined {
    const r = this.db.prepare('SELECT * FROM characters WHERE account = ? AND name = ?').get(account, name) as Row | undefined;
    return r ? toCharacter(r) : undefined;
  }

  /** Creates the character and its first bag items (the starter items) in one transaction. */
  createCharacter(c: NewCharacter, now: number, bag: readonly BagItemRow[] = []): void {
    this.transaction(() => {
      this.db
        .prepare('INSERT INTO characters (name, account, job, sex, hair, created_at) VALUES (?, ?, ?, ?, ?, ?)')
        .run(c.name, c.account, c.job, c.sex, c.hair, now);
      bag.forEach((it, slot) => this.insertItem(c.name, PLACE_BAG, slot, it));
    });
  }

  deleteCharacter(account: string, name: string): boolean {
    const r = this.db.prepare('DELETE FROM characters WHERE account = ? AND name = ?').run(account, name);
    if (Number(r.changes) > 0) {
      this.db.prepare('DELETE FROM items WHERE owner = ?').run(name);
      this.db.prepare('DELETE FROM magics WHERE owner = ?').run(name);
      this.db.prepare('DELETE FROM guild_members WHERE char_name = ?').run(name);
    }
    return Number(r.changes) > 0;
  }

  /** The learned skills in learn order. */
  listMagics(name: string): UserMagic[] {
    const rows = this.db.prepare('SELECT * FROM magics WHERE owner = ? ORDER BY slot').all(name) as Row[];
    return rows.map((r) => ({ id: Number(r.magic_id), level: Number(r.level), train: Number(r.train), key: Number(r.key) }));
  }

  markSelected(account: string, name: string, now: number): void {
    this.db.prepare('UPDATE characters SET last_selected = ? WHERE account = ? AND name = ?').run(now, account, name);
  }

  savePosition(name: string, p: Position): void {
    this.db.prepare('UPDATE characters SET map = ?, x = ?, y = ?, dir = ? WHERE name = ?').run(p.map, p.x, p.y, p.dir, name);
  }

  /** The bag in list order (the server bag has no slot positions; the client arranges them). */
  listBag(name: string): BagItemRow[] {
    const rows = this.db.prepare('SELECT * FROM items WHERE owner = ? AND place = ? ORDER BY slot').all(name, PLACE_BAG) as Row[];
    return rows.map(toItem);
  }

  /** The worn items: 13 entries, index = slot, null = empty. */
  listUseItems(name: string): (BagItemRow | null)[] {
    const out: (BagItemRow | null)[] = new Array(WORN_SLOTS).fill(null);
    const rows = this.db.prepare('SELECT * FROM items WHERE owner = ? AND place = ?').all(name, PLACE_WORN) as Row[];
    for (const r of rows) {
      const slot = Number(r.slot);
      if (slot >= 0 && slot < WORN_SLOTS) out[slot] = toItem(r);
    }
    return out;
  }

  /** The storage items in list order (place = PLACE_STORAGE). */
  listStorage(name: string): BagItemRow[] {
    const rows = this.db.prepare('SELECT * FROM items WHERE owner = ? AND place = ? ORDER BY slot').all(name, PLACE_STORAGE) as Row[];
    return rows.map(toItem);
  }

  /** Not Delphi: makes the bot account (BOT_ACCOUNT) once. Nobody can log in to it: '#' is not a valid account name. */
  ensureAccount(account: string, now: number): void {
    this.db
      .prepare('INSERT OR IGNORE INTO accounts (account, salt, hash, error_count, error_tick, created_at) VALUES (?, ?, ?, 0, 0, ?)')
      .run(account, new Uint8Array(16), new Uint8Array(32), now);
  }

  /** A number in the meta table (absent = undefined). */
  getMeta(key: string): number | undefined {
    const r = this.db.prepare('SELECT value FROM meta WHERE key = ?').get(key) as Row | undefined;
    return r ? Number(r.value) : undefined;
  }

  setMeta(key: string, value: number): void {
    this.db.prepare('INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value').run(key, value);
  }

  /** Saved AI brain state JSON for an AI bot (absent = undefined). */
  getBotState(name: string): string | undefined {
    const r = this.stmt('SELECT state FROM bot_state WHERE name = ?').get(name) as Row | undefined;
    return r ? String(r.state) : undefined;
  }

  setBotState(name: string, state: string): void {
    this.stmt('INSERT INTO bot_state (name, state) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET state = excluded.state').run(name, state);
  }

  deleteBotState(name: string): void {
    this.stmt('DELETE FROM bot_state WHERE name = ?').run(name);
  }

  /** The highest MakeIndex handed out so far (meta item_seq). */
  maxMakeIndex(): number {
    const r = this.db.prepare("SELECT value FROM meta WHERE key = 'item_seq'").get() as Row;
    return Number(r.value);
  }

  /** Reserves `count` MakeIndexes; returns the first. The next start is saved at once, so a restart never reuses one. */
  reserveMakeIndexes(count: number): number {
    const r = this.db.prepare("UPDATE meta SET value = value + ? WHERE key = 'item_seq' RETURNING value").get(count) as Row;
    return Number(r.value) - count + 1;
  }

  /** Saves position, stats, the bag and the worn items (and optional storage, quest flags, group flag) in one transaction (spec section 6). */
  saveCharacter(name: string, s: CharacterSave): void {
    this.transaction(() => {
      this.stmt(`UPDATE characters SET map = ?, x = ?, y = ?, dir = ?, level = ?, exp = ?, gold = ?, hp = ?, mp = ?,
          inc_health = ?, inc_spell = ? WHERE name = ?`)
        .run(s.map, s.x, s.y, s.dir, s.level, s.exp, s.gold, s.hp, s.mp, s.incHealth, s.incSpell, name);
      if (s.questFlags !== undefined) {
        this.stmt('UPDATE characters SET quest_flags = ? WHERE name = ?').run(s.questFlags, name);
      }
      if (s.allowGroup !== undefined) {
        this.stmt('UPDATE characters SET allow_group = ? WHERE name = ?').run(s.allowGroup ? 1 : 0, name);
      }
      if (s.pkPoint !== undefined) {
        this.stmt('UPDATE characters SET pk_point = ? WHERE name = ?').run(s.pkPoint, name);
      }
      if (s.attackMode !== undefined) {
        this.stmt('UPDATE characters SET attack_mode = ? WHERE name = ?').run(s.attackMode, name);
      }
      if (s.allowGuild !== undefined) {
        this.stmt('UPDATE characters SET allow_guild = ? WHERE name = ?').run(s.allowGuild ? 1 : 0, name);
      }
      if (s.allowDeal !== undefined) {
        this.stmt('UPDATE characters SET allow_deal = ? WHERE name = ?').run(s.allowDeal ? 1 : 0, name);
      }
      if (s.banGuildChat !== undefined) {
        this.stmt('UPDATE characters SET ban_guild_chat = ? WHERE name = ?').run(s.banGuildChat ? 1 : 0, name);
      }
      if (s.home !== undefined) {
        this.stmt('UPDATE characters SET home_map = ?, home_x = ?, home_y = ? WHERE name = ?').run(s.home.map, s.home.x, s.home.y, name);
      }
      if (s.storage === undefined) {
        // Keep stored warehouse rows untouched for M3/M4 callers that omit `storage`.
        this.stmt('DELETE FROM items WHERE owner = ? AND place IN (?, ?)').run(name, PLACE_BAG, PLACE_WORN);
      } else {
        this.stmt('DELETE FROM items WHERE owner = ?').run(name);
      }
      // OR REPLACE: an item that moved to this character before the old owner saved is taken over (last saver wins;
      // the old owner's next save deletes its rows by owner).
      s.bag.forEach((it, slot) => this.insertItem(name, PLACE_BAG, slot, it, true));
      s.useItems.forEach((it, slot) => {
        if (it) this.insertItem(name, PLACE_WORN, slot, it, true);
      });
      if (s.storage !== undefined) {
        s.storage.forEach((it, slot) => this.insertItem(name, PLACE_STORAGE, slot, it, true));
      }
      if (s.magics) {
        this.stmt('DELETE FROM magics WHERE owner = ?').run(name);
        const ins = this.stmt('INSERT INTO magics (owner, magic_id, slot, level, train, key) VALUES (?, ?, ?, ?, ?, ?)');
        s.magics.forEach((m, slot) => ins.run(name, m.id, slot, m.level, m.train, m.key));
      }
    });
  }

  /** Lists all persisted guilds with ranks, members, allies, and active wars. */
  listGuilds(): GuildRow[] {
    const guildRows = this.db.prepare('SELECT * FROM guilds ORDER BY created_at, rowid').all() as Row[];
    const byKey = new Map<string, GuildRow>();
    const out: GuildRow[] = [];
    for (const r of guildRows) {
      const g: GuildRow = {
        name: String(r.name),
        notices: String(r.notices),
        enableAuthAlly: Number(r.enable_auth_ally ?? 0) !== 0,
        createdAt: Number(r.created_at),
        ranks: [],
        members: [],
        allies: [],
        wars: [],
      };
      byKey.set(g.name.toLowerCase(), g);
      out.push(g);
    }
    const ranks = this.db.prepare('SELECT * FROM guild_ranks ORDER BY rank_no').all() as Row[];
    for (const r of ranks) {
      byKey.get(String(r.guild_name).toLowerCase())?.ranks.push({ rankNo: Number(r.rank_no), rankName: String(r.rank_name) });
    }
    const members = this.db.prepare('SELECT * FROM guild_members ORDER BY rank_no, rowid').all() as Row[];
    for (const r of members) {
      byKey.get(String(r.guild_name).toLowerCase())?.members.push({ charName: String(r.char_name), rankNo: Number(r.rank_no) });
    }
    const allies = this.db.prepare('SELECT * FROM guild_allies').all() as Row[];
    for (const r of allies) {
      const a = byKey.get(String(r.guild_a).toLowerCase());
      const b = byKey.get(String(r.guild_b).toLowerCase());
      if (a && b && a !== b) {
        a.allies.push(b.name);
        b.allies.push(a.name);
      }
    }
    const wars = this.db.prepare('SELECT * FROM guild_wars').all() as Row[];
    for (const r of wars) {
      const ms = Number(r.remaining_ms);
      if (ms <= 0) continue;
      const a = byKey.get(String(r.guild_a).toLowerCase());
      const b = byKey.get(String(r.guild_b).toLowerCase());
      if (a && b && a !== b) {
        a.wars.push({ enemy: b.name, remainingMs: ms });
        b.wars.push({ enemy: a.name, remainingMs: ms });
      }
    }
    return out;
  }

  /** Persists a guild's metadata, ranks, and members cleanly in one transaction. */
  saveGuild(g: Omit<GuildRow, 'allies' | 'wars'>): void {
    this.transaction(() => {
      this.db
        .prepare('INSERT OR REPLACE INTO guilds (name, notices, enable_auth_ally, created_at) VALUES (?, ?, ?, ?)')
        .run(g.name, g.notices, g.enableAuthAlly ? 1 : 0, g.createdAt);
      this.db.prepare('DELETE FROM guild_ranks WHERE guild_name = ?').run(g.name);
      const insRank = this.db.prepare('INSERT INTO guild_ranks (guild_name, rank_no, rank_name) VALUES (?, ?, ?)');
      for (const r of g.ranks) insRank.run(g.name, r.rankNo, r.rankName);
      this.db.prepare('DELETE FROM guild_members WHERE guild_name = ?').run(g.name);
      const insMem = this.db.prepare('INSERT OR REPLACE INTO guild_members (char_name, guild_name, rank_no) VALUES (?, ?, ?)');
      for (const m of g.members) insMem.run(m.charName, g.name, m.rankNo);
    });
  }

  /** Removes a guild and all its ranks, members, ally links, and war links. */
  deleteGuild(name: string): void {
    this.transaction(() => {
      this.db.prepare('DELETE FROM guild_allies WHERE guild_a = ? OR guild_b = ?').run(name, name);
      this.db.prepare('DELETE FROM guild_wars WHERE guild_a = ? OR guild_b = ?').run(name, name);
      this.db.prepare('DELETE FROM guild_members WHERE guild_name = ?').run(name);
      this.db.prepare('DELETE FROM guild_ranks WHERE guild_name = ?').run(name);
      this.db.prepare('DELETE FROM guilds WHERE name = ?').run(name);
    });
  }

  /** Adds or removes a symmetric alliance between two guilds. */
  setGuildAlly(guildA: string, guildB: string, active: boolean): void {
    const [a, b] = canonicalPair(guildA, guildB);
    if (active) {
      this.db.prepare('INSERT OR IGNORE INTO guild_allies (guild_a, guild_b) VALUES (?, ?)').run(a, b);
    } else {
      this.db.prepare('DELETE FROM guild_allies WHERE guild_a = ? AND guild_b = ?').run(a, b);
    }
  }

  /** Creates, updates, or clears (when remainingMs <= 0) a symmetric war link between two guilds. */
  setGuildWar(guildA: string, guildB: string, remainingMs: number): void {
    const [a, b] = canonicalPair(guildA, guildB);
    if (remainingMs > 0) {
      this.db.prepare('INSERT OR REPLACE INTO guild_wars (guild_a, guild_b, remaining_ms) VALUES (?, ?, ?)').run(a, b, remainingMs);
    } else {
      this.db.prepare('DELETE FROM guild_wars WHERE guild_a = ? AND guild_b = ?').run(a, b);
    }
  }

  /** Loads the Sabuk castle state row (id = 0 by default). */
  getCastleState(id = 0): CastleStateRow | undefined {
    const r = this.db.prepare('SELECT * FROM castle_state WHERE id = ?').get(id) as Row | undefined;
    if (!r) return undefined;
    let guards: CastleGuardRow[] = [];
    try {
      const parsed = JSON.parse(String(r.guards_json));
      if (Array.isArray(parsed)) guards = parsed as CastleGuardRow[];
    } catch {
      guards = [];
    }
    return {
      id: Number(r.id),
      name: String(r.name),
      ownGuild: String(r.own_guild),
      changeDate: String(r.change_date),
      warDate: String(r.war_date),
      totalGold: Number(r.total_gold),
      todayIncome: Number(r.today_income),
      incomeDate: String(r.income_date),
      doorHp: Number(r.door_hp),
      doorOpen: Number(r.door_open) !== 0,
      leftWallHp: Number(r.left_wall_hp),
      centerWallHp: Number(r.center_wall_hp),
      rightWallHp: Number(r.right_wall_hp),
      guards,
    };
  }

  /** Saves Sabuk castle ownership, treasury, and structural HP. */
  saveCastleState(c: CastleStateRow): void {
    this.db
      .prepare(`INSERT OR REPLACE INTO castle_state
        (id, name, own_guild, change_date, war_date, total_gold, today_income, income_date,
         door_hp, door_open, left_wall_hp, center_wall_hp, right_wall_hp, guards_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`)
      .run(
        c.id,
        c.name,
        c.ownGuild,
        c.changeDate,
        c.warDate,
        c.totalGold,
        c.todayIncome,
        c.incomeDate,
        c.doorHp,
        c.doorOpen ? 1 : 0,
        c.leftWallHp,
        c.centerWallHp,
        c.rightWallHp,
        JSON.stringify(c.guards),
      );
  }

  /** Lists guilds scheduled to attack Sabuk castle. */
  listCastleAttackers(): CastleAttackerRow[] {
    const rows = this.db.prepare('SELECT * FROM castle_attackers ORDER BY rowid').all() as Row[];
    return rows.map((r) => ({ guildName: String(r.guild_name), attackDate: String(r.attack_date) }));
  }

  /** Replaces the scheduled Sabuk castle attacker list atomically. */
  saveCastleAttackers(rows: readonly CastleAttackerRow[]): void {
    this.transaction(() => {
      this.db.prepare('DELETE FROM castle_attackers').run();
      const ins = this.db.prepare('INSERT OR REPLACE INTO castle_attackers (guild_name, attack_date) VALUES (?, ?)');
      for (const r of rows) ins.run(r.guildName, r.attackDate);
    });
  }

  /** Market 寄售: every listing (loaded once at start). */
  listMarket(): MarketListingRow[] {
    return (this.db.prepare('SELECT * FROM market_listings ORDER BY listed_at').all() as Row[]).map((r) => ({
      item: toItem(r), seller: String(r.seller), price: Number(r.price), listedAt: Number(r.listed_at), pricedAt: Number(r.priced_at),
    }));
  }

  insertListing(l: MarketListingRow): void {
    this.stmt(`INSERT INTO market_listings (make_index, seller, price, std_index, dura, dura_max, bt_value, listed_at, priced_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`)
      .run(l.item.makeIndex, l.seller, l.price, l.item.index, l.item.dura, l.item.duraMax, encodeValues(l.item.values), l.listedAt, l.pricedAt);
  }

  /** True when the listing was there (a second delete of the same item does nothing). */
  deleteListing(makeIndex: number): boolean {
    return Number(this.stmt('DELETE FROM market_listings WHERE make_index = ?').run(makeIndex).changes) > 0;
  }

  setListingPrice(makeIndex: number, price: number, pricedAt: number): void {
    this.stmt('UPDATE market_listings SET price = ?, priced_at = ? WHERE make_index = ?').run(price, pricedAt, makeIndex);
  }

  /**
   * Market 寄售: pays a character that is not in the world (its row is the only copy of its gold). Refused (false) when
   * the character does not exist or the gold would pass `cap`, so no gold is ever cut off.
   */
  addGoldOffline(name: string, amount: number, cap: number): boolean {
    return Number(this.stmt('UPDATE characters SET gold = gold + ? WHERE name = ? AND gold + ? <= ?').run(amount, name, amount, cap).changes) > 0;
  }

  /** The saved gold of a character, or undefined when there is none. */
  characterGold(name: string): number | undefined {
    const r = this.stmt('SELECT gold FROM characters WHERE name = ?').get(name) as Row | undefined;
    return r ? Number(r.gold) : undefined;
  }

  /** M10 武器修炼: the weapon an NPC keeps for a player (ObjNpc.pas TUpgradeInfo, game/upgradeWeapon.ts). */
  getUpgrade(npcKey: string, owner: string): UpgradeWeaponRow | undefined {
    const r = this.db.prepare('SELECT * FROM upgrade_weapons WHERE npc_key = ? AND owner = ?').get(npcKey, owner) as Row | undefined;
    if (!r) return undefined;
    return {
      npcKey: String(r.npc_key), owner: String(r.owner), item: toItem(r),
      dc: Number(r.bt_dc), sc: Number(r.bt_sc), mc: Number(r.bt_mc), dura: Number(r.bt_dura), startedAt: Number(r.started_at),
    };
  }

  saveUpgrade(u: UpgradeWeaponRow): void {
    this.db.prepare(`INSERT OR REPLACE INTO upgrade_weapons
      (npc_key, owner, make_index, std_index, dura, dura_max, bt_value, bt_dc, bt_sc, bt_mc, bt_dura, started_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`)
      .run(u.npcKey, u.owner, u.item.makeIndex, u.item.index, u.item.dura, u.item.duraMax, encodeValues(u.item.values),
        u.dc, u.sc, u.mc, u.dura, u.startedAt);
  }

  deleteUpgrade(npcKey: string, owner: string): void {
    this.db.prepare('DELETE FROM upgrade_weapons WHERE npc_key = ? AND owner = ?').run(npcKey, owner);
  }

  /** nClearExpireUpgradeWeaponDays: records started before `before` are dropped (the weapons are lost, as in Delphi). */
  purgeUpgrades(before: number): number {
    return Number(this.db.prepare('DELETE FROM upgrade_weapons WHERE started_at < ?').run(before).changes);
  }

  close(): void {
    this.stmts.clear();
    this.db.close();
  }
}
