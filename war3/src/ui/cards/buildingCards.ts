import { getKindInfoCopy, itemsFor } from '../../factions/index.ts'
import { HERO_DEFS, ITEM_DEFS, type Entity, type ItemId, type Kind, type Recruit } from '../../game.ts'
import { t } from '../../preferences.ts'
import { price } from '../common.ts'
import type { CardContext } from './types.ts'

function addRally(ctx: CardContext) {
  ctx.place(
    7,
    'y',
    t('设置集结点', 'Set Rally Point'),
    '',
    t(
      '可指向空地、金矿/林场、建筑或友军/英雄，新单位将自动前往并工作或跟随',
      'Target ground, Gold Mine/Grove, buildings, or allied units/Heroes',
    ),
    { sign: 'rally' },
    () => ctx.aim('rally'),
  )
}

function addCancelLast(ctx: CardContext, u: Entity) {
  if (!u.queue.length) return
  ctx.place(
    11,
    'escape',
    t('取消队尾', 'Cancel Last'),
    t('全额退款', 'Full refund'),
    t('取消最后一个排队的单位', 'Refund last queued unit'),
    { sign: 'cancel' },
    () => ctx.issue({ type: 'cancel', id: u.id }),
  )
}

function trainDesc(ctx: CardContext, k: Kind, fallback = '') {
  const info = getKindInfoCopy(ctx.side, k)
  return info ? t(...info) : fallback
}

function placeTrain(
  ctx: CardContext,
  u: Entity,
  slot: number,
  hk: string,
  kind: Exclude<Recruit, 'hero'>,
  fallbackDesc = '',
  lockedOverride?: boolean,
  lockedCostNote?: string,
) {
  const req = lockedOverride === undefined ? ctx.app.game.recruitReq(kind) : lockedOverride ? 'locked' : ''
  ctx.place(
    slot,
    hk,
    t('训练 ', 'Train ') + ctx.kindName(kind),
    price(kind) + (req ? (lockedCostNote ?? t(' (前置未满足)', ' (Locked)')) : ''),
    trainDesc(ctx, kind, fallbackDesc),
    kind,
    () => ctx.issue({ type: 'train', kind, id: u.id }),
    req ? 'waiting' : '',
  )
}

export function renderBuildingCard(ctx: CardContext, u: Entity) {
  const { app, side, faction, place, placeUpgrade, kindName, notice, issue } = ctx
  if (u.kind === 'keep') {
    placeTrain(ctx, u, 0, 'p', 'worker', t('采集资源与建造建筑', 'Gathers resources and builds'))
    if (u.tier < 3) {
      const nextTier = u.tier === 1 ? 'keep2' : 'keep3'
      const nextName = kindName('keep', u.tier + 1)
      place(
        8,
        'u',
        t('升级至 ', 'Upgrade to ') + nextName,
        u.tier === 1
          ? t('320 金 · 210 木 · 22s', '320 gold · 210 lumber · 22s')
          : t('360 金 · 210 木 · 25s', '360 gold · 210 lumber · 25s'),
        u.tier === 1 ? t(...faction.abilities.keepUpTier1) : t(...faction.abilities.keepUpTier2),
        'keep_up',
        () => issue({ type: 'upgradeBuilding', id: u.id, to: nextTier }),
        u.upgradingTo ? 'waiting' : '',
      )
    }
    addRally(ctx)
    addCancelLast(ctx, u)
  } else if (u.kind === 'barracks') {
    placeTrain(ctx, u, 0, 'f', 'guard')
    placeTrain(ctx, u, 1, 'r', 'archer')
    placeTrain(ctx, u, 2, 'k', 'knight', t('需 3 本 + 铁匠铺', 'Requires Castle + Blacksmith'))
    placeTrain(ctx, u, 3, 'b', 'ballista', t('对建筑造成 4 倍伤害', 'Deals 4× vs buildings'))
    placeUpgrade(8, 'defend', u)
    placeUpgrade(9, 'longRifles', u)
    placeUpgrade(10, 'animalWar', u)
    addRally(ctx)
    addCancelLast(ctx, u)
  } else if (u.kind === 'altar') {
    const available =
      side === 'human'
        ? faction.heroes
        : [app.game.chosenHero, ...faction.heroes.filter((k) => k !== app.game.chosenHero)]
    available.forEach((hc, idx) => {
      const def = HERO_DEFS[hc]
      const rec = app.game.heroRecords.get(hc)
      const alive = app.game.heroes.some((h) => h.heroClass === hc)
      const queued = app.game.units.some(
        (v) => v.team === 0 && v.kind === 'altar' && v.queue.some((entry) => entry.heroClass === hc),
      )
      const isRevive = !!rec?.dead
      const heroCost = app.game.heroPrice(hc)
      const costStr = isRevive
        ? heroCost.gold + t(' 金 · 5 人口 · 12s', ' gold · 5 food · 12s')
        : !heroCost.gold
          ? t('免费 (首位英雄) · 5 人口 · 10s', 'Free (1st Hero) · 5 food · 10s')
          : heroCost.gold + t(' 金 · ', ' gold · ') + heroCost.wood + t(' 木 · 5 人口', ' lumber · 5 food')
      const locked = !isRevive && !alive && !queued && app.game.heroCountAll() >= app.game.maxTier
      place(
        idx,
        def.hotkey,
        (isRevive ? t('复活 ', 'Revive ') : t('召唤 ', 'Summon ')) + t(def.zh, def.en),
        costStr + (locked ? t(' (需升本)', ' (Upgrade base)') : ''),
        t(def.traitZh, def.traitEn),
        hc,
        () => issue({ type: 'summonHero', id: u.id, heroClass: hc }),
        alive || queued || locked ? 'waiting' : '',
      )
    })
    addRally(ctx)
    addCancelLast(ctx, u)
  } else if (u.kind === 'mill') {
    placeUpgrade(0, 'lumber', u)
    placeUpgrade(1, 'masonry', u)
  } else if (u.kind === 'blacksmith') {
    placeUpgrade(0, 'meleeAtk', u)
    placeUpgrade(1, 'rangedAtk', u)
    placeUpgrade(4, 'plateArmor', u)
    placeUpgrade(5, 'leatherArmor', u)
  } else if (u.kind === 'scout_tower') {
    place(
      0,
      'g',
      t('升级为 ', 'Upgrade to ') + kindName('tower'),
      t('70 金 · 50 木 · 7s', '70 gold · 50 lumber · 7s'),
      trainDesc(ctx, 'tower', t('对空对地穿刺防御', 'Anti-ground & anti-air tower')),
      'tower',
      () => issue({ type: 'upgradeBuilding', id: u.id, to: 'tower' }),
    )
    place(
      1,
      'c',
      t('升级为 ', 'Upgrade to ') + kindName('cannon_tower'),
      t('170 金 · 100 木 · 10s', '170 gold · 100 lumber · 10s'),
      trainDesc(ctx, 'cannon_tower', t('重型溅射攻城塔 (需车间)', 'Splash siege tower (Requires Workshop)')),
      'cannon_tower',
      () => issue({ type: 'upgradeBuilding', id: u.id, to: 'cannon_tower' }),
      app.game.hasFinished('workshop') ? '' : 'waiting',
    )
    place(
      2,
      'n',
      t('升级为 ', 'Upgrade to ') + kindName('arcane_tower'),
      t('70 金 · 50 木 · 7s', '70 gold · 50 lumber · 7s'),
      trainDesc(ctx, 'arcane_tower', t('削蓝、克制召唤物并反隐', 'Feedback, anti-summon & true sight')),
      'arcane_tower',
      () => issue({ type: 'upgradeBuilding', id: u.id, to: 'arcane_tower' }),
    )
  } else if (u.kind === 'vault') {
    const shop: ItemId[] = itemsFor(side)
    shop.forEach((itemId, idx) => {
      const def = ITEM_DEFS[itemId]
      const locked = app.game.maxTier < def.reqTier || !app.game.hero
      const body =
        itemId === 'scroll_tp' && faction.abilities.scrollTpBody
          ? t(...faction.abilities.scrollTpBody)
          : t(def.descZh, def.descEn)
      place(
        idx,
        def.key,
        t(def.zh, def.en),
        def.gold +
          t(' 金', ' gold') +
          (locked ? t(' (需英雄/升本)', ' (Need Hero / Tier ' + def.reqTier + ')') : ''),
        body,
        itemId,
        () => {
          if (!app.game.hero) return notice(t('请先召唤英雄以购买物品', 'Summon a Hero to buy items'))
          issue({ type: 'buyItem', shopId: u.id, heroId: app.game.hero.id, item: itemId })
        },
        locked ? 'waiting' : '',
      )
    })
  } else if (u.kind === 'sanctum') {
    placeTrain(ctx, u, 0, 'p', 'priest', t('治疗、驱散与心灵之火', 'Heal, Dispel & Inner Fire'))
    placeTrain(ctx, u, 1, 's', 'sorceress', t('减速、隐身与变形术', 'Slow, Invisibility & Polymorph'))
    placeTrain(ctx, u, 2, 'b', 'breaker', t('魔免、反馈与法术窃取', 'Spell Immune, Feedback & Steal'))
    placeUpgrade(8, 'priestTrain', u)
    placeUpgrade(9, 'sorcTrain', u)
    placeUpgrade(10, 'controlMagic', u)
    addRally(ctx)
    addCancelLast(ctx, u)
  } else if (u.kind === 'workshop') {
    placeTrain(ctx, u, 0, 'f', 'copter', t('高速对空侦察飞行器', 'Fast anti-air scout'))
    placeTrain(ctx, u, 1, 'm', 'mortar', t('超远溅射攻城与照明弹', 'Long-range splash & Flare'))
    placeTrain(
      ctx,
      u,
      2,
      'e',
      'tank',
      t('重甲魔免拆楼坦克 (需 3 本)', 'Heavy siege tank (Requires Castle)'),
      app.game.maxTier < 3,
      t(' (需三阶主城)', ' (Tier 3)'),
    )
    placeUpgrade(8, 'flak', u)
    placeUpgrade(9, 'barrage', u)
    placeUpgrade(10, 'siegecraft', u)
    addRally(ctx)
    addCancelLast(ctx, u)
  } else if (u.kind === 'aviary') {
    placeTrain(ctx, u, 0, 'g', 'gryphon', t('重型魔法攻击飞行单位', 'Heavy magic air unit'))
    placeTrain(ctx, u, 1, 'd', 'dragonhawk', t('迷雾之云与空中锁链', 'Cloud & Aerial Shackles'))
    placeUpgrade(8, 'stormHammers', u)
    addRally(ctx)
    addCancelLast(ctx, u)
  }
}
