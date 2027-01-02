import {
  HERO_DEFS,
  ITEM_DEFS,
  UPGRADE_DEFS,
  foodCost,
  stats,
  unitMeta,
  type Kind,
  type UpgradeId,
} from '../game.ts'
import { championsBySide, itemsFor, type Faction } from '../factions/index.ts'
import { skillsFor } from '../factions/abilities.ts'
import { producer, researchSite } from '../factions/roles.ts'
import { definition } from '../factions/roster.ts'
import { tombInfo, tombResearch, tombTech } from '../factions/undead/index.ts'
import { factionNames, resource, techLabel, wildSide } from '../factions/wild/rosters.ts'
import { applyCustomIcon } from '../icons.ts'
import { $, sound, t } from '../preferences.ts'
import { courtArt, humanSpellArt, staticPortrait, wildArt } from '../scene/portraitArt.ts'
import { sprite } from '../view.ts'
import { itemInfo, tile } from './common.ts'
import type { createLabels } from './labels.ts'
import { researchInfo, wildInfo } from './wild.ts'

type ExploreTab = 'overview' | 'heroes' | 'units' | 'buildings' | 'tech'

const FACTIONS: readonly Faction[] = ['human', 'undead', 'orc', 'nightelf']
const TABS: readonly ExploreTab[] = ['overview', 'heroes', 'units', 'buildings', 'tech']

const UNIT_ORDER: readonly Kind[] = [
  'worker',
  'militia',
  'guard',
  'archer',
  'knight',
  'priest',
  'sorceress',
  'breaker',
  'copter',
  'mortar',
  'tank',
  'ballista',
  'gryphon',
  'dragonhawk',
  'elemental',
  'phoenix',
]

const BUILDING_ORDER: readonly Kind[] = [
  'keep',
  'farm',
  'altar',
  'barracks',
  'mill',
  'blacksmith',
  'scout_tower',
  'tower',
  'cannon_tower',
  'arcane_tower',
  'vault',
  'sanctum',
  'workshop',
  'aviary',
]

const HUMAN_BUILDING_INFO: Partial<Record<Kind, [string, string]>> = {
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
}

const HUMAN_UNIT_INFO: Partial<Record<Kind, [string, string]>> = {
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

const OVERVIEW_COPY: Record<
  Faction,
  {
    subtitle: [string, string]
    summary: [string, string]
    traits: [string, string][]
    tiers: [string, string][]
  }
> = {
  human: {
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
  undead: {
    subtitle: ['幽冥王庭 · 灵魂与黑夜掌控', 'Night Court · Souls & Nocturnal Mastery'],
    summary: [
      '依赖灵魂回收与仪式建造的亡灵阵营。守墓人启动仪式后即可离开，王庭与墓园持续治疗附近友军并在黑夜中拥有更远视野。',
      'A soul-harvesting faction of self-completing rituals. Gravetenders channel gold in place, while Courts and Graveyards heal nearby allies and thrive at night.',
    ],
    traits: [
      ['仪式建造：守墓人到达工地启动仪式后即可自由离开。', 'Ritual Construction: Structures finish themselves once started.'],
      ['灵魂储备（上限 12）：附近地面部队阵亡产魂，按 V 唤起游魂或吞魂。', 'Souls (cap 12): Nearby deaths yield souls for Shades, Feast, and Wail.'],
      ['圣域自愈：王庭(180)与墓园(125)范围内友军每秒回复 4 生命。', 'Sanctuary Healing: Courts & Graveyards restore 4 HP/s nearby.'],
      ['夜行优势：亡灵部队在夜间反而拥有更远的视野范围。', 'Night Vision: Undead units see farther after dusk.'],
    ],
    tiers: [
      ['守墓人驻矿采金、骷髅卫士、骸弓手与第 1 位英雄', 'Gravetenders, Boneguards, Hollow Bows & 1st Hero'],
      ['解锁哀歌教堂、缝骨工坊与第 2 位英雄', 'Unlocks Chapel, Boneworks & 2nd Hero'],
      ['解锁龙墓、冥骑士、甲冢虫与第 3 位英雄', 'Unlocks Dragon Tomb, Grave Riders, Beetles & 3rd Hero'],
    ],
  },
  orc: {
    subtitle: ['烬牙氏族 · 狂战与掠夺战意', 'Cinderjaw Clans · Plunder & Fury'],
    summary: [
      '极具侵略性的氏族阵营。伐木与攻击敌方建筑均可积攒战意，高生命前排与狼骑兵配合战鼓与焰狼图腾能打出极强压制力。',
      'An aggressive clan fueled by Fury. Lumber deliveries and raiding enemy buildings earn Fury to power War Drums and Wolf Totems.',
    ],
    traits: [
      ['战意系统（上限 12）：每次交回木材或攻击敌方建筑获得战意。', 'Fury (cap 12): Earned from lumber deliveries and hitting enemy buildings.'],
      ['掠夺经济：部队每次攻击敌方建筑额外掠夺 2 黄金。', 'Plunder: Every troop hit against an enemy building yields +2 gold.'],
      ['战鼓与图腾：按 V 消耗战意加速友军或召唤焰狼作战。', 'War Drums & Wolf Totem: Spend Fury for haste or Ember Wolves.'],
      ['厚重前排：搬运工、劈斧兵、重甲卫与攻城犀拥有更高生命值。', 'Durable Roster: Beefier Haulers, Cleavers, Ironhides, and Ramhorns.'],
    ],
    tiers: [
      ['搬运工、劈斧兵、掷矛手与第 1 位英雄', 'Haulers, Cleavers, Javelineers & 1st Hero'],
      ['解锁烟灵帐、战兽栏与第 2 位英雄', 'Unlocks Smoke Lodge, Ram Yard & 2nd Hero'],
      ['解锁焚岩巢、狼骑兵、攻城犀与第 3 位英雄', 'Unlocks Cinder Crag, Wolf Riders, Ramhorns & 3rd Hero'],
    ],
  },
  nightelf: {
    subtitle: ['星枝秘境 · 月露与暗夜游击', 'Starbough Enclave · Dew & Lunar Mobility'],
    summary: [
      '灵动优雅的森林守望者。星火灵可在林场原地采木，星枝古树与月露池自动积攒月露并在夜晚加快恢复与扩大视野。',
      'Graceful forest guardians. Sparks channel groves directly, while Trees and Dew Pools gather Dew faster at night to sustain agile skirmishers.',
    ],
    traits: [
      ['共生采木：星火灵在林场原地采集木材，无需往返搬运。', 'Grove Channeling: Sparks harvest lumber directly at Timber Groves.'],
      ['月露系统（上限 12）：古树与月露池自动积攒月露，夜间更快。', 'Dew (cap 12): Collected passively by Trees & Dew Pools, faster at night.'],
      ['暗夜庇护：夜间视野扩大，脱离战斗的友军持续回复生命。', 'Night Grace: Extended sight and out-of-combat HP regeneration at night.'],
      ['涌泉与棘网：按 V 消耗月露治疗回蓝，或束缚敌军部队。', 'Dewspring & Briar Net: Spend Dew to restore allies or bind enemies.'],
    ],
    tiers: [
      ['星火灵、叶卫、长弓手与第 1 位英雄', 'Sparks, Leafguards, Longbows & 1st Hero'],
      ['解锁星语林、育种园与第 2 位英雄', 'Unlocks Whisper Glade, Seed Garden & 2nd Hero'],
      ['解锁翠羽巢、夜豹骑、树甲巨卫与第 3 位英雄', 'Unlocks Jade Aerie, Panther Riders, Barkbacks & 3rd Hero'],
    ],
  },
}

const el = <K extends keyof HTMLElementTagNameMap>(tag: K, className = '', text?: string) => {
  const node = document.createElement(tag)
  if (className) node.className = className
  if (text !== undefined) node.textContent = text
  return node
}

function applyIcon(target: HTMLElement, side: Faction, key: string) {
  target.className = 'ex-ico'
  target.removeAttribute('style')
  delete target.dataset.portrait
  if (wildSide(side) && wildArt(target, side, key)) return
  if (side === 'undead' && courtArt(target, key)) return
  if (staticPortrait(target, key)) return
  if (humanSpellArt(target, key)) return
  if (['keep', 'barracks', 'altar', 'tower', 'farm', 'mine', 'grove'].includes(key)) {
    tile(target, ...sprite(key as 'keep' | 'barracks' | 'altar' | 'tower' | 'farm' | 'mine' | 'grove'))
    return
  }
  if (key === 'siegecraft') {
    tile(target, 'icons', 11)
    return
  }
  applyCustomIcon(target, key)
}

function makeChips(container: HTMLElement, items: [string, string?][]) {
  for (const [text, cls] of items) {
    if (!text) continue
    container.append(el('span', cls ? 'ex-chip ' + cls : 'ex-chip', text))
  }
}

export function createExplore(labels: ReturnType<typeof createLabels>, closeDialog: () => void) {
  let faction: Faction = 'human'
  let tab: ExploreTab = 'overview'

  const { kindName } = labels

  function buildingDesc(side: Faction, k: Kind) {
    if (wildSide(side)) return wildInfo(side, k)
    if (side === 'undead' && tombInfo[k]) return t(...tombInfo[k]!)
    return HUMAN_BUILDING_INFO[k] ? t(...HUMAN_BUILDING_INFO[k]!) : ''
  }

  function unitDesc(side: Faction, k: Kind) {
    if (wildSide(side)) return wildInfo(side, k) || (HUMAN_UNIT_INFO[k] ? t(...HUMAN_UNIT_INFO[k]!) : '')
    if (side === 'undead' && tombInfo[k]) return t(...tombInfo[k]!)
    return HUMAN_UNIT_INFO[k] ? t(...HUMAN_UNIT_INFO[k]!) : ''
  }

  function buildingReqLabel(k: Kind) {
    switch (k) {
      case 'sanctum':
        return t('需 II 阶主城', 'Tier II Hall')
      case 'workshop':
        return t('需 II 阶 + 铁匠/熔炉', 'Tier II + Forge')
      case 'aviary':
        return t('需 III 阶 + 伐木场', 'Tier III + Mill')
      case 'cannon_tower':
        return t('需车间/工坊', 'Workshop')
      default:
        return ''
    }
  }

  function unitReqLabel(kind: Kind) {
    switch (kind) {
      case 'knight':
        return t('需 III 阶 + 锻造', 'Tier III + Forge')
      case 'tank':
        return t('需 III 阶主城', 'Tier III Hall')
      case 'ballista':
        return t('需攻城术研究', 'Siegecraft')
      default:
        return ''
    }
  }

  function renderOverview(body: HTMLElement, side: Faction) {
    const info = OVERVIEW_COPY[side]
    const heroCard = el('div', 'ex-overview-hero')
    const emblem = el('div', 'ex-overview-emblem')
    applyIcon(emblem, side, 'keep')
    const head = el('div', 'ex-overview-head')
    head.append(el('h3', '', t(...factionNames[side])))
    head.append(el('div', 'ex-sub', t(...info.subtitle)))
    head.append(el('p', '', t(...info.summary)))
    heroCard.append(emblem, head)
    body.append(heroCard)

    const statsBar = el('div', 'ex-counters')
    const counters: [string, string][] = [
      ['4', t('英雄', 'Heroes')],
      ['16', t('技能', 'Hero Spells')],
      [String(UNIT_ORDER.length), t('单位', 'Units')],
      [String(BUILDING_ORDER.length), t('建筑', 'Buildings')],
      [String(Object.keys(UPGRADE_DEFS).length), t('科技', 'Upgrades')],
      [String(itemsFor(side).length), t('商店物品', 'Shop Items')],
    ]
    for (const [num, label] of counters) {
      const box = el('div', 'ex-counter')
      box.append(el('b', '', num), el('span', '', label))
      statsBar.append(box)
    }
    body.append(statsBar)

    body.append(el('h4', 'ex-section-title', t('阵营特性与机制', 'Faction Mechanics & Identity')))
    const traitList = el('div', 'ex-trait-grid')
    for (const line of info.traits) {
      traitList.append(el('div', 'ex-trait-card', t(...line)))
    }
    body.append(traitList)

    body.append(el('h4', 'ex-section-title', t('主城科技阶段', 'Main Hall Progression')))
    const tierGrid = el('div', 'ex-tier-grid')
    info.tiers.forEach((unlocks, idx) => {
      const tier = idx + 1
      const card = el('div', 'ex-tier-card')
      const badge = el('div', 'ex-tier-badge', 'TIER ' + ['I', 'II', 'III'][idx])
      const title = el('b', '', kindName('keep', tier, undefined, side))
      const desc = el('p', '', t(...unlocks))
      card.append(badge, title, desc)
      tierGrid.append(card)
    })
    body.append(tierGrid)
  }

  function renderHeroes(body: HTMLElement, side: Faction) {
    const grid = el('div', 'ex-grid ex-grid-heroes')
    for (const hc of championsBySide[side]) {
      const def = HERO_DEFS[hc]
      const card = el('article', 'ex-card ex-hero-card')
      const top = el('div', 'ex-card-head')
      const ico = el('div')
      applyIcon(ico, side, hc)
      const meta = el('div', 'ex-card-title')
      meta.append(el('h4', '', t(def.zh, def.en)))
      meta.append(el('div', 'ex-card-sub', t(def.traitZh, def.traitEn)))
      top.append(ico, meta)
      card.append(top)

      const chips = el('div', 'ex-chips')
      makeChips(chips, [
        ['HP ' + def.hp, 'hp'],
        ['MP ' + def.mana, 'mp'],
        [t('攻 ', 'DMG ') + (def.dmg - def.spread) + '-' + (def.dmg + def.spread)],
        [t('甲 ', 'ARM ') + def.armor],
        [def.ranged ? t('远程 ', 'Ranged ') + def.reach : t('近战 ', 'Melee ') + def.reach],
        [t('移速 ', 'SPD ') + def.speed],
        [t('力 ', 'STR ') + def.str + ' (+' + def.strPerLv + ')', 'attr'],
        [t('敏 ', 'AGI ') + def.agi + ' (+' + def.agiPerLv + ')', 'attr'],
        [t('智 ', 'INT ') + def.int + ' (+' + def.intPerLv + ')', 'attr'],
      ])
      card.append(chips)

      const spellsEl = el('div', 'ex-spells')
      for (const sp of def.spells) {
        const spRow = el('div', 'ex-spell-row')
        const spIco = el('div')
        const key = side === 'human' && sp.id === 'phoenix' ? 'phoenix_spell' : sp.id
        applyIcon(spIco, side, key)
        spIco.classList.add('ex-spell-ico')
        const spInfo = el('div', 'ex-spell-info')
        const spTitle = el('div', 'ex-spell-title')
        spTitle.append(el('b', '', t(sp.zh, sp.en) + ' [' + sp.key.toUpperCase() + ']'))
        if (sp.ultimate) spTitle.append(el('span', 'ex-tag ult', t('Lv 6 大招', 'Ult · Lv 6')))
        if (sp.passive) spTitle.append(el('span', 'ex-tag passive', t('被动', 'Passive')))
        else {
          const statsTxt = [
            sp.mana ? sp.mana + ' MP' : '',
            sp.cd ? sp.cd + 's CD' : '',
            sp.range ? t('射程 ', 'Rng ') + sp.range : '',
          ]
            .filter(Boolean)
            .join(' · ')
          if (statsTxt) spTitle.append(el('span', 'ex-spell-meta', statsTxt))
        }
        spInfo.append(spTitle, el('div', 'ex-spell-desc', t(sp.descZh, sp.descEn)))
        spRow.append(spIco, spInfo)
        spellsEl.append(spRow)
      }
      card.append(spellsEl)
      grid.append(card)
    }
    body.append(grid)
  }

  function renderUnits(body: HTMLElement, side: Faction) {
    const grid = el('div', 'ex-grid')
    for (const kind of UNIT_ORDER) {
      const def = definition(kind, side)
      const [, , , , gold, wood, time] = stats[kind]
      const meta = unitMeta[kind]
      const fc = foodCost[kind]
      const card = el('article', 'ex-card')
      const top = el('div', 'ex-card-head')
      const ico = el('div')
      applyIcon(ico, side, kind)
      const titleBox = el('div', 'ex-card-title')
      titleBox.append(el('h4', '', kindName(kind, 1, undefined, side)))
      const from = Object.hasOwn(producer, kind)
        ? kindName(producer[kind as keyof typeof producer], 1, undefined, side)
        : kind === 'militia'
          ? t('工人变身', 'Worker Form')
          : t('英雄召唤', 'Hero Summon')
      const req = unitReqLabel(kind)
      titleBox.append(el('div', 'ex-card-sub', from + (req ? ' · ' + req : '')))
      top.append(ico, titleBox)
      card.append(top)

      const chips = el('div', 'ex-chips')
      makeChips(chips, [
        ['HP ' + def.hp, 'hp'],
        [def.damage ? t('攻 ', 'DMG ') + def.damage + (meta.attackType ? ' ' + meta.attackType : '') : ''],
        [t('甲 ', 'ARM ') + meta.armor + ' ' + meta.armorType],
        [def.reach ? t('射程 ', 'Rng ') + def.reach : ''],
        [t('速 ', 'SPD ') + (def.speed ?? 56)],
        [gold ? gold + 'g' : '', 'gold'],
        [wood ? wood + 'w' : '', 'wood'],
        [fc ? fc + t(' 人口', ' food') : ''],
        [time ? time + 's' : ''],
        [def.flying ? t('飞行', 'Flying') : '', 'tag'],
        [def.hitsAir ? t('对空', 'Hits Air') : '', 'tag'],
        [def.spellImmune ? t('魔免', 'Spell Immune') : '', 'tag'],
        [def.splash ? t('溅射', 'Splash') : '', 'tag'],
        [def.drain ? t('吸血 +' + def.drain, 'Drain +' + def.drain) : '', 'tag'],
        [def.frost ? t('寒霜减速', 'Frost Slow') : '', 'tag'],
      ])
      card.append(chips)

      const desc = unitDesc(side, kind)
      if (desc) card.append(el('p', 'ex-card-desc', desc))

      const abs = [...skillsFor({ kind, faction: side }).entries()]
      if (abs.length) {
        const list = el('div', 'ex-abilities')
        for (const [, spec] of abs) {
          const row = el('div', 'ex-ability')
          const costs = [
            spec.mana ? spec.mana + ' MP' : '',
            spec.souls ? spec.souls + t(' 灵魂', ' Souls') : '',
            spec.reserve && wildSide(side) ? spec.reserve + ' ' + t(...resource[side]) : '',
            spec.cd ? spec.cd + 's CD' : '',
          ]
            .filter(Boolean)
            .join(' · ')
          row.append(
            el('b', '', t(...spec.name) + ' [' + spec.key.toUpperCase() + ']' + (costs ? ' · ' + costs : '')),
          )
          row.append(el('span', '', t(...spec.help)))
          list.append(row)
        }
        card.append(list)
      }
      grid.append(card)
    }
    body.append(grid)
  }

  function renderBuildings(body: HTMLElement, side: Faction) {
    const grid = el('div', 'ex-grid')
    const trainedBy = new Map<Kind, string[]>()
    for (const [rec, bld] of Object.entries(producer) as [Kind, Kind][]) {
      if (rec === 'hero') continue
      const list = trainedBy.get(bld) ?? []
      list.push(kindName(rec, 1, undefined, side))
      trainedBy.set(bld, list)
    }
    const researchedBy = new Map<Kind, string[]>()
    for (const [upId, site] of Object.entries(researchSite) as [UpgradeId, Kind][]) {
      const list = researchedBy.get(site) ?? []
      const label = wildSide(side)
        ? t(...techLabel(side, upId))
        : side === 'undead'
          ? t(...tombTech[upId])
          : t(UPGRADE_DEFS[upId].zh, UPGRADE_DEFS[upId].en)
      list.push(label)
      researchedBy.set(site, list)
    }

    for (const kind of BUILDING_ORDER) {
      const def = definition(kind, side)
      const [, , , , gold, wood, time] = stats[kind]
      const meta = unitMeta[kind]
      const card = el('article', 'ex-card')
      const top = el('div', 'ex-card-head')
      const ico = el('div')
      applyIcon(ico, side, kind)
      const titleBox = el('div', 'ex-card-title')
      const title =
        kind === 'keep'
          ? [1, 2, 3].map((tr) => kindName('keep', tr, undefined, side)).join(' → ')
          : kindName(kind, 1, undefined, side)
      titleBox.append(el('h4', '', title))
      const req = buildingReqLabel(kind)
      if (req) titleBox.append(el('div', 'ex-card-sub', req))
      top.append(ico, titleBox)
      card.append(top)

      const chips = el('div', 'ex-chips')
      makeChips(chips, [
        ['HP ' + def.hp, 'hp'],
        [t('甲 ', 'ARM ') + meta.armor + ' ' + meta.armorType],
        [def.damage ? t('攻 ', 'DMG ') + def.damage + (meta.attackType ? ' ' + meta.attackType : '') : ''],
        [def.reach ? t('射程 ', 'Rng ') + def.reach : ''],
        [gold ? gold + 'g' : '', 'gold'],
        [wood ? wood + 'w' : '', 'wood'],
        [time ? time + 's' : ''],
        [def.hitsAir ? t('对空', 'Hits Air') : '', 'tag'],
        [def.sanctuary ? t('自愈 ', 'Aura ') + def.sanctuary : '', 'tag'],
      ])
      card.append(chips)

      const desc = buildingDesc(side, kind)
      if (desc) card.append(el('p', 'ex-card-desc', desc))

      const tr = trainedBy.get(kind)
      if (tr?.length) {
        const line = el('div', 'ex-meta-line')
        line.append(el('b', '', t('训练：', 'Trains: ')), document.createTextNode(tr.join(' · ')))
        card.append(line)
      }
      const rs = researchedBy.get(kind)
      if (rs?.length) {
        const line = el('div', 'ex-meta-line')
        line.append(el('b', '', t('研究：', 'Researches: ')), document.createTextNode(rs.join(' · ')))
        card.append(line)
      }
      grid.append(card)
    }
    body.append(grid)
  }

  function renderTech(body: HTMLElement, side: Faction) {
    body.append(el('h4', 'ex-section-title', t('科技升级 (16)', 'Research & Upgrades (16)')))
    const upGrid = el('div', 'ex-grid')
    for (const def of Object.values(UPGRADE_DEFS)) {
      const card = el('article', 'ex-card')
      const top = el('div', 'ex-card-head')
      const ico = el('div')
      applyIcon(ico, side, def.id)
      const titleBox = el('div', 'ex-card-title')
      const name = wildSide(side)
        ? t(...techLabel(side, def.id))
        : side === 'undead'
          ? t(...tombTech[def.id])
          : t(def.zh, def.en)
      titleBox.append(el('h4', '', name))
      titleBox.append(
        el(
          'div',
          'ex-card-sub',
          kindName(researchSite[def.id], 1, undefined, side) +
            (def.reqTier ? ' · ' + t('需 ' + def.reqTier + ' 阶', 'Tier ' + def.reqTier) : ''),
        ),
      )
      top.append(ico, titleBox)
      card.append(top)

      const chips = el('div', 'ex-chips')
      makeChips(chips, [
        [def.gold + 'g', 'gold'],
        [def.wood ? def.wood + 'w' : '', 'wood'],
        [def.time + 's'],
        [def.maxLevel > 1 ? t('最多 ', 'Max ') + def.maxLevel + t(' 级', ' ranks') : t('单次', '1 rank')],
      ])
      card.append(chips)

      const desc = wildSide(side)
        ? researchInfo(side, def.id, (k) => kindName(k, 1, undefined, side))
        : side === 'undead' && tombResearch[def.id]
          ? t(...tombResearch[def.id]!)
          : t(def.descZh, def.descEn)
      card.append(el('p', 'ex-card-desc', desc))
      upGrid.append(card)
    }
    body.append(upGrid)

    const items = itemsFor(side)
    body.append(el('h4', 'ex-section-title', t('商店物品 (' + items.length + ')', 'Shop Items (' + items.length + ')')))
    const itemGrid = el('div', 'ex-grid')
    for (const id of items) {
      const def = ITEM_DEFS[id]
      const meta = itemInfo(id)
      const card = el('article', 'ex-card')
      const top = el('div', 'ex-card-head')
      const ico = el('div', 'ex-ico ex-item-ico', meta.icon)
      const titleBox = el('div', 'ex-card-title')
      titleBox.append(el('h4', '', meta.name))
      titleBox.append(
        el(
          'div',
          'ex-card-sub',
          kindName('vault', 1, undefined, side) + ' · ' + t('需 ' + def.reqTier + ' 阶', 'Tier ' + def.reqTier),
        ),
      )
      top.append(ico, titleBox)
      card.append(top)

      const chips = el('div', 'ex-chips')
      makeChips(chips, [[def.gold + 'g', 'gold'], [t('次数 ', 'Charges ') + def.charges]])
      card.append(chips)
      card.append(el('p', 'ex-card-desc', meta.desc))
      itemGrid.append(card)
    }
    body.append(itemGrid)
  }

  function render() {
    const dlg = $('dialog')
    dlg.classList.add('explore-dialog')
    dlg.dataset.exploreFaction = faction
    dlg.replaceChildren()

    const head = el('div', 'explore-head')
    const titleBar = el('div', 'explore-titlebar')
    titleBar.append(el('h2', '', t('探索阵营图鉴', 'Explore Factions')))
    const closeBtn = el('button', 'explore-close', '×')
    closeBtn.setAttribute('aria-label', t('关闭', 'Close'))
    closeBtn.onclick = () => {
      sound('click')
      closeDialog()
    }
    titleBar.append(closeBtn)
    head.append(titleBar)

    const fBar = el('div', 'explore-factions')
    for (const side of FACTIONS) {
      const b = el('button', side === faction ? 'active' : '', t(...factionNames[side]))
      b.dataset.exploreFaction = side
      b.setAttribute('aria-pressed', String(side === faction))
      b.onclick = () => {
        sound('click')
        faction = side
        render()
      }
      fBar.append(b)
    }
    head.append(fBar)

    const tabLabels: Record<ExploreTab, [string, string]> = {
      overview: ['总览', 'Overview'],
      heroes: ['英雄与技能', 'Heroes & Spells'],
      units: ['部队', 'Units'],
      buildings: ['建筑', 'Buildings'],
      tech: ['科技与物品', 'Tech & Items'],
    }
    const tBar = el('div', 'explore-tabs')
    for (const tb of TABS) {
      const b = el('button', tb === tab ? 'active' : '', t(...tabLabels[tb]))
      b.dataset.exploreTab = tb
      b.setAttribute('aria-pressed', String(tb === tab))
      b.onclick = () => {
        sound('click')
        tab = tb
        render()
      }
      tBar.append(b)
    }
    head.append(tBar)

    const body = el('div', 'explore-body')
    if (tab === 'overview') renderOverview(body, faction)
    else if (tab === 'heroes') renderHeroes(body, faction)
    else if (tab === 'units') renderUnits(body, faction)
    else if (tab === 'buildings') renderBuildings(body, faction)
    else renderTech(body, faction)

    dlg.append(head, body)
  }

  function open(initialFaction: Faction = 'human') {
    faction = initialFaction
    tab = 'overview'
    $('overlay').hidden = false
    render()
  }

  return { open }
}
