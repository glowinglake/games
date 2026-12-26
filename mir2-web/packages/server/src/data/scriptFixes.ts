// Not Delphi data: links in GeeM2 NPC scripts that point at a label with a typo. The section they mean is in the
// same script, so the link is changed to it when the script loads (the files on disk stay as they are). Links whose
// target is in no script stay dead (merchant.ts / scriptRunner.ts answer them with MSG_LINK_NOT_OPEN).
import type { MapInfoData, MerchantEntry } from '@mir2/shared/game/mapInfo';
import { parseMonItems, type MonGenEntry, type MonItem } from '@mir2/shared/game/spawns';
import type { MonsterDef } from './gameData';

/** script key (`<script>-<map>`, lower case, as in GameData.marketScripts) -> [link target, fixed target][]. */
export const SCRIPT_LINK_FIXES: ReadonlyMap<string, readonly (readonly [string, string])[]> = new Map([
  // 助手阿姸 / 助理小敏: "返回" from the help pages; the script has [@Main] only.
  ['9helper-0', [['@Main1', '@main']]],
  // 书店老板: 大火球 is [@help22] (the other 法师 line of the same script links it so).
  ['5ibo-5', [['@help23', '@help22']]],
  // 海边老兵: "去" means [@jump] (圣域, which is closed: the player gets 这个地方还未开放).
  ['9bisender-0', [['@j', '@jump']]],
]);

/** Rewrites `<caption/@from>` links (any case) of the scripts in SCRIPT_LINK_FIXES. */
export function applyScriptLinkFixes(scripts: Map<string, string>): void {
  for (const [key, fixes] of SCRIPT_LINK_FIXES) {
    const text = scripts.get(key);
    if (text === undefined) continue;
    let out = text;
    for (const [from, to] of fixes) {
      const esc = from.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      out = out.replace(new RegExp(`/${esc}>`, 'gi'), `/${to}>`);
    }
    scripts.set(key, out);
  }
}

/** The city 传送员 scripts (Npcs.txt: 比奇 0, 毒蛇山谷 2, 盟重 3, 封魔谷 4, 白日门 11; `${name}-${map}`, lower case). */
export const CITY_TELEPORTERS = ['传送员-0', '传送员-2', '传送员-3', '传送员-4', '传送员-11'];

/**
 * Not Delphi data (the user asked for it): the city 传送员 also go to 苍月岛 and 魔龙城, at the same 2000 gold.
 * Arrivals: 苍月岛 where 海边老人 lands (5 110,360), 魔龙城 where 远古比奇传送石 lands (6 76,249). Each link is added
 * after the last place of [@main-1], and its section at the end of the script.
 */
export const EXTRA_TELEPORTS: readonly { label: string; caption: string; map: string; x: number; y: number }[] = [
  { label: '@苍月岛', caption: '苍月岛(2000元)', map: '5', x: 110, y: 360 },
  { label: '@魔龙城', caption: '魔龙城(2000元)', map: '6', x: 76, y: 249 },
];

export function addCityTeleports(scripts: Map<string, string>): void {
  for (const key of CITY_TELEPORTERS) {
    const text = scripts.get(key);
    if (text === undefined) continue;
    const menu = text.indexOf('[@main-1]');
    const exit = menu < 0 ? -1 : text.indexOf('<离开/@exit>', menu);
    if (exit < 0 || EXTRA_TELEPORTS.some((t) => text.includes(`/${t.label}>`))) continue;
    const links = EXTRA_TELEPORTS.map((t) => `<${t.caption}/${t.label}>\\\n`).join('');
    const sections = EXTRA_TELEPORTS.map((t) => [
      '', `[${t.label}]`, '#IF', 'checkgold 2000', '#ACT', 'take 金币 2000', `mapmove ${t.map} ${t.x} ${t.y}`, '#ELSESAY', '金钱不足!',
      '<确定/@exit>',
    ].join('\n')).join('\n');
    scripts.set(key, `${text.slice(0, exit)}${links}${text.slice(exit)}\n${sections}\n`);
  }
}

/**
 * Not Delphi data (market 寄售, user request 2026-12-05): every warehouse keeper (script `6?wh`, or a 仓库 script) gets a
 * `<寄售/@market>物品` link before its exit link, and the [@market] menu. Its `@mk_*` links are built-in labels
 * (merchant.ts -> world.ts marketSelect): `@mk_0`..`@mk_6` list a group, `@mk_7` the player's own listings, `@mk_sell`
 * the sell box.
 */
export const MARKET_SECTION = [
  '[@market]',
  '寄售行：把用不上的装备标价寄售，别人买下后，\\',
  '金币直接存入你的角色，不收任何费用。\\ \\',
  '<全部/@mk_0>  <武器/@mk_1>  <衣服/@mk_2>  <头盔/@mk_3>\\',
  '<项链/@mk_4>  <戒指/@mk_5>  <手镯/@mk_6>\\ \\',
  '<寄售物品/@mk_sell>  <我的寄售/@mk_7>\\',
  '<返回/@main>',
].join('\n');

export function isWarehouseScript(key: string): boolean {
  return /^6[a-z]wh-/i.test(key) || /仓库-/.test(key);
}

export function addMarketLinks(scripts: Map<string, string>): void {
  for (const [key, text] of scripts) {
    if (!isWarehouseScript(key) || /\[@market\]/i.test(text)) continue;
    const main = text.search(/\[@main\]/i);
    const exit = main < 0 ? -1 : text.indexOf('/@exit>', main);
    const open = exit < 0 ? -1 : text.lastIndexOf('<', exit);
    if (open < 0) continue;
    scripts.set(key, `${text.slice(0, open)}<寄售/@market>物品\\\n${text.slice(open)}\n\n${MARKET_SECTION}\n`);
  }
}

/** Not Delphi data: vendor in dead-end 尸王殿 (Q004, zero exit gates) selling 地牢逃脱卷 so players and bots can leave. */
export const Q004_VENDOR: MerchantEntry = {
  script: 'Q004vendor', map: 'Q004', x: 14, y: 8, name: '尸王殿小贩', flag: 0, appr: 3, isCastle: false,
};

export const Q004_VENDOR_SCRIPT = [
  '+3',
  '(@buy @sell)',
  '%100',
  '[@main]',
  '尸王殿没有出口，没带卷轴可出不去哦。\\',
  '需要买点地牢逃脱卷吗？\\ \\',
  '<购买物品/@buy>\\',
  '<出售物品/@sell>\\',
  '<离开/@exit>',
  '',
  '[goods]',
  '地牢逃脱卷 200 1',
  '地牢逃脱卷包 50 1',
  '',
].join('\n');

/** Adds escape-scroll vendors to dead-end dungeon maps (currently Q004 尸王殿) when those maps are loaded. */
export function addDeadEndVendors(
  parts: { mapInfo: MapInfoData; merchants: MerchantEntry[]; marketScripts: Map<string, string> },
): void {
  if (!parts.mapInfo.maps.has(Q004_VENDOR.map)) return;
  if (parts.merchants.some((m) => m.map === Q004_VENDOR.map && m.script === Q004_VENDOR.script)) return;
  parts.merchants.push(Q004_VENDOR);
  parts.marketScripts.set(`${Q004_VENDOR.script}-${Q004_VENDOR.map}`.toLowerCase(), Q004_VENDOR_SCRIPT);
}

/** Canonical Mir 2 1.60/1.76 wild spawns on R001 桃源之门 (GeeM2 MonGen.txt left R001 empty). */
export const TAOYUAN_SPAWNS: readonly MonGenEntry[] = [
  { line: 0, map: 'R001', x: 90, y: 95, monName: '神兽2', range: 85, count: 40, zenMs: 10 * 60_000, missionRate: 0 },
  { line: 0, map: 'R001', x: 90, y: 95, monName: '变异骷髅0', range: 85, count: 30, zenMs: 10 * 60_000, missionRate: 0 },
  { line: 0, map: 'R001', x: 90, y: 95, monName: '神兽0', range: 85, count: 8, zenMs: 20 * 60_000, missionRate: 0 },
];

const TAOYUAN_DROPS: ReadonlyMap<string, string> = new Map([
  // 2400-HP treasure Shinsu (神兽0): famous in original Mir 2 for big gold explosions + high-tier gear/books.
  ['神兽0', [
    '1/1 金币 5000', '1/1 金币 5000', '1/2 金币 5000', '1/2 金币 5000',
    '1/1 强效金创药', '1/1 强效魔法药', '1/2 强效太阳水', '1/2 强效太阳水',
    '1/8 战神盔甲(男)', '1/8 战神盔甲(女)', '1/8 恶魔长袍(男)', '1/8 恶魔长袍(女)', '1/8 幽灵战衣(男)', '1/8 幽灵战衣(女)',
    '1/15 炼狱', '1/15 魔杖', '1/15 银蛇', '1/25 井中月',
    '1/15 祝福油', '1/25 召唤神兽', '1/25 冰咆哮', '1/25 烈火剑法',
  ].join('\n')],
  ['神兽2', [
    '1/2 金币 2000', '1/4 强效金创药', '1/4 强效魔法药', '1/6 太阳水',
    '1/35 炼狱', '1/35 魔杖', '1/35 银蛇', '1/40 祝福油',
  ].join('\n')],
  ['变异骷髅0', [
    '1/2 金币 2000', '1/4 强效金创药', '1/4 强效魔法药', '1/6 太阳水',
    '1/30 炼狱', '1/30 魔杖', '1/30 银蛇', '1/40 祝福油',
  ].join('\n')],
]);

/** Populates R001 桃源之门 with canonical wild 神兽/变异骷髅0 spawns and drop tables when R001 is empty. */
export function addTaoyuanSpawns(
  parts: { mapInfo: MapInfoData; monGen: MonGenEntry[]; monItems: Map<string, MonItem[]>; monsters: ReadonlyMap<string, unknown> },
): void {
  if (!parts.mapInfo.maps.has('R001')) return;
  if (!parts.monGen.some((g) => g.map === 'R001')) {
    for (const s of TAOYUAN_SPAWNS) {
      if (parts.monsters.has(s.monName)) parts.monGen.push({ ...s });
    }
  }
  for (const [monName, raw] of TAOYUAN_DROPS) {
    if (!parts.monsters.has(monName)) continue;
    if ((parts.monItems.get(monName)?.length ?? 0) === 0) {
      parts.monItems.set(monName, parseMonItems(raw));
    }
  }
}

/**
 * Remaps the 7 mon15 Appr slots (142..148) whose sprite frames are empty in both Shanda and Korean clients onto real,
 * packed skeleton/zombie/boss sprites so 尸魔洞 (D2051-D2053), 骨魔洞 (D2061-D2067), and 黄泉教主 render cleanly.
 */
const MISSING_MON15_ART: Readonly<Record<number, { appr: number; raceImg: number }>> = {
  142: { appr: 40, raceImg: 40 },  // 恶灵僵尸 -> 僵尸1 (mon5)
  143: { appr: 152, raceImg: 19 }, // 恶灵尸王 -> 尸王 (mon16)
  144: { appr: 23, raceImg: 14 },  // 骷髅锤兵 -> 骷髅战将 (mon3)
  145: { appr: 22, raceImg: 14 },  // 骷髅长枪兵 -> 骷髅战士 (mon3)
  146: { appr: 37, raceImg: 23 },  // 骷髅刀斧手 -> 变异骷髅 (mon4)
  147: { appr: 21, raceImg: 15 },  // 骷髅弓箭手 -> 掷斧骷髅 (mon3)
  148: { appr: 150, raceImg: 14 }, // 黄泉教主 -> 骷髅精灵 (mon16)
};

/** Canonical Mir 2 1.76 bosses missing from GeeM2's Monster table (reusing verified packed client sprites). */
const MISSING_CLASSIC_MONSTERS: readonly MonsterDef[] = [
  {
    name: '双头金刚', race: 81, raceImg: 19, appr: 115, level: 55, undead: true, coolEye: 1,
    exp: 10000, hp: 5000, mp: 0, ac: 20, mac: 20, dc: 40, dcMax: 75, speed: 24, hit: 28,
    walkSpeed: 700, walkStep: 1, walkWait: 0, attackSpeed: 1100,
  },
  {
    name: '双头血魔', race: 96, raceImg: 42, appr: 116, level: 55, undead: true, coolEye: 1,
    exp: 10000, hp: 5000, mp: 0, ac: 22, mac: 18, dc: 45, dcMax: 85, speed: 26, hit: 30,
    walkSpeed: 650, walkStep: 1, walkWait: 0, attackSpeed: 1000,
  },
  {
    name: '千年树妖', race: 107, raceImg: 33, appr: 140, level: 55, undead: false, coolEye: 1,
    exp: 8000, hp: 5000, mp: 0, ac: 18, mac: 25, dc: 35, dcMax: 70, speed: 20, hit: 28,
    walkSpeed: 2000, walkStep: 1, walkWait: 0, attackSpeed: 1200,
  },
  {
    name: '半兽统领', race: 81, raceImg: 19, appr: 102, level: 45, undead: false, coolEye: 1,
    exp: 2500, hp: 900, mp: 0, ac: 12, mac: 10, dc: 25, dcMax: 45, speed: 22, hit: 24,
    walkSpeed: 750, walkStep: 1, walkWait: 0, attackSpeed: 1200,
  },
];

/** Canonical Mir 2 1.76 boss and wizard-pet spawns omitted from GeeM2's MonGen.txt. */
export const CLASSIC_EXTRA_SPAWNS: readonly MonGenEntry[] = [
  { line: 0, map: 'D717', x: 75, y: 32, monName: '石墓尸王', range: 6, count: 1, zenMs: 30 * 60_000, missionRate: 0 },
  { line: 0, map: '1002', x: 12, y: 12, monName: '虎卫', range: 4, count: 1, zenMs: 60 * 60_000, missionRate: 0 },
  { line: 0, map: '12', x: 180, y: 180, monName: '鹰卫', range: 120, count: 2, zenMs: 60 * 60_000, missionRate: 0 },
  { line: 0, map: 'D10061', x: 20, y: 20, monName: '双头金刚', range: 10, count: 1, zenMs: 60 * 60_000, missionRate: 0 },
  { line: 0, map: 'D10061', x: 20, y: 20, monName: '双头血魔', range: 10, count: 1, zenMs: 60 * 60_000, missionRate: 0 },
  { line: 0, map: 'H009', x: 156, y: 106, monName: '双头金刚', range: 15, count: 1, zenMs: 60 * 60_000, missionRate: 0 },
  { line: 0, map: 'H009', x: 156, y: 106, monName: '双头血魔', range: 15, count: 1, zenMs: 60 * 60_000, missionRate: 0 },
  { line: 0, map: '4', x: 130, y: 395, monName: '千年树妖', range: 8, count: 1, zenMs: 60 * 60_000, missionRate: 0 },
  { line: 0, map: '11', x: 250, y: 250, monName: '半兽统领', range: 120, count: 2, zenMs: 30 * 60_000, missionRate: 0 },
];

/**
 * Patches Monster DB and MonGen for canonical Mir 2 completeness:
 * - Remaps empty mon15 skeleton/zombie sprites (appr 142..148) onto packed client art.
 * - Restores 红野猪3 / 黑野猪3 (140 missing D713/D714 spawns) and missing 1.76 bosses (双头金刚, 双头血魔, 千年树妖, 半兽统领).
 * - Adds missing classic spawns (石墓尸王 on D717, 虎卫 on 1002, 鹰卫 on 12, twin bosses on D10061/H009, 千年树妖 on 4, 半兽统领 on 11).
 */
export function applyClassicMonsterPatches(parts: {
  monsters: MonsterDef[];
  monGen: MonGenEntry[];
  mapInfo: MapInfoData;
}): void {
  const byName = new Map(parts.monsters.map((m) => [m.name, m]));
  for (const m of parts.monsters) {
    const remap = MISSING_MON15_ART[m.appr];
    if (remap) {
      m.appr = remap.appr;
      m.raceImg = remap.raceImg;
    }
  }
  const addDef = (def: MonsterDef): void => {
    if (byName.has(def.name)) return;
    parts.monsters.push(def);
    byName.set(def.name, def);
  };
  const huwei = byName.get('虎卫');
  if (huwei && huwei.race === 100) huwei.race = 81; // race 100 is Taoist summon; wild 虎卫 uses standard melee race 81
  const redBoar = byName.get('红野猪0') ?? byName.get('红野猪');
  if (redBoar) addDef({ ...redBoar, name: '红野猪3', level: 40, hp: 500, exp: Math.max(redBoar.exp, 800) });
  const blackBoar = byName.get('黑野猪0') ?? byName.get('黑野猪');
  if (blackBoar) addDef({ ...blackBoar, name: '黑野猪3', level: 40, hp: 500, exp: Math.max(blackBoar.exp, 900) });
  for (const def of MISSING_CLASSIC_MONSTERS) addDef({ ...def });

  for (const s of CLASSIC_EXTRA_SPAWNS) {
    if (!parts.mapInfo.maps.has(s.map) || !byName.has(s.monName)) continue;
    if (parts.monGen.some((g) => g.map === s.map && g.monName === s.monName)) continue;
    parts.monGen.push({ ...s });
  }
}

const BASE_CLASSIC_DROPS: ReadonlyMap<string, string> = new Map([
  ['石墓尸王', [
    '1/1 金币 5000', '1/1 金币 5000', '1/1 强效金创药', '1/1 强效魔法药', '1/2 强效太阳水',
    '1/8 战神盔甲(男)', '1/8 战神盔甲(女)', '1/8 恶魔长袍(男)', '1/8 恶魔长袍(女)', '1/8 幽灵战衣(男)', '1/8 幽灵战衣(女)',
    '1/10 井中月', '1/12 裁决之杖', '1/12 骨玉权杖', '1/12 龙纹剑',
    '1/10 祝福油', '1/12 召唤神兽', '1/12 冰咆哮', '1/12 烈火剑法', '1/12 魔法盾', '1/12 半月弯刀',
  ].join('\n')],
  ['双头金刚', [
    '1/1 金币 8000', '1/1 金币 8000', '1/1 强效太阳水', '1/1 强效太阳水',
    '1/6 鬼面铠甲(男)', '1/6 鬼面铠甲(女)', '1/6 火龙魔衣(男)', '1/6 火龙魔衣(女)', '1/6 玄天宝衣(男)', '1/6 玄天宝衣(女)',
    '1/8 裁决之杖', '1/8 骨玉权杖', '1/8 龙纹剑', '1/8 祝福油',
    '1/12 召唤神兽', '1/12 冰咆哮', '1/12 烈火剑法',
  ].join('\n')],
  ['双头血魔', [
    '1/1 金币 8000', '1/1 金币 8000', '1/1 强效太阳水', '1/1 强效太阳水',
    '1/6 鬼面铠甲(男)', '1/6 鬼面铠甲(女)', '1/6 火龙魔衣(男)', '1/6 火龙魔衣(女)', '1/6 玄天宝衣(男)', '1/6 玄天宝衣(女)',
    '1/8 裁决之杖', '1/8 骨玉权杖', '1/8 龙纹剑', '1/8 祝福油',
    '1/12 召唤神兽', '1/12 冰咆哮', '1/12 烈火剑法',
  ].join('\n')],
  ['千年树妖', [
    '1/1 金币 6000', '1/1 金币 6000', '1/1 强效太阳水', '1/2 强效太阳水',
    '1/10 裁决之杖', '1/10 骨玉权杖', '1/10 龙纹剑', '1/8 祝福油',
    '1/10 战神盔甲(男)', '1/10 恶魔长袍(男)', '1/10 幽灵战衣(男)',
  ].join('\n')],
  ['半兽统领', [
    '1/1 金币 3000', '1/2 强效金创药', '1/2 强效魔法药', '1/3 太阳水',
    '1/15 炼狱', '1/15 魔杖', '1/15 银蛇', '1/12 祝福油',
  ].join('\n')],
  ['魔龙石碑', [
    '1/1 金币 4000', '1/2 强效金创药', '1/2 强效魔法药', '1/3 强效太阳水',
    '1/20 裁决之杖', '1/20 骨玉权杖', '1/20 龙纹剑', '1/15 祝福油',
  ].join('\n')],
  ['祖玛击雷将', [
    '1/1 金币 5000', '1/1 强效太阳水', '1/12 裁决之杖', '1/12 骨玉权杖', '1/12 龙纹剑', '1/10 祝福油',
  ].join('\n')],
  ['幻影寒虎', [
    '1/1 金币 4000', '1/2 强效太阳水', '1/15 井中月', '1/15 炼狱', '1/15 魔杖', '1/15 银蛇', '1/12 祝福油',
  ].join('\n')],
  ['神石毒魔蛛', [
    '1/1 金币 5000', '1/1 强效太阳水', '1/12 裁决之杖', '1/12 骨玉权杖', '1/12 龙纹剑', '1/10 祝福油',
  ].join('\n')],
]);

const ICONIC_BOSS_EXTRAS: readonly { bosses: readonly string[]; drops: string }[] = [
  {
    bosses: ['牛魔王', '黄泉教主'],
    drops: [
      '1/15 怒斩', '1/15 龙牙', '1/15 逍遥扇', '1/18 龙纹剑', '1/25 嗜魂法杖', '1/30 屠龙',
      '1/12 鬼面铠甲(男)', '1/12 鬼面铠甲(女)', '1/12 火龙魔衣(男)', '1/12 火龙魔衣(女)', '1/12 玄天宝衣(男)', '1/12 玄天宝衣(女)',
      '1/40 麻痹戒指', '1/40 复活戒指', '1/40 护身戒指',
    ].join('\n'),
  },
  {
    bosses: ['赤月恶魔', '双头金刚', '双头血魔'],
    drops: [
      '1/20 怒斩', '1/20 龙牙', '1/20 逍遥扇', '1/18 龙纹剑', '1/25 嗜魂法杖', '1/25 屠龙',
      '1/12 鬼面铠甲(男)', '1/12 鬼面铠甲(女)', '1/12 火龙魔衣(男)', '1/12 火龙魔衣(女)', '1/12 玄天宝衣(男)', '1/12 玄天宝衣(女)',
      '1/35 麻痹戒指', '1/35 复活戒指', '1/35 护身戒指', '1/40 传送戒指',
    ].join('\n'),
  },
  {
    bosses: ['祖玛教主', '虹魔教主', '触龙神', '沃玛教主', '石墓尸王', '千年树妖'],
    drops: [
      '1/18 龙纹剑', '1/20 命运之刃', '1/20 赤血魔剑', '1/30 嗜魂法杖', '1/35 屠龙',
      '1/45 麻痹戒指', '1/45 复活戒指', '1/45 护身戒指', '1/45 传送戒指', '1/30 记忆戒指',
    ].join('\n'),
  },
  {
    bosses: ['魔龙教主'],
    drops: [
      '1/12 怒斩', '1/12 龙牙', '1/12 逍遥扇', '1/15 嗜魂法杖', '1/15 屠龙',
      '1/25 独孤九剑', '1/25 映邪天神', '1/25 太极慧剑',
      '1/30 麻痹戒指', '1/30 复活戒指', '1/30 护身戒指', '1/30 传送戒指',
    ].join('\n'),
  },
];

/**
 * Wires canonical Mir 2 endgame weapons, Lv 40 armors, and special rings onto bosses (currently 0 droppers in GeeM2)
 * and seeds drop tables for patched/newly-spawned monsters. Idempotent.
 */
export function addClassicBossDrops(parts: {
  monItems: Map<string, MonItem[]>;
  monsters: ReadonlyMap<string, unknown>;
  stdItems: ReadonlySet<string>;
}): void {
  const append = (monName: string, raw: string): void => {
    if (!parts.monsters.has(monName)) return;
    const list = parts.monItems.get(monName) ?? [];
    const have = new Set(list.map((d) => d.name));
    for (const d of parseMonItems(raw)) {
      if (d.name !== '金币' && !parts.stdItems.has(d.name)) continue;
      if (d.name !== '金币' && have.has(d.name)) continue;
      list.push(d);
      have.add(d.name);
    }
    if (list.length > 0) parts.monItems.set(monName, list);
  };
  for (const [alias, src] of [['红野猪3', '红野猪0'], ['黑野猪3', '黑野猪0']] as const) {
    if (parts.monsters.has(alias) && (parts.monItems.get(alias)?.length ?? 0) === 0) {
      const base = parts.monItems.get(src);
      if (base && base.length > 0) parts.monItems.set(alias, base.map((d) => ({ ...d })));
    }
  }
  for (const [monName, raw] of BASE_CLASSIC_DROPS) {
    if ((parts.monItems.get(monName)?.length ?? 0) === 0) append(monName, raw);
  }
  for (const { bosses, drops } of ICONIC_BOSS_EXTRAS) {
    for (const boss of bosses) append(boss, drops);
  }
}

/** All 7 town bookshop script keys (`${script}-${map}`, lower case). */
export const ALL_BOOKSHOPS = [
  '5bbo-0104',
  '5bichon_bookstore1-0',
  '5tbo-0132',
  '5mbo-0161',
  '5nbo-1004',
  '5dbo-b343',
  '5ibo-5',
] as const;

/** Mid/high-level town bookshops that also stock the Lv 35 ultimate skill books (盟重, 白日门, 封魔, 苍月). */
export const HIGH_BOOKSHOPS: ReadonlySet<string> = new Set([
  '5mbo-0161',
  '5nbo-1004',
  '5dbo-b343',
  '5ibo-5',
]);

/** Lv 15-32 skill books added to all town bookshops (100 stock, 1 min refill). */
export const MID_SKILL_BOOKS: readonly string[] = [
  '攻杀剑术', '刺杀剑术', '半月弯刀', '野蛮冲撞',
  '诱惑之光', '地狱火', '瞬息移动', '爆裂火焰', '火墙', '疾光电影', '地狱雷光', '魔法盾', '圣言术',
  '召唤骷髅', '隐身术', '集体隐身术', '幽灵盾', '心灵启示', '神圣战甲术', '困魔咒', '群体治愈术',
];

/** Lv 35 ultimate skill books added to 盟重, 封魔, 苍月, and 白日门 bookshops. */
export const HIGH_SKILL_BOOKS: readonly string[] = ['烈火剑法', '冰咆哮', '召唤神兽'];

/** Appends mid-tier (Lv 15-32) skill books to all town bookshops and Lv 35 books to 盟重/封魔/苍月/白日门. */
export function addBookshopBooks(marketScripts: Map<string, string>): void {
  for (const key of ALL_BOOKSHOPS) {
    const raw = marketScripts.get(key);
    if (raw === undefined) continue;
    const goodsIdx = raw.toLowerCase().indexOf('[goods]');
    if (goodsIdx < 0) continue;
    const existing = raw.slice(goodsIdx);
    const list = HIGH_BOOKSHOPS.has(key) ? [...MID_SKILL_BOOKS, ...HIGH_SKILL_BOOKS] : MID_SKILL_BOOKS;
    const extra = list
      .filter((name) => !new RegExp(`^\\s*${name}(?:\\s|$)`, 'm').test(existing))
      .map((name) => `${name} 100 1`);
    if (extra.length === 0) continue;
    const sep = raw.endsWith('\n') ? '' : '\n';
    marketScripts.set(key, `${raw}${sep}${extra.join('\n')}\n`);
  }
}
