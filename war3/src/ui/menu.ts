import { FACTION_IDS, getFaction, type Faction } from '../factions/index.ts'
import { Game, dt, type RecordData } from '../game.ts'
import type { createOrders } from '../input/targeting.ts'
import { MAP_IDS, MAPS, type MapId } from '../maps.ts'
import { $, options as o, persist, sound, t } from '../preferences.ts'
import { type Session } from '../session.ts'
import { Playback, parseRecord, restoreGame } from '../simulation/replay.ts'
import { button } from './common.ts'
import {
  createDialogs,
  difficultyLabel,
  mapBadge,
  mapButtonLabel,
  rivalOptionLabel,
} from './dialogs.ts'
import { createExplore } from './explore.ts'
import type { createHud } from './hud.ts'
import type { createLabels } from './labels.ts'
import { restoreGroups } from './selection.ts'
import { renderSettings } from './settings.ts'

export function createMenus(
  app: Session,
  labels: ReturnType<typeof createLabels>,
  orders: ReturnType<typeof createOrders>,
  display: ReturnType<typeof createHud>,
) {
  const { view } = app
  const { names, traits, notice, fmt, portrait } = labels
  const { select } = orders
  const { hud } = display
  const dialogs = createDialogs(app, () => home(), () => menu())
  const { dialog, closeDialog, preferences, help, allies, logDialog, credits, recordError } = dialogs
  const explore = createExplore(labels, closeDialog)

  const resolvedRival = (): Faction | undefined => (o.rival === 'auto' ? undefined : o.rival)

  function theme() {
    const f = getFaction(app.game.faction)
    document.body.classList.toggle('undead', app.game.undead)
    document.body.dataset.faction = f.id
    $('souls').hidden = f.resource.cap === 0
    $('souls').title = t(...f.resource.tooltip)
    $('objective').textContent = t('⚔ 摧毁', '⚔ Destroy ') + labels.kindName('keep', 1, undefined, app.game.rival)
    portrait($('idle-art'), 'worker')
  }

  function menu() {
    theme()
    const factionsEl = $('factions')
    factionsEl.replaceChildren()
    for (const side of FACTION_IDS) {
      const b = button(
        factionsEl,
        t(...getFaction(side).name),
        () => {
          if (side === o.faction) return
          o.faction = side
          if (o.rival === side) o.rival = 'auto'
          o.champion = 0
          persist()
          home()
        },
        side === o.faction,
      )
      b.dataset.faction = side
      b.setAttribute('aria-pressed', String(side === o.faction))
    }
    let optsEl = document.getElementById('skirmish-opts')
    if (!optsEl) {
      optsEl = document.createElement('div')
      optsEl.id = 'skirmish-opts'
      factionsEl.after(optsEl)
    }
    optsEl.replaceChildren()
    const mRow = document.createElement('div')
    mRow.className = 'row compact'
    mRow.id = 'map-row'
    const mLabel = document.createElement('span')
    mLabel.textContent = t('地图', 'Map')
    const mGrid = document.createElement('div')
    mGrid.className = 'map-grid'
    for (const id of MAP_IDS) {
      const spec = MAPS[id]
      const mb = button(
        mGrid,
        mapButtonLabel(id),
        () => {
          if (o.map === id) return
          o.map = id
          persist()
          home()
        },
        o.map === id,
      )
      mb.dataset.map = id
      mb.title = t(spec.zh, spec.en) + ' · ' + spec.wc3Size + ' · ' + spec.players
      mb.setAttribute('aria-label', mb.title)
      mb.setAttribute('aria-pressed', String(o.map === id))
    }
    mRow.append(mLabel, mGrid)
    optsEl.append(mRow)

    const rRow = document.createElement('div')
    rRow.className = 'row compact'
    rRow.id = 'rival-row'
    const rLabel = document.createElement('span')
    rLabel.textContent = t('对手', 'Rival')
    rRow.append(rLabel)
    for (const rv of ['auto', ...FACTION_IDS] as const) {
      const rb = button(
        rRow,
        rivalOptionLabel(rv),
        () => {
          if (o.rival === rv) return
          o.rival = rv
          persist()
          app.game = new Game(o.champion, true, o.faction, resolvedRival(), o.difficulty, o.map)
          menu()
        },
        o.rival === rv,
      )
      rb.dataset.rival = rv
      rb.title = rv === 'auto' ? t('自动匹配对手', 'Default rival') : t(...getFaction(rv).name)
      rb.setAttribute('aria-label', rb.title)
      rb.setAttribute('aria-pressed', String(o.rival === rv))
    }
    optsEl.append(rRow)

    const dRow = document.createElement('div')
    dRow.className = 'row compact'
    dRow.id = 'difficulty-row'
    const dLabel = document.createElement('span')
    dLabel.textContent = t('难度', 'Level')
    dRow.append(dLabel)
    for (const diff of ['relaxed', 'normal', 'hard'] as const) {
      const db = button(
        dRow,
        difficultyLabel(diff),
        () => {
          if (o.difficulty === diff) return
          o.difficulty = diff
          persist()
          app.game = new Game(o.champion, true, o.faction, resolvedRival(), o.difficulty, o.map)
          menu()
        },
        o.difficulty === diff,
      )
      db.dataset.difficulty = diff
      db.setAttribute('aria-pressed', String(o.difficulty === diff))
    }
    optsEl.append(dRow)

    document.documentElement.lang = o.english ? 'en' : 'zh'
    $('title').innerText = t('烬落', 'Emberfall')
    $('subtitle').innerText = t(...getFaction(app.game.faction).menuSubtitle)
    $('lords').replaceChildren()
    names().forEach((name, i) => {
      const b = button(
        $('lords'),
        '',
        () => {
          o.champion = i
          persist()
          menu()
          app.game = new Game(i, true, o.faction, resolvedRival(), o.difficulty, o.map)
          app.menuTime = app.game.faction !== 'human' ? 2 + i * 2 : i < 2 ? 3 : 21
          notice(name + ' · ' + traits()[i])
        },
        i === o.champion,
      )
      b.title = name + ' · ' + traits()[i]
      b.setAttribute('aria-label', name)
      portrait(b, 'hero', i)
    })
    $('start').innerText = t('⚔ 遭遇战', '⚔ Skirmish')
    $('start').onclick = () => begin()
    const el = $('choices')
    el.replaceChildren()
    const exBtn = button(el, t('📖 探索阵营', '📖 Explore Factions'), () => explore.open(o.faction))
    exBtn.id = 'explore-btn'
    button(el, t('新手教程', 'Tutorial'), () => begin(true))
    button(el, t('读取游戏', 'Load game'), () => load(false))
    button(el, t('录像', 'Replays'), () => load(true))
    button(el, t('设置', 'Settings'), preferences)
    button(el, t('玩法说明', 'How to play'), help)
    button(el, t('制作鸣谢', 'Credits'), credits)
    button(el, '♫ ' + (o.sound ? t('声音：开', 'Sound on') : t('声音：关', 'Sound off')), () => {
      o.sound = !o.sound
      persist()
      menu()
    })
    button(el, document.fullscreenElement ? t('窗口', 'Window') : t('全屏', 'Fullscreen'), async () => {
      try {
        if (document.fullscreenElement) await document.exitFullscreen()
        else await document.documentElement.requestFullscreen()
      } catch {
        notice(t('浏览器不支持全屏', 'Fullscreen unavailable'))
      }
    })
    renderSettings($('settings'), app, menu, menu)
    $('help').innerText = t('任务 (F9)', 'Quests (F9)')
    $('pause').innerText = t('菜单 (F10)', 'Menu (F10)')
    $('allies').innerText = t('盟友 (F11)', 'Allies (F11)')
    $('log').innerText = t('日志 (F12)', 'Log (F12)')
    $('inv-label').innerText = t('物品栏', 'INVENTORY')
    $('btn-bars').classList.toggle('active', o.bars)
    $('btn-fog').classList.toggle('active', view.fogTint)
    ;['gold', 'wood', 'food'].forEach(
      (k, i) => ($(k).parentElement!.title = [t('黄金', 'Gold'), t('木材', 'Lumber'), t('人口', 'Food')][i]),
    )
    portrait($('hero-art'), 'hero')
  }

  function home() {
    view.menu = true
    app.game = new Game(o.champion, true, o.faction, resolvedRival(), o.difficulty, o.map)
    app.cursorLog = undefined
    app.replay = undefined
    $('overlay').hidden = $('play').hidden = true
    $('shade').hidden = $('menu').hidden = false
    $('toast').hidden = true
    app.menuTime = 0
    menu()
  }

  function storeRecord(key: string) {
    try {
      const history = app.game.history
      const record = key === 'save' ? { ...history, groups: app.groups } : history
      localStorage.setItem('ember3.' + key, JSON.stringify(record))
      return true
    } catch {
      notice(t('存储空间不足', 'Browser storage full'))
      return false
    }
  }

  function load(watch: boolean) {
    const raw = localStorage.getItem(watch ? 'ember3.replay' : 'ember3.save')
    if (!raw)
      return notice(
        watch
          ? t('完成或退出一场战斗后可观看录像', 'Finish or leave a match to record it')
          : t('暂无存档。在战斗菜单中保存游戏。', 'No save yet. Save from the battle menu.'),
      )
    let rec: RecordData & { groups?: unknown }
    try {
      rec = parseRecord(raw)
    } catch (error) {
      return recordError(error)
    }
    dialog(
      watch ? t('战斗录像', 'Last replay') : t('读取游戏', 'Load game'),
      '<p>' +
        names(rec.faction)[rec.champion] +
        (rec.rival ? ' vs ' + t(...getFaction(rec.rival).name) : '') +
        (rec.difficulty ? ' · ' + difficultyLabel(rec.difficulty) : '') +
        ' · ' +
        fmt(rec.length * dt) +
        '<br>' +
        mapBadge(rec.map) +
        '</p>',
      [[watch ? t('播放', 'Play') : t('继续', 'Continue'), () => {
        const { groups, ...history } = rec
        begin(false, history, watch, groups)
      }]],
    )
  }

  function begin(teach = false, rec?: RecordData, watch = false, groups?: unknown) {
    try {
      const rival = rec?.rival ?? resolvedRival()
      const difficulty = rec?.difficulty ?? o.difficulty
      const mapId: MapId = rec ? (rec.map ?? 'valley') : o.map
      app.game =
        rec && !watch
          ? restoreGame(rec)
          : new Game(
              rec?.champion ?? o.champion,
              false,
              rec?.faction ?? o.faction,
              rival,
              difficulty,
              mapId,
            )
    } catch (error) {
      return recordError(error)
    }
    theme()
    app.speed = 1
    app.battleLog = []
    app.replay = watch ? rec : undefined
    app.cursorLog = app.replay ? new Playback(app.replay) : undefined
    app.game.sound = sound
    app.groups = restoreGroups(app.game, watch ? undefined : groups)
    view.menu = false
    view.yaw = 0
    app.targetZoom = view.zoom = 1
    view.panTo(app.game.map.playerBase)
    $('menu').hidden = $('shade').hidden = $('overlay').hidden = $('toast').hidden = true
    $('play').hidden = false
    app.tutorial = teach ? 1 : 0
    app.acc = 0
    portrait($('hero-art'), 'hero')
    const keep = app.game.units.find((u) => u.team === 0 && u.kind === 'keep')
    select(keep ? [keep.id] : [])
    app.hudKey = ''
    hud()
    if (!teach && !watch) notice(t(...getFaction(app.game.faction).openingNotice))
  }

  function pause() {
    const actions: [string, () => void][] = []
    if (!app.replay)
      actions.push([
        t('保存游戏', 'Save game'),
        () => {
          if (storeRecord('save')) notice(t('保存成功', 'Game saved'))
        },
      ])
    actions.push(
      [t('设置', 'Settings'), preferences],
      [
        t('返回主菜单', 'Main menu'),
        () => {
          if (!app.replay) storeRecord('replay')
          home()
        },
      ],
    )
    dialog(
      t('暂停', 'Paused'),
      '<p>' + fmt(app.game.time) + ' · ' + t('击杀 ', 'Kills ') + app.game.kills + '</p>',
      actions,
    )
  }

  function end() {
    if (!app.replay) storeRecord('replay')
    const title =
      app.game.result === 'win'
        ? t('胜利', 'Victory')
        : app.game.result
          ? t('战败', 'Defeat')
          : t('录像结束', 'Replay finished')
    dialog(title, '<p>' + fmt(app.game.time) + ' · ' + t('击杀 ', 'Kills ') + app.game.kills + '</p>', [
      [t('再战', 'New battle'), () => begin()],
      [t('主菜单', 'Main menu'), home],
    ])
    $('dialog').lastElementChild!.remove()
  }

  return { help, home, closeDialog, menu, pause, allies, logDialog, end, recordError }
}
