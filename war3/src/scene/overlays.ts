import type { View } from '../view.ts'
import { isResource, stats, type Entity, type Game } from '../game.ts'
import { type Point, clamp, distance } from '../navigation.ts'
import { tall } from './picking.ts'
import { unitsById } from '../factions/roster.ts'

type HealthBar = Point & { width: number; h: number }

export function placeHealthBar(occupied: HealthBar[], { x, y }: Point, width: number, h: number) {
  // Visit bars from bottom to top. Moving upward can never hit a bar we
  // already cleared. Retesting it can loop forever when subpixel rounding
  // makes (other.y - h - 2) + h + 2 slightly larger than other.y.
  for (const other of occupied) {
    if (Math.abs(other.x - x) >= (width + other.width) / 2 + 3 || y >= other.y + other.h + 2) continue
    y = Math.min(y, other.y - h - 2)
  }
  const bar = { x, y, width, h }
  const index = occupied.findIndex((other) => other.y < y)
  if (index < 0) occupied.push(bar)
  else occupied.splice(index, 0, bar)
  return bar
}

export function circle(view: View, p: Point, r: number, color: string, weight = 2, dash?: number[]) {
  const c = view.ctx
  c.save()
  c.beginPath()
  c.strokeStyle = color
  c.lineWidth = weight
  if (dash) c.setLineDash(dash)
  for (let i = 0; i <= 48; i++) {
    const a = (i * Math.PI) / 24,
      q = view.project({ x: p.x + Math.sin(a) * r, y: p.y + Math.cos(a) * r }, 2)
    if (!i) c.moveTo(q.x, q.y)
    else c.lineTo(q.x, q.y)
  }
  c.stroke()
  c.restore()
}

function drawStatusOverlays(view: View, u: Entity, display: Point, time: number) {
  const c = view.ctx
  const baseR = u.r * (u.mobile ? 1.28 : 1.08)
  if (u.kind === 'hero' && u.skillRanks[2] > 0) {
    if (u.heroClass === 'paladin') {
      circle(view, display, 200, 'rgba(255, 215, 95, 0.28)', 1.5, [10, 8])
    } else if (u.heroClass === 'archmage') {
      circle(view, display, 215, 'rgba(92, 168, 255, 0.30)', 1.5, [10, 8])
    }
  }
  if (u.divineTimer > 0) {
    const pulse = 1 + 0.05 * Math.sin(time * 7)
    circle(view, display, (baseR + 5) * pulse, 'rgba(255, 217, 74, 0.92)', 2.4)
    circle(view, display, (baseR + 9) * pulse, 'rgba(255, 244, 178, 0.5)', 1.4, [14, 10])
  }
  if (u.slowTimer > 0) {
    circle(view, display, baseR + 4, 'rgba(126, 232, 255, 0.85)', 2, [6, 5])
  }
  if (u.banishTimer > 0) {
    circle(view, display, baseR + 3, 'rgba(80, 255, 168, 0.72)', 2.2)
  }
  if (u.invisTimer > 0) {
    circle(view, display, baseR + 2, 'rgba(180, 210, 255, 0.68)', 1.8, [5, 5])
  }
  if (u.innerFireTimer > 0) {
    circle(view, display, baseR + 2, 'rgba(255, 174, 66, 0.76)', 1.8)
    const apex = view.project(display, tall[u.kind] + 15 + Math.sin(time * 5) * 2)
    c.save()
    c.fillStyle = '#ffbc52'
    c.strokeStyle = '#3b2108'
    c.lineWidth = 1.2
    c.beginPath()
    c.moveTo(apex.x, apex.y - 5)
    c.lineTo(apex.x + 4, apex.y)
    c.lineTo(apex.x, apex.y + 5)
    c.lineTo(apex.x - 4, apex.y)
    c.closePath()
    c.fill()
    c.stroke()
    c.restore()
  }
  if (u.polyTimer > 0) {
    const top = view.project(display, tall[u.kind] + 20)
    c.save()
    c.fillStyle = 'rgba(248, 244, 232, 0.94)'
    c.strokeStyle = '#2d2922'
    c.lineWidth = 1.4
    c.beginPath()
    c.roundRect(top.x - 22, top.y - 8, 44, 15, 7)
    c.fill()
    c.stroke()
    c.font = 'bold 9px sans-serif'
    c.textAlign = 'center'
    c.textBaseline = 'middle'
    c.fillStyle = '#2d2922'
    c.fillText('SHEEP', top.x, top.y)
    c.restore()
  }
}

function drawPendingQueue(view: View, game: Game, u: Entity, display: Point) {
  if (!u.mobile || !u.pending.length) return
  const c = view.ctx
  c.save()
  const start = view.project(u.goal ?? u.route[u.route.length - 1] ?? display, 2)
  c.strokeStyle = 'rgba(118, 255, 134, 0.52)'
  c.lineWidth = 1.6
  c.setLineDash([6, 6])
  c.beginPath()
  c.moveTo(start.x, start.y)
  const pts: { x: number; y: number; n: number }[] = []
  u.pending.forEach((wp, i) => {
    const target = wp.target ? game.find(wp.target) : undefined
    const dest = target ? (view.actors.get(target.id)?.motion.point ?? target) : wp.p
    const q = view.project(dest, 2)
    c.lineTo(q.x, q.y)
    pts.push({ x: q.x, y: q.y, n: i + 1 })
  })
  c.stroke()
  c.setLineDash([])
  for (const pt of pts) {
    c.fillStyle = 'rgba(24, 62, 30, 0.85)'
    c.strokeStyle = '#7dff8e'
    c.lineWidth = 1.5
    c.beginPath()
    c.arc(pt.x, pt.y, 7, 0, Math.PI * 2)
    c.fill()
    c.stroke()
    c.font = 'bold 9px sans-serif'
    c.textAlign = 'center'
    c.textBaseline = 'middle'
    c.fillStyle = '#eaffed'
    c.fillText(String(pt.n), pt.x, pt.y + 0.5)
  }
  c.restore()
}
export function text(view: View, p: Point, label: string, color: string) {
  const c = view.ctx
  c.font = 'bold 15px Georgia,serif'
  c.textAlign = 'center'
  c.strokeStyle = '#151720'
  c.lineWidth = 3
  c.strokeText(label, p.x, p.y)
  c.fillStyle = color
  c.fillText(label, p.x, p.y)
}
export function drawRallyFlag(view: View, game: Game, source: Entity, time: number) {
  const c = view.ctx,
    m = view.mini.getContext('2d')!
  const rallyEnt = source.rallyTarget ? game.find(source.rallyTarget) : undefined
  const dest = rallyEnt ? (view.actors.get(rallyEnt.id)?.motion.point ?? rallyEnt) : source.rally
  if (!dest) return
  const isEnemy = rallyEnt && (rallyEnt.team === 1 || rallyEnt.team === 3)
  const color =
    rallyEnt?.kind === 'mine'
      ? '#ffd452'
      : rallyEnt?.kind === 'grove'
        ? '#66e878'
        : isEnemy
          ? '#ff5c5c'
          : source.faction === 'orc'
            ? '#ff9936'
            : source.faction === 'nightelf'
              ? '#a8ffde'
              : source.undead
                ? '#6bffe2'
                : '#ffe078'
  // Subtle pulsing ground ring around the rally target or point
  const pulse = 1 + 0.06 * Math.sin(time * 4.5)
  const ringR = rallyEnt ? rallyEnt.r * 1.18 * pulse : 12 * pulse
  circle(view, dest, ringR, '#0a0e1488', 4)
  circle(view, dest, ringR, color, 2)
  // Project flagpole base above ground, resource/building, or moving unit/Hero
  const lift = !rallyEnt
    ? 1
    : rallyEnt.mobile
      ? (rallyEnt.flying ? 46 : 0) + tall[rallyEnt.kind] + 14
      : tall[rallyEnt.kind] * 0.72
  const base = view.project(dest, lift)
  const poleH = 28
  const topY = base.y - poleH
  const wave = Math.sin(time * 5.2) * 2.5
  c.save()
  // Ground contact tick when rallying to terrain
  if (!rallyEnt) {
    c.fillStyle = '#070a10aa'
    c.beginPath()
    c.ellipse(base.x, base.y, 5, 2.6, 0, 0, Math.PI * 2)
    c.fill()
  }
  // Pole shadow & metallic shaft
  c.lineCap = 'round'
  c.strokeStyle = '#090b12bb'
  c.lineWidth = 4
  c.beginPath()
  c.moveTo(base.x, base.y)
  c.lineTo(base.x, topY)
  c.stroke()
  c.strokeStyle = '#d8c38c'
  c.lineWidth = 2
  c.beginPath()
  c.moveTo(base.x, base.y)
  c.lineTo(base.x, topY)
  c.stroke()
  // Fluttering swallowtail pennant banner
  c.beginPath()
  c.moveTo(base.x, topY + 1)
  c.quadraticCurveTo(base.x + 10, topY + 1 + wave * 0.5, base.x + 21, topY + 3 + wave)
  c.lineTo(base.x + 15, topY + 7.5 + wave * 0.75)
  c.lineTo(base.x + 21, topY + 12 + wave)
  c.quadraticCurveTo(base.x + 10, topY + 13 + wave * 0.45, base.x, topY + 13)
  c.closePath()
  c.fillStyle = color
  c.shadowColor = color
  c.shadowBlur = 6
  c.fill()
  c.shadowBlur = 0
  c.strokeStyle = '#24190e'
  c.lineWidth = 1.4
  c.stroke()
  // Golden finial orb on top of flagpole
  c.fillStyle = '#fff0b2'
  c.strokeStyle = '#3d2a0d'
  c.lineWidth = 1.2
  c.beginPath()
  c.arc(base.x, topY, 2.8, 0, Math.PI * 2)
  c.fill()
  c.stroke()
  c.restore()
  // Mini flag marker on minimap
  m.save()
  m.fillStyle = color
  m.strokeStyle = '#0e1018'
  m.lineWidth = 4
  m.beginPath()
  m.moveTo(dest.x, dest.y + 4)
  m.lineTo(dest.x, dest.y - 38)
  m.lineTo(dest.x + 32, dest.y - 26)
  m.lineTo(dest.x, dest.y - 14)
  m.closePath()
  m.stroke()
  m.fill()
  m.restore()
}
export function hud(view: View, game: Game, elapsed: number, time = game.time) {
  const c = view.ctx,
    m = view.mini.getContext('2d')!
  const mw = game.map.w,
    mh = game.map.h
  const ms = Math.max(mw, mh) / 1536
  m.setTransform(1, 0, 0, 1, 0, 0)
  m.drawImage(view.miniGround, 0, 0)
  m.setTransform(view.mini.width / mw, 0, 0, view.mini.height / mh, 0, 0)
  m.fillStyle = '#10172277'
  m.fillRect(0, 0, mw, mh)
  m.save()
  m.globalCompositeOperation = 'multiply'
  m.globalAlpha = view.fogTint ? 0.66 : 0.2
  m.drawImage(view.vision.field, 0, 0, mw, mh)
  m.restore()
  if (view.pingPoint && view.pingTime > 0) {
    const pulse = 24 + 38 * ((view.pingTime * 2) % 1)
    m.beginPath()
    m.arc(view.pingPoint.x, view.pingPoint.y, pulse, 0, Math.PI * 2)
    m.strokeStyle = '#ffdf6e'
    m.lineWidth = 10
    m.stroke()
  }
  if (view.alertPoint && view.alertTime > 0) {
    const phase = (view.alertTime * 2.2) % 1
    const phase2 = (phase + 0.5) % 1
    m.save()
    m.strokeStyle = `rgba(255, 58, 52, ${(1 - phase * 0.72).toFixed(2)})`
    m.lineWidth = 10
    m.beginPath()
    m.arc(view.alertPoint.x, view.alertPoint.y, 22 + 54 * phase, 0, Math.PI * 2)
    m.stroke()
    m.strokeStyle = `rgba(255, 102, 74, ${(1 - phase2 * 0.72).toFixed(2)})`
    m.lineWidth = 7
    m.beginPath()
    m.arc(view.alertPoint.x, view.alertPoint.y, 22 + 54 * phase2, 0, Math.PI * 2)
    m.stroke()
    m.restore()
  }
  game.map.camps.forEach((p, i) => {
    if (!game.units.some((u) => u.camp === i)) return
    const tier = p.tier
    const rad = (tier === 'green' ? 24 : tier === 'red' ? 34 : 30) * ms
    const fill = tier === 'green' ? '#4be06b' : tier === 'red' ? '#ff4d3b' : '#ff9c24'
    const stroke = tier === 'green' ? '#143218' : tier === 'red' ? '#3d0e0a' : '#451d0c'
    m.beginPath()
    m.arc(p.x, p.y, rad, 0, Math.PI * 2)
    m.fillStyle = fill
    m.fill()
    m.strokeStyle = stroke
    m.lineWidth = 7 * ms
    m.stroke()
  })
  const occupied: HealthBar[] = []
  let boxSet: Set<number> | undefined
  if (view.box) {
    const boxUnits = game.units.filter(
      (u) => !u.team && u.mobile && view.actors.get(u.id)?.model.visible && view.enclosedBox(u, view.box!),
    )
    const boxArmy = boxUnits.filter((u) => u.kind !== 'worker')
    boxSet = new Set((boxArmy.length ? boxArmy : boxUnits).map((u) => u.id))
  }
  for (const u of game.units) {
    const actor = view.actors.get(u.id)
    if (!actor?.model.visible) continue
    const display = actor.motion.point
    const hero = u.kind === 'hero',
      selected = view.selection.includes(u.id),
      hover = u === view.hover,
      preSelected = !!boxSet?.has(u.id)
    const r = u.kind === 'keep' ? 35 : u.mobile ? 14 : 20
    const color = !u.team ? '#79fa69' : u.team === 1 ? '#ff5151' : u.team === 3 ? '#ff9e38' : '#ffda68'
    m.fillStyle = selected ? 'white' : color
    m.strokeStyle = '#191725'
    m.lineWidth = 6
    m.strokeRect(display.x - r, display.y - r, r * 2, r * 2)
    m.fillRect(display.x - r, display.y - r, r * 2, r * 2)
    if (selected || hero || hover || preSelected) {
      const rad = u.r * (u.mobile ? 1.24 : 1.08)
      circle(view, display, rad, '#1823168c', 4)
      if (selected && !u.progress && u.faction === 'nightelf' && (u.kind === 'farm' || u.kind === 'keep'))
        circle(view, display, 156, '#82efdf66', 1.4)
      const sanctuary = unitsById[u.unitId].sanctuary
      if (selected && !u.progress && sanctuary) circle(view, display, sanctuary, '#76f5dd77', 1.5)
      circle(view, display, rad, preSelected ? '#aaff70' : hero ? '#ffdb57' : color)
      if (hero && selected) circle(view, display, rad + 3, '#fff8b3a1', 1.5)
    }
    if (selected && (u.rally || u.rallyTarget)) drawRallyFlag(view, game, u, time)
    if (selected && u.pending.length > 0) drawPendingQueue(view, game, u, display)
    drawStatusOverlays(view, u, display, time)
    if (!isResource(u) && (selected || hover || u.progress || (view.bars && (u.mobile || u.hp < u.max)))) {
      const w = hero ? 66 : u.mobile ? clamp(16 * view.scale, 24, 38) : 75
      const h = hero || u.progress ? 13 : 7
      const q = placeHealthBar(occupied, view.project(display, tall[u.kind] + 3), w, h)
      c.fillStyle = '#0b0b0e'
      c.fillRect(q.x - w / 2 - 1, q.y - 1, w + 2, h)
      c.fillStyle = color
      c.fillRect(q.x - w / 2, q.y, (w * u.hp) / u.max, 5)
      if (hero) {
        c.fillStyle = '#459aff'
        c.fillRect(q.x - w / 2, q.y + 6, (w * u.mana) / Math.max(1, u.maxMana), 5)
        text(view, { x: q.x - w / 2 - 9, y: q.y + 10 }, String(u.level), '#ffdf86')
      }
      if (u.progress) {
        c.fillStyle = '#ffc345'
        c.fillRect(q.x - w / 2, q.y + 6, w * (1 - u.progress / stats[u.kind][6]), 5)
      }
    }
    if (u.cargo) text(view, view.project(display, 22), '♦', '#ffd250')
  }
  const bottomEl = document.getElementById('bottom')
  const bottomTop = bottomEl?.offsetTop || innerHeight
  const corners = [
    [0, 49],
    [innerWidth, 49],
    [innerWidth, bottomTop],
    [0, bottomTop],
  ]
  m.beginPath()
  for (const [x, y] of corners) {
    const p = view.world(x, y)
    m.lineTo(clamp(p.x, 5, mw - 5), clamp(p.y, 5, mh - 5))
  }
  m.closePath()
  m.lineWidth = 7
  m.strokeStyle = 'white'
  m.stroke()
  for (const e of game.effects) {
    const f = 1 - Math.max(0, e.life - elapsed) / e.total,
      k = e.kind
    const color =
      k === 'moon'
        ? '#8cffda'
        : k === 'ember'
          ? '#ff8031'
          : k === 'frost'
            ? '#96edff'
            : k === 'eclipse' || k === 'volley'
              ? '#c297ff'
              : k === 'soul'
                ? '#6bffe2'
                : k === 'heal'
                  ? '#74ffa2'
                  : k === 'haste'
                    ? '#a7c3ff'
                    : k === 'red'
                      ? '#ff5040'
                      : k === 'point'
                        ? '#7dff67'
                        : '#ffdb61'
    c.save()
    c.globalAlpha = 1 - f * f
    if (e.label) text(view, view.project(e, 35 + f * 29), e.label, color)
    else if (e.end) {
      const a = view.project(e, e.launch ?? 19),
        b = view.project(e.end, 16)
      const x = a.x + (b.x - a.x) * f,
        y = a.y + (b.y - a.y) * f - Math.sin(Math.PI * f) * 12
      c.beginPath()
      c.moveTo(x, y)
      c.lineTo(x + (a.x - b.x) * 0.12, y + (a.y - b.y) * 0.12)
      c.shadowColor = color
      c.shadowBlur = 7
      c.strokeStyle = k === 'soul' ? color : '#fff5bd'
      c.lineWidth = 3
      c.stroke()
    } else if (k === 'point' || k === 'red') circle(view, e, 25 - 20 * f, color, 3)
    else {
      const r = e.radius ?? (k === 'heal' ? 140 : k === 'burst' ? 23 : 76)
      c.shadowColor = color
      c.shadowBlur = 12
      circle(view, e, r * f, color, 2)
      if (view.quality === 1 && k === 'strike') {
        const q = view.project(e)
        c.fillStyle = '#fff5ac'
        c.fillRect(q.x - 3, q.y - 180, 6, 180)
      }
    }
    c.restore()
  }
  if (view.ritual) {
    const { caster, range, radius } = view.ritual
    circle(view, view.actors.get(caster.id)?.motion.point ?? caster, range, '#94eed998')
    circle(view, view.cursor, radius, distance(view.cursor, caster) <= range ? '#86ffdc' : '#ff5656', 2)
  }
  if (view.strike && game.hero) {
    circle(view, view.actors.get(game.hero.id)?.motion.point ?? game.hero, 215, '#ffeaa3a1')
    circle(view, view.cursor, 76, distance(view.cursor, game.hero) <= 215 ? '#ffdc6a' : '#ff5656')
  }
  if (view.placing)
    circle(
      view,
      view.cursor,
      stats[view.placing][3],
      game.valid(view.placing, view.cursor) ? '#67ff69' : '#ff4833',
      4,
    )
  if (view.box) {
    const { x0, y0, x1, y1 } = view.box
    c.fillStyle = '#7bff882c'
    c.strokeStyle = '#aaff70'
    c.lineWidth = 1.5
    c.fillRect(x0, y0, x1 - x0, y1 - y0)
    c.strokeRect(x0, y0, x1 - x0, y1 - y0)
  }
}
