import { createAudio } from './audio/playback.ts'
import type { Faction } from './factions/types.ts'
import { MAP_IDS, type MapId } from './maps.ts'
import type { Difficulty } from './simulation/entity.ts'
export const $ = (id: string) => document.getElementById(id)!
const saved = JSON.parse(localStorage.getItem('ember.settings') || '{}')
const savedMap: MapId = saved && MAP_IDS.includes(saved.map) ? saved.map : 'valley'
export const options = {
  english: false,
  quality: 3,
  bars: true,
  fps: false,
  sound: true,
  music: 0.68,
  fx: 0.78,
  edgeScroll: 0.55,
  lockCursor: false,
  gridKeys: false,
  faction: 'human',
  rival: 'auto',
  difficulty: 'normal',
  champion: 0,
  ...saved,
  map: savedMap,
} as {
  english: boolean
  quality: number
  bars: boolean
  fps: boolean
  sound: boolean
  music: number
  fx: number
  edgeScroll: number
  lockCursor: boolean
  gridKeys: boolean
  faction: Faction
  rival: Faction | 'auto'
  difficulty: Difficulty
  map: MapId
  champion: number
}
export const t = (zh: string, en: string) => (options.english ? en : zh)
export function persist() {
  localStorage.setItem('ember.settings', JSON.stringify(options))
  syncAudio()
}
const { sound, syncAudio } = createAudio(options)
export { sound }
