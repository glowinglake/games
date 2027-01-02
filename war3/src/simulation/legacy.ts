import { type ItemSlot } from '../factions/index.ts'
import { clamp, distance } from '../navigation.ts'
import { type Command, cost, enemies } from './entity.ts'
import { type Game } from './game.ts'

// Isolated v0 compatibility state & casting helpers for pre-hero/legacy tests.
export class LegacyHeroState {
  items: (ItemSlot | null)[] = [null, null, null, null, null, null]
  level = 1
  xp = 0
  private _mana = 150
  points = 1
  ranks: [number, number, number, number] = [1, 1, 1, 0]
  cds: [number, number, number, number] = [0, 0, 0, 0]

  get mana() {
    return this._mana
  }

  set mana(v: number) {
    this._mana = clamp(v, 0, 285)
  }

  tickCds(dt: number) {
    for (let i = 0; i < 4; i++) this.cds[i] = Math.max(0, this.cds[i] - dt)
  }

  awardXp(gain: number) {
    this.xp += gain
    if (this.xp >= 100) {
      this.xp -= 100
      this.level++
      if (this.level < 10) this.points++
    }
  }
}

export function legacyCast(game: Game, a: Extract<Command, { type: 'cast' }>): string {
  const h = game.hero,
    s = a.skill
  if (!h || game.cds[s] > 0 || h.mana < cost[s]) return 'cooldown'
  if (s === 'strike' && distance(h, a.p) > 215) return 'range'
  h.mana -= cost[s]
  const idx = s === 'strike' ? 0 : s === 'heal' ? 1 : 2
  h.skillCds[idx] = { strike: 7, heal: 15, haste: 21 }[s]
  game.effect(s === 'strike' ? a.p : h, s, 0.85)
  game.sound(s)
  if (s === 'haste') game.haste = 10 + 4 * (h.skillRanks[2] - 1)
  for (const u of game.units) {
    if (s === 'strike' && enemies(h, u) && distance(u, a.p) < 76 + u.r)
      game.damage(u, 80 + h.level * 12 + 40 * (h.skillRanks[0] - 1), 'Hero', true)
    if (s === 'heal' && u.team === 0 && u.mobile && distance(u, h) < 145)
      u.hp = Math.min(u.max, u.hp + 115 + 55 * (h.skillRanks[1] - 1))
  }
  return ''
}
