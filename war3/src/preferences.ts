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
  faction: import('./undead.ts').Faction
  champion: number
}
export const t = (zh: string, en: string) => (options.english ? en : zh)
export function persist() {
  localStorage.setItem('ember.settings', JSON.stringify(options))
  syncAudio()
}
const track = new Audio('/emberfall.mp3')
track.loop = true
document.body.append(track)
let audio: AudioContext | undefined
function syncAudio() {
  track.volume = options.music
  if (!options.sound) track.pause()
  else if (audio && track.paused) void track.play().catch(() => {})
}
function unlock() {
  if (!audio) audio = new AudioContext()
  if (audio.state === 'suspended') void audio.resume()
  syncAudio()
}
window.addEventListener('pointerdown', unlock)
window.addEventListener('keydown', unlock)
let lastHit = 0
export function sound(kind: string) {
  if (!audio || !options.sound || !options.fx) return
  const now = audio.currentTime
  if (kind === 'hit') {
    if (now - lastHit < 0.14) return
    lastHit = now
  }
  const osc = audio.createOscillator(),
    gain = audio.createGain()
  const [freq, end, len] = (
    {
      soul: [155, 530, 0.82],
      hit: [220, 43, 0.11],
      click: [850, 390, 0.08],
      ready: [620, 900, 0.28],
      strike: [410, 45, 0.5],
      heal: [410, 940, 0.55],
      haste: [330, 660, 0.38],
      order: [460, 245, 0.1],
    } as Record<string, number[]>
  )[kind] ?? [550, 395, 0.13]
  osc.type = 'triangle'
  osc.frequency.value = freq
  osc.frequency.exponentialRampToValueAtTime(end, now + len)
  gain.gain.setValueAtTime(0.075 * options.fx, now)
  gain.gain.exponentialRampToValueAtTime(0.0001, now + len)
  osc.connect(gain).connect(audio.destination)
  osc.start()
  osc.stop(now + len)
}
