import type { Kind } from '../shared.ts'
import type { UnitType } from '../roles.ts'
import type { Faction, UpgradeId } from '../types.ts'

export const orcHeroes = ['tauren_chieftain', 'far_seer', 'shadow_hunter', 'blademaster'] as const
export const elfHeroes = [
  'priestess_of_the_moon',
  'keeper_of_the_grove',
  'demon_hunter',
  'warden',
] as const
export type WildHero = (typeof orcHeroes)[number] | (typeof elfHeroes)[number]
export type WildSide = 'orc' | 'nightelf'
export const wildSide = (side: Faction): side is WildSide => side === 'orc' || side === 'nightelf'
export const house = (side: WildSide) => (side === 'orc' ? orcHeroes : elfHeroes)
export const heroSide = (id: string): WildSide | undefined =>
  orcHeroes.some((h) => h === id) ? 'orc' : elfHeroes.some((h) => h === id) ? 'nightelf' : undefined
export const factionNames: Record<Faction, [string, string]> = {
  human: ['人族', 'Humans'],
  undead: ['亡灵', 'Undead'],
  orc: ['兽人', 'Orcs'],
  nightelf: ['暗夜精灵', 'Night Elves'],
} as const
export const rivals: Record<Faction, Faction> = {
  human: 'undead',
  undead: 'human',
  orc: 'nightelf',
  nightelf: 'orc',
}
export const wildHalls: Record<WildSide, [string, string][]> = {
  orc: [
    ['大厅', 'Great Hall'],
    ['要塞', 'Stronghold'],
    ['堡垒', 'Fortress'],
  ],
  nightelf: [
    ['生命之树', 'Tree of Life'],
    ['远古之树', 'Tree of Ages'],
    ['永恒之树', 'Tree of Eternity'],
  ],
} as const
export const resource: Record<WildSide, [string, string]> = {
  orc: ['战意', 'Fury'],
  nightelf: ['月露', 'Dew'],
} as const
export const reserveCap = 12
type Entry = [string, string, string, Omit<UnitType, 'id'>?]
const orcs = {
  keep: ['great_hall', ...wildHalls.orc[0]],
  altar: ['altar_of_storms', '风暴祭坛', 'Altar of Storms'],
  barracks: ['orc_barracks', '兽人兵营', 'Barracks'],
  mill: ['war_mill', '战争磨坊', 'War Mill'],
  blacksmith: ['warsong_forge', '战歌锻炉', 'Warsong Forge'],
  scout_tower: ['watch_tower', '瞭望塔', 'Watch Tower'],
  tower: ['reinforced_tower', '强化瞭望塔', 'Reinforced Watch Tower'],
  cannon_tower: ['siege_watch_tower', '攻城瞭望塔', 'Siege Watch Tower'],
  arcane_tower: ['serpent_tower', '毒蛇守卫塔', 'Serpent Ward Tower'],
  vault: ['voodoo_lounge', '巫毒商店', 'Voodoo Lounge'],
  sanctum: ['spirit_lodge', '灵魂归宿', 'Spirit Lodge'],
  workshop: ['tauren_totem', '牛头人图腾', 'Tauren Totem'],
  aviary: ['beastiary', '兽栏', 'Beastiary'],
  farm: ['orc_burrow', '兽人地洞', 'Orc Burrow'],
  mine: ['mine', '金矿', 'Gold Mine'],
  grove: ['grove', '林场', 'Timber Grove'],
  hero: ['warchief', '大酋长', 'Warchief'],
  worker: ['peon', '苦工', 'Peon', { hp: 112 }],
  militia: ['warsong_peon', '战备苦工', 'Warsong Peon', { damage: 15 }],
  guard: ['grunt', '兽人步兵', 'Grunt', { hp: 255, damage: 19 }],
  archer: ['troll_headhunter', '巨魔猎头者', 'Troll Headhunter', { hp: 160, damage: 21, reach: 110 }],
  knight: ['raider', '掠夺者', 'Raider', { damage: 35, hp: 465 }],
  priest: ['witch_doctor', '巨魔巫医', 'Troll Witch Doctor'],
  sorceress: ['shaman', '萨满祭司', 'Shaman'],
  breaker: ['spirit_walker', '灵魂行者', 'Spirit Walker', { hp: 360 }],
  copter: ['troll_batrider', '巨魔蝙蝠骑士', 'Troll Batrider'],
  mortar: ['demolisher', '粉碎者', 'Demolisher', { damage: 42 }],
  tank: ['tauren', '牛头人', 'Tauren', { hp: 540 }],
  ballista: ['kodo_beast', '科多兽', 'Kodo Beast'],
  gryphon: ['wind_rider', '风骑士', 'Wind Rider', { damage: 39 }],
  dragonhawk: ['fire_batrider', '烈焰蝙蝠骑士', 'Liquid Fire Batrider'],
  elemental: ['spirit_wolf', '幽灵狼', 'Spirit Wolf', { hp: 190, damage: 20, reach: 18, hitsAir: false }],
  phoenix: [
    'lava_spawn',
    '熔岩兽',
    'Lava Spawn',
    { hp: 890, damage: 51, reach: 30, flying: false, hitsAir: false },
  ],
} as const satisfies Record<Kind, Entry>
const elves = {
  keep: ['tree_of_life', ...wildHalls.nightelf[0]],
  altar: ['altar_of_elders', '长者祭坛', 'Altar of Elders'],
  barracks: ['ancient_of_war', '战争古树', 'Ancient of War'],
  mill: ['hunters_hall', '猎手大厅', "Hunter's Hall"],
  blacksmith: ['moonstone_forge', '月石工坊', 'Moonstone Forge'],
  scout_tower: ['ancient_protector', '远古守护者', 'Ancient Protector'],
  tower: ['rooted_protector', '扎根守护者', 'Rooted Protector'],
  cannon_tower: ['boulder_protector', '巨石守护者', 'Boulder Protector'],
  arcane_tower: ['star_protector', '星芒守护者', 'Starfall Protector'],
  vault: ['ancient_of_wonders', '奇迹古树', 'Ancient of Wonders'],
  sanctum: ['ancient_of_lore', '知识古树', 'Ancient of Lore'],
  workshop: ['ancient_of_wind', '风之古树', 'Ancient of Wind'],
  aviary: ['chimaera_roost', '奇美拉栖木', 'Chimaera Roost'],
  farm: ['moon_well', '月亮井', 'Moon Well'],
  mine: ['mine', '金矿', 'Gold Mine'],
  grove: ['grove', '林场', 'Timber Grove'],
  hero: ['sentinel_hero', '哨兵英雄', 'Sentinel Hero'],
  worker: ['wisp', '小精灵', 'Wisp', { hp: 85 }],
  militia: ['sentinel', '哨兵', 'Sentinel'],
  guard: ['huntress', '女猎手', 'Huntress', { hp: 190, reach: 46 }],
  archer: ['ne_archer', '弓箭手', 'Archer', { hp: 138, damage: 22, reach: 155 }],
  knight: ['claw_bear', '利爪熊德', 'Druid of the Claw (Bear)', { damage: 34 }],
  priest: ['druid_claw', '利爪德鲁伊', 'Druid of the Claw'],
  sorceress: ['druid_talon', '猛禽德鲁伊', 'Druid of the Talon'],
  breaker: ['dryad', '树妖', 'Dryad'],
  copter: ['hippogryph', '角鹰兽', 'Hippogryph'],
  mortar: ['glaive_thrower', '投刃车', 'Glaive Thrower', { reach: 215 }],
  tank: ['mountain_giant', '山岭巨人', 'Mountain Giant'],
  ballista: ['vorpal_glaive', '锋刃投刃车', 'Vorpal Glaive Thrower'],
  gryphon: ['chimaera', '奇美拉', 'Chimaera', { reach: 135 }],
  dragonhawk: ['faerie_dragon', '精灵龙', 'Faerie Dragon'],
  elemental: ['treant', '树人', 'Treant', { hp: 220, reach: 20, hitsAir: false }],
  phoenix: [
    'avatar_of_vengeance',
    '复仇天神',
    'Avatar of Vengeance',
    { hp: 775, damage: 46, reach: 130, flying: false, hitsAir: true },
  ],
} as const satisfies Record<Kind, Entry>

export const wildUnits = { orc: orcs, nightelf: elves }
function specs<T extends Record<Kind, Entry>>(table: T) {
  return Object.fromEntries(
    (Object.keys(table) as Kind[]).map((k) => [k, { id: table[k][0], ...table[k][3] }]),
  ) as { [K in Kind]: UnitType & { id: T[K][0] } }
}
export const orcUnits = specs(orcs)
export const elfUnits = specs(elves)

export const wildTech = {
  meleeAtk: ['钢铁近战武器', 'Steel Melee Weapons', '自然力量', 'Strength of the Wild'],
  rangedAtk: ['钢铁远程武器', 'Steel Ranged Weapons', '月之力量', 'Strength of the Moon'],
  plateArmor: ['钢铁护甲', 'Steel Unit Armor', '强化兽皮', 'Reinforced Hides'],
  leatherArmor: ['强化兽皮', 'Reinforced Hides', '月之护甲', 'Moon Armor'],
  lumber: ['掠夺', 'Pillage', '自然祝福', "Nature's Blessing"],
  masonry: ['强化防御', 'Reinforced Defenses', '井水涌流', 'Well Spring'],
  defend: ['狂战士力量', 'Berserker Strength', '月刃', 'Moon Glaive'],
  longRifles: ['巨魔再生', 'Troll Regeneration', '改良弓箭', 'Improved Bows'],
  animalWar: ['战鼓升级', 'War Drums', '利爪印记', 'Mark of the Claw'],
  priestTrain: ['巫医训练', 'Witch Doctor Training', '利爪德鲁伊训练', 'Druid of the Claw Training'],
  sorcTrain: ['萨满训练', 'Shaman Training', '猛禽德鲁伊训练', 'Druid of the Talon Training'],
  controlMagic: ['灵魂行者训练', 'Spirit Walker Training', '驱逐魔法', 'Abolish Magic'],
  flak: ['烈焰液体', 'Liquid Fire', '角鹰兽驯服', 'Hippogryph Taming'],
  barrage: ['粉碎', 'Pulverize', '硬化皮肤', 'Hardened Skin'],
  siegecraft: ['燃烧之油', 'Burning Oil', '锋锐之刃', 'Vorpal Blades'],
  stormHammers: ['浸毒长矛', 'Envenomed Spears', '腐蚀吐息', 'Corrosive Breath'],
} as const satisfies Record<UpgradeId, [string, string, string, string]>
export function techLabel(side: WildSide, id: UpgradeId): [string, string] {
  const [a, b, c, d] = wildTech[id]
  return side === 'orc' ? [a, b] : [c, d]
}
