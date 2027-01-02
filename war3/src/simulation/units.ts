import { definition } from '../factions/roster.ts'
import { HERO_DEFS, type HeroClass } from '../factions/index.ts'
import { type Kind } from '../factions/shared.ts'
import { type Entity, pos } from './entity.ts'
import { type Game } from './game.ts'
export function createEntity(game: Game, kind: Kind, team: number, x: number, y: number): Entity {
  const faction = team === 0 ? game.faction : team === 1 ? game.rival : 'human'
  const undead = faction === 'undead'
  const { hp, radius: r, mobile, flying, spellImmune, id: unitId } = definition(kind, faction)
  const p = mobile && !flying ? game.nav.nearest({ x, y }) : { x, y }
  const masonryBonus = !mobile && team === 0 ? 1 + game.upgrades.masonry * 0.2 : 1
  const animalBonus =
    team === 0 && game.upgrades.animalWar > 0 && ['knight', 'gryphon', 'dragonhawk'].includes(kind) ? 120 : 0
  const maxHp = Math.round(hp * masonryBonus) + animalBonus
  const maxMana =
    kind === 'priest'
      ? 200 + (team === 0 ? game.upgrades.priestTrain * 100 : 0)
      : kind === 'sorceress'
        ? 200 + (team === 0 ? game.upgrades.sorcTrain * 100 : 0)
        : 0
  return {
    unitId,
    kind,
    team,
    faction,
    frenzy: 0,
    undead,
    ...p,
    hp: maxHp,
    max: maxHp,
    r,
    id: ++game.serial,
    mobile,
    flying,
    spellImmune,
    tier: 1,
    level: 1,
    xp: 0,
    mana: maxMana,
    maxMana,
    points: 1,
    skillRanks: [1, 1, 1, 0],
    skillCds: [0, 0, 0, 0],
    items: [null, null, null, null, null, null],
    timedLife: 0,
    stunTimer: 0,
    slowTimer: 0,
    banishTimer: 0,
    divineTimer: 0,
    avatarTimer: 0,
    innerFireTimer: 0,
    invisTimer: 0,
    polyTimer: 0,
    cloudTimer: 0,
    defending: false,
    home: pos(p),
    pending: [],
    cooldown: 0,
    flash: 0,
    swing: 0,
    facing: team === 1 ? -1 : 1,
    moving: false,
    order: 'idle',
    route: [],
    work: 0,
    progress: 0,
    cargo: false,
    queue: [],
    researchLeft: 0,
    ...(kind === 'mine' ? { goldLeft: 12500, mineWarned: false } : {}),
  }
}
export function spawn(game: Game, kind: Kind, team: number, x: number, y: number) {
  const unit = createEntity(game, kind, team, x, y)
  game.units.push(unit)
  game.indexEntity(unit)
  if (!unit.mobile) game.nav.block(unit, unit.r)
  return unit
}
export function spawnHeroEntity(game: Game, heroClass: HeroClass, x: number, y: number) {
  const def = HERO_DEFS[heroClass]
  const h = createEntity(game, 'hero', 0, x, y)
  const rec = game.heroRecords.get(heroClass)
  h.heroClass = heroClass
  if (rec) {
    h.level = rec.level
    h.xp = rec.xp
    h.points = rec.points
    h.skillRanks = [...rec.skillRanks] as [number, number, number, number]
    h.items = rec.items.map((s) => (s ? { ...s } : null))
    h.max = h.hp = rec.maxHp
    h.maxMana = h.mana = rec.maxMana
    rec.dead = false
  } else {
    h.hp = h.max = def.hp
    h.maxMana = h.mana = def.mana
    h.skillRanks = [1, 0, 0, 0]
    h.points = 1
    game.heroRecords.set(heroClass, {
      level: 1,
      xp: 0,
      points: 1,
      skillRanks: [...h.skillRanks] as [number, number, number, number],
      items: h.items,
      dead: false,
      maxMana: def.mana,
      maxHp: def.hp,
    })
  }
  game.units.push(h)
  game.indexEntity(h)
  return h
}
