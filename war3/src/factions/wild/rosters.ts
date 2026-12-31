import type { Kind } from '../shared.ts'
import type { UnitType } from '../roles.ts'
import type { Faction, UpgradeId } from '../types.ts'

export const orcHeroes = ['tusk', 'tempest', 'packmaster', 'anvil'] as const
export const elfHeroes = ['starling', 'briar', 'lunarch', 'vesper'] as const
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
    ['烬牙营地', 'Cinderjaw Camp'],
    ['火脊要塞', 'Firecrest Hold'],
    ['赤岩王座', 'Redstone Throne'],
  ],
  nightelf: [
    ['星枝古树', 'Starbough Tree'],
    ['暮光圣林', 'Twilight Grove'],
    ['天穹树冠', 'Astral Canopy'],
  ],
} as const
export const resource: Record<WildSide, [string, string]> = {
  orc: ['战意', 'Fury'],
  nightelf: ['月露', 'Dew'],
} as const
export const reserveCap = 12
type Entry = [string, string, string, Omit<UnitType, 'id'>?]
const orcs = {
  keep: ['cinder_camp', ...wildHalls.orc[0]],
  altar: ['oath_pyre', '誓火祭坛', 'Oath Pyre'],
  barracks: ['war_lodge', '战斧营', 'Axe Lodge'],
  mill: ['timber_yard', '伐木场', 'Timber Yard'],
  blacksmith: ['slag_forge', '熔渣炉', 'Slag Forge'],
  scout_tower: ['lookout', '瞭望台', 'Lookout'],
  tower: ['spear_tower', '投矛塔', 'Spear Tower'],
  cannon_tower: ['pitch_tower', '沥青塔', 'Pitch Tower'],
  arcane_tower: ['storm_pole', '风暴图腾', 'Storm Totem'],
  vault: ['caravan', '行商营', 'Caravan'],
  sanctum: ['smoke_tent', '烟灵帐', 'Smoke Lodge'],
  workshop: ['ram_yard', '战兽栏', 'Ram Yard'],
  aviary: ['crag', '焚岩巢', 'Cinder Crag'],
  farm: ['hide_tent', '兽皮帐', 'Hide Tent'],
  mine: ['mine', '金矿', 'Gold Mine'],
  grove: ['grove', '林场', 'Timber Grove'],
  hero: ['chieftain', '酋长', 'Chieftain'],
  worker: ['hauler', '搬运工', 'Hauler', { hp: 112 }],
  militia: ['pit_fighter', '斗士', 'Pit Fighter', { damage: 15 }],
  guard: ['cleaver', '劈斧兵', 'Cleaver', { hp: 255, damage: 19 }],
  archer: ['javelin', '掷矛手', 'Javelineer', { hp: 160, damage: 21, reach: 110 }],
  knight: ['wolf_rider', '狼骑兵', 'Wolf Rider', { damage: 35, hp: 465 }],
  priest: ['bone_mender', '巫医', 'Bonemender'],
  sorceress: ['storm_voice', '风语者', 'Storm Voice'],
  breaker: ['ironhide', '重甲卫', 'Ironhide', { hp: 360 }],
  copter: ['red_kite', '赤隼', 'Red Kite'],
  mortar: ['firepot', '火罐手', 'Firepot', { damage: 42 }],
  tank: ['ramhorn', '攻城犀', 'Ramhorn', { hp: 540 }],
  ballista: ['skewer', '穿刺弩', 'Skewer'],
  gryphon: ['ash_drake', '烬翼龙', 'Ash Drake', { damage: 39 }],
  dragonhawk: ['razorwing', '刀翼鹫', 'Razorwing'],
  elemental: ['ember_wolf', '焰狼', 'Ember Wolf', { hp: 190, damage: 20, reach: 18, hitsAir: false }],
  phoenix: [
    'slag_giant',
    '熔岩巨人',
    'Slag Giant',
    { hp: 890, damage: 51, reach: 30, flying: false, hitsAir: false },
  ],
} as const satisfies Record<Kind, Entry>
const elves = {
  keep: ['starbough', ...wildHalls.nightelf[0]],
  altar: ['moon_dais', '月辉祭坛', 'Moon Dais'],
  barracks: ['thorn_hall', '棘叶庭', 'Thorn Hall'],
  mill: ['weave', '织枝坊', 'Branchweave'],
  blacksmith: ['moon_forge', '月银炉', 'Silver Forge'],
  scout_tower: ['perch', '观星台', 'Perch'],
  tower: ['thorn_spire', '荆棘塔', 'Thorn Spire'],
  cannon_tower: ['seed_spire', '裂果塔', 'Seed Spire'],
  arcane_tower: ['star_spire', '星芒塔', 'Star Spire'],
  vault: ['bower', '林间集市', 'Bower'],
  sanctum: ['glade', '星语林', 'Whisper Glade'],
  workshop: ['seed_lab', '育种园', 'Seed Garden'],
  aviary: ['aerie', '翠羽巢', 'Jade Aerie'],
  farm: ['dew_pool', '月露池', 'Dew Pool'],
  mine: ['mine', '金矿', 'Gold Mine'],
  grove: ['grove', '林场', 'Timber Grove'],
  hero: ['warden_scion', '星裔', 'Scion'],
  worker: ['spark', '星火灵', 'Spark', { hp: 85 }],
  militia: ['sapling', '幼树卫', 'Sapling'],
  guard: ['leafguard', '叶卫', 'Leafguard', { hp: 190, reach: 46 }],
  archer: ['longbow', '长弓手', 'Longbow', { hp: 138, damage: 22, reach: 155 }],
  knight: ['panther', '夜豹骑', 'Panther Rider', { damage: 34 }],
  priest: ['bloom', '花语者', 'Bloomkeeper'],
  sorceress: ['seer', '星术师', 'Starseer'],
  breaker: ['hushblade', '寂刃', 'Hushblade'],
  copter: ['moon_owl', '月枭', 'Moon Owl'],
  mortar: ['seed_slinger', '抛种者', 'Seed Slinger', { reach: 215 }],
  tank: ['barkback', '树甲巨卫', 'Barkback'],
  ballista: ['thornbow', '刺藤弩', 'Thornbow'],
  gryphon: ['jade_wyrm', '翠羽龙', 'Jade Wyrm', { reach: 135 }],
  dragonhawk: ['moth', '蝶龙', 'Moth Drake'],
  elemental: ['dusk_cat', '暮影猫', 'Dusk Lynx', { hp: 220, reach: 20, hitsAir: false }],
  phoenix: [
    'alabaster',
    '银角神鹿',
    'Silver Stag',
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
  meleeAtk: ['血斧', 'Bloodsteel', '月刃', 'Moonsteel'],
  rangedAtk: ['倒钩', 'Barbs', '星羽', 'Starflight'],
  plateArmor: ['铁皮', 'Iron Shell', '树皮', 'Barkskin'],
  leatherArmor: ['鳞甲', 'Scales', '羽衣', 'Featherweave'],
  lumber: ['重载', 'Heavy Loads', '共生', 'Symbiosis'],
  masonry: ['铁桩', 'Iron Stakes', '盘根', 'Deep Roots'],
  defend: ['盾墙', 'Shield Wall', '叶盾', 'Leaf Ward'],
  longRifles: ['强掷', 'Far Throw', '远瞄', 'Far Sight'],
  animalWar: ['兽血', 'Beastblood', '荒野之心', 'Wild Heart'],
  priestTrain: ['药术', 'Medicine', '花语', 'Bloomcraft'],
  sorcTrain: ['风语', 'Windcraft', '星语', 'Starlore'],
  controlMagic: ['破咒', 'Hexbreaker', '魔刃', 'Null Edge'],
  flak: ['裂羽', 'Razor Plumes', '飞羽', 'Split Feather'],
  barrage: ['震地', 'Tremor', '散刺', 'Briars'],
  siegecraft: ['攻城尖刺', 'War Spikes', '强弩', 'Thorncraft'],
  stormHammers: ['跳焰', 'Wildfire', '跳电', 'Arc Light'],
} as const satisfies Record<UpgradeId, [string, string, string, string]>
export function techLabel(side: WildSide, id: UpgradeId): [string, string] {
  const [a, b, c, d] = wildTech[id]
  return side === 'orc' ? [a, b] : [c, d]
}
