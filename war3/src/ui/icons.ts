import { FACTIONS, type Faction } from '../factions/index.ts'
import { wildSide } from '../factions/wild/rosters.ts'
import { applyCustomIcon } from '../icons.ts'
import { courtArt, humanSpellArt, staticPortrait, wildArt } from '../scene/portraitArt.ts'
import { sprite } from '../view.ts'
import { appendSign, type CommandSign } from './commandSigns.ts'
import { tile } from './common.ts'

const SPRITE_KINDS = new Set(['keep', 'barracks', 'altar', 'tower', 'farm', 'mine', 'grove'])

export function resolveIcon(el: HTMLElement, side: Faction, key: string, champion = 0) {
  const heroes = FACTIONS[side].heroes
  const resolved = key === 'hero' ? (heroes[champion] ?? heroes[0]) : key
  if (side === 'human' && (resolved === 'call_to_arms' || resolved === 'back_to_work')) {
    if (staticPortrait(el, resolved === 'call_to_arms' ? 'militia' : 'worker')) return
  }
  if (wildSide(side) && wildArt(el, side, resolved)) return
  if (side === 'undead' && courtArt(el, resolved)) return
  if (staticPortrait(el, resolved)) return
  if (humanSpellArt(el, resolved)) return
  if (SPRITE_KINDS.has(resolved)) {
    tile(el, ...sprite(resolved as 'keep' | 'barracks' | 'altar' | 'tower' | 'farm' | 'mine' | 'grove'))
    return
  }
  if (resolved === 'siegecraft') {
    tile(el, 'icons', 11)
    return
  }
  applyCustomIcon(el, resolved)
}

export function applyCommandIcon(
  el: HTMLButtonElement,
  side: Faction,
  icon: string | number | { sign: CommandSign },
  champion = 0,
) {
  if (typeof icon === 'object') appendSign(el, icon.sign)
  else if (typeof icon === 'number') tile(el, 'icons', icon)
  else resolveIcon(el, side, icon, champion)
}
