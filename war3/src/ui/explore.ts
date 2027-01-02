import {
  FACTION_IDS,
  championsBySide,
  getFaction,
  getKindCopy,
  getKindInfoCopy,
  getUpgradeDescCopy,
  getUpgradeNameCopy,
  itemsFor,
  type Faction,
} from '../factions/index.ts'
import { skillsFor } from '../factions/abilities.ts'
import { producer, researchSite } from '../factions/roles.ts'
import { definition } from '../factions/roster.ts'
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
import { $, sound, t } from '../preferences.ts'
import { itemInfo } from './common.ts'
import { resolveIcon } from './icons.ts'
import type { createLabels } from './labels.ts'

type ExploreTab = 'overview' | 'heroes' | 'units' | 'buildings' | 'tech'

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
  resolveIcon(target, side, key)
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
    const desc = getFaction(side)
    const info = desc.overview
    const heroCard = el('div', 'ex-overview-hero')
    const emblem = el('div', 'ex-overview-emblem')
    applyIcon(emblem, side, 'keep')
    const head = el('div', 'ex-overview-head')
    head.append(el('h3', '', t(...desc.name)))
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
      const text = el('p', '', t(...unlocks))
      card.append(badge, title, text)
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
    const f = getFaction(side)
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

      const desc = getKindInfoCopy(side, kind)
      if (desc) card.append(el('p', 'ex-card-desc', t(...desc)))

      const abs = [...skillsFor({ kind, faction: side }).entries()]
      if (abs.length) {
        const list = el('div', 'ex-abilities')
        for (const [, spec] of abs) {
          const row = el('div', 'ex-ability')
          const costs = [
            spec.mana ? spec.mana + ' MP' : '',
            spec.souls ? spec.souls + t(' 灵魂', ' Souls') : '',
            spec.reserve && f.resource.cap ? spec.reserve + ' ' + t(...f.resource.label) : '',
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
      list.push(t(...getUpgradeNameCopy(side, upId)))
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

      const desc = getKindInfoCopy(side, kind)
      if (desc) card.append(el('p', 'ex-card-desc', t(...desc)))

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
      titleBox.append(el('h4', '', t(...getUpgradeNameCopy(side, def.id))))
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

      const desc = getUpgradeDescCopy(side, def.id, (k) => getKindCopy(side, k))
      card.append(el('p', 'ex-card-desc', t(...desc)))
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
    for (const side of FACTION_IDS) {
      const b = el('button', side === faction ? 'active' : '', t(...getFaction(side).name))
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
