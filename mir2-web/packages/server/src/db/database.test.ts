import { mkdtempSync, rmSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { QUEST_FLAG_BYTES, setQuestFlag } from '@mir2/shared/game/npcScript';
import { describe, expect, it } from 'vitest';
import { Database, PLACE_STORAGE, type CharacterSave } from './database';

const salt = new Uint8Array([1, 2, 3]);
const hash = new Uint8Array([4, 5, 6]);

describe('Database accounts', () => {
  it('creates and reads an account, names without case', () => {
    const db = new Database(':memory:');
    expect(db.getAccount('Ann01')).toBeUndefined();
    db.createAccount('Ann01', salt, hash, 1000);
    const a = db.getAccount('ann01')!;
    expect(a.account).toBe('Ann01');
    expect([...a.salt]).toEqual([1, 2, 3]);
    expect([...a.hash]).toEqual([4, 5, 6]);
    expect([a.errorCount, a.errorTick]).toEqual([0, 0]);
    db.setLoginErrors('Ann01', 3, 5000);
    expect([db.getAccount('Ann01')!.errorCount, db.getAccount('Ann01')!.errorTick]).toEqual([3, 5000]);
    expect(() => db.createAccount('ANN01', salt, hash, 1)).toThrow();
  });
});

describe('Database characters', () => {
  it('creates, lists, selects, saves and deletes characters', () => {
    const db = new Database(':memory:');
    db.createAccount('acc', salt, hash, 1);
    db.createCharacter({ name: 'Ann', account: 'acc', job: 1, sex: 1, hair: 3 }, 10);
    db.createCharacter({ name: 'Bob', account: 'acc', job: 0, sex: 0, hair: 4 }, 10);
    expect(db.countCharacters('acc')).toBe(2);
    expect(db.characterExists('ANN')).toBe(true);
    expect(db.characterExists('Cat')).toBe(false);
    expect(db.listCharacters('acc').map((c) => c.name)).toEqual(['Ann', 'Bob']);

    const ann = db.getCharacter('acc', 'Ann')!;
    expect(ann).toEqual({
      name: 'Ann', account: 'acc', job: 1, sex: 1, hair: 3, level: 1, map: '', x: 0, y: 0, dir: 0, lastSelected: 0, exp: 0, gold: 0, hp: -1, mp: -1,
      incHealth: 0, incSpell: 0, questFlags: new Uint8Array(QUEST_FLAG_BYTES), allowGroup: false,
      pkPoint: 0, attackMode: 0, allowGuild: false, allowDeal: true, banGuildChat: true,
    });
    expect(db.getCharacter('other', 'Ann')).toBeUndefined();

    db.markSelected('acc', 'Bob', 99);
    db.savePosition('Ann', { map: '0', x: 289, y: 618, dir: 4 });
    expect(db.getCharacter('acc', 'Bob')!.lastSelected).toBe(99);
    expect(db.getCharacter('acc', 'Ann')).toMatchObject({ map: '0', x: 289, y: 618, dir: 4 });

    expect(db.deleteCharacter('other', 'Ann')).toBe(false);
    expect(db.deleteCharacter('acc', 'Ann')).toBe(true);
    expect(db.listCharacters('acc').map((c) => c.name)).toEqual(['Bob']);
    db.close();
  });
});

const save = (o: Partial<CharacterSave> = {}): CharacterSave => ({
  map: '0', x: 290, y: 618, dir: 2, level: 2, exp: 15, gold: 44, hp: 20, mp: 18, incHealth: 0, incSpell: 0, bag: [],
  useItems: [], ...o,
});

describe('Database stats, bag and worn items', () => {
  it('saves level, exp, gold, HP/MP, potion pools, the bag and the worn items in one call; delete removes them', () => {
    const db = new Database(':memory:');
    db.createAccount('a1', salt, hash, 1);
    db.createCharacter({ name: 'Ann', account: 'a1', job: 0, sex: 1, hair: 3 }, 1);
    const fresh = db.getCharacter('a1', 'Ann')!;
    expect([fresh.level, fresh.exp, fresh.gold, fresh.hp, fresh.mp, fresh.incHealth]).toEqual([1, 0, 0, -1, -1, 0]);
    const bag = [{ makeIndex: 7, index: 6, dura: 1240, duraMax: 4000 }, { makeIndex: 9, index: 1, dura: 1, duraMax: 1 }];
    const worn = [{ makeIndex: 11, index: 5, dura: 5000, duraMax: 5000 }, null, { makeIndex: 12, index: 17, dura: 8000, duraMax: 8000 }];
    db.saveCharacter('Ann', save({ bag, useItems: worn, incHealth: 25, incSpell: 3 }));
    const c = db.getCharacter('a1', 'Ann')!;
    expect([c.map, c.x, c.y, c.dir, c.level, c.exp, c.gold, c.hp, c.mp, c.incHealth, c.incSpell]).toEqual(['0', 290, 618, 2, 2, 15, 44, 20, 18, 25, 3]);
    expect(db.listBag('ann')).toEqual(bag);
    const use = db.listUseItems('Ann');
    expect(use).toHaveLength(13);
    expect([use[0], use[1], use[2], use[3]]).toEqual([worn[0], null, worn[2], null]);
    db.saveCharacter('Ann', save({ bag: bag.slice(1) }));
    expect(db.listBag('Ann')).toEqual(bag.slice(1));
    expect(db.listUseItems('Ann').every((u) => u === null)).toBe(true);
    expect(db.deleteCharacter('a1', 'Ann')).toBe(true);
    expect(db.listBag('Ann')).toEqual([]);
  });

  it('keeps the home point (HumData.sHomeMap): none at first, saved when given, kept when a save omits it', () => {
    const db = new Database(':memory:');
    db.createAccount('a1', salt, hash, 1);
    db.createCharacter({ name: 'Ann', account: 'a1', job: 0, sex: 1, hair: 3 }, 1);
    expect(db.getCharacter('a1', 'Ann')!.home).toBeUndefined();
    db.saveCharacter('Ann', save({ home: { map: '4', x: 245, y: 215 } }));
    db.saveCharacter('Ann', save());
    expect(db.getCharacter('a1', 'Ann')!.home).toEqual({ map: '4', x: 245, y: 215 });
  });

  it('an item that moved from one character to another between saves does not break the second save (last saver wins)', () => {
    const db = new Database(':memory:');
    db.createAccount('a1', salt, hash, 1);
    db.createCharacter({ name: 'A', account: 'a1', job: 0, sex: 0, hair: 3 }, 1);
    db.createCharacter({ name: 'B', account: 'a1', job: 0, sex: 0, hair: 3 }, 1);
    const it1 = { makeIndex: 1, index: 6, dura: 10, duraMax: 10 };
    db.saveCharacter('A', save({ bag: [it1] }));
    expect(() => db.saveCharacter('B', save({ bag: [it1] }))).not.toThrow();
    expect(db.listBag('B')).toEqual([it1]);
    db.saveCharacter('A', save({ bag: [] }));
    expect([db.listBag('A'), db.listBag('B')]).toEqual([[], [it1]]);
  });

  it('creates a character with its starter items in one transaction', () => {
    const db = new Database(':memory:');
    db.createAccount('a1', salt, hash, 1);
    const starter = [{ makeIndex: 1, index: 17, dura: 8000, duraMax: 8000 }, { makeIndex: 2, index: 1, dura: 1, duraMax: 1 }];
    db.createCharacter({ name: 'Bob', account: 'a1', job: 0, sex: 0, hair: 3 }, 1, starter);
    expect(db.listBag('Bob')).toEqual(starter);
    expect(() => db.createCharacter({ name: 'Cat', account: 'a1', job: 0, sex: 0, hair: 3 }, 1, starter)).toThrow();
    expect(db.characterExists('Cat')).toBe(false);
  });

  it('hands out MakeIndexes in persisted blocks (meta item_seq)', () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-db-'));
    const file = path.join(dir, 'seq.sqlite');
    const db = new Database(file);
    expect(db.maxMakeIndex()).toBe(0);
    expect(db.reserveMakeIndexes(100)).toBe(1);
    expect(db.reserveMakeIndexes(100)).toBe(101);
    expect(db.maxMakeIndex()).toBe(200);
    db.close();
    const again = new Database(file);
    expect(again.reserveMakeIndexes(10)).toBe(201);
    again.close();
    rmSync(dir, { recursive: true, force: true });
  });
});

describe('Database migrations', () => {
  it('adds the M2 columns to an M1 database file', () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-db-'));
    const file = path.join(dir, 'm1.sqlite');
    const old = new DatabaseSync(file);
    old.exec(`CREATE TABLE characters (name TEXT PRIMARY KEY COLLATE NOCASE, account TEXT NOT NULL COLLATE NOCASE,
      job INTEGER NOT NULL, sex INTEGER NOT NULL, hair INTEGER NOT NULL, level INTEGER NOT NULL DEFAULT 1,
      map TEXT NOT NULL DEFAULT '', x INTEGER NOT NULL DEFAULT 0, y INTEGER NOT NULL DEFAULT 0, dir INTEGER NOT NULL DEFAULT 0,
      last_selected INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL);
      INSERT INTO characters (name, account, job, sex, hair, created_at) VALUES ('Old', 'a', 0, 0, 3, 1);`);
    old.close();
    const db = new Database(file);
    expect(db.getCharacter('a', 'Old')!.hp).toBe(-1);
    db.close();
    rmSync(dir, { recursive: true, force: true });
  });
});

describe('Database M2 -> M3 migration', () => {
  it('moves the M2 bag_items rows into items, keeps the characters and starts item_seq after the highest MakeIndex', () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-db-'));
    const file = path.join(dir, 'm2.sqlite');
    const old = new DatabaseSync(file);
    old.exec(`CREATE TABLE accounts (account TEXT PRIMARY KEY COLLATE NOCASE, salt BLOB NOT NULL, hash BLOB NOT NULL,
      error_count INTEGER NOT NULL DEFAULT 0, error_tick INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL);
      CREATE TABLE characters (name TEXT PRIMARY KEY COLLATE NOCASE, account TEXT NOT NULL COLLATE NOCASE,
      job INTEGER NOT NULL, sex INTEGER NOT NULL, hair INTEGER NOT NULL, level INTEGER NOT NULL DEFAULT 1,
      map TEXT NOT NULL DEFAULT '', x INTEGER NOT NULL DEFAULT 0, y INTEGER NOT NULL DEFAULT 0, dir INTEGER NOT NULL DEFAULT 0,
      last_selected INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL, exp INTEGER NOT NULL DEFAULT 0,
      gold INTEGER NOT NULL DEFAULT 0, hp INTEGER NOT NULL DEFAULT -1, mp INTEGER NOT NULL DEFAULT -1);
      CREATE TABLE bag_items (make_index INTEGER PRIMARY KEY, character TEXT NOT NULL COLLATE NOCASE, slot INTEGER NOT NULL,
      std_index INTEGER NOT NULL, dura INTEGER NOT NULL, dura_max INTEGER NOT NULL);
      INSERT INTO characters (name, account, job, sex, hair, level, map, x, y, created_at, exp, gold, hp, mp)
        VALUES ('Old', 'a', 0, 0, 3, 7, '0', 300, 600, 1, 55, 1234, 40, 12);
      INSERT INTO bag_items VALUES (42, 'Old', 1, 6, 3000, 4000), (40, 'Old', 0, 1, 1, 1);`);
    old.close();
    const db = new Database(file);
    const c = db.getCharacter('a', 'Old')!;
    expect([c.level, c.map, c.x, c.y, c.exp, c.gold, c.hp, c.mp, c.incHealth]).toEqual([7, '0', 300, 600, 55, 1234, 40, 12, 0]);
    expect(db.listBag('Old').map((b) => b.makeIndex)).toEqual([40, 42]);
    expect(db.maxMakeIndex()).toBe(42);
    expect(db.reserveMakeIndexes(5)).toBe(43);
    db.close();
    const check = new DatabaseSync(file);
    expect(check.prepare("SELECT name FROM sqlite_master WHERE name = 'bag_items'").get()).toBeUndefined();
    check.close();
    const again = new Database(file);
    expect(again.listBag('Old')).toHaveLength(2);
    expect(again.maxMakeIndex()).toBe(47);
    again.close();
    rmSync(dir, { recursive: true, force: true });
  });
});

describe('Database M4 skills', () => {
  it('saves the learned skills in learn order with level, training points and key; delete removes them', () => {
    const db = new Database(':memory:');
    db.createAccount('acc', salt, hash, 1);
    db.createCharacter({ name: 'Ann', account: 'acc', job: 1, sex: 1, hair: 3 }, 10);
    expect(db.listMagics('Ann')).toEqual([]);
    db.saveCharacter('Ann', save({ magics: [{ id: 11, level: 2, train: 40, key: 0x31 }, { id: 1, level: 0, train: 3, key: 0 }] }));
    expect(db.listMagics('ann')).toEqual([{ id: 11, level: 2, train: 40, key: 0x31 }, { id: 1, level: 0, train: 3, key: 0 }]);
    db.saveCharacter('Ann', save({ magics: [{ id: 1, level: 1, train: 0, key: 0x32 }] }));
    expect(db.listMagics('Ann')).toEqual([{ id: 1, level: 1, train: 0, key: 0x32 }]);
    // A save without the magics field keeps the stored rows.
    db.saveCharacter('Ann', save());
    expect(db.listMagics('Ann')).toHaveLength(1);
    expect(db.deleteCharacter('acc', 'Ann')).toBe(true);
    expect(db.listMagics('Ann')).toEqual([]);
    db.close();
  });

  it('adds the magics table to an M3 database file', () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-db-'));
    const file = path.join(dir, 'm3.sqlite');
    const m3 = new Database(file);
    m3.createAccount('a', salt, hash, 1);
    m3.createCharacter({ name: 'Old', account: 'a', job: 2, sex: 0, hair: 3 }, 1);
    m3.close();
    const raw = new DatabaseSync(file);
    raw.exec('DROP TABLE magics');
    raw.close();
    const db = new Database(file);
    expect(db.listMagics('Old')).toEqual([]);
    db.saveCharacter('Old', save({ magics: [{ id: 2, level: 0, train: 0, key: 0 }] }));
    db.close();
    const again = new Database(file);
    expect(again.listMagics('Old')).toEqual([{ id: 2, level: 0, train: 0, key: 0 }]);
    again.close();
    rmSync(dir, { recursive: true, force: true });
  });
});

describe('Database M5 storage, questFlags and allowGroup', () => {
  it('saves and lists storage without wiping it when callers omit storage', () => {
    expect(PLACE_STORAGE).toBe(2);
    const db = new Database(':memory:');
    db.createAccount('acc', salt, hash, 1);
    db.createCharacter({ name: 'Ann', account: 'acc', job: 0, sex: 1, hair: 3 }, 10);
    expect(db.listStorage('Ann')).toEqual([]);

    const bag = [{ makeIndex: 1, index: 6, dura: 4000, duraMax: 4000 }];
    const storage = [
      { makeIndex: 20, index: 8, dura: 5000, duraMax: 6000 },
      { makeIndex: 21, index: 1, dura: 1, duraMax: 1 },
    ];
    const flags = new Uint8Array(QUEST_FLAG_BYTES);
    setQuestFlag(flags, 756, 1);

    db.saveCharacter('Ann', save({ bag, storage, questFlags: flags, allowGroup: true }));
    expect(db.listStorage('ann')).toEqual(storage);
    const ch = db.getCharacter('acc', 'Ann')!;
    expect(ch.allowGroup).toBe(true);
    expect(ch.questFlags).toEqual(flags);

    // M3/M4 style save omitting storage, questFlags, and allowGroup preserves all three.
    db.saveCharacter('Ann', save({ bag: [] }));
    expect(db.listBag('Ann')).toEqual([]);
    expect(db.listStorage('Ann')).toEqual(storage);
    const chAfter = db.getCharacter('acc', 'Ann')!;
    expect(chAfter.allowGroup).toBe(true);
    expect(chAfter.questFlags).toEqual(flags);

    // Explicitly passing empty storage clears it.
    db.saveCharacter('Ann', save({ storage: [], allowGroup: false }));
    expect(db.listStorage('Ann')).toEqual([]);
    expect(db.getCharacter('acc', 'Ann')!.allowGroup).toBe(false);

    // Delete removes storage items too.
    db.saveCharacter('Ann', save({ storage }));
    expect(db.deleteCharacter('acc', 'Ann')).toBe(true);
    expect(db.listStorage('Ann')).toEqual([]);
    db.close();
  });

  it('normalizes short quest_flags blobs and migrates an M4 database file', () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-db-'));
    const file = path.join(dir, 'm4.sqlite');
    const old = new DatabaseSync(file);
    old.exec(`CREATE TABLE accounts (account TEXT PRIMARY KEY COLLATE NOCASE, salt BLOB NOT NULL, hash BLOB NOT NULL,
      error_count INTEGER NOT NULL DEFAULT 0, error_tick INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL);
      CREATE TABLE characters (name TEXT PRIMARY KEY COLLATE NOCASE, account TEXT NOT NULL COLLATE NOCASE,
      job INTEGER NOT NULL, sex INTEGER NOT NULL, hair INTEGER NOT NULL, level INTEGER NOT NULL DEFAULT 1,
      map TEXT NOT NULL DEFAULT '', x INTEGER NOT NULL DEFAULT 0, y INTEGER NOT NULL DEFAULT 0, dir INTEGER NOT NULL DEFAULT 0,
      last_selected INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL, exp INTEGER NOT NULL DEFAULT 0,
      gold INTEGER NOT NULL DEFAULT 0, hp INTEGER NOT NULL DEFAULT -1, mp INTEGER NOT NULL DEFAULT -1,
      inc_health INTEGER NOT NULL DEFAULT 0, inc_spell INTEGER NOT NULL DEFAULT 0);
      INSERT INTO characters (name, account, job, sex, hair, created_at) VALUES ('Old', 'a', 0, 0, 3, 1);`);
    old.close();

    const db = new Database(file);
    const migrated = db.getCharacter('a', 'Old')!;
    expect(migrated.questFlags).toEqual(new Uint8Array(QUEST_FLAG_BYTES));
    expect(migrated.allowGroup).toBe(false);
    // Short blob normalizes to 128 zero-padded bytes.
    db.saveCharacter('Old', save({ questFlags: new Uint8Array([0x80, 0x01]) }));
    const shortRead = db.getCharacter('a', 'Old')!;
    expect(shortRead.questFlags).toHaveLength(QUEST_FLAG_BYTES);
    expect(shortRead.questFlags[0]).toBe(0x80);
    expect(shortRead.questFlags[1]).toBe(0x01);
    expect(shortRead.questFlags[2]).toBe(0);
    db.close();
    rmSync(dir, { recursive: true, force: true });
  });
});

describe('Database M6 PK/modes, item values, guilds and castle', () => {
  it('persists M6 character fields and non-zero item bt_value bytes while preserving zero-value items', () => {
    const db = new Database(':memory:');
    db.createAccount('acc', salt, hash, 1);
    db.createCharacter({ name: 'Ann', account: 'acc', job: 0, sex: 1, hair: 3 }, 10);

    const luckValues = [0, 0, 0, 7, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    const plain = { makeIndex: 1, index: 6, dura: 4000, duraMax: 4000 };
    const lucky = { makeIndex: 2, index: 12, dura: 5000, duraMax: 5000, values: luckValues };

    db.saveCharacter('Ann', save({
      bag: [plain],
      useItems: [null, lucky],
      pkPoint: 210,
      attackMode: 3,
      allowGuild: true,
      allowDeal: false,
      banGuildChat: false,
    }));

    const row = db.getCharacter('acc', 'Ann')!;
    expect([row.pkPoint, row.attackMode, row.allowGuild, row.allowDeal, row.banGuildChat]).toEqual([210, 3, true, false, false]);
    expect(db.listBag('Ann')).toEqual([plain]);
    expect(db.listBag('Ann')[0]!.values).toBeUndefined();
    expect(db.listUseItems('Ann')[1]).toEqual(lucky);

    // Omitting M6 fields in an older-style save preserves existing values.
    db.saveCharacter('Ann', save({ bag: [plain], useItems: [null, lucky] }));
    const kept = db.getCharacter('acc', 'Ann')!;
    expect([kept.pkPoint, kept.attackMode, kept.allowGuild, kept.allowDeal, kept.banGuildChat]).toEqual([210, 3, true, false, false]);
    db.close();
  });

  it('persists guilds, ranks, members, allies, war durations and castle state across reopen', () => {
    const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-m6db-'));
    const file = path.join(dir, 'm6.sqlite');
    const db = new Database(file);

    db.saveGuild({
      name: '龙魂殿',
      notices: '守沙必胜\n团结一致',
      enableAuthAlly: true,
      createdAt: 1000,
      ranks: [{ rankNo: 1, rankName: '会长' }, { rankNo: 2, rankName: '长老' }, { rankNo: 99, rankName: '会员' }],
      members: [{ charName: 'Hero', rankNo: 1 }, { charName: 'Mage', rankNo: 2 }],
    });
    db.saveGuild({
      name: '风云阁',
      notices: '',
      enableAuthAlly: false,
      createdAt: 2000,
      ranks: [{ rankNo: 1, rankName: '掌门' }, { rankNo: 99, rankName: '成员' }],
      members: [{ charName: 'Foe', rankNo: 1 }],
    });
    db.saveGuild({
      name: '兄弟盟',
      notices: '',
      enableAuthAlly: true,
      createdAt: 3000,
      ranks: [{ rankNo: 1, rankName: '老大' }],
      members: [{ charName: 'Bro', rankNo: 1 }],
    });

    db.setGuildAlly('龙魂殿', '兄弟盟', true);
    db.setGuildWar('龙魂殿', '风云阁', 9_876_543);

    db.saveCastleState({
      id: 0,
      name: '沙巴克',
      ownGuild: '龙魂殿',
      changeDate: '2026-11-18',
      warDate: '2026-11-21',
      totalGold: 123456,
      todayIncome: 4500,
      incomeDate: '2026-11-18',
      doorHp: 9800,
      doorOpen: true,
      leftWallHp: 5000,
      centerWallHp: 4200,
      rightWallHp: 5000,
      guards: [{ slot: 0, kind: 'archer', hp: 2000 }, { slot: 12, kind: 'guard', hp: 9999 }],
    });
    db.saveCastleAttackers([{ guildName: '风云阁', attackDate: '2026-11-21' }]);
    db.close();

    const again = new Database(file);
    const guilds = again.listGuilds();
    expect(guilds.map((g) => g.name)).toEqual(['龙魂殿', '风云阁', '兄弟盟']);
    const dragon = guilds.find((g) => g.name === '龙魂殿')!;
    expect(dragon.notices).toBe('守沙必胜\n团结一致');
    expect(dragon.enableAuthAlly).toBe(true);
    expect(dragon.allies).toEqual(['兄弟盟']);
    expect(dragon.wars).toEqual([{ enemy: '风云阁', remainingMs: 9_876_543 }]);
    expect(guilds.find((g) => g.name === '风云阁')!.wars).toEqual([{ enemy: '龙魂殿', remainingMs: 9_876_543 }]);

    again.setGuildWar('龙魂殿', '风云阁', 0);
    expect(again.listGuilds().find((g) => g.name === '龙魂殿')!.wars).toEqual([]);
    again.deleteGuild('兄弟盟');
    expect(again.listGuilds().find((g) => g.name === '龙魂殿')!.allies).toEqual([]);

    const castle = again.getCastleState()!;
    expect(castle.ownGuild).toBe('龙魂殿');
    expect(castle.doorOpen).toBe(true);
    expect(castle.centerWallHp).toBe(4200);
    expect(castle.guards).toHaveLength(2);
    expect(again.listCastleAttackers()).toEqual([{ guildName: '风云阁', attackDate: '2026-11-21' }]);

    again.close();
    rmSync(dir, { recursive: true, force: true });
  });
});

describe('Database upgrade_weapons (武器修炼)', () => {
  it('saves, reads (without case), and deletes the weapon an NPC keeps, values included', () => {
    const db = new Database(':memory:');
    const values = new Array<number>(14).fill(0);
    values[10] = 21;
    db.saveUpgrade({ npcKey: '9Aup-0151', owner: 'Smith', item: { makeIndex: 7, index: 6, dura: 3000, duraMax: 4000, values }, dc: 1, sc: 2, mc: 3, dura: 9, startedAt: 123 });
    expect(db.getUpgrade('9aup-0151', 'smith')).toEqual({
      npcKey: '9Aup-0151', owner: 'Smith', item: { makeIndex: 7, index: 6, dura: 3000, duraMax: 4000, values }, dc: 1, sc: 2, mc: 3, dura: 9, startedAt: 123,
    });
    expect(db.purgeUpgrades(100)).toBe(0);
    db.deleteUpgrade('9Aup-0151', 'Smith');
    expect(db.getUpgrade('9Aup-0151', 'Smith')).toBeUndefined();
    db.close();
  });
});

describe('Database transaction batching', () => {
  it('batches nested saveCharacter + setBotState calls and isolates a failing inner savepoint', () => {
    const db = new Database(':memory:');
    db.createAccount('acc', salt, hash, 1);
    db.createCharacter({ name: 'A', account: 'acc', job: 0, sex: 0, hair: 1 }, 10);
    db.createCharacter({ name: 'B', account: 'acc', job: 1, sex: 1, hair: 2 }, 10);

    db.transaction(() => {
      db.saveCharacter('A', save({ level: 30, gold: 5000 }));
      db.setBotState('A', '{"mode":"hunt"}');
      expect(() => {
        db.transaction(() => {
          db.saveCharacter('B', save({ level: 99, gold: 9999 }));
          throw new Error('boom');
        });
      }).toThrow('boom');
      db.saveCharacter('B', save({ level: 25, gold: 1200 }));
      db.setBotState('B', '{"mode":"travel"}');
    });

    expect(db.getCharacter('acc', 'A')?.level).toBe(30);
    expect(db.getBotState('A')).toBe('{"mode":"hunt"}');
    expect(db.getCharacter('acc', 'B')?.level).toBe(25);
    expect(db.getBotState('B')).toBe('{"mode":"travel"}');
    db.close();
  });
});
