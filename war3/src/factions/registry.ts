import { humanHeroes } from './human/heroes.ts'
import type { Kind } from './shared.ts'
import { UPGRADE_DEFS } from './technology.ts'
import type { Faction, HeroClass, UpgradeId } from './types.ts'
import {
  court,
  halls as undeadHalls,
  lords,
  ritualRadius,
  soulCap,
  tombInfo,
  tombNames,
  tombResearch,
  tombTech,
} from './undead/index.ts'
import { radii as wildRadii, wildHeroes } from './wild/heroes.ts'
import {
  elfHeroes,
  factionNames,
  orcHeroes,
  reserveCap,
  resource as wildResource,
  rivals,
  techLabel,
  wildHalls,
  wildUnits,
  type WildSide,
} from './wild/rosters.ts'

export type Copy = [string, string]
export type EconomyMode = 'carry' | 'channel_mine' | 'channel_grove'
export type ConstructionStyle = 'powerbuild' | 'ritual'

export interface ResourcePool {
  id: 'none' | 'souls' | 'fury' | 'dew'
  label: Copy
  cap: number
  symbol?: string
  tooltip: Copy
}

export interface AbilityCopyOverrides {
  callToArms: { title: Copy; body: Copy }
  backToWork: { title: Copy; body: Copy }
  defendTitle?: Copy
  defendCost?: Copy
  keepUpTier1: Copy
  keepUpTier2: Copy
  repairBody: Copy
  scrollTpBody?: Copy
  buildProgress: Copy
  ritualWaiting?: Copy
  ritualActive?: Copy
}

export interface FactionDescriptor {
  id: Faction
  name: Copy
  shortName: Copy
  menuSubtitle: Copy
  defaultRival: Faction
  heroes: readonly HeroClass[]
  menuHeroNames: readonly Copy[]
  menuHeroTraits: readonly Copy[]
  economyMode: EconomyMode
  constructionStyle: ConstructionStyle
  resource: ResourcePool
  halls: readonly [Copy, Copy, Copy]
  names: Record<Kind, Copy>
  info: Partial<Record<Kind, Copy>>
  techNames: Record<UpgradeId, Copy>
  techDesc: (id: UpgradeId, kindLabel: (k: Kind) => Copy) => Copy
  abilities: AbilityCopyOverrides
  guide: { title: Copy; body: Copy }
  openingNotice: Copy
  tutorialSteps: (kindLabel: (k: Kind) => Copy) => readonly [Copy, Copy, Copy, Copy, Copy]
  overview: {
    subtitle: Copy
    summary: Copy
    traits: Copy[]
    tiers: [Copy, Copy, Copy]
  }
  errorMessages: {
    research: Copy
    supply: Copy
    tech: Copy
    missingAltar: (altarName: Copy) => Copy
  }
  loopMessages: {
    research: Copy
    tier2: (hallName: Copy) => Copy
    tier3: (hallName: Copy) => Copy
    raid: Copy
    heroDead: (altarName: Copy) => Copy
  }
  spellRadius: (spellId: string) => number | undefined
}

export const FACTION_IDS = ['human', 'undead', 'orc', 'nightelf'] as const satisfies readonly Faction[]

const HERO_DEFS_ALL = { ...humanHeroes, ...lords, ...wildHeroes }
const UPGRADE_IDS = Object.keys(UPGRADE_DEFS) as UpgradeId[]

const HUMAN_NAMES: Record<Kind, Copy> = {
  keep: ['王城', 'Town Hall'],
  altar: ['国王祭坛', 'Altar of Kings'],
  barracks: ['兵营', 'Barracks'],
  mill: ['伐木场', 'Lumber Mill'],
  blacksmith: ['铁匠铺', 'Blacksmith'],
  scout_tower: ['侦察塔', 'Scout Tower'],
  tower: ['箭塔', 'Guard Tower'],
  cannon_tower: ['炮塔', 'Cannon Tower'],
  arcane_tower: ['奥术塔', 'Arcane Tower'],
  vault: ['神秘藏宝室', 'Arcane Vault'],
  sanctum: ['神秘圣地', 'Arcane Sanctum'],
  workshop: ['车间', 'Workshop'],
  aviary: ['狮鹫笼', 'Gryphon Aviary'],
  farm: ['农舍', 'Farm'],
  mine: ['金矿', 'Gold Mine'],
  grove: ['林场', 'Timber Grove'],
  worker: ['农民', 'Peasant'],
  militia: ['民兵', 'Militia'],
  guard: ['步兵', 'Footman'],
  archer: ['火枪手', 'Rifleman'],
  knight: ['骑士', 'Knight'],
  priest: ['牧师', 'Priest'],
  sorceress: ['女巫', 'Sorceress'],
  breaker: ['破法者', 'Spell Breaker'],
  copter: ['飞行机器', 'Flying Machine'],
  mortar: ['迫击炮小队', 'Mortar Team'],
  tank: ['蒸汽坦克', 'Siege Engine'],
  ballista: ['弩炮', 'Ballista'],
  gryphon: ['狮鹫骑士', 'Gryphon Rider'],
  dragonhawk: ['龙鹰骑士', 'Dragonhawk Rider'],
  elemental: ['水元素', 'Water Elemental'],
  phoenix: ['凤凰', 'Phoenix'],
  hero: ['曙光骑士', 'Dawn Knight'],
}

const HUMAN_INFO: Partial<Record<Kind, Copy>> = {
  keep: [
    '主基地与黄金/木材交回处，可训练农民并升级为要塞(II)与城堡(III)',
    'Main hall & resource drop-off. Trains Peasants and upgrades to Keep (II) and Castle (III).',
  ],
  farm: ['提供 6 点人口上限', 'Provides +6 food capacity.'],
  altar: ['召唤并复活 4 位人族英雄（首位免费）', 'Summon & revive all 4 Human Heroes (first free).'],
  barracks: [
    '训练步兵、火枪手、骑士(III+铁匠)与弩炮(攻城术)',
    'Trains Footmen, Riflemen, Knights (III + Blacksmith) & Ballistas (Siegecraft).',
  ],
  mill: ['木材交回处，研究强化伐木与石工', 'Lumber drop-off. Researches Lumber Harvesting & Masonry.'],
  blacksmith: ['研究近战/远程武器与重甲/皮甲', 'Researches melee/ranged weapons and plate/leather armor.'],
  scout_tower: ['侦察塔，可升级为箭塔、炮塔或奥术塔', 'Scout post upgrading to Guard, Cannon, or Arcane Tower.'],
  tower: ['对空对地穿刺防御塔', 'Anti-ground & anti-air piercing defense tower.'],
  cannon_tower: ['重型溅射攻城塔（需车间）', 'Heavy splash siege tower (requires Workshop).'],
  arcane_tower: ['削蓝、反隐并克制召唤物', 'Drains mana, reveals invisible foes, and counters summons.'],
  vault: ['购买英雄药水、卷轴与火焰之球', 'Shop for hero potions, scrolls, and Orb of Fire.'],
  sanctum: ['训练牧师、女巫与破法者（需二阶主城）', 'Trains Priests, Sorceresses & Spell Breakers (Tier II).'],
  workshop: [
    '制造飞行机器、迫击炮与蒸汽坦克（需二阶主城+铁匠）',
    'Builds Flying Machines, Mortar Teams & Siege Engines (Tier II + Blacksmith).',
  ],
  aviary: ['训练狮鹫骑士与龙鹰骑士（需三阶主城+伐木场）', 'Trains Gryphon & Dragonhawk Riders (Tier III + Mill).'],
  worker: ['采集资源、建造与维修建筑，可协作加速建造', 'Gathers resources, power-builds, and repairs structures.'],
  militia: ['农民临时武装形态，持续 45 秒', 'Armed Peasant form lasting 45 seconds.'],
  guard: ['前排重甲步兵，可开启防御姿态抵挡穿刺', 'Frontline infantry with Defend against piercing attacks.'],
  archer: ['远程穿刺火枪手，可升级长管火枪', 'Ranged piercing shooter; upgrades with Long Rifles.'],
  knight: ['三阶高速重甲骑兵', 'Tier III heavy cavalry with high speed and armor.'],
  priest: ['支援施法者：治疗、驱散与心灵之火', 'Support caster: Heal, Dispel Magic & Inner Fire.'],
  sorceress: ['控场施法者：减速、隐形术与变形术', 'Control caster: Slow, Invisibility & Polymorph.'],
  breaker: ['魔免反法师，攻击削蓝并可窃取法术', 'Spell-immune anti-caster with Feedback & Spell Steal.'],
  copter: ['高速对空侦察飞行器', 'Fast anti-air scout aircraft.'],
  mortar: ['超远溅射攻城小队，带照明弹', 'Long-range splash siege team with Flare.'],
  tank: ['魔免重甲攻城坦克', 'Heavy spell-immune siege tank.'],
  ballista: ['攻城术解锁的远程拆楼弩炮', 'Siege weapon dealing 4× damage to structures.'],
  gryphon: ['重型魔法攻击飞行骑士', 'Heavy flying attacker with magic damage.'],
  dragonhawk: ['机动空军，拥有迷雾之云与空中锁链', 'Support flyer with Cloud & Aerial Shackles.'],
  elemental: ['大法师召唤的水元素，持续 45 秒', 'Water Elemental summoned by the Archmage (45s).'],
  phoenix: ['血魔法师大招召唤的烈焰凤凰，持续 40 秒', 'Fiery flying Phoenix summoned by the Blood Mage (40s).'],
}

const HUMAN_TECH_NAMES = Object.fromEntries(
  UPGRADE_IDS.map((id) => [id, [UPGRADE_DEFS[id].zh, UPGRADE_DEFS[id].en] as Copy]),
) as Record<UpgradeId, Copy>

const UNDEAD_NAMES = Object.fromEntries(
  (Object.keys(HUMAN_NAMES) as Kind[]).map((k) => [k, tombNames[k] ?? HUMAN_NAMES[k]]),
) as Record<Kind, Copy>

function buildWildNames(side: WildSide): Record<Kind, Copy> {
  const table = wildUnits[side]
  return Object.fromEntries(
    (Object.keys(table) as Kind[]).map((k) => [k, [table[k][1], table[k][2]] as Copy]),
  ) as Record<Kind, Copy>
}

function buildWildTechNames(side: WildSide): Record<UpgradeId, Copy> {
  return Object.fromEntries(UPGRADE_IDS.map((id) => [id, techLabel(side, id)])) as Record<UpgradeId, Copy>
}

function wildInfoCopy(side: WildSide, k: Kind): Copy | undefined {
  const orc = side === 'orc'
  switch (k) {
    case 'worker':
      return orc
        ? ['运回木材获得战意 · B 建造', 'Timber earns Fury · B builds']
        : ['在林场原地采木 · B 建造', 'Channel groves for lumber · B builds']
    case 'keep':
      return orc ? ['训练苦工 · V 战鼓', 'Train Peons · V War Drums'] : ['训练小精灵 · V 月亮井回复', 'Train Wisps · V Replenish']
    case 'altar':
      return ['召唤或复活英雄。首位免费。', 'Summon or revive heroes. First hero free.']
    case 'farm':
      return orc ? ['增加 6 点人口', 'Adds 6 food'] : ['人口 +6 · 收集月露 · V 治疗', '+6 food · Collect Dew · V to heal']
    case 'barracks':
      return orc
        ? ['训练兽人步兵、猎头者、掠夺者与科多兽', 'Trains Grunts, Headhunters, Raiders and Kodo Beasts']
        : ['训练女猎手、弓箭手、熊德与投刃车', 'Trains Huntresses, Archers, Claw Druids and Glaive Throwers']
    case 'mill':
      return orc ? ['木材交付与升级', 'Drop off timber and research upgrades'] : ['采木与建筑强化', 'Lumber and building upgrades']
    case 'blacksmith':
      return ['强化武器与护甲', 'Research weapons and armor']
    case 'vault':
      return ['为英雄购买物品', 'Purchase hero items']
    case 'sanctum':
      return ['训练施法者与反魔法部队 · 需要二阶', 'Casters and anti-magic troops · Tier 2']
    case 'workshop':
      return ['侦察与攻城 · 需要二阶和锻造建筑', 'Scouts and siege · Tier 2 and forge']
    case 'aviary':
      return ['训练空军 · 需要三阶和伐木建筑', 'Flying troops · Tier 3 and mill']
    case 'scout_tower':
      return ['侦察并升级为三种防御塔', 'Scout and upgrade to one of three defenses']
    case 'knight':
      return ['重骑兵 · 需要三阶和锻造建筑', 'Heavy cavalry · Tier 3 and forge']
    case 'tank':
      return ['魔免攻城兽 · 需要三阶', 'Spell-immune siege beast · Tier 3']
    case 'guard':
      return orc ? ['前排战士 · V 战鼓', 'Frontline warrior · V War Drums'] : ['长柄/月刃守卫', 'Glaive-wielding sentinel']
    case 'archer':
      return orc ? ['投矛对空与对地', 'Ground and air attacker'] : ['长射程 · V 纠缠藤网', 'Long range · V Entangling Net']
    default:
      return undefined
  }
}

function buildWildInfo(side: WildSide): Partial<Record<Kind, Copy>> {
  const out: Partial<Record<Kind, Copy>> = {}
  for (const k of Object.keys(HUMAN_NAMES) as Kind[]) {
    out[k] = wildInfoCopy(side, k) ?? HUMAN_INFO[k]
  }
  return out
}

function wildTechDesc(side: WildSide, id: UpgradeId, kindLabel: (k: Kind) => Copy): Copy {
  const byRole = (roles: Kind[], bonus: Copy): Copy => [
    roles.map((k) => kindLabel(k)[0]).join(' · ') + ' ' + bonus[0],
    roles.map((k) => kindLabel(k)[1]).join(' · ') + ' ' + bonus[1],
  ]
  switch (id) {
    case 'lumber':
      return side === 'nightelf'
        ? ['每次采木额外获得3木材', '+3 lumber per grove harvest']
        : ['每次运回额外获得5木材', '+5 lumber per trip']
    case 'longRifles':
      return byRole(['archer'], ['射程 +45', '+45 range'])
    case 'animalWar':
      return byRole(['knight', 'gryphon', 'dragonhawk'], ['生命 +120', '+120 HP'])
    case 'defend':
      return byRole(['guard'], ['可防御，穿刺伤害减半', 'can block half of piercing damage'])
    case 'controlMagic':
      return byRole(['breaker'], ['增强法术窃取', 'stronger Spell Steal'])
    case 'flak':
      return byRole(['copter'], ['对空溅射', 'splash damage against flyers'])
    case 'barrage':
      return byRole(['tank'], ['攻击时伤害周围敌人', 'damages nearby enemies on hit'])
    case 'siegecraft':
      return ['解锁 ' + kindLabel('ballista')[0], 'Unlock ' + kindLabel('ballista')[1]]
    case 'stormHammers':
      return byRole(['gryphon'], ['攻击弹射', 'bouncing attacks'])
    case 'meleeAtk':
      return byRole(['guard', 'militia', 'knight'], ['攻击 +3', '+3 attack'])
    case 'rangedAtk':
      return byRole(['archer', 'mortar', 'tank', 'copter'], ['攻击 +3', '+3 attack'])
    case 'plateArmor':
      return ['重甲与近战部队护甲 +2', '+2 armor for heavy and melee troops']
    case 'leatherArmor':
      return ['轻甲与飞行部队护甲 +2', '+2 armor for light and flying troops']
    default:
      return [UPGRADE_DEFS[id].descZh, UPGRADE_DEFS[id].descEn]
  }
}

const HUMAN_HERO_IDS: readonly HeroClass[] = ['paladin', 'mountain_king', 'archmage', 'blood_mage']

const humanDescriptor: FactionDescriptor = {
  id: 'human',
  name: factionNames.human,
  shortName: ['人族', 'Hum'],
  menuSubtitle: ['古冢边境之战', 'The Tomb Marches'],
  defaultRival: rivals.human,
  heroes: HUMAN_HERO_IDS,
  menuHeroNames: [
    ['曙光骑士', 'Dawn Knight'],
    ['赤盾卫士', 'Crimson Guard'],
    ['幽冥领主', 'Wraith Lord'],
    ['夜影女王', 'Night Queen'],
  ],
  menuHeroTraits: [
    ['法力回复加快', 'Faster mana regeneration'],
    ['额外 170 生命', '170 extra health'],
    ['额外 8 攻击', '8 extra damage'],
    ['远程攻击', 'Ranged attacks'],
  ],
  economyMode: 'carry',
  constructionStyle: 'powerbuild',
  resource: {
    id: 'none',
    label: ['', ''],
    cap: 0,
    tooltip: ['', ''],
  },
  halls: [
    ['王城', 'Town Hall'],
    ['要塞', 'Keep'],
    ['城堡', 'Castle'],
  ],
  names: HUMAN_NAMES,
  info: HUMAN_INFO,
  techNames: HUMAN_TECH_NAMES,
  techDesc: (id) => [UPGRADE_DEFS[id].descZh, UPGRADE_DEFS[id].descEn],
  abilities: {
    callToArms: {
      title: ['全民皆兵', 'Call to Arms'],
      body: ['变身民兵战斗 45 秒', 'Transform into Militia for 45s.'],
    },
    backToWork: {
      title: ['回归劳作', 'Back to Work'],
      body: ['变回农民恢复采集与建造', 'Return to Peasant form.'],
    },
    keepUpTier1: ['解锁圣地、车间与第 2 位英雄', 'Unlocks Sanctum, Workshop & 2nd Hero'],
    keepUpTier2: ['解锁狮鹫笼、骑士、坦克与第 3 位英雄', 'Unlocks Aviary, Knights, Tanks & 3rd Hero'],
    repairBody: ['修复或加速建造建筑', 'Repair or power-build structures'],
    buildProgress: ['建造中 · 可增派农民加速', 'Constructing · Add Peasants to power-build'],
  },
  guide: {
    title: ['任务与说明 (F9)', 'Quests & Guide (F9)'],
    body: [
      '<p><strong>魔兽争霸 3 经典开局：</strong>开局仅拥有 1 座王城与 5 名农民（500 金 / 150 木 / 5/12 人口）。请先派遣农民采集金矿与林场。</p><p><strong>建造与英雄：</strong>选中农民按 <b>B</b> 打开建造菜单：农舍(F)、兵营(B)、国王祭坛(A)、日辉塔(T)。多名农民可协作加速建造，Esc 可取消施工/训练并退款。建成国王祭坛后可免费召唤首位英雄（占 5 人口），阵亡后需在祭坛花金币复活。</p><p><strong>热键与物品栏：</strong>可在设置中切换 <b>经典</b> 与 <b>网格 (QWER/ASDF/ZXCV)</b>。经典模式下：王城训练农民 <b>P</b>、兵营训练步兵 <b>F</b>、集结点 <b>Y</b>、取消 <b>Esc</b>；农民维修 <b>R</b>、采集 <b>G</b>；英雄技能升级 <b>O</b>。物品栏使用小键盘 <b>Numpad 7/8/4/5/1/2</b>（或点击使用，经典模式下 <b>R</b> 喝血瓶）。</p>',
      '<p><strong>Classic Warcraft III Opening:</strong> Start with 1 Town Hall and 5 Peasants (500 Gold / 150 Lumber / 5/12 Food). Send Peasants to gather gold and lumber first.</p><p><strong>Building & Hero:</strong> Select a Peasant and press <b>B</b> for Build Structure: Farm (F), Barracks (B), Altar of Kings (A), Scout Tower (T). Multiple Peasants power-build faster; Esc cancels construction (75% refund) or queued units (100% refund). Summon your first Hero free at the Altar (5 Food); revive fallen Heroes there for gold.</p><p><strong>Hotkeys & Inventory:</strong> Toggle <b>Classic</b> or <b>Grid (QWER/ASDF/ZXCV)</b> in Settings. Classic: Town Hall Peasant <b>P</b>, Barracks Footman <b>F</b>, Rally <b>Y</b>, Cancel <b>Esc</b>; Peasant Repair <b>R</b>, Gather <b>G</b>; Hero Abilities <b>O</b>. Inventory slots map to <b>Numpad 7/8/4/5/1/2</b> (plus click, or <b>R</b> for Potion in Classic).</p>',
    ],
  },
  openingNotice: [
    '开局：1 王城 + 5 农民 · F8 找农民 · 按 B 建造祭坛/兵营',
    'Start: 1 Town Hall + 5 Peasants · F8 idle worker · B builds Altar & Barracks',
  ],
  tutorialSteps: () => [
    ['① 按 F8 选中农民，右键金矿或林场采集', '① Press F8 for a Peasant, right-click Gold Mine or Grove'],
    ['② 选中农民按 B → A 建造国王祭坛', '② Select a Peasant, press B → A to build Altar of Kings'],
    ['③ 选中农民按 B → B 建造兵营', '③ Select a Peasant, press B → B to build Barracks'],
    ['④ 祭坛建成后按 H 免费召唤英雄', '④ Select Altar and press H to summon your Hero free'],
    ['利用小地图进攻橙色营地获取经验与药水！', 'Attack-move (A) to an orange camp for XP & potions!'],
  ],
  overview: {
    subtitle: ['人族远征军 · 均衡与科技协同', 'Human Alliance · Versatile Tech & Synergy'],
    summary: [
      '经典三阶科技阵营，擅长多农民协作速建、兵种互补、强力法师支援以及重型机械与空军推进。',
      'Balanced three-tier faction built around power-building, versatile combined arms, potent caster support, siege machines, and air power.',
    ],
    traits: [
      ['协作速建：多名农民可同时加速施工，Esc 可取消返还资源。', 'Power-build: Multiple Peasants accelerate construction together.'],
      ['全民皆兵：农民可临时化身民兵（45 秒）抵御突袭。', 'Call to Arms: Peasants transform into Militia (45s) for base defense.'],
      ['防御多样：侦察塔可自由升级为箭塔、炮塔或奥术塔。', 'Flexible Towers: Upgrade Scout Towers to Guard, Cannon, or Arcane.'],
      ['全面科技：圣地法师、车间机械与狮鹫笼空军形成完整克制链。', 'Deep Tech: Sanctum casters, Workshop siege, and Aviary flyers.'],
    ],
    tiers: [
      ['农民、步兵、火枪手、祭坛、农舍与第 1 位英雄', 'Peasants, Footmen, Riflemen, Altar, Farms & 1st Hero'],
      ['解锁神秘圣地、车间、炮塔与第 2 位英雄', 'Unlocks Sanctum, Workshop, Cannon Tower & 2nd Hero'],
      ['解锁狮鹫笼、骑士、蒸汽坦克与第 3 位英雄', 'Unlocks Aviary, Knights, Siege Engine & 3rd Hero'],
    ],
  },
  errorMessages: {
    research: ['请先在王城研究攻城术', 'Research siegecraft at your Town Hall first'],
    supply: ['人口不足，请建造农舍', 'Build a Farm for more food'],
    tech: ['前置建筑或主城等级未满足', 'Prerequisite building or Town Hall tier required'],
    missingAltar: () => ['请建造国王祭坛以召唤/复活英雄', 'Build an Altar of Kings to summon/revive your Hero'],
  },
  loopMessages: {
    research: ['研究完成 · 兵营可训练弩炮', 'Siegecraft complete · train Ballistas at Barracks'],
    tier2: () => [
      '王城已升级为要塞 · 解锁圣地与车间',
      'Town Hall upgraded to Keep · Sanctum & Workshop unlocked',
    ],
    tier3: () => [
      '要塞已升级为城堡 · 解锁狮鹫笼、骑士与坦克',
      'Keep upgraded to Castle · Aviary, Knights & Tanks unlocked',
    ],
    raid: ['敌军正向王城进发！', 'A raiding party approaches!'],
    heroDead: () => ['英雄已阵亡！可在国王祭坛复活', 'Your Hero fell! Revive at Altar of Kings'],
  },
  spellRadius: () => undefined,
}

const undeadDescriptor: FactionDescriptor = {
  id: 'undead',
  name: factionNames.undead,
  shortName: ['亡灵', 'Und'],
  menuSubtitle: ['天灾军团', 'Undead Scourge'],
  defaultRival: rivals.undead,
  heroes: court,
  menuHeroNames: court.map((id) => [HERO_DEFS_ALL[id].zh, HERO_DEFS_ALL[id].en] as Copy),
  menuHeroTraits: court.map((id) => [HERO_DEFS_ALL[id].traitZh, HERO_DEFS_ALL[id].traitEn] as Copy),
  economyMode: 'channel_mine',
  constructionStyle: 'ritual',
  resource: {
    id: 'souls',
    label: ['灵魂', 'Souls'],
    cap: soulCap,
    symbol: '✦',
    tooltip: [
      '附近阵亡的地面部队留下灵魂。消耗 2 灵魂唤起骷髅战士。',
      'Nearby fallen ground troops yield souls. Spend 2 to raise Skeleton Warriors.',
    ],
  },
  halls: [undeadHalls[0], undeadHalls[1], undeadHalls[2]],
  names: UNDEAD_NAMES,
  info: tombInfo,
  techNames: tombTech,
  techDesc: (id) => tombResearch[id] ?? [UPGRADE_DEFS[id].descZh, UPGRADE_DEFS[id].descEn],
  abilities: {
    callToArms: {
      title: ['化身阴影', 'Become Shade'],
      body: ['变身阴影侦察战斗 45 秒', 'Transform into a Shade for 45s.'],
    },
    backToWork: {
      title: ['回归侍僧', 'Return to Acolyte'],
      body: ['变回侍僧', 'Return to Acolyte form.'],
    },
    defendTitle: ['食尸鬼狂热', 'Ghoul Frenzy'],
    defendCost: ['地穴研究', 'Research at the Crypt'],
    keepUpTier1: ['解锁诅咒神庙、屠宰场与第 2 位英雄', 'Unlocks Temple of the Damned, Slaughterhouse & 2nd Hero.'],
    keepUpTier2: [
      '解锁埋骨地、憎恶、血肉傀儡与第 3 位英雄',
      'Unlocks Boneyard, Abominations, Flesh Golems & 3rd Hero.',
    ],
    repairBody: ['修复建筑或启动召唤仪式', 'Repair or start a summoning rite'],
    buildProgress: ['仪式进行中 · 侍僧已释放', 'Summoning rite active · Acolyte released'],
    ritualWaiting: ['等待侍僧', 'Awaiting Acolyte'],
    ritualActive: ['仪式进行中 · 侍僧已释放', 'Summoning rite active · Acolyte released'],
  },
  guide: {
    title: ['亡灵 · 天灾军团', 'Undead · Scourge'],
    body: [
      '<p>选中侍僧，右键金矿驻守采金，或右键林场伐木。按 B 建造，侍僧到达后会启动召唤仪式，建筑自行完成。</p><p>用 B → A 建造黑暗祭坛，免费召唤第一位英雄（死亡骑士/巫妖/恐惧魔王/地穴领主）。B → F 建通灵塔增加人口，B → B 建地穴。大墓地和通灵塔会治疗附近亡灵，夜间视野更远。</p><p>附近地面部队阵亡可获得灵魂，上限 12。选择大墓地、祭坛或亡灵巫师按 V 消耗 2 个灵魂唤起两名骷髅战士。升级主城解锁诅咒神庙、屠宰场和埋骨地。</p>',
      '<p>Send Acolytes to channel gold at a mine or harvest lumber from a grove. Press B to summon structures; once started, buildings finish themselves.</p><p>Build an Altar of Darkness (B → A) for a free first hero (Death Knight, Lich, Dreadlord, Crypt Lord), Ziggurats (B → F) for food and a Crypt (B → B) for troops. Necropolises and Ziggurats restore 4 HP/s and Undead see farther at night.</p><p>Nearby ground deaths yield souls (cap 12). At a Necropolis, Altar or Necromancer press V to spend 2 souls on two Skeleton Warriors. Upgrade to Halls of the Dead and Black Citadel for casters, siege and Frost Wyrms.</p>',
    ],
  },
  openingNotice: [
    '侍僧可驻矿采金 · B → A 建黑暗祭坛 · F9 查看亡灵指南',
    'Acolytes channel gold · B → A for Altar of Darkness · F9 for Undead guide',
  ],
  tutorialSteps: () => [
    ['① F8 选侍僧，右键金矿驻守采金', '① F8 selects an Acolyte. Right-click a Gold Mine.'],
    ['② 按 B → A 建黑暗祭坛，仪式启动后可离开', '② B → A builds an Altar of Darkness. Leave once started.'],
    ['③ 按 B → B 建地穴', '③ B → B builds a Crypt.'],
    ['④ 选中黑暗祭坛，点击第一位英雄免费召唤', '④ At the Altar click your first hero to summon for free.'],
    [
      '⑤ 附近地面部队死亡留下灵魂。大墓地按 V 唤起骷髅',
      '⑤ Nearby deaths give souls. Press V at your Necropolis to raise Skeleton Warriors.',
    ],
  ],
  overview: {
    subtitle: ['天灾军团 · 灵魂与黑夜掌控', 'Undead Scourge · Souls & Nocturnal Mastery'],
    summary: [
      '依赖灵魂回收与仪式建造的亡灵阵营。侍僧启动召唤后即可离开，大墓地与通灵塔持续治疗附近友军并在黑夜中拥有更远视野。',
      'A soul-harvesting Scourge faction of self-completing summoning rites. Acolytes channel gold in place, while Necropolises and Ziggurats heal nearby allies and thrive at night.',
    ],
    traits: [
      ['召唤建造：侍僧到达工地启动仪式后即可自由离开。', 'Summoning Rites: Structures finish themselves once started.'],
      ['灵魂储备（上限 12）：附近地面部队阵亡产魂，按 V 唤起骷髅或吞食尸体。', 'Souls (cap 12): Nearby deaths yield souls for Skeleton Warriors, Cannibalize and Wail.'],
      ['圣域自愈：大墓地(180)与通灵塔(125)范围内友军每秒回复 4 生命。', 'Blight Healing: Necropolises & Ziggurats restore 4 HP/s nearby.'],
      ['夜行优势：亡灵部队在夜间拥有更远的视野范围。', 'Night Vision: Undead units see farther after dusk.'],
    ],
    tiers: [
      ['侍僧、食尸鬼、穴居恶魔、通灵塔与第 1 位英雄', 'Acolytes, Ghouls, Crypt Fiends, Ziggurats & 1st Hero'],
      ['解锁诅咒神庙、屠宰场与第 2 位英雄', 'Unlocks Temple of the Damned, Slaughterhouse & 2nd Hero'],
      ['解锁埋骨地、憎恶、血肉傀儡与第 3 位英雄', 'Unlocks Boneyard, Abominations, Flesh Golems & 3rd Hero'],
    ],
  },
  errorMessages: {
    research: ['请先研究相应科技', 'Research the required technology first'],
    supply: ['建造通灵塔增加人口', 'Build a Ziggurat for more food'],
    tech: ['需要前置建筑或主城升级', 'Requires another structure or a higher Necropolis tier'],
    missingAltar: () => ['请在黑暗祭坛召唤或复活英雄', 'Summon or revive a hero at the Altar of Darkness.'],
  },
  loopMessages: {
    research: ['地穴已解锁骷髅法师', 'Skeletal Mages unlocked at the Crypt'],
    tier2: () => [
      '亡者大厅建成 · 解锁诅咒神庙和屠宰场',
      'Halls of the Dead · Temple of the Damned & Slaughterhouse unlocked',
    ],
    tier3: () => [
      '黑色城堡建成 · 解锁埋骨地、憎恶与血肉傀儡',
      'Black Citadel · Boneyard, Abominations & Flesh Golems unlocked',
    ],
    raid: ['敌军正向大墓地进发！', 'A raiding party approaches!'],
    heroDead: () => ['英雄已阵亡 · 可在黑暗祭坛复活', 'Revive your hero at the Altar of Darkness'],
  },
  spellRadius: ritualRadius,
}

const orcDescriptor: FactionDescriptor = {
  id: 'orc',
  name: factionNames.orc,
  shortName: ['兽人', 'Orc'],
  menuSubtitle: ['兽人部落', 'Orc Horde'],
  defaultRival: rivals.orc,
  heroes: orcHeroes,
  menuHeroNames: orcHeroes.map((id) => [HERO_DEFS_ALL[id].zh, HERO_DEFS_ALL[id].en] as Copy),
  menuHeroTraits: orcHeroes.map((id) => [HERO_DEFS_ALL[id].traitZh, HERO_DEFS_ALL[id].traitEn] as Copy),
  economyMode: 'carry',
  constructionStyle: 'powerbuild',
  resource: {
    id: 'fury',
    label: wildResource.orc,
    cap: reserveCap,
    tooltip: [
      '运回木材或掠夺建筑获得战意 · 按 V 发动战鼓/幽灵狼图腾',
      'Timber & pillage earn Fury · Press V for War Drums / Spirit Wolf Totem',
    ],
  },
  halls: [wildHalls.orc[0], wildHalls.orc[1], wildHalls.orc[2]],
  names: buildWildNames('orc'),
  info: buildWildInfo('orc'),
  techNames: buildWildTechNames('orc'),
  techDesc: (id, kindLabel) => wildTechDesc('orc', id, kindLabel),
  abilities: {
    callToArms: {
      title: [wildUnits.orc.militia[1], wildUnits.orc.militia[2]],
      body: ['战斗形态持续45秒', 'Fight for 45s.'],
    },
    backToWork: {
      title: [wildUnits.orc.worker[1], wildUnits.orc.worker[2]],
      body: ['恢复采集和建造', 'Resume gathering and construction.'],
    },
    defendTitle: techLabel('orc', 'defend'),
    keepUpTier1: ['解锁灵魂归宿、牛头人图腾与第 2 位英雄', 'Unlocks Spirit Lodge, Tauren Totem & 2nd Hero.'],
    keepUpTier2: ['解锁兽栏、掠夺者、牛头人与第 3 位英雄', 'Unlocks Beastiary, Raiders, Tauren & 3rd Hero.'],
    repairBody: ['修复或加速建造建筑', 'Repair or power-build structures'],
    scrollTpBody: ['将英雄和附近友军传送回大厅', 'Teleport your hero and nearby allies home.'],
    buildProgress: ['建造中 · 可增派苦工加速', 'Building · Add Peons to speed up'],
  },
  guide: {
    title: [factionNames.orc[0] + ' · ' + wildHalls.orc[0][0], factionNames.orc[1] + ' · ' + wildHalls.orc[0][1]],
    body: [
      '<p>F8 选苦工，右键采集。每次运回木材获得 1 点战意，攻击敌方建筑掠夺 2 金币和 1 点战意。</p><p>B → A 建风暴祭坛，免费召唤第一位英雄（牛头人酋长/先知/暗影猎手/剑圣）。B → B 建兽人兵营，B → F 建兽人地洞增加人口。</p><p>兽人步兵、掠夺者或大厅按 V 消耗 2 点战意发动战鼓加速友军。巫医或祭坛按 V 消耗 3 点召唤幽灵狼。摧毁敌方主城获胜。</p>',
      '<p>F8 selects a Peon. Right-click a mine or grove. Each timber delivery earns 1 Fury; each troop hit on an enemy building plunders 2 gold and 1 Fury.</p><p>B → A builds an Altar of Storms for your first free hero (Tauren Chieftain, Far Seer, Shadow Hunter, Blademaster). B → B builds Barracks; B → F builds an Orc Burrow for food.</p><p>Press V on Grunts, Raiders or the Great Hall to spend 2 Fury on War Drums. Spend 3 at an Altar or Witch Doctor to summon Spirit Wolves.</p>',
    ],
  },
  openingNotice: ['运回木材获得战意 · B 建造 · F9 查看兽人指南', 'Timber earns Fury · B builds · F9 for Orc guide'],
  tutorialSteps: (kindLabel) => [
    ['① F8 选择苦工，右键金矿或林场', '① F8 selects a Peon. Right-click a mine or grove.'],
    ['② B → A · ' + kindLabel('altar')[0], '② B → A · ' + kindLabel('altar')[1]],
    ['③ B → B · ' + kindLabel('barracks')[0], '③ B → B · ' + kindLabel('barracks')[1]],
    ['④ 在风暴祭坛免费召唤第一位英雄', '④ Select Altar of Storms and summon a free hero.'],
    ['⑤ 训练苦工 · V 战鼓', '⑤ Train Peons · V War Drums'],
  ],
  overview: {
    subtitle: ['兽人部落 · 狂战与掠夺战意', 'Orc Horde · Pillage & Fury'],
    summary: [
      '极具侵略性的部落阵营。伐木与掠夺敌方建筑均可积攒战意，高生命兽人步兵与掠夺者配合战鼓与幽灵狼图腾能打出极强压制力。',
      'An aggressive Horde faction fueled by Fury. Lumber deliveries and pillaging enemy buildings earn Fury to power War Drums and Spirit Wolf Totems.',
    ],
    traits: [
      ['战意系统（上限 12）：每次交回木材或攻击敌方建筑获得战意。', 'Fury (cap 12): Earned from lumber deliveries and hitting enemy buildings.'],
      ['掠夺经济：部队每次攻击敌方建筑额外掠夺 2 黄金。', 'Pillage: Every troop hit against an enemy building yields +2 gold.'],
      ['战鼓与图腾：按 V 消耗战意加速友军或召唤幽灵狼作战。', 'War Drums & Wolf Totem: Spend Fury for haste or Spirit Wolves.'],
      ['厚重前排：苦工、兽人步兵、灵魂行者与牛头人拥有更高生命值。', 'Durable Roster: Tougher Peons, Grunts, Spirit Walkers, and Tauren.'],
    ],
    tiers: [
      ['苦工、兽人步兵、巨魔猎头者与第 1 位英雄', 'Peons, Grunts, Troll Headhunters & 1st Hero'],
      ['解锁灵魂归宿、牛头人图腾与第 2 位英雄', 'Unlocks Spirit Lodge, Tauren Totem & 2nd Hero'],
      ['解锁兽栏、掠夺者、牛头人与第 3 位英雄', 'Unlocks Beastiary, Raiders, Tauren & 3rd Hero'],
    ],
  },
  errorMessages: {
    research: ['请先完成相关研究', 'Research the required upgrade first'],
    supply: ['建造兽人地洞增加人口', 'Build an Orc Burrow for more food'],
    tech: ['需要前置建筑或大厅升级', 'Requires another structure or a higher Great Hall tier'],
    missingAltar: (altar) => ['请建造' + altar[0], 'Build ' + altar[1]],
  },
  loopMessages: {
    research: ['研究完成 · 兵营可训练科多兽', 'Burning Oil complete · train Kodo Beasts at Barracks'],
    tier2: (hall) => [hall[0] + ' · 升级完成', hall[1] + ' · Upgrade complete'],
    tier3: (hall) => [hall[0] + ' · 升级完成', hall[1] + ' · Upgrade complete'],
    raid: ['敌军正向大厅进发！', 'A raiding party approaches!'],
    heroDead: (altar) => ['英雄阵亡 · 复活地点 ' + altar[0], 'Revive your hero at ' + altar[1]],
  },
  spellRadius: (id) => wildRadii[id],
}

const nightelfDescriptor: FactionDescriptor = {
  id: 'nightelf',
  name: factionNames.nightelf,
  shortName: ['暗夜', 'Elf'],
  menuSubtitle: ['暗夜精灵哨兵', 'Night Elf Sentinels'],
  defaultRival: rivals.nightelf,
  heroes: elfHeroes,
  menuHeroNames: elfHeroes.map((id) => [HERO_DEFS_ALL[id].zh, HERO_DEFS_ALL[id].en] as Copy),
  menuHeroTraits: elfHeroes.map((id) => [HERO_DEFS_ALL[id].traitZh, HERO_DEFS_ALL[id].traitEn] as Copy),
  economyMode: 'channel_grove',
  constructionStyle: 'powerbuild',
  resource: {
    id: 'dew',
    label: wildResource.nightelf,
    cap: reserveCap,
    tooltip: [
      '小精灵在林场原地采木 · 月亮井自动收集月露 · V 回复生命与法力',
      'Wisps harvest groves in place · Moon Wells gather Dew · V to Replenish',
    ],
  },
  halls: [wildHalls.nightelf[0], wildHalls.nightelf[1], wildHalls.nightelf[2]],
  names: buildWildNames('nightelf'),
  info: buildWildInfo('nightelf'),
  techNames: buildWildTechNames('nightelf'),
  techDesc: (id, kindLabel) => wildTechDesc('nightelf', id, kindLabel),
  abilities: {
    callToArms: {
      title: [wildUnits.nightelf.militia[1], wildUnits.nightelf.militia[2]],
      body: ['战斗形态持续45秒', 'Fight for 45s.'],
    },
    backToWork: {
      title: [wildUnits.nightelf.worker[1], wildUnits.nightelf.worker[2]],
      body: ['恢复采集和建造', 'Resume gathering and construction.'],
    },
    defendTitle: techLabel('nightelf', 'defend'),
    keepUpTier1: ['解锁知识古树、风之古树与第 2 位英雄', 'Unlocks Ancient of Lore, Ancient of Wind & 2nd Hero.'],
    keepUpTier2: ['解锁奇美拉栖木、熊德、山岭巨人与第 3 位英雄', 'Unlocks Chimaera Roost, Claw Bears, Mountain Giants & 3rd Hero.'],
    repairBody: ['修复或加速建造建筑', 'Repair or power-build structures'],
    scrollTpBody: ['将英雄和附近友军传送回生命之树', 'Teleport your hero and nearby allies home.'],
    buildProgress: ['建造中 · 可增派小精灵加速', 'Building · Add Wisps to speed up'],
  },
  guide: {
    title: [
      factionNames.nightelf[0] + ' · ' + wildHalls.nightelf[0][0],
      factionNames.nightelf[1] + ' · ' + wildHalls.nightelf[0][1],
    ],
    body: [
      '<p>F8 选小精灵。右键林场原地采木，右键金矿运金。生命之树与月亮井会积攒月露，夜晚积攒更快，视野扩大，脱离战斗的部队恢复生命。</p><p>B → A 建长者祭坛，免费召唤第一位英雄（月之女祭司/丛林守护者/恶魔猎手/守望者）。B → B 建战争古树，B → F 建月亮井。</p><p>在生命之树、月亮井或利爪德鲁伊按 V 消耗 2 点月露恢复生命与法力。弓箭手或猛禽德鲁伊按 V 消耗 3 点束缚敌人。</p>',
      '<p>F8 selects a Wisp. Right-click a grove to gather in place or a mine to carry gold. Trees of Life and Moon Wells collect Dew faster after dusk. At night troops see farther and regenerate while disengaged.</p><p>B → A builds an Altar of Elders for a free hero (Priestess of the Moon, Keeper of the Grove, Demon Hunter, Warden). B → B builds an Ancient of War; B → F grows a Moon Well.</p><p>Press V on the Tree, Moon Well or Druid of the Claw to spend 2 Dew on healing and mana. Archers and Druids of the Talon spend 3 to bind a group.</p>',
    ],
  },
  openingNotice: ['小精灵在林场原地采木 · B 建造 · F9 查看暗夜指南', 'Wisps channel groves · B builds · F9 for Night Elf guide'],
  tutorialSteps: (kindLabel) => [
    ['① F8 选择小精灵，右键金矿或林场', '① F8 selects a Wisp. Right-click a mine or grove.'],
    ['② B → A · ' + kindLabel('altar')[0], '② B → A · ' + kindLabel('altar')[1]],
    ['③ B → B · ' + kindLabel('barracks')[0], '③ B → B · ' + kindLabel('barracks')[1]],
    ['④ 在长者祭坛免费召唤第一位英雄', '④ Select Altar of Elders and summon a free hero.'],
    ['⑤ 训练小精灵 · V 月亮井回复', '⑤ Train Wisps · V Replenish Mana & Life'],
  ],
  overview: {
    subtitle: ['暗夜精灵哨兵 · 月露与暗夜游击', 'Night Elf Sentinels · Dew & Lunar Mobility'],
    summary: [
      '灵动优雅的暗夜精灵哨兵。小精灵可在林场原地采木，生命之树与月亮井自动积攒月露并在夜晚加快恢复与扩大视野。',
      'Graceful Night Elf guardians. Wisps channel groves directly, while Trees of Life and Moon Wells gather Dew faster at night to sustain agile skirmishers.',
    ],
    traits: [
      ['共生采木：小精灵在林场原地采集木材，无需往返搬运。', 'Grove Channeling: Wisps harvest lumber directly at Timber Groves.'],
      ['月露系统（上限 12）：生命之树与月亮井自动积攒月露，夜间更快。', 'Dew (cap 12): Collected passively by Trees & Moon Wells, faster at night.'],
      ['暗夜庇护：夜间视野扩大，脱离战斗的友军持续回复生命。', 'Night Grace: Extended sight and out-of-combat HP regeneration at night.'],
      ['月亮井与藤网：按 V 消耗月露治疗回蓝，或束缚敌军部队。', 'Moon Wells & Net: Spend Dew to restore allies or bind enemies.'],
    ],
    tiers: [
      ['小精灵、女猎手、弓箭手与第 1 位英雄', 'Wisps, Huntresses, Archers & 1st Hero'],
      ['解锁知识古树、风之古树与第 2 位英雄', 'Unlocks Ancient of Lore, Ancient of Wind & 2nd Hero'],
      ['解锁奇美拉栖木、熊德、山岭巨人与第 3 位英雄', 'Unlocks Chimaera Roost, Claw Bears, Mountain Giants & 3rd Hero'],
    ],
  },
  errorMessages: {
    research: ['请先完成相关研究', 'Research the required upgrade first'],
    supply: ['建造月亮井增加人口', 'Build a Moon Well for more food'],
    tech: ['需要前置建筑或主城升级', 'Requires another structure or a higher Tree tier'],
    missingAltar: (altar) => ['请建造' + altar[0], 'Build ' + altar[1]],
  },
  loopMessages: {
    research: ['研究完成 · 战争古树可训练锋刃投刃车', 'Vorpal Blades complete · train Vorpal Glaive Throwers'],
    tier2: (hall) => [hall[0] + ' · 升级完成', hall[1] + ' · Upgrade complete'],
    tier3: (hall) => [hall[0] + ' · 升级完成', hall[1] + ' · Upgrade complete'],
    raid: ['敌军正向生命之树进发！', 'A raiding party approaches!'],
    heroDead: (altar) => ['英雄阵亡 · 复活地点 ' + altar[0], 'Revive your hero at ' + altar[1]],
  },
  spellRadius: (id) => wildRadii[id],
}

export const FACTIONS: Record<Faction, FactionDescriptor> = {
  human: humanDescriptor,
  undead: undeadDescriptor,
  orc: orcDescriptor,
  nightelf: nightelfDescriptor,
}

export function getFaction(side: Faction): FactionDescriptor {
  return FACTIONS[side]
}

export function getKindCopy(side: Faction, k: Kind, tier = 1, heroClass?: HeroClass): Copy {
  if (k === 'hero' && heroClass) {
    const def = HERO_DEFS_ALL[heroClass]
    return [def.zh, def.en]
  }
  const f = FACTIONS[side]
  if (k === 'keep') return f.halls[tier - 1] ?? f.halls[0]
  return f.names[k]
}

export function getKindInfoCopy(side: Faction, k: Kind): Copy | undefined {
  return FACTIONS[side].info[k]
}

export function getUpgradeNameCopy(side: Faction, id: UpgradeId): Copy {
  return FACTIONS[side].techNames[id]
}

export function getUpgradeDescCopy(side: Faction, id: UpgradeId, kindLabel: (k: Kind) => Copy): Copy {
  return FACTIONS[side].techDesc(id, kindLabel)
}
