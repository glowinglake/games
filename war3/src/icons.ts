// Generates a crisp cached Canvas data-URL sprite atlas for the extended
// Warcraft III Human Alliance buildings, units, hero spells, abilities,
// upgrades, and Arcane Vault items.

export const ICON_LIST = [
  // Buildings (0..8)
  'mill',
  'blacksmith',
  'scout_tower',
  'cannon_tower',
  'arcane_tower',
  'vault',
  'sanctum',
  'workshop',
  'aviary',
  // Units & Summons (9..20)
  'militia',
  'knight',
  'priest',
  'sorceress',
  'breaker',
  'copter',
  'mortar',
  'tank',
  'gryphon',
  'dragonhawk',
  'elemental',
  'phoenix',
  // Hero Portraits (21..24)
  'paladin',
  'archmage',
  'mountain_king',
  'blood_mage',
  // Hero Spells (25..40)
  'holy_light',
  'divine_shield',
  'devotion_aura',
  'resurrection',
  'blizzard',
  'water_elemental',
  'brilliance_aura',
  'mass_teleport',
  'storm_bolt',
  'thunder_clap',
  'bash',
  'avatar',
  'flame_strike',
  'banish',
  'siphon_mana',
  'phoenix_spell',
  // Unit Abilities (41..51)
  'call_to_arms',
  'back_to_work',
  'defend',
  'heal',
  'dispel',
  'inner_fire',
  'slow',
  'invis',
  'polymorph',
  'spell_steal',
  'flare',
  'cloud',
  'shackles',
  // Upgrades & Tier (54..61)
  'keep_up',
  'meleeAtk',
  'rangedAtk',
  'plateArmor',
  'leatherArmor',
  'lumber',
  'masonry',
  'longRifles',
  'animalWar',
  'priestTrain',
  'sorcTrain',
  'controlMagic',
  'flak',
  'barrage',
  'stormHammers',
  // Items (69..74)
  'scroll_regen',
  'hp_potion',
  'mp_potion',
  'scroll_speed',
  'scroll_tp',
  'orb_fire',
] as const

export type CustomIconKey = (typeof ICON_LIST)[number]

const COLS = 8
const CELL = 64
const ROWS = Math.ceil(ICON_LIST.length / COLS)

const COLORS: Record<string, [string, string, string]> = {
  // [bgTop, bgBot, accent]
  mill: ['#3b2a19', '#1c120a', '#d49a4c'],
  blacksmith: ['#4f2214', '#1a0c08', '#ff8b38'],
  scout_tower: ['#33414f', '#121820', '#d8c499'],
  cannon_tower: ['#3c3631', '#141210', '#e3a84f'],
  arcane_tower: ['#2b2e5e', '#10122a', '#70e8ff'],
  vault: ['#3b2a54', '#150f24', '#ffd86b'],
  sanctum: ['#57223e', '#1d0b17', '#ff89d6'],
  workshop: ['#4d3822', '#1c140b', '#e5b858'],
  aviary: ['#224554', '#0b1c24', '#8fe6ff'],
  militia: ['#54331d', '#1f1209', '#f2bd52'],
  knight: ['#1e3759', '#0b1626', '#ffd264'],
  priest: ['#4c4420', '#1e1a0c', '#fff0a6'],
  sorceress: ['#492259', '#190b21', '#e08cff'],
  breaker: ['#59231f', '#210c0a', '#ffaa55'],
  copter: ['#38484f', '#141b1e', '#e3c068'],
  mortar: ['#52321b', '#1c1109', '#ff9b42'],
  tank: ['#3a3c47', '#13141a', '#cfd8e6'],
  gryphon: ['#1f3f54', '#0b1a24', '#87dcff'],
  dragonhawk: ['#5e241b', '#220c09', '#ff8a47'],
  elemental: ['#154a6b', '#071d2c', '#6be4ff'],
  phoenix: ['#6b290c', '#260e04', '#ffcf40'],
  paladin: ['#574115', '#1d1507', '#ffe278'],
  archmage: ['#1c3e6b', '#091629', '#7ad8ff'],
  mountain_king: ['#4d2c1b', '#1c1009', '#d8e2f0'],
  blood_mage: ['#631a1a', '#210808', '#ff9a38'],
  holy_light: ['#6b5214', '#261d06', '#fff29e'],
  divine_shield: ['#5c4e18', '#1e1907', '#ffe875'],
  devotion_aura: ['#203a6b', '#0c162b', '#87b8ff'],
  resurrection: ['#6e5c1b', '#241e08', '#fff7ba'],
  blizzard: ['#1a416b', '#09192b', '#9ce6ff'],
  water_elemental: ['#144e6e', '#061f2d', '#5ee2ff'],
  brilliance_aura: ['#1b3d70', '#081830', '#70c5ff'],
  mass_teleport: ['#282c6b', '#0d0f2b', '#a89cff'],
  storm_bolt: ['#293f66', '#0e1729', '#b8e8ff'],
  thunder_clap: ['#3b4157', '#151824', '#ffd866'],
  bash: ['#543322', '#1d120c', '#ffaa55'],
  avatar: ['#4c4d5e', '#1a1b24', '#e8f0ff'],
  flame_strike: ['#73210b', '#290b04', '#ffb838'],
  banish: ['#214d2c', '#0b1e10', '#80ff9e'],
  siphon_mana: ['#204a57', '#0a1c21', '#6bf7ff'],
  phoenix_spell: ['#752a0c', '#290e04', '#ffda47'],
  call_to_arms: ['#6b451b', '#241608', '#ffd86b'],
  back_to_work: ['#42311f', '#17110a', '#d4a66a'],
  defend: ['#263a52', '#0d1521', '#d6e3f5'],
  heal: ['#1d572a', '#091f0e', '#8aff9e'],
  dispel: ['#3c4e6b', '#141c29', '#d6f2ff'],
  inner_fire: ['#6b3e18', '#241508', '#ffcf66'],
  slow: ['#3c2257', '#140b1f', '#c98aff'],
  invis: ['#233345', '#0b111a', '#8cc2ff'],
  polymorph: ['#524833', '#1c1811', '#f7f0e1'],
  spell_steal: ['#5e2a1f', '#210e0a', '#ffbb66'],
  flare: ['#6e5619', '#241c08', '#fff099'],
  cloud: ['#2d3f4a', '#10181d', '#b8d8e6'],
  shackles: ['#4f2a1d', '#1c0e0a', '#ff9b55'],
  keep_up: ['#543b1c', '#1e1409', '#ffd46b'],
  meleeAtk: ['#4d221f', '#1a0c0a', '#f0f5ff'],
  rangedAtk: ['#473422', '#17110b', '#ffd06b'],
  plateArmor: ['#2b3b4f', '#10161e', '#dce6f5'],
  leatherArmor: ['#4f3620', '#1c130b', '#e0a96b'],
  lumber: ['#3d2c19', '#171009', '#c48f52'],
  masonry: ['#3d3d42', '#141417', '#ded8c8'],
  longRifles: ['#3b3329', '#14110e', '#e0c596'],
  animalWar: ['#4f331d', '#1c1209', '#f0b86b'],
  priestTrain: ['#52461f', '#1c180a', '#fff099'],
  sorcTrain: ['#4a2257', '#1a0b1f', '#e58cff'],
  controlMagic: ['#224554', '#0b1a21', '#70f2ff'],
  flak: ['#54341e', '#1c120a', '#ffbb55'],
  barrage: ['#5e2618', '#210d08', '#ff9e42'],
  stormHammers: ['#224163', '#0b1826', '#9ce6ff'],
  scroll_regen: ['#245230', '#0c1f11', '#99ffaa'],
  hp_potion: ['#6b1a24', '#26090d', '#ff6b7c'],
  mp_potion: ['#1a3c6b', '#091529', '#6bc0ff'],
  scroll_speed: ['#1c4d52', '#0a1c1e', '#75fff0'],
  scroll_tp: ['#302663', '#100c24', '#b89eff'],
  orb_fire: ['#73210b', '#260b04', '#ffca38'],
}

let cachedUrl: string | undefined

function drawGlyph(ctx: CanvasRenderingContext2D, key: string, cx: number, cy: number, accent: string) {
  ctx.save()
  ctx.translate(cx, cy)
  ctx.strokeStyle = accent
  ctx.fillStyle = accent
  ctx.lineWidth = 2.6
  ctx.lineCap = 'round'
  ctx.lineJoin = 'round'

  if (key === 'mill' || key === 'lumber') {
    // Timber logs / sawmill wheel
    for (const [ox, oy] of [[-7, 6], [7, 6], [0, -5]]) {
      ctx.beginPath()
      ctx.arc(ox, oy, 7, 0, Math.PI * 2)
      ctx.stroke()
      ctx.beginPath()
      ctx.arc(ox, oy, 2.5, 0, Math.PI * 2)
      ctx.fill()
    }
  } else if (key === 'blacksmith' || key === 'meleeAtk' || key === 'stormHammers' || key === 'storm_bolt') {
    // Hammer / Crossed blade
    ctx.beginPath()
    ctx.moveTo(-10, 12)
    ctx.lineTo(8, -6)
    ctx.stroke()
    ctx.fillRect(0, -14, 15, 9)
  } else if (key === 'scout_tower' || key === 'cannon_tower' || key === 'arcane_tower' || key === 'keep_up' || key === 'masonry') {
    // Castle / Tower silhouette
    ctx.fillRect(-10, -4, 20, 18)
    ctx.beginPath()
    ctx.moveTo(-14, -4)
    ctx.lineTo(0, -17)
    ctx.lineTo(14, -4)
    ctx.closePath()
    ctx.fill()
    ctx.fillStyle = '#181410'
    ctx.fillRect(-3, 5, 6, 9)
  } else if (key === 'vault' || key === 'sanctum' || key === 'orb_fire') {
    // Arcane domed orb
    ctx.beginPath()
    ctx.arc(0, 0, 12, 0, Math.PI * 2)
    ctx.fill()
    ctx.strokeStyle = '#fff8dc'
    ctx.beginPath()
    ctx.arc(-3, -3, 5, 0, Math.PI * 2)
    ctx.stroke()
  } else if (key === 'workshop' || key === 'tank' || key === 'copter' || key === 'barrage' || key === 'flak') {
    // Gear / mechanical wheel
    ctx.beginPath()
    ctx.arc(0, 0, 9, 0, Math.PI * 2)
    ctx.stroke()
    for (let i = 0; i < 8; i++) {
      const a = (i * Math.PI) / 4
      ctx.beginPath()
      ctx.moveTo(Math.cos(a) * 9, Math.sin(a) * 9)
      ctx.lineTo(Math.cos(a) * 15, Math.sin(a) * 15)
      ctx.stroke()
    }
  } else if (key === 'aviary' || key === 'gryphon' || key === 'dragonhawk' || key === 'phoenix' || key === 'phoenix_spell') {
    // Sweeping wings emblem
    ctx.beginPath()
    ctx.moveTo(0, 8)
    ctx.quadraticCurveTo(-18, -4, -15, -14)
    ctx.quadraticCurveTo(-6, -6, 0, 0)
    ctx.quadraticCurveTo(6, -6, 15, -14)
    ctx.quadraticCurveTo(18, -4, 0, 8)
    ctx.fill()
  } else if (key === 'hp_potion' || key === 'mp_potion') {
    // Round flask
    ctx.fillRect(-4, -14, 8, 6)
    ctx.beginPath()
    ctx.arc(0, 4, 11, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#ffffff88'
    ctx.beginPath()
    ctx.arc(-4, 0, 3.2, 0, Math.PI * 2)
    ctx.fill()
  } else if (key.startsWith('scroll_')) {
    // Rolled parchment scroll
    ctx.fillRect(-10, -9, 20, 18)
    ctx.fillStyle = '#1b140d'
    ctx.fillRect(-6, -4, 12, 2.2)
    ctx.fillRect(-6, 1, 12, 2.2)
    ctx.fillRect(-6, 6, 8, 2.2)
  } else if (key === 'defend' || key === 'divine_shield' || key === 'devotion_aura' || key === 'plateArmor' || key === 'leatherArmor') {
    // Shield emblem
    ctx.beginPath()
    ctx.moveTo(0, -14)
    ctx.lineTo(12, -8)
    ctx.lineTo(10, 5)
    ctx.lineTo(0, 15)
    ctx.lineTo(-10, 5)
    ctx.lineTo(-12, -8)
    ctx.closePath()
    ctx.fill()
    ctx.strokeStyle = '#1a140d'
    ctx.stroke()
  } else if (key === 'holy_light' || key === 'resurrection' || key === 'heal' || key === 'priest' || key === 'priestTrain') {
    // Radiant sunburst / cross
    ctx.fillRect(-3.5, -14, 7, 28)
    ctx.fillRect(-14, -3.5, 28, 7)
  } else if (key === 'blizzard' || key === 'water_elemental' || key === 'elemental' || key === 'brilliance_aura') {
    // Crystal star / ice shard
    for (let i = 0; i < 6; i++) {
      const a = (i * Math.PI) / 3
      ctx.beginPath()
      ctx.moveTo(0, 0)
      ctx.lineTo(Math.cos(a) * 14, Math.sin(a) * 14)
      ctx.stroke()
    }
    ctx.beginPath()
    ctx.arc(0, 0, 5, 0, Math.PI * 2)
    ctx.fill()
  } else if (key === 'flame_strike' || key === 'inner_fire' || key === 'mortar' || key === 'flare') {
    // Rising flame
    ctx.beginPath()
    ctx.moveTo(0, -15)
    ctx.quadraticCurveTo(14, 0, 8, 13)
    ctx.quadraticCurveTo(0, 16, -8, 13)
    ctx.quadraticCurveTo(-14, 0, 0, -15)
    ctx.fill()
  } else {
    // Heroic diamond star / rune crest
    ctx.beginPath()
    ctx.moveTo(0, -14)
    ctx.lineTo(12, 0)
    ctx.lineTo(0, 14)
    ctx.lineTo(-12, 0)
    ctx.closePath()
    ctx.fill()
    ctx.strokeStyle = '#ffffff88'
    ctx.beginPath()
    ctx.arc(0, 0, 5, 0, Math.PI * 2)
    ctx.stroke()
  }

  ctx.restore()
}

export function getCustomAtlasUrl(): string {
  if (cachedUrl) return cachedUrl
  const c = document.createElement('canvas')
  c.width = COLS * CELL
  c.height = ROWS * CELL
  const ctx = c.getContext('2d')!
  ICON_LIST.forEach((key, idx) => {
    const col = idx % COLS
    const row = Math.floor(idx / COLS)
    const x = col * CELL
    const y = row * CELL
    const [top, bot, accent] = COLORS[key] ?? ['#2b2e3a', '#10121a', '#ffd870']
    const g = ctx.createLinearGradient(x, y, x, y + CELL)
    g.addColorStop(0, top)
    g.addColorStop(1, bot)
    ctx.fillStyle = g
    ctx.fillRect(x, y, CELL, CELL)
    // Soft inner vignette & gold bevel border
    const rg = ctx.createRadialGradient(x + CELL / 2, y + CELL / 2, 4, x + CELL / 2, y + CELL / 2, CELL * 0.6)
    rg.addColorStop(0, accent + '44')
    rg.addColorStop(1, '#00000000')
    ctx.fillStyle = rg
    ctx.fillRect(x, y, CELL, CELL)
    drawGlyph(ctx, key, x + CELL / 2, y + CELL / 2, accent)
    ctx.strokeStyle = '#c4a25966'
    ctx.lineWidth = 2
    ctx.strokeRect(x + 1, y + 1, CELL - 2, CELL - 2)
  })
  cachedUrl = c.toDataURL('image/png')
  return cachedUrl
}

export function applyCustomIcon(el: HTMLElement, key: string): boolean {
  const idx = (ICON_LIST as readonly string[]).indexOf(key)
  if (idx === -1) return false
  const col = idx % COLS
  const row = Math.floor(idx / COLS)
  el.classList.add('cicon')
  el.style.backgroundImage = `url("${getCustomAtlasUrl()}")`
  el.style.backgroundSize = `${COLS * 100}% ${ROWS * 100}%`
  el.style.backgroundPosition = `${(col * 100) / (COLS - 1)}% ${(row * 100) / (ROWS - 1)}%`
  return true
}
