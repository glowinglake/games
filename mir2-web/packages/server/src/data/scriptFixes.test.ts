import { describe, expect, it } from 'vitest';
import { parseMapInfo, type MerchantEntry } from '@mir2/shared/game/mapInfo';
import { parseNpcScript } from '@mir2/shared/game/npcScript';
import {
  addBookshopBooks, addCityTeleports, addClassicBossDrops, addDeadEndVendors, addTaoyuanSpawns,
  applyClassicMonsterPatches, applyScriptLinkFixes, Q004_VENDOR,
} from './scriptFixes';

describe('applyScriptLinkFixes', () => {
  it('changes only the listed link targets of the listed scripts, in any case', () => {
    const scripts = new Map([
      ['9helper-0', '<返回/@Main1>\\<返回/@main1>\\<继续/@Move2>'],
      ['9bisender-0', '<去/@j>\\<跳/@jump>'],
      ['other-0', '<返回/@Main1>'],
    ]);
    applyScriptLinkFixes(scripts);
    expect(scripts.get('9helper-0')).toBe('<返回/@main>\\<返回/@main>\\<继续/@Move2>');
    expect(scripts.get('9bisender-0')).toBe('<去/@jump>\\<跳/@jump>');
    expect(scripts.get('other-0')).toBe('<返回/@Main1>');
  });
});

describe('addCityTeleports', () => {
  it('adds 苍月岛 and 魔龙城 to the [@main-1] list of the city 传送员, once, with their sections', () => {
    const base = '[@main]\n<离开/@exit>\\\n[@main-1]\n去哪?\\\n<封魔谷(2000元)/@封魔谷>\\\n<离开/@exit>\\\n\n[@封魔谷]\nmapmove 4 1 1\n';
    const scripts = new Map([['传送员-3', base], ['传送员-9', base]]);
    addCityTeleports(scripts);
    addCityTeleports(scripts);
    const s = scripts.get('传送员-3')!;
    expect(s).toContain('<封魔谷(2000元)/@封魔谷>\\\n<苍月岛(2000元)/@苍月岛>\\\n<魔龙城(2000元)/@魔龙城>\\\n<离开/@exit>');
    expect(s.split('<苍月岛(2000元)/@苍月岛>').length).toBe(2);
    const p = parseNpcScript(s, false);
    const acts = (l: string) => p.byLabel.get(l)!.procedures[0].actions.map((a) => a.raw.trim());
    expect(acts('@苍月岛')).toEqual(['take 金币 2000', 'mapmove 5 110 360']);
    expect(acts('@魔龙城')).toEqual(['take 金币 2000', 'mapmove 6 76 249']);
    expect(scripts.get('传送员-9')).toBe(base);
  });
});

describe('addDeadEndVendors', () => {
  it('adds 尸王殿小贩 selling 地牢逃脱卷 to Q004 once', () => {
    const mapInfo = parseMapInfo('[Q004 尸王殿 0]\n');
    const merchants: MerchantEntry[] = [];
    const marketScripts = new Map<string, string>();
    addDeadEndVendors({ mapInfo, merchants, marketScripts });
    addDeadEndVendors({ mapInfo, merchants, marketScripts });
    expect(merchants).toHaveLength(1);
    expect(merchants[0]).toEqual(Q004_VENDOR);
    const parsed = parseNpcScript(marketScripts.get('q004vendor-q004')!, true);
    expect(parsed.perms.buy).toBe(true);
    expect(parsed.goods.some((g) => g.itemName === '地牢逃脱卷')).toBe(true);
  });
});

describe('addBookshopBooks', () => {
  it('adds Lv 15-32 books to all bookshops and Lv 35 ultimate books only to 盟重/白日门/封魔/苍月, idempotently', () => {
    const base = '+4\n(@buy)\n[@main]\n<买/@buy>\n[goods]\n火球术 20 1\n';
    const scripts = new Map<string, string>([
      ['5bichon_bookstore1-0', base],
      ['5mbo-0161', base],
      ['5ibo-5', base],
      ['other-0', base],
    ]);
    addBookshopBooks(scripts);
    addBookshopBooks(scripts);
    const biqi = parseNpcScript(scripts.get('5bichon_bookstore1-0')!, true).goods.map((g) => g.itemName);
    const mz = parseNpcScript(scripts.get('5mbo-0161')!, true).goods.map((g) => g.itemName);
    const cy = parseNpcScript(scripts.get('5ibo-5')!, true).goods.map((g) => g.itemName);
    expect(biqi).toContain('召唤骷髅');
    expect(biqi).toContain('魔法盾');
    expect(biqi).toContain('半月弯刀');
    expect(biqi).not.toContain('召唤神兽');
    expect(biqi).not.toContain('冰咆哮');
    expect(biqi).not.toContain('烈火剑法');
    expect(mz).toContain('召唤神兽');
    expect(mz).toContain('冰咆哮');
    expect(mz).toContain('烈火剑法');
    expect(cy).toContain('召唤神兽');
    // Idempotent: no duplicate entries
    expect(new Set(mz).size).toBe(mz.length);
    expect(scripts.get('other-0')).toBe(base);
  });
});

describe('addTaoyuanSpawns', () => {
  it('adds canonical wild 神兽2, 变异骷髅0, and 神兽0 spawns and drops on R001 idempotently', () => {
    const mapInfo = parseMapInfo('[R001 桃源之门 0]\n');
    const monGen: any[] = [];
    const monItems = new Map();
    const monsters = new Map([['神兽2', {}], ['变异骷髅0', {}], ['神兽0', {}]]);
    addTaoyuanSpawns({ mapInfo, monGen, monItems, monsters });
    addTaoyuanSpawns({ mapInfo, monGen, monItems, monsters });
    expect(monGen.map((g) => `${g.map}:${g.monName}:${g.count}`)).toEqual([
      'R001:神兽2:40', 'R001:变异骷髅0:30', 'R001:神兽0:8',
    ]);
    expect(monItems.get('神兽0')?.length).toBeGreaterThan(5);
    expect(monItems.get('神兽2')?.length).toBeGreaterThan(3);
    expect(monItems.get('变异骷髅0')?.length).toBeGreaterThan(3);
  });
});

describe('applyClassicMonsterPatches & addClassicBossDrops', () => {
  it('remaps empty mon15 skeleton apprs, restores 红野猪3/黑野猪3 and missing bosses, and adds iconic boss drops idempotently', () => {
    const mk = (name: string, appr: number, raceImg: number) => ({
      name, race: 81, raceImg, appr, level: 35, undead: true, coolEye: 0, exp: 500, hp: 500, mp: 0,
      ac: 5, mac: 5, dc: 10, dcMax: 20, speed: 15, hit: 15, walkSpeed: 900, walkStep: 1, walkWait: 0, attackSpeed: 1200,
    });
    const monsters = [mk('黄泉教主', 148, 63), mk('恶灵僵尸', 142, 19), mk('红野猪0', 110, 19), mk('黑野猪0', 111, 19), mk('石墓尸王', 50, 41), mk('牛魔王', 207, 72)];
    const monGen: any[] = [];
    const mapInfo = parseMapInfo('[D717 石墓七层 0]\n[D10061 恶魔祭坛 0]\n[4 封魔谷 0]\n');
    applyClassicMonsterPatches({ monsters, monGen, mapInfo });
    applyClassicMonsterPatches({ monsters, monGen, mapInfo });
    const byName = new Map(monsters.map((m) => [m.name, m]));
    expect(byName.get('黄泉教主')?.appr).toBe(150);
    expect(byName.get('恶灵僵尸')?.appr).toBe(40);
    expect(byName.has('红野猪3')).toBe(true);
    expect(byName.has('黑野猪3')).toBe(true);
    expect(byName.has('双头金刚')).toBe(true);
    expect(byName.has('双头血魔')).toBe(true);
    expect(monGen.map((g) => `${g.map}:${g.monName}`)).toEqual(['D717:石墓尸王', 'D10061:双头金刚', 'D10061:双头血魔', '4:千年树妖']);

    const monItems = new Map();
    const stdItems = new Set(['屠龙', '怒斩', '龙牙', '逍遥扇', '龙纹剑', '嗜魂法杖', '麻痹戒指', '复活戒指', '护身戒指', '祝福油']);
    addClassicBossDrops({ monItems, monsters: byName, stdItems });
    addClassicBossDrops({ monItems, monsters: byName, stdItems });
    const niuDrops = monItems.get('牛魔王')?.map((d: any) => d.name) ?? [];
    expect(niuDrops).toContain('屠龙');
    expect(niuDrops).toContain('怒斩');
    expect(niuDrops).toContain('麻痹戒指');
    expect(new Set(niuDrops).size).toBe(niuDrops.length);
  });
});
