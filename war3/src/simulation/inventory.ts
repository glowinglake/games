import { earn } from './wild.ts'
import { distance } from '../navigation.ts'
import { soulCap } from '../factions/undead/index.ts'
import { ITEM_DEFS, itemsFor } from '../factions/index.ts'
import { type Command } from './entity.ts'
import { type Game } from './game.ts'

export function purchase(game: Game, a: Extract<Command, { type: 'buyItem' }>): string {
  const shop = game.find(a.shopId)
  const h = game.find(a.heroId)
  if (!shop || shop.kind !== 'vault' || shop.team !== 0 || shop.progress) return 'invalid'
  if (!h || h.team !== 0 || h.kind !== 'hero') return 'invalid'
  if (!itemsFor(game.faction).includes(a.item)) return 'invalid'
  const def = ITEM_DEFS[a.item]
  if (game.maxTier < def.reqTier) return 'tech'
  if (game.gold < def.gold) return 'funds'
  if (!game.addItem(a.item, def.charges, h)) return 'invalid'
  game.gold -= def.gold
  game.sound('ready')
  return ''
}

export function consume(game: Game, a: Extract<Command, { type: 'useItem' }>): string {
  const h = a.heroId ? game.find(a.heroId) : game.hero
  if (!h || h.team !== 0 || h.kind !== 'hero') return 'potion'
  const s = h.items[a.slot]
  if (!s || s.charges <= 0 || s.id === 'orb_fire') return 'potion'
  if (s.id === 'war_horn' || s.id === 'dew_vial') {
    if (!itemsFor(game.faction).includes(s.id)) return 'invalid'
    earn(game, 0, 3)
    if (s.id === 'dew_vial') h.mana = Math.min(h.maxMana, h.mana + 80)
    else
      for (const u of game.units)
        if (!u.team && u.hp > 0 && u.mobile && distance(h, u) < 145) u.frenzy = Math.max(5, u.frenzy)
    game.effect(h, s.id === 'war_horn' ? 'ember' : 'moon', 0.7)
    game.sound('haste')
  } else if (s.id === 'soul_jar') {
    if (!game.undead || game.souls[0] >= soulCap) return 'invalid'
    game.souls[0] = Math.min(soulCap, game.souls[0] + 3)
    game.effect(h, 'soul', 0.8)
    game.sound('soul')
  } else if (s.id === 'hp_potion') {
    if (h.hp >= h.max) return 'potion'
    h.hp = Math.min(h.max, h.hp + 250)
    game.effect(h, 'heal', 0.7, '+250')
    game.sound('heal')
  } else if (s.id === 'mp_potion') {
    if (h.mana >= h.maxMana) return 'potion'
    h.mana = Math.min(h.maxMana, h.mana + 150)
    game.effect(h, 'haste', 0.7, '+150 MP')
    game.sound('heal')
  } else if (s.id === 'scroll_regen') {
    for (const u of game.units)
      if (u.team === 0 && u.mobile && distance(u, h) < 160) u.hp = Math.min(u.max, u.hp + 140)
    game.effect(h, 'heal', 0.9, '+140')
    game.sound('heal')
  } else if (s.id === 'scroll_speed') {
    game.haste = Math.max(game.haste, 10)
    game.effect(h, 'haste', 0.85)
    game.sound('haste')
  } else if (s.id === 'scroll_tp') {
    const keep = game.units.find((u) => u.team === 0 && u.kind === 'keep' && u.hp > 0)
    if (!keep) return 'invalid'
    const group = game.units.filter((u) => u.team === 0 && u.mobile && distance(u, h) < 140)
    for (const u of group) {
      const dest = u.flying
        ? { x: keep.x + 20, y: keep.y + 65 }
        : game.nav.nearest({ x: keep.x + (u === h ? 0 : 28), y: keep.y + 72 })
      u.x = dest.x
      u.y = dest.y
      game.assign(u, 'idle')
      game.effect(u, 'haste', 0.7)
    }
    game.sound('haste')
  }
  s.charges--
  if (s.charges <= 0) h.items[a.slot] = null
  return ''
}

export function transferItem(game: Game, a: Extract<Command, { type: 'transferItem' }>): string {
  const from = game.find(a.fromHeroId)
  const to = game.find(a.toHeroId)
  if (!from || !to || from.id === to.id) return 'invalid'
  if (from.team !== 0 || to.team !== 0 || from.kind !== 'hero' || to.kind !== 'hero') return 'invalid'
  if (distance(from, to) > 200) return 'range'
  if (!Number.isInteger(a.slot) || a.slot < 0 || a.slot >= from.items.length) return 'invalid'
  const slot = from.items[a.slot]
  if (!slot || slot.charges <= 0) return 'invalid'
  if (!game.addItem(slot.id, slot.charges, to)) return 'invalid'
  from.items[a.slot] = null
  game.sound('click')
  return ''
}

export function sellItem(game: Game, a: Extract<Command, { type: 'sellItem' }>): string {
  const shop = game.find(a.shopId)
  const h = game.find(a.heroId)
  if (!shop || shop.kind !== 'vault' || shop.team !== 0 || shop.progress) return 'invalid'
  if (!h || h.team !== 0 || h.kind !== 'hero') return 'invalid'
  if (distance(shop, h) > 260) return 'range'
  if (!Number.isInteger(a.slot) || a.slot < 0 || a.slot >= h.items.length) return 'invalid'
  const slot = h.items[a.slot]
  if (!slot || slot.charges <= 0) return 'invalid'
  const def = ITEM_DEFS[slot.id]
  const ratio = def.charges > 0 ? slot.charges / def.charges : 1
  const refund = Math.round(def.gold * 0.5 * ratio)
  h.items[a.slot] = null
  game.gold += refund
  game.effect(h, 'mine', 0.7, '+' + refund)
  game.sound('ready')
  return ''
}

export function dropItem(game: Game, a: Extract<Command, { type: 'dropItem' }>): string {
  const h = game.find(a.heroId)
  if (!h || h.team !== 0 || h.kind !== 'hero') return 'invalid'
  if (!Number.isInteger(a.slot) || a.slot < 0 || a.slot >= h.items.length) return 'invalid'
  const slot = h.items[a.slot]
  if (!slot) return 'invalid'
  h.items[a.slot] = null
  return ''
}
