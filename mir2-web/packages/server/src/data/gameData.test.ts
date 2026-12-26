import { copyFileSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { gateKey } from '@mir2/shared/game/mapInfo';
import { loadGameData } from './gameData';

let dir: string;

beforeAll(() => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-data-'));
  const db = new DatabaseSync(path.join(dir, 'GEEM2.db'));
  db.exec(`CREATE TABLE Monster (Name TEXT, Race INTEGER, RaceImg INTEGER, Appr INTEGER, Lvl INTEGER, Undead INTEGER,
    CoolEye INTEGER, Exp INTEGER, HP INTEGER, MP INTEGER, AC INTEGER, MAC INTEGER, DC INTEGER, DCMAX INTEGER, MC INTEGER,
    SC INTEGER, SPEED INTEGER, HIT INTEGER, WALK_SPD INTEGER, WalkStep INTEGER, WalkWait INTEGER, ATTACK_SPD INTEGER);
    CREATE TABLE StdItems (Idx INTEGER, Name TEXT, Stdmode INTEGER, Shape INTEGER, Weight INTEGER, Anicount INTEGER,
    Source INTEGER, Reserved INTEGER, Looks INTEGER, DuraMax INTEGER, Ac INTEGER, Ac2 INTEGER, Mac INTEGER, Mac2 INTEGER,
    Dc INTEGER, Dc2 INTEGER, Mc INTEGER, Mc2 INTEGER, Sc INTEGER, Sc2 INTEGER, Need INTEGER, NeedLevel INTEGER, Price INTEGER);
    CREATE TABLE Magic (MagID INTEGER, MagName TEXT, EffectType INTEGER, Effect INTEGER, Spell INTEGER, Power INTEGER,
    MaxPower INTEGER, DefSpell INTEGER, DefPower INTEGER, DefMaxPower INTEGER, Job INTEGER, NeedL1 INTEGER, L1Train INTEGER,
    NeedL2 INTEGER, L2Train INTEGER, NeedL3 INTEGER, L3Train INTEGER, Delay INTEGER, MaxTrainLv INTEGER);
    INSERT INTO Magic VALUES (1,'火球术',1,1,4,8,8,1,2,2,1,7,20,9,35,11,70,60,4);
    INSERT INTO Magic VALUES (41,'狮子吼',0,0,0,0,0,0,0,0,0,1,1,1,1,1,1,0,4);
    INSERT INTO Magic VALUES (1,'英雄火球术',1,1,4,8,8,1,2,2,1,7,20,9,35,11,70,60,4);
    INSERT INTO Magic VALUES (2,'治愈术',2,2,7,14,14,0,0,0,2,7,15,11,35,16,70,40,4);
    INSERT INTO Monster VALUES ('稻草人',83,18,27,10,1,0,15,20,0,0,0,1,2,0,0,10,5,1500,0,0,100);
    INSERT INTO StdItems VALUES (6,'木剑',5,1,4,0,0,0,30,4000,0,0,0,0,2,5,0,0,0,0,0,1,50);
    INSERT INTO StdItems VALUES (9,'长剑',5,9,9,0,-2,0,40,100000,1,2,3,4,5,6,7,8,9,10,1,11,99);`);
  db.close();
  mkdirSync(path.join(dir, 'Envir', 'MonItems'), { recursive: true });
  writeFileSync(path.join(dir, 'Envir', 'mongen.txt'), ';x\r\n0 270 625 稻草人 60 60 5\r\n0 1 1 鸡 5 1 5\r\n');
  writeFileSync(path.join(dir, 'Envir', 'MonItems', '稻草人.txt'), ';稻草人\r\n1/4 金币 30\r\n1/600 木剑\r\n');
  writeFileSync(path.join(dir, 'Exps.ini'), '[Exp]\r\nHighLevelKillMonFixExp=1\r\nLevel1=100\r\nLevel2=200\r\n');
});

afterAll(() => rmSync(dir, { recursive: true, force: true }));

describe('loadGameData', () => {
  it('reads monsters (with the LoadMonsterDB minimums), items, spawns, drops and the exp table', () => {
    const d = loadGameData(dir);
    const m = d.monsters.get('稻草人')!;
    expect([m.race, m.raceImg, m.appr, m.level, m.undead, m.exp, m.hp, m.dc, m.dcMax, m.speed, m.hit]).toEqual([83, 18, 27, 10, true, 15, 20, 1, 2, 10, 5]);
    expect([m.walkSpeed, m.walkStep, m.attackSpeed]).toEqual([1500, 1, 200]);
    expect(d.stdItems.get('木剑')).toEqual({
      index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, aniCount: 0, source: 0, reserved: 0, looks: 30, duraMax: 4000,
      ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 2, dc2: 5, mc: 0, mc2: 0, sc: 0, sc2: 0, need: 0, needLevel: 1, price: 50,
    });
    // DuraMax 100000 is cut to a Word (LocalDB.pas:283): 100000 & 0xffff = 34464.
    expect(d.stdItems.get('长剑')).toMatchObject({ source: -2, duraMax: 34464, ac: 1, sc2: 10, need: 1, needLevel: 11 });
    expect(d.stdByIndex.get(6)?.name).toBe('木剑');
    expect(d.monGen.map((e) => e.monName)).toEqual(['稻草人', '鸡']);
    // The two file lines plus the potion lines of the low-monster drop boost (dropBoost.ts).
    expect(d.monItems.get('稻草人')?.map((l) => l.name).slice(2)).toEqual(['金创药(小量)', '魔法药(小量)']);
    expect(d.monItems.has('鸡')).toBe(false); // no Monster row
    expect(d.exp.needExps).toEqual([0, 100, 200]);
    // Magic: ids 1..33 only, hero copies (英雄...) skipped (decision 1), plus custom EXTRA_MAGICS (魔法恢复).
    expect([...d.magics.keys()]).toEqual([1, 2, 10001]);
    expect(d.magicByName.get('魔法恢复')?.id).toBe(10001);
    expect(d.magics.get(1)).toEqual({
      id: 1, name: '火球术', effectType: 1, effect: 1, spell: 4, power: 8, maxPower: 8, defSpell: 1, defPower: 2, defMaxPower: 2,
      job: 1, needLevel: [7, 9, 11], maxTrain: [20, 35, 70], delay: 60,
    });
    expect(d.magicByName.get('治愈术')?.id).toBe(2);
    expect(d.magicByName.has('英雄火球术')).toBe(false);
    expect(d.merchants).toEqual([]);
    expect(d.npcs).toEqual([]);
    expect(d.mapInfo.maps.size).toBe(0);
    expect(d.marketScripts.size).toBe(0);
    expect(d.npcScripts.size).toBe(0);
    expect(d.unbind.size).toBe(0);
  });

  it('loads M5 MapInfo, Merchant, Npcs (skipping post-1.76 NPCs), UnbindList and lowercase scripts while skipping .part', () => {
    const m5Dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-m5-data-'));
    try {
      copyFileSync(path.join(dir, 'GEEM2.db'), path.join(m5Dir, 'GEEM2.db'));
      copyFileSync(path.join(dir, 'Exps.ini'), path.join(m5Dir, 'Exps.ini'));
      mkdirSync(path.join(m5Dir, 'Envir', 'Market_Def', 'Sub'), { recursive: true });
      mkdirSync(path.join(m5Dir, 'Envir', 'Npc_def'), { recursive: true });
      writeFileSync(path.join(m5Dir, 'Envir', 'mongen.txt'), '');
      writeFileSync(path.join(m5Dir, 'Envir', 'MapInfo.txt'), '[0 比奇省 0]\n0 307,627 -> 0140 2,10\n');
      writeFileSync(
        path.join(m5Dir, 'Envir', 'Merchant.txt'),
        '4Tdu 0 291 610 边界村小店老板 0 1 0\n英雄使者 0 342 258 英雄使者 0 31 0\n垃圾收购员 0 342 268 垃圾收购员 0 3 0\n',
      );
      writeFileSync(
        path.join(m5Dir, 'Envir', 'Npcs.txt'),
        '传送员 0 0 287 614 0 15\n国王 1 0122 29 32 0 8\n沙巴克城堡官员 2 0150 7 16 0 8\n雇佣商人 0 0 318 267 0 8\n回收商人 0 0 304 254 0 8\n拍卖师 0 0 297 255 0 2\n宝玉专家 0 0 344 270 0 10\n公告板 0 0 335 251 0 49\n',
      );
      writeFileSync(path.join(m5Dir, 'Envir', 'UnbindList.txt'), '102 金创药(小量)\n');
      writeFileSync(path.join(m5Dir, 'Envir', 'MiniMap.txt'), '0 101\n3 106\n');
      writeFileSync(path.join(m5Dir, 'Envir', 'Market_Def', '4Tdu-0.txt'), '[@main]\nhi\n');
      writeFileSync(path.join(m5Dir, 'Envir', 'Market_Def', '4Tdu-0.txt.part'), 'partial');
      writeFileSync(path.join(m5Dir, 'Envir', 'Market_Def', 'Sub', 'Shop-6.TXT'), '[@main]\nsub\n');
      writeFileSync(path.join(m5Dir, 'Envir', 'Npc_def', '传送员-0.txt'), '[@main]\ntp\n');

      const d = loadGameData(m5Dir);
      expect(d.mapInfo.maps.has('0')).toBe(true);
      expect(d.mapInfo.gates.get(gateKey('0', 307, 627))?.dstMap).toBe('0140');
      expect(d.merchants.map((m) => m.name)).toEqual(['边界村小店老板']);
      expect(d.npcs.map((n) => [n.name, n.type])).toEqual([['传送员', 0], ['国王', 1], ['沙巴克城堡官员', 2]]);
      expect(d.unbind.get(102)).toBe('金创药(小量)');
      expect(d.miniMaps.get('3')).toBe(106);
      expect(d.marketScripts.get('4tdu-0')).toBe('[@main]\nhi\n');
      expect(d.marketScripts.get('sub/shop-6')).toBe('[@main]\nsub\n');
      expect(d.marketScripts.has('4tdu-0.txt')).toBe(false);
      expect(d.npcScripts.get('传送员-0')).toBe('[@main]\ntp\n');
    } finally {
      rmSync(m5Dir, { recursive: true, force: true });
    }
  });

  it('fails with a hint when GEEM2.db is missing', () => {
    expect(() => loadGameData(path.join(dir, 'nope'))).toThrow('assets:fetch');
  });
});
