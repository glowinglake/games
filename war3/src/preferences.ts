import { createAudio } from './audio/playback.ts'
export const $ = (id: string) => document.getElementById(id)!
export const options = {
  english: false,
  quality: 3,
  bars: true,
  fps: false,
  sound: true,
  music: 0.68,
  fx: 0.78,
  edgeScroll: 0.55,
  gridKeys: false,
  faction: 'human',
  champion: 0,
  ...JSON.parse(localStorage.getItem('ember.settings') || '{}'),
} as {
  english: boolean
  quality: number
  bars: boolean
  fps: boolean
  sound: boolean
  music: number
  fx: number
  edgeScroll: number
  gridKeys: boolean
  faction: import('./factions/types.ts').Faction
  champion: number
}
export const t = (zh: string, en: string) => (options.english ? en : zh)
export function persist() {
  localStorage.setItem('ember.settings', JSON.stringify(options))
  syncAudio()
}
const { sound, syncAudio } = createAudio(options)
export { sound }
