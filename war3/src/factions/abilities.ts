import type { Faction, UpgradeId } from './types.ts'
import type { Kind } from './shared.ts'

type Copy = [string, string]
type Ability = {
  roles: Kind[]
  target: 'point' | 'enemy' | 'ally' | 'self'
  slot: number
  key: string
  name: Copy
  help: Copy
  mana: number
  reserve: number
  souls: number
  range: number
  radius: number
  cd: number
  index: number
  research?: [UpgradeId, number]
}
function skill(
  roles: Kind[],
  slot: number,
  key: string,
  name: Copy,
  help: Copy,
  options: Partial<Omit<Ability, 'roles' | 'slot' | 'key' | 'name' | 'help'>> = {},
): Ability {
  return {
    roles,
    slot,
    key,
    name,
    help,
    target: 'self',
    mana: 0,
    reserve: 0,
    souls: 0,
    range: 0,
    radius: 22,
    cd: 0,
    index: 0,
    ...options,
  }
}
const abilities = {
  call_to_arms: skill(
    ['worker'],
    11,
    'c',
    ['全民皆兵', 'Call to Arms'],
    ['农民转化为民兵 45 秒', 'Transform Peasant into Militia (45s)'],
  ),
  back_to_work: skill(
    ['militia'],
    11,
    'w',
    ['恢复劳作', 'Back to Work'],
    ['变回农民继续采集建造', 'Return Militia to Peasant'],
  ),
  defend: skill(
    ['guard'],
    8,
    'd',
    ['防御姿态', 'Defend'],
    ['减少 50% 穿刺伤害，移速略降', 'Halve piercing damage at reduced speed.'],
    { research: ['defend', 1] },
  ),
  heal: skill(
    ['priest'],
    8,
    'e',
    ['治疗', 'Heal'],
    ['自动或手动治疗友军 25 生命', 'Heal friendly unit 25 HP'],
    { mana: 5, range: 180, target: 'ally' },
  ),
  dispel: skill(
    ['priest'],
    9,
    'd',
    ['驱散魔法', 'Dispel Magic'],
    ['驱散区域负面状态并重创召唤物', 'Dispel debuffs and damage summons'],
    { mana: 75, range: 200, radius: 90, target: 'point', research: ['priestTrain', 1] },
  ),
  inner_fire: skill(
    ['priest'],
    10,
    'f',
    ['心灵之火', 'Inner Fire'],
    ['友军攻击 +10%、护甲 +5', '+10% damage and +5 armor'],
    { mana: 35, range: 180, target: 'ally', research: ['priestTrain', 2] },
  ),
  slow: skill(
    ['sorceress'],
    8,
    'w',
    ['减速', 'Slow'],
    ['降低敌军移速与攻速', 'Slow enemy movement and attack speed'],
    { mana: 50, range: 180, target: 'enemy' },
  ),
  invis: skill(
    ['sorceress'],
    9,
    'i',
    ['隐形术', 'Invisibility'],
    ['隐身友军 30 秒', 'Turn an ally invisible for 30s'],
    { mana: 50, range: 180, target: 'ally', research: ['sorcTrain', 1] },
  ),
  polymorph: skill(
    ['sorceress'],
    10,
    'o',
    ['变形术', 'Polymorph'],
    ['将敌军变成绵羊 15 秒', 'Turn an enemy into a sheep for 15s'],
    { mana: 220, range: 180, target: 'enemy', research: ['sorcTrain', 2] },
  ),
  spell_steal: skill(
    ['breaker'],
    8,
    't',
    ['法术窃取', 'Spell Steal'],
    ['盗取魔法效果并造成额外伤害', 'Steal buffs and burn target'],
    { range: 180, cd: 10, target: 'enemy' },
  ),
  flare: skill(
    ['mortar'],
    8,
    'f',
    ['照明弹', 'Flare'],
    ['照亮目标区域 15 秒', 'Reveal the target area for 15s'],
    { range: 500, radius: 220, cd: 20, target: 'point' },
  ),
  cloud: skill(
    ['dragonhawk'],
    8,
    'c',
    ['迷雾之云', 'Cloud'],
    ['使区域内敌方防御塔无法攻击', 'Silence towers for 15s'],
    { range: 220, radius: 105, cd: 25, index: 1, target: 'point' },
  ),
  shackles: skill(
    ['dragonhawk'],
    9,
    'e',
    ['空中锁链', 'Aerial Shackles'],
    ['束缚并伤害敌人', 'Bind and damage target enemy'],
    { range: 200, cd: 15, target: 'enemy' },
  ),
  drums: skill(
    ['guard', 'knight', 'keep'],
    6,
    'v',
    ['战鼓', 'War Drums'],
    ['附近部队攻击加速九秒', 'Nearby troops attack faster for 9s.'],
    { reserve: 2, cd: 18, index: 3, radius: 145 },
  ),
  totem: skill(
    ['altar', 'priest'],
    6,
    'v',
    ['幽灵狼图腾', 'Spirit Wolf Totem'],
    ['召唤两头幽灵狼，持续二十二秒', 'Call two Spirit Wolves for 22s.'],
    { reserve: 3, cd: 24, index: 3 },
  ),
  dew: skill(
    ['farm', 'keep', 'priest'],
    6,
    'v',
    ['月亮井回复', 'Replenish Mana & Life'],
    ['附近友军恢复95生命和40法力', 'Nearby troops gain 95 health and 40 mana.'],
    { reserve: 2, cd: 14, index: 3, radius: 156 },
  ),
  thorns: skill(
    ['archer', 'sorceress'],
    6,
    'v',
    ['纠缠藤网', 'Entangling Net'],
    ['束缚敌军1.5秒，造成36伤害', 'Bind troops for 1.5s and deal 36 damage.'],
    { reserve: 3, cd: 17, index: 3, range: 195, radius: 78, target: 'point' },
  ),
  feast: skill(
    ['guard', 'knight'],
    6,
    'v',
    ['吞食尸体', 'Cannibalize'],
    [
      '每名受伤的食尸鬼或憎恶消耗 1 个灵魂回复 100 生命',
      'Each wounded Ghoul or Abomination spends 1 soul to restore 100 HP.',
    ],
    { souls: 1, cd: 10 },
  ),
  wail: skill(
    ['sorceress'],
    6,
    'v',
    ['女妖哀嚎', 'Banshee Wail'],
    ['震慑附近敌军 2 秒并造成 45 伤害', 'Stun nearby foes for 2s and deal 45 damage.'],
    { mana: 60, souls: 1, cd: 14, radius: 120 },
  ),
  raise: skill(
    ['keep', 'altar', 'priest'],
    6,
    'v',
    ['操纵死尸', 'Raise Dead'],
    ['消耗 2 个灵魂唤起两名骷髅战士，持续 30 秒。', 'Spend 2 souls to raise two Skeleton Warriors for 30s.'],
    { souls: 2, cd: 12 },
  ),
}
export type AbilityId = keyof typeof abilities

const FACTION_SKILL_TEXT: Partial<Record<Faction, Partial<Record<AbilityId, [Copy, Copy]>>>> = {
  undead: {
    defend: [
      ['食尸鬼狂热', 'Ghoul Frenzy'],
      ['抵挡 50% 穿刺伤害，移速略降', 'Halve piercing damage at reduced speed.'],
    ],
    heal: [
      ['邪恶修补', 'Unholy Mending'],
      ['自动或手动治疗友方亡灵 25 生命', 'Heal allied Undead for 25 HP'],
    ],
    dispel: [
      ['残废', 'Cripple'],
      ['驱散负面状态并重创召唤物', 'Dispel debuffs and damage summons'],
    ],
    inner_fire: [
      ['邪恶狂热', 'Unholy Frenzy'],
      ['友军攻击 +10%、护甲 +5', '+10% damage and +5 armor'],
    ],
    slow: [
      ['诅咒', 'Curse'],
      ['降低敌军移速与攻速', 'Slow enemy movement and attack speed'],
    ],
    invis: [
      ['反魔法外壳', 'Anti-magic Shell'],
      ['隐匿并保护友军 30 秒', 'Shield and conceal an ally for 30s'],
    ],
    polymorph: [
      ['占据', 'Possession'],
      ['瘫痪敌军 15 秒', 'Disable an enemy for 15s'],
    ],
    spell_steal: [
      ['灵魂触摸', 'Spirit Touch'],
      ['吸取魔法效果并造成额外伤害', 'Steal buffs and burn target'],
    ],
    flare: [
      ['疾病云雾', 'Disease Cloud'],
      ['照亮并笼罩目标区域 15 秒', 'Reveal target area for 15s'],
    ],
    cloud: [
      ['吞噬魔法', 'Devour Magic'],
      ['封锁区域内敌方防御塔 15 秒', 'Silence enemy towers for 15s'],
    ],
    shackles: [
      ['毁灭之球', 'Orb of Annihilation'],
      ['束缚并重创目标敌人', 'Bind and damage target enemy'],
    ],
  },
  orc: {
    defend: [
      ['狂战姿态', 'Berserker Stance'],
      ['抵挡 50% 穿刺伤害，移速略降', 'Halve piercing damage at reduced speed.'],
    ],
    heal: [
      ['治疗守卫', 'Healing Ward'],
      ['自动或手动治疗友军 25 生命', 'Heal friendly unit 25 HP'],
    ],
    dispel: [
      ['消魔', 'Disenchant'],
      ['驱散区域负面状态并重创召唤物', 'Dispel debuffs and damage summons'],
    ],
    inner_fire: [
      ['嗜血术', 'Bloodlust'],
      ['友军攻击 +10%、护甲 +5', '+10% damage and +5 armor'],
    ],
    slow: [
      ['净化', 'Purge'],
      ['减速敌军并削弱攻速', 'Slow enemy movement and attack speed'],
    ],
    invis: [
      ['闪电护盾', 'Lightning Shield'],
      ['隐匿并保护友军 30 秒', 'Conceal and shield an ally for 30s'],
    ],
    polymorph: [
      ['静止陷阱', 'Stasis Trap'],
      ['瘫痪敌军 15 秒', 'Incapacitate an enemy for 15s'],
    ],
    spell_steal: [
      ['灵魂链', 'Spirit Link'],
      ['吸取魔法效果并造成额外伤害', 'Link buffs and damage target'],
    ],
    flare: [
      ['燃烧之油', 'Burning Oil'],
      ['照亮目标区域 15 秒', 'Reveal target area for 15s'],
    ],
    cloud: [
      ['烈焰液体', 'Liquid Fire'],
      ['使区域内敌方防御塔无法攻击', 'Silence enemy towers for 15s'],
    ],
    shackles: [
      ['不稳定化合物', 'Unstable Concoction'],
      ['束缚并重创目标敌人', 'Bind and damage target enemy'],
    ],
  },
  nightelf: {
    defend: [
      ['艾露恩的优雅', "Elune's Grace"],
      ['抵挡 50% 穿刺伤害，移速略降', 'Halve piercing damage at reduced speed.'],
    ],
    heal: [
      ['返老还童', 'Rejuvenation'],
      ['自动或手动治疗友军 25 生命', 'Heal friendly unit 25 HP'],
    ],
    dispel: [
      ['驱逐魔法', 'Abolish Magic'],
      ['驱散区域负面状态并重创召唤物', 'Dispel debuffs and damage summons'],
    ],
    inner_fire: [
      ['咆哮', 'Roar'],
      ['友军攻击 +10%、护甲 +5', '+10% damage and +5 armor'],
    ],
    slow: [
      ['精灵之火', 'Faerie Fire'],
      ['削弱并减速敌军', 'Slow enemy movement and attack speed'],
    ],
    invis: [
      ['影遁', 'Shadowmeld'],
      ['隐身友军 30 秒', 'Turn an ally invisible for 30s'],
    ],
    polymorph: [
      ['飓风', 'Cyclone'],
      ['卷起并瘫痪敌军 15 秒', 'Trap an enemy in a cyclone for 15s'],
    ],
    spell_steal: [
      ['驱逐魔法', 'Abolish Magic'],
      ['盗取魔法效果并造成额外伤害', 'Strip buffs and burn target'],
    ],
    flare: [
      ['猫头鹰侦察', 'Owl Scout'],
      ['照亮目标区域 15 秒', 'Reveal target area for 15s'],
    ],
    cloud: [
      ['法力耀斑', 'Mana Flare'],
      ['封锁区域内敌方防御塔 15 秒', 'Silence enemy towers for 15s'],
    ],
    shackles: [
      ['相位冲击', 'Phase Shift Strike'],
      ['束缚并伤害敌人', 'Bind and damage target enemy'],
    ],
  },
}

// Human support skills historically have unrestricted range and no active cooldown.
function makeBook(side: Faction) {
  const overrides = FACTION_SKILL_TEXT[side]
  const entries = new Map<Kind, Map<AbilityId, Ability>>()
  for (const id of Object.keys(abilities) as AbilityId[]) {
    const a = abilities[id]
    if (side !== 'undead' && a.souls) continue
    if (a.reserve && side !== (id === 'drums' || id === 'totem' ? 'orc' : 'nightelf')) continue
    const ov = overrides?.[id]
    const base = ov ? { ...a, name: ov[0], help: ov[1] } : a
    const spec = side !== 'human' ? base : { ...base, range: 0, cd: 0 }
    for (const role of a.roles) {
      if (!entries.has(role)) entries.set(role, new Map())
      entries.get(role)!.set(id, spec)
    }
  }
  return entries
}
const books = {
  human: makeBook('human'),
  undead: makeBook('undead'),
  orc: makeBook('orc'),
  nightelf: makeBook('nightelf'),
}
const empty = new Map<AbilityId, Ability>()
export const skillsFor = (unit: { kind: Kind; faction: Faction }): ReadonlyMap<AbilityId, Ability> =>
  books[unit.faction].get(unit.kind) ?? empty
