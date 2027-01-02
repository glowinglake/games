import { wildSide } from '../factions/wild/rosters.ts'
import { skillsFor } from '../factions/abilities.ts'
import { sortSelection, nextSubgroup } from '../ui/selection.ts'
import { isResource, type Command, type Entity, type Structure, type Order } from '../game.ts'
import { distance, type Point } from '../navigation.ts'
import { $, t, sound } from '../preferences.ts'
import type { Session, TargetMode } from '../session.ts'
import type { createLabels } from '../ui/labels.ts'
const PRODUCTION_KINDS = ['keep', 'barracks', 'altar', 'sanctum', 'workshop', 'aviary']
export function createOrders(app: Session, labels: ReturnType<typeof createLabels>, refresh: () => void) {
  const { view } = app
  const { notice } = labels
  let idleCursor = 0
  function resetMode() {
    app.mode = ''
    view.strike = false
    view.ritual = undefined
    view.placing = undefined
    view.box = undefined
    app.drag = undefined
    view.canvas.style.cursor = 'default'
    $('tip').hidden = true
  }
  function aim(which: TargetMode, building?: Structure) {
    resetMode()
    app.mode = which
    view.strike = app.mode === 'strike'
    view.placing = building
    const caster = selected()
    if (caster && typeof which === 'object' && which.type === 'ability') {
      const spec = skillsFor(caster).get(which.ability)
      if (spec?.range) view.ritual = { caster, range: spec.range, radius: spec.radius }
    }
    view.canvas.style.cursor = 'crosshair'
  }
  function select(ids: number[]) {
    resetMode()
    app.cardMenu = 'main'
    view.selection = sortSelection(app.game, ids)
    app.hudKey = ''
    if (!$('play').hidden) refresh()
  }
  const selected = () => app.game.find(view.selection[0])
  function issue(cmd: Command) {
    if (app.replay) return
    // Expand building groups into normal single-building orders so recordings
    // don't depend on the player's current selection or hotkeys.
    if (view.selection.length > 1 && (cmd.type === 'train' || cmd.type === 'rally' || cmd.type === 'summonHero')) {
      const source = app.game.find(cmd.id)
      const selectedEntities = view.selection
        .map((id) => app.game.find(id))
        .filter((u): u is Entity => !!u && !u.mobile && !u.progress)
      if (cmd.type === 'rally') {
        const producers = selectedEntities.filter((u) => PRODUCTION_KINDS.includes(u.kind))
        for (const b of producers) if (b.id !== cmd.id) app.game.issue({ ...cmd, id: b.id })
      } else {
        const buildings = selectedEntities.filter((u) => u.kind === source?.kind)
        if (buildings.length) {
          const producer = buildings.reduce((a, b) => (b.queue.length < a.queue.length ? b : a))
          cmd = { ...cmd, id: producer.id }
        }
      }
    }
    const error = app.game.issue(cmd)
    if (error) {
      sound('error')
      const messages: Record<string, string> = {
        reserve: t('战意或月露不足', 'Not enough Fury or Dew'),
        research: wildSide(app.game.faction)
          ? t('请先完成相关研究', 'Research the required upgrade first')
          : app.game.undead
            ? t('请先研究相应科技', 'Research the required technology first')
            : t('请先在王城研究攻城术', 'Research siegecraft at your Town Hall first'),
        potion: t('无法使用该物品', 'Cannot use that item right now'),
        range: t('超出施法距离', 'Out of range'),
        funds: t('黄金或木材不足', 'Not enough gold or lumber'),
        souls: t('灵魂不足 · 击杀附近部队或使用封魂瓶', 'Not enough souls. Fight nearby or use a Soul Jar.'),
        supply: wildSide(app.game.faction)
          ? t('需要更多人口建筑', 'Increase food capacity')
          : app.game.undead
            ? t('建造墓园增加人口', 'Build a Graveyard for more food')
            : t('人口不足，请建造农舍', 'Build a Farm for more food'),
        queue: t('队列已满（最多 7 个）', 'Queue full (max 7)'),
        site: t('请选择开阔空地（不可建在桥面）', 'Choose open ground (not on a bridge)'),
        cooldown: t('冷却中或法力不足', 'Recharging or low mana'),
        tech:
          app.game.faction !== 'human'
            ? t('需要前置建筑或主城升级', 'Requires another structure or a higher Court tier')
            : t('前置建筑或主城等级未满足', 'Prerequisite building or Town Hall tier required'),
        level: t('需要英雄达到 6 级', 'Requires Hero Level 6'),
      }
      notice(
        messages[error] ??
          (app.game.faction !== 'human' && ['tier2', 'tier3', 'workshop', 'aviary', 'knight'].includes(error)
            ? messages.tech
            : t('指令无效', 'Unavailable')),
      )
      return
    }
    // Tutorial progression
    if (app.tutorial === 1 && cmd.type === 'order' && cmd.order === 'gather') app.tutorial = 2
    if (app.tutorial === 2 && cmd.type === 'place' && cmd.kind === 'altar') app.tutorial = 3
    if (app.tutorial === 3 && cmd.type === 'place' && cmd.kind === 'barracks') app.tutorial = 4
    if (app.tutorial === 4 && (cmd.type === 'summonHero' || (cmd.type === 'train' && cmd.kind === 'hero'))) {
      app.tutorial = 5
      app.tutorialEnd = app.game.time + 12
    }
    sound('order')
    resetMode()
    if (cmd.type === 'place') app.cardMenu = 'main'
    app.hudKey = ''
  }
  function army() {
    select(app.game.army.map((u) => u.id))
  }
  function idleWorker() {
    const workers = app.game.units.filter((u) => u.team === 0 && u.kind === 'worker' && u.order === 'idle')
    if (!workers.length) return notice(t('没有闲置工人', 'No idle workers'))
    const w = workers[idleCursor++ % workers.length]
    select([w.id])
    view.panTo(w)
  }
  function cycleSubgroup(reverse = false) {
    resetMode()
    view.selection = nextSubgroup(app.game, view.selection, reverse)
    app.cardMenu = 'main'
    app.hudKey = ''
    if (!$('play').hidden) refresh()
  }
  function order(p: Point, context = false, enqueue = false) {
    const u = selected()
    if (!u) return
    if (view.placing) return issue({ type: 'place', id: u.id, kind: view.placing, p })
    if (app.mode === 'strike') return issue({ type: 'cast', skill: 'strike', p })
    let hit = p === view.cursor ? view.hover : undefined
    if (context && u.mobile && view.selection.some((id) => app.game.find(id)?.kind === 'worker')) {
      if (!hit || (hit.team === 0 && hit.mobile)) {
        const building = app.game.units
          .filter(
            (v) =>
              !v.team &&
              !v.mobile &&
              v.hp > 0 &&
              (v.progress > 0 || v.hp < v.max) &&
              distance(p, v) <= v.r + 14,
          )
          .sort(
            (a, b) => Number(b.progress > 0) - Number(a.progress > 0) || distance(p, a) - distance(p, b),
          )[0]
        const node =
          !building &&
          app.game.units
            .filter((v) => isResource(v) && v.hp > 0 && distance(p, v) <= v.r + 10)
            .sort((a, b) => distance(p, a) - distance(p, b))[0]
        if (building) hit = building
        else if (node) hit = node
      }
    }
    if (typeof app.mode === 'object') {
      if (app.mode.type === 'heroSpell') return issue({ ...app.mode, p, target: hit?.id })
      return issue({
        type: 'unitAbility',
        ids: view.selection,
        ability: app.mode.ability,
        p,
        target: hit?.id,
      })
    }
    if (!u.mobile) {
      const producers = view.selection
        .map((id) => app.game.find(id))
        .filter((e): e is Entity => !!e && !e.mobile && !e.progress && PRODUCTION_KINDS.includes(e.kind))
      if (producers.length) issue({ type: 'rally', id: producers[0].id, p, target: hit?.id })
      return
    }
    let action: Order = app.mode === 'march' ? 'march' : app.mode === 'patrol' ? 'patrol' : 'walk',
      target: number | undefined
    if (app.mode === 'gather' && hit && isResource(hit)) {
      action = 'gather'
      target = hit.id
    } else if (app.mode === 'repair' && hit && !hit.team && !hit.mobile) {
      action = hit.progress ? 'build' : 'repair'
      target = hit.id
    } else if (hit && (context || app.mode === 'march')) {
      if (hit.team === 1 || hit.team === 3) {
        action = 'attack'
        target = hit.id
      }
      if (context && view.selection.some((id) => app.game.find(id)?.kind === 'worker')) {
        if (isResource(hit)) {
          action = 'gather'
          target = hit.id
        }
        if (!hit.team && !hit.mobile) {
          action = hit.progress ? 'build' : 'repair'
          target = hit.id
        }
      }
    }
    issue({ type: 'order', order: action, ids: view.selection, p, target, enqueue })
  }

  function hero() {
    if (app.game.hero) {
      select([app.game.hero.id])
      view.panTo(app.game.hero)
    } else if (app.game.revive > 0) {
      notice(t('英雄召唤/复活中 ', 'Hero ready in ') + Math.ceil(app.game.revive) + 's')
    } else {
      notice(
        wildSide(app.game.faction)
          ? t('请建造', 'Build ') + labels.kindName('altar')
          : app.game.undead
            ? t('请在回魂祭坛召唤或复活英雄', 'Summon or revive a lord at the Altar of Echoes.')
            : t('请建造国王祭坛以召唤/复活英雄', 'Build an Altar of Kings to summon/revive your Hero'),
      )
    }
  }

  function rallyToHero(h?: Entity): boolean {
    if (app.replay || !h || h.hp <= 0) return false
    const producers = view.selection
      .map((id) => app.game.find(id))
      .filter((e): e is Entity => !!e && !e.mobile && !e.progress && PRODUCTION_KINDS.includes(e.kind))
    if (!producers.length) return false
    issue({ type: 'rally', id: producers[0].id, p: { x: h.x, y: h.y }, target: h.id })
    if (producers.some((b) => b.rallyTarget === h.id))
      notice(t('集结点已设为 ', 'Rally point set to ') + labels.kindName('hero', 1, h.heroClass))
    return true
  }

  return { aim, resetMode, issue, selected, select, cycleSubgroup, order, rallyToHero, idleWorker, army, hero }
}
