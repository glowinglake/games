import {
  Game,
  dt,
  foodCost,
  isResource,
  stats,
  unitMeta,
  cost,
  camps,
  type Command,
  type Entity,
  type ItemId,
  type Kind,
  type RecordData,
  type Structure,
  type Order,
} from './game.ts'
import { clamp, distance, W, H, type Point } from './navigation.ts'
import { View, loaded, sprite } from './view.ts'
import { $, options as o, t, persist, sound } from './preferences.ts'

if (
  !document
    .querySelector<HTMLCanvasElement>('#world')!
    .getContext('webgl2', { antialias: true, powerPreference: 'high-performance' })
) {
  $('loading').innerText = 'WebGL 2 required · 请开启硬件加速'
  throw new Error('WebGL 2 unavailable')
}
await loaded
const view = new View()
let game = new Game(o.champion, true)
let replay: RecordData | undefined,
  replayIndex = 0,
  speed = 1
let mode = '',
  cardMenu: 'main' | 'build' | 'skills' = 'main',
  tutorial = 0,
  tutorialEnd = 0
let pointer = { x: -1, y: -1 },
  pointerInside = false,
  pointerOverControl = false,
  drag: Point | undefined,
  pan: Point | undefined
let toastTimer = 0,
  menuTime = 0
let lastClickTime = 0,
  lastClickUnitId = -1,
  lastGroupKey = '',
  lastGroupTime = 0,
  idleCursor = 0,
  campPingIdx = 0
let battleLog: string[] = []
let bindings: Record<string, () => void> = {}
const groups: Record<string, number[]> = {}
const held = new Set<string>()
const modal = () => !$('overlay').hidden
const names = () => [
  t('曙光骑士', 'Dawn Knight'),
  t('赤盾卫士', 'Crimson Guard'),
  t('幽冥领主', 'Wraith Lord'),
  t('夜影女王', 'Night Queen'),
]
const traits = () => [
  t('法力回复加快', 'Faster mana regeneration'),
  t('额外 170 生命', '170 extra health'),
  t('额外 8 攻击', '8 extra damage'),
  t('远程攻击', 'Ranged attacks'),
]
const kindName = (k: Kind) =>
  ({
    keep: t('王城', 'Town Hall'),
    altar: t('国王祭坛', 'Altar of Kings'),
    barracks: t('兵营', 'Barracks'),
    tower: t('日辉塔', 'Scout Tower'),
    farm: t('农舍', 'Farm'),
    mine: t('金矿', 'Gold Mine'),
    grove: t('林场', 'Timber Grove'),
    ballista: t('弩炮', 'Ballista'),
    guard: t('步兵', 'Footman'),
    archer: t('弓手', 'Archer'),
    worker: t('农民', 'Peasant'),
    hero: names()[game.history.champion],
  })[k]
const itemInfo = (id: ItemId) =>
  ({
    hp_potion: {
      icon: '🧪',
      name: t('治疗药水', 'Potion of Healing'),
      desc: t('恢复英雄 240 点生命值', 'Restores 240 HP to your hero'),
    },
    mp_potion: {
      icon: '💧',
      name: t('法力药水', 'Potion of Mana'),
      desc: t('恢复英雄 100 点法力值', 'Restores 100 Mana to your hero'),
    },
    scroll_speed: {
      icon: '📜',
      name: t('加速卷轴', 'Scroll of Speed'),
      desc: t('全军攻击加速 8 秒', 'Hastes your army for 8 seconds'),
    },
  })[id]

function notice(str: string) {
  battleLog.unshift(fmt(game.time) + ' · ' + str)
  if (battleLog.length > 24) battleLog.pop()
  $('toast').innerText = str
  $('toast').hidden = false
  clearTimeout(toastTimer)
  toastTimer = window.setTimeout(() => ($('toast').hidden = true), 2600)
}
const fmt = (n: number) =>
  [Math.floor(n / 60), Math.floor(n % 60)].map((x) => String(x).padStart(2, '0')).join(':')
function button(parent: HTMLElement, text: string, action: () => void, active = false) {
  const b = document.createElement('button')
  b.textContent = text
  b.onclick = () => {
    sound('click')
    action()
  }
  if (active) b.className = 'active'
  parent.append(b)
  return b
}
function tile(el: HTMLElement, atlas: string, i: number) {
  const n = atlas === 'lords' ? 2 : atlas === 'icons' ? 4 : 3
  el.classList.add(n === 2 ? 'lord' : n === 4 ? 'icon' : 'art')
  el.style.setProperty('--x', ((i % n) * 100) / (n - 1) + '%')
  el.style.setProperty('--y', (Math.floor(i / n) * 100) / (n === 4 ? 3 : 1) + '%')
  el.style.setProperty('--img', 'url(/art/' + atlas + '.png)')
}
function syncSlider(a: HTMLInputElement) {
  a.style.setProperty('--attr-min', a.min || '0')
  a.style.setProperty('--attr-max', a.max || '100')
  a.style.setProperty('--control-value', a.value)
}
function settings(parent: HTMLElement, refresh: () => void) {
  parent.replaceChildren()
  const row = (label = '') => {
    const r = document.createElement('div')
    r.className = 'row'
    if (label) r.innerHTML = '<span>' + label + '</span>'
    parent.append(r)
    return r
  }
  for (const k of ['music', 'fx'] as const) {
    const r = row(k === 'music' ? t('音乐', 'Music') : t('音效', 'Effects'))
    const a = document.createElement('input')
    a.type = 'range'
    a.min = '0'
    a.max = '100'
    a.step = '1'
    a.value = String(Math.round(o[k] * 100))
    a.setAttribute('aria-label', k)
    a.setAttribute('aria-valuetext', a.value + '%')
    const val = document.createElement('span')
    val.className = 'val'
    val.textContent = a.value + '%'
    syncSlider(a)
    a.oninput = () => {
      o[k] = Number(a.value) / 100
      val.textContent = a.value + '%'
      a.setAttribute('aria-valuetext', val.textContent)
      syncSlider(a)
      persist()
    }
    r.append(a, val)
  }
  const er = row(t('边缘滚屏', 'Edge scroll'))
  const ea = document.createElement('input')
  ea.type = 'range'
  ea.min = '0'
  ea.max = '100'
  ea.step = '5'
  ea.value = String(Math.round((o.edgeScroll ?? 0.55) * 100))
  ea.setAttribute('aria-label', 'edgeScroll')
  const evalEl = document.createElement('span')
  evalEl.className = 'val'
  const fmtEdge = (v: number) => (v === 0 ? t('关', 'Off') : v + '%')
  evalEl.textContent = fmtEdge(Number(ea.value))
  ea.setAttribute('aria-valuetext', evalEl.textContent)
  syncSlider(ea)
  ea.oninput = () => {
    const v = Number(ea.value)
    o.edgeScroll = v / 100
    evalEl.textContent = fmtEdge(v)
    ea.setAttribute('aria-valuetext', evalEl.textContent)
    syncSlider(ea)
    persist()
  }
  er.append(ea, evalEl)

  const q = row(t('画质', 'Quality'))
  ;[t('自动', 'Auto'), t('低', 'Low'), t('中', 'Med'), t('高', 'High'), t('极致', 'Ultra')].forEach(
    (s, i) =>
      button(
        q,
        s,
        () => {
          o.quality = i
          persist()
          refresh()
        },
        i === o.quality,
      ),
  )
  const desc = document.createElement('div')
  desc.className = 'desc'
  desc.innerText =
    o.quality === 1
      ? t('精简光效，优先帧率', 'Reduced lighting for speed')
      : t('边缘平滑，环境光遮蔽，更多动态灯光', 'Smooth edges, soft shadows and dynamic light')
  parent.append(desc)
  const hk = row(t('热键模式', 'Hotkeys'))
  for (const grid of [false, true])
    button(
      hk,
      grid ? t('网格 (QWER)', 'Grid (QWER)') : t('经典', 'Classic'),
      () => {
        o.gridKeys = grid
        persist()
        refresh()
        hudKey = ''
      },
      !!o.gridKeys === grid,
    )
  const checks = row()
  for (const k of ['bars', 'fps'] as const) {
    const label = document.createElement('label'),
      check = document.createElement('input')
    check.type = 'checkbox'
    check.checked = o[k]
    check.onchange = () => {
      o[k] = check.checked
      persist()
    }
    label.append(
      check,
      k === 'bars' ? t('显示血条和法力条', 'Health & mana bars') : t('显示帧率', 'Show FPS'),
    )
    checks.append(label)
  }
  const lang = row('语言 / Language')
  lang.classList.add('small')
  for (const en of [false, true])
    button(
      lang,
      en ? 'English' : '中文',
      () => {
        o.english = en
        persist()
        menu()
        refresh()
        hudKey = ''
      },
      o.english === en,
    )
}
function dialog(title: string, body: string, actions: [string, () => void][] = []) {
  held.clear()
  drag = pan = view.box = undefined
  $('overlay').hidden = false
  const el = $('dialog')
  el.innerHTML = '<h2>' + title + '</h2><div class="rule"></div>' + body
  for (const [text, fn] of actions) button(el, text, fn)
  button(el, t('返回', 'Back'), closeDialog)
}
function closeDialog() {
  if ((game.result || (replay && game.tick >= replay.length)) && !view.menu) {
    home()
    return
  }
  $('overlay').hidden = true
}
function preferences() {
  dialog(t('设置', 'Settings'), '<div class="options"></div>')
  settings(document.querySelector('.options')!, preferences)
}
function help() {
  dialog(
    t('任务与说明 (F9)', 'Quests & Guide (F9)'),
    t(
      '<p><strong>魔兽争霸 3 经典开局：</strong>开局仅拥有 1 座王城与 5 名农民（500 金 / 150 木 / 5/12 人口）。请先派遣农民采集金矿与林场。</p><p><strong>建造与英雄：</strong>选中农民按 <b>B</b> 打开建造菜单：农舍(F)、兵营(B)、国王祭坛(A)、日辉塔(T)。多名农民可协作加速建造，Esc 可取消施工/训练并退款。建成国王祭坛后可免费召唤首位英雄（占 5 人口），阵亡后需在祭坛花金币复活。</p><p><strong>热键与物品栏：</strong>可在设置中切换 <b>经典</b> 与 <b>网格 (QWER/ASDF/ZXCV)</b>。经典模式下：王城训练农民 <b>P</b>、兵营训练步兵 <b>F</b>、集结点 <b>Y</b>、取消 <b>Esc</b>；农民维修 <b>R</b>、采集 <b>G</b>；英雄技能升级 <b>O</b>。物品栏使用小键盘 <b>Numpad 7/8/4/5/1/2</b>（或点击使用，经典模式下 <b>R</b> 喝血瓶）。</p>',
      '<p><strong>Classic Warcraft III Opening:</strong> Start with 1 Town Hall and 5 Peasants (500 Gold / 150 Lumber / 5/12 Food). Send Peasants to gather gold and lumber first.</p><p><strong>Building & Hero:</strong> Select a Peasant and press <b>B</b> for Build Structure: Farm (F), Barracks (B), Altar of Kings (A), Scout Tower (T). Multiple Peasants power-build faster; Esc cancels construction (75% refund) or queued units (100% refund). Summon your first Hero free at the Altar (5 Food); revive fallen Heroes there for gold.</p><p><strong>Hotkeys & Inventory:</strong> Toggle <b>Classic</b> or <b>Grid (QWER/ASDF/ZXCV)</b> in Settings. Classic: Town Hall Peasant <b>P</b>, Barracks Footman <b>F</b>, Rally <b>Y</b>, Cancel <b>Esc</b>; Peasant Repair <b>R</b>, Gather <b>G</b>; Hero Abilities <b>O</b>. Inventory slots map to <b>Numpad 7/8/4/5/1/2</b> (plus click, or <b>R</b> for Potion in Classic).</p>',
    ),
  )
}
function allies() {
  dialog(
    t('盟友与情报 (F11)', 'Allies & Intel (F11)'),
    '<p>' +
      t('阵营：人族远征军（西岸） vs 幽冥军团（东岸）', 'Factions: Human Alliance (West) vs Dusk Scourge (East)') +
      '</p><p>' +
      t('当前维护费：', 'Upkeep: ') +
      (game.upkeep === 'none'
        ? t('无维护费 (100% 金矿收益)', 'No Upkeep (100% gold income)')
        : game.upkeep === 'low'
          ? t('低维护费 (70% 金矿收益)', 'Low Upkeep (70% gold income)')
          : t('高维护费 (40% 金矿收益)', 'High Upkeep (40% gold income)')) +
      '</p><p>' +
      t('已击杀：', 'Kills: ') +
      game.kills +
      ' · ' +
      t('敌方波次：', 'Enemy waves: ') +
      game.raids +
      '</p>',
  )
}
function logDialog() {
  const lines = battleLog.length
    ? battleLog.map((l) => '<div>' + l + '</div>').join('')
    : t('暂无消息记录', 'No messages yet')
  dialog(t('消息记录 (F12)', 'Message Log (F12)'), '<p>' + lines + '</p>')
}
function menu() {
  document.documentElement.lang = o.english ? 'en' : 'zh'
  $('title').innerText = t('烬落', 'Emberfall')
  $('subtitle').innerText = t('古冢边境之战', 'The Tomb Marches')
  $('lords').replaceChildren()
  names().forEach((name, i) => {
    const b = button(
      $('lords'),
      '',
      () => {
        o.champion = i
        persist()
        menu()
        game = new Game(i, true)
        menuTime = i < 2 ? 3 : 21
        notice(name + ' · ' + traits()[i])
      },
      i === o.champion,
    )
    b.title = name + ' · ' + traits()[i]
    b.setAttribute('aria-label', name)
    tile(b, 'lords', i)
  })
  $('start').innerText = t('⚔ 遭遇战', '⚔ Skirmish')
  $('start').onclick = () => begin()
  const el = $('choices')
  el.replaceChildren()
  button(el, t('新手教程', 'Tutorial'), () => begin(true))
  button(el, t('读取游戏', 'Load game'), () => load(false))
  button(el, t('录像', 'Replays'), () => load(true))
  button(el, t('设置', 'Settings'), preferences)
  button(el, t('玩法说明', 'How to play'), help)
  button(el, t('制作鸣谢', 'Credits'), () =>
    dialog(
      t('制作鸣谢', 'Credits'),
      t(
        '<p>烬落 · 古冢边境之战</p><p>根据您提供的游戏实录改编。音乐取自原实录，插画使用 OpenAI 图像生成工具创作。网页版使用 TypeScript 和 Three.js WebGL。</p>',
        '<p>Emberfall · The Tomb Marches</p><p>Adapted from your original game footage, with audio from your recording and art created with OpenAI image generation. Built with TypeScript and Three.js WebGL.</p>',
      ),
    ),
  )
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
  settings($('settings'), menu)
  $('help').innerText = t('任务 (F9)', 'Quests (F9)')
  $('pause').innerText = t('菜单 (F10)', 'Menu (F10)')
  $('allies').innerText = t('盟友 (F11)', 'Allies (F11)')
  $('log').innerText = t('日志 (F12)', 'Log (F12)')
  $('inv-label').innerText = t('物品栏', 'INVENTORY')
  $('objective').innerText = t('⚔ 摧毁幽冥主城', '⚔ Destroy the eastern keep')
  $('btn-bars').classList.toggle('active', o.bars)
  $('btn-fog').classList.toggle('active', view.fogTint)
  ;['gold', 'wood', 'food'].forEach(
    (k, i) =>
      ($(k).parentElement!.title = [t('黄金', 'Gold'), t('木材', 'Lumber'), t('人口', 'Food')][i]),
  )
  const heroArt = $('hero-art')
  heroArt.className = ''
  tile(heroArt, 'lords', game.history.champion)
}
function home() {
  view.menu = true
  game = new Game(o.champion, true)
  replay = undefined
  $('overlay').hidden = $('play').hidden = true
  $('shade').hidden = $('menu').hidden = false
  $('toast').hidden = true
  menuTime = 0
  menu()
}
function storeRecord(key: string) {
  try {
    localStorage.setItem('ember3.' + key, JSON.stringify(game.history))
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
  const rec: RecordData = JSON.parse(raw)
  dialog(
    watch ? t('战斗录像', 'Last replay') : t('读取游戏', 'Load game'),
    '<p>' + names()[rec.champion] + ' · ' + fmt(rec.length * dt) + '</p>',
    [[watch ? t('播放', 'Play') : t('继续', 'Continue'), () => begin(false, rec, watch)]],
  )
}
function playback(rec: RecordData) {
  while (replayIndex < rec.commands.length && rec.commands[replayIndex].tick <= game.tick)
    game.issue(rec.commands[replayIndex++].action, false)
}
function begin(teach = false, rec?: RecordData, watch = false) {
  // Always start real matches with authentic WC3 state: 1 Town Hall + 5 Peasants
  game = new Game(rec?.champion ?? o.champion, false)
  speed = 1
  replayIndex = 0
  battleLog = []
  replay = watch ? rec : undefined
  if (rec && !watch) {
    while (game.tick < rec.length && !game.result) {
      playback(rec)
      game.step()
    }
    playback(rec)
    game.history = rec
    game.message = ''
  }
  game.sound = sound
  for (const k in groups) delete groups[k]
  view.menu = false
  view.yaw = 0
  view.zoom = 1
  view.panTo({ x: 361, y: 424 })
  $('menu').hidden = $('shade').hidden = $('overlay').hidden = $('toast').hidden = true
  $('play').hidden = false
  tutorial = teach ? 1 : 0
  acc = 0
  const heroArt = $('hero-art')
  heroArt.className = ''
  tile(heroArt, 'lords', game.history.champion)
  const keep = game.units.find((u) => u.team === 0 && u.kind === 'keep')
  select(keep ? [keep.id] : [])
  hudKey = ''
  hud()
  if (!teach && !watch)
    notice(
      t(
        '开局：1 王城 + 5 农民 · F8 找农民 · 按 B 建造祭坛/兵营',
        'Start: 1 Town Hall + 5 Peasants · F8 idle worker · B builds Altar & Barracks',
      ),
    )
}
function pause() {
  const actions: [string, () => void][] = []
  if (!replay)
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
        if (!replay) storeRecord('replay')
        home()
      },
    ],
  )
  dialog(
    t('暂停', 'Paused'),
    '<p>' + fmt(game.time) + ' · ' + t('击杀 ', 'Kills ') + game.kills + '</p>',
    actions,
  )
}
function end() {
  if (!replay) storeRecord('replay')
  const title =
    game.result === 'win'
      ? t('胜利', 'Victory')
      : game.result
        ? t('战败', 'Defeat')
        : t('录像结束', 'Replay finished')
  dialog(title, '<p>' + fmt(game.time) + ' · ' + t('击杀 ', 'Kills ') + game.kills + '</p>', [
    [t('再战', 'New battle'), () => begin()],
    [t('主菜单', 'Main menu'), home],
  ])
  $('dialog').lastElementChild!.remove()
}
function resetMode() {
  mode = ''
  view.strike = false
  view.placing = undefined
  view.box = undefined
  drag = undefined
  view.canvas.style.cursor = 'default'
  $('tip').hidden = true
}
function aim(which: string, building?: Structure) {
  resetMode()
  mode = which
  view.strike = mode === 'strike'
  view.placing = building
  view.canvas.style.cursor = 'crosshair'
}
function select(ids: number[]) {
  resetMode()
  cardMenu = 'main'
  // Authentic Warcraft III 12-unit selection cap
  view.selection = [...new Set(ids)].slice(0, 12)
  hudKey = ''
  if (!$('play').hidden) hud()
}
const selected = () => game.find(view.selection[0])
function issue(cmd: Command) {
  if (replay) return
  const error = game.issue(cmd)
  if (error) {
    const messages: Record<string, string> = {
      research: t('请先在王城研究攻城术', 'Research siegecraft at your Town Hall first'),
      potion: t('无法使用该物品', 'Cannot use that item right now'),
      range: t('超出施法距离', 'Out of range'),
      funds: t('黄金或木材不足', 'Not enough gold or lumber'),
      supply: t('人口不足，请建造农舍', 'Build a Farm for more food'),
      queue: t('队列已满（最多 7 个）', 'Queue full (max 7)'),
      site: t('请选择西岸的空地', 'Choose open ground west of the river'),
      cooldown: t('冷却中或法力不足', 'Recharging or low mana'),
    }
    notice(messages[error] ?? t('指令无效', 'Unavailable'))
    return
  }
  // Tutorial progression
  if (tutorial === 1 && cmd.type === 'order' && cmd.order === 'gather') tutorial = 2
  if (tutorial === 2 && cmd.type === 'place' && cmd.kind === 'altar') tutorial = 3
  if (tutorial === 3 && cmd.type === 'place' && cmd.kind === 'barracks') tutorial = 4
  if (tutorial === 4 && cmd.type === 'train' && cmd.kind === 'hero') {
    tutorial = 5
    tutorialEnd = game.time + 12
  }
  sound('order')
  resetMode()
  if (cmd.type === 'place') cardMenu = 'main'
  hudKey = ''
}
function army() {
  select(game.army.map((u) => u.id))
}
function idleWorker() {
  const workers = game.units.filter((u) => u.team === 0 && u.kind === 'worker' && u.order === 'idle')
  if (!workers.length) return notice(t('没有闲置农民', 'No idle Peasants'))
  const w = workers[idleCursor++ % workers.length]
  select([w.id])
  view.panTo(w)
}
function cycleSubgroup() {
  const kinds = [...new Set(view.selection.map((id) => game.find(id)?.kind).filter(Boolean))] as Kind[]
  if (kinds.length < 2) return
  const nextKind = kinds[1]
  const front = view.selection.filter((id) => game.find(id)?.kind === nextKind)
  const rest = view.selection.filter((id) => game.find(id)?.kind !== nextKind)
  view.selection = [...front, ...rest]
  cardMenu = 'main'
  hudKey = ''
}
function order(p: Point, context = false, enqueue = false) {
  const u = selected(),
    hit = view.hit(game, p)
  if (!u) return
  if (view.placing) return issue({ type: 'place', id: u.id, kind: view.placing, p })
  if (mode === 'strike') return issue({ type: 'cast', skill: 'strike', p })
  if (!u.mobile) {
    if (['keep', 'barracks', 'altar'].includes(u.kind)) issue({ type: 'rally', id: u.id, p })
    return
  }
  let action: Order = mode === 'march' ? 'march' : mode === 'patrol' ? 'patrol' : 'walk',
    target: number | undefined
  if (mode === 'gather' && hit && isResource(hit)) {
    action = 'gather'
    target = hit.id
  } else if (mode === 'repair' && hit && !hit.team && !hit.mobile) {
    action = hit.progress ? 'build' : 'repair'
    target = hit.id
  } else if (hit && (context || mode === 'march')) {
    if (hit.team === 1 || hit.team === 3) {
      action = 'attack'
      target = hit.id
    }
    if (context && view.selection.some((id) => game.find(id)?.kind === 'worker')) {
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

let hudKey = ''
function unitIcon(k: Kind): number {
  return k === 'ballista' ? 11 : k === 'worker' ? 15 : k === 'guard' ? 13 : 14
}
function showTip(title: string, costLine: string, body: string) {
  const tip = $('tip')
  tip.replaceChildren()
  const b = document.createElement('b')
  b.textContent = title
  tip.append(b)
  if (costLine) {
    const c = document.createElement('div')
    c.className = 'tip-cost'
    c.textContent = costLine
    tip.append(c)
  }
  if (body) tip.append(document.createTextNode(body))
  tip.hidden = false
}
function price(k: Kind) {
  const fc = foodCost[k]
  return (
    stats[k][4] +
    t(' 金 · ', ' gold · ') +
    stats[k][5] +
    t(' 木', ' lumber') +
    (fc ? ' · ' + fc + t(' 人口', ' food') : '') +
    ' · ' +
    stats[k][6] +
    's'
  )
}

// Authentic 4x3 (12-slot) Warcraft 3 command card with Classic & Grid (QWER/ASDF/ZXCV) hotkeys
const GRID_KEYS = ['q', 'w', 'e', 'r', 'a', 's', 'd', 'f', 'z', 'x', 'c', 'v']
const NUMPAD_BADGES = ['N7', 'N8', 'N4', 'N5', 'N1', 'N2']
const NUMPAD_SLOT: Record<string, number> = {
  Numpad7: 0,
  Numpad8: 1,
  Numpad4: 2,
  Numpad5: 3,
  Numpad1: 4,
  Numpad2: 5,
}

function commands(u?: Entity) {
  bindings = {}
  const panel = $('commands')
  panel.replaceChildren()
  $('tip').hidden = true
  const slots: (HTMLButtonElement | null)[] = Array(12).fill(null)

  function place(
    slot: number,
    classicKey: string,
    titleBase: string,
    costLine: string,
    body: string,
    icon: number | Kind,
    fn: () => void,
    extraClass = '',
  ) {
    const key = classicKey === 'escape' ? 'escape' : o.gridKeys ? GRID_KEYS[slot] : classicKey
    const labelKey = key === 'escape' ? 'Esc' : key.toUpperCase()
    const title = titleBase + ' [' + labelKey + ']'
    bindings[key] = fn
    const b = document.createElement('button')
    b.onclick = () => {
      sound('click')
      fn()
    }
    b.dataset.slot = String(slot)
    b.dataset.key = key
    if (extraClass) b.classList.add(extraClass)
    b.setAttribute('aria-label', title)
    if (typeof icon === 'number') tile(b, 'icons', icon)
    else tile(b, ...sprite(icon))
    b.innerHTML = '<strong></strong><kbd>' + labelKey + '</kbd>'
    b.onmouseenter = () => showTip(title, costLine, body)
    b.onmouseleave = () => {
      $('tip').hidden = true
    }
    slots[slot] = b
  }

  if (replay) {
    place(
      0,
      'x',
      t('播放速度', 'Playback speed'),
      speed + '×',
      t('切换 1× / 2× / 4×', 'Cycle 1× / 2× / 4×'),
      6,
      () => {
        speed = speed === 1 ? 2 : speed === 2 ? 4 : 1
      },
    )
  } else if (u && u.progress > 0) {
    // Unfinished structure: Cancel Construction (75% refund)
    place(
      11,
      'escape',
      t('取消建造', 'Cancel Construction'),
      t('返还 75% 资源', 'Refund 75% cost'),
      t('拆除施工中的建筑', 'Cancel building under construction'),
      2,
      () => issue({ type: 'cancelBuild', id: u.id }),
    )
  } else if (u?.mobile && u.kind === 'worker' && cardMenu === 'build') {
    // Peasant Build Structure submenu (authentic WC3 sub-card)
    const infos: Record<Structure, string> = {
      farm: t('人口上限 +6', '+6 Food cap'),
      barracks: t('训练步兵、弓手与弩炮', 'Train Footmen, Archers & Ballistas'),
      altar: t('召唤并复活英雄', 'Summon and revive Heroes'),
      tower: t('自动远程防御', 'Automatic ranged defense'),
    }
    const orderList: Structure[] = ['farm', 'barracks', 'altar', 'tower']
    orderList.forEach((k, idx) =>
      place(idx, k[0], kindName(k), price(k), infos[k], k, () => aim('build', k)),
    )
    place(11, 'escape', t('返回', 'Cancel'), '', t('返回主指令面板', 'Return to main commands'), 2, () => {
      cardMenu = 'main'
      hudKey = ''
      hud()
    })
  } else if (u?.mobile && view.selection.includes(game.hero?.id ?? -1) && cardMenu === 'skills') {
    // Hero Abilities submenu to spend skill points
    const skills = ['strike', 'heal', 'haste'] as const
    const labels = [
      [t('升级圣光斩', 'Learn Smite'), t('+40 区域伤害', '+40 Area Damage')],
      [t('升级圣疗', 'Learn Mend'), t('+55 治疗量', '+55 Healing')],
      [t('升级战吼', 'Learn War Cry'), t('+4 秒持续时间', '+4s Duration')],
    ]
    skills.forEach((sk, i) => {
      const k = 'qwe'[i]
      const rank = game.ranks[sk]
      const canUp = game.points > 0 && rank < 3
      place(
        i,
        k,
        labels[i][0] + ' (' + rank + '/3)',
        canUp ? t('消耗 1 技能点', '1 Skill Point') : t('已满级或无点数', 'Max rank or no points'),
        labels[i][1],
        i + 4,
        () => {
          issue({ type: 'talent', skill: sk })
          if (game.points === 0) cardMenu = 'main'
        },
        canUp ? '' : 'waiting',
      )
    })
    place(11, 'escape', t('返回', 'Cancel'), '', t('返回英雄指令面板', 'Return to hero commands'), 2, () => {
      cardMenu = 'main'
      hudKey = ''
      hud()
    })
  } else if (u?.mobile) {
    const immediate = (order: Order) =>
      issue({ type: 'order', order, ids: view.selection, p: { x: 0, y: 0 } })
    // WC3 Row 1: Move, Stop, Hold, Attack
    place(0, 'm', t('移动', 'Move'), '', t('前往目标位置', 'Move to target location'), 0, () => aim('walk'))
    place(1, 's', t('停止', 'Stop'), '', t('停止当前动作', 'Cancel current action'), 2, () => immediate('idle'))
    place(2, 'h', t('坚守', 'Hold Position'), '', t('原地防御，不追击', 'Hold ground without chasing'), 3, () =>
      immediate('hold'),
    )
    place(3, 'a', t('攻击移动', 'Attack'), '', t('沿途攻击任何敌人', 'Attack target or advance'), 1, () =>
      aim('march'),
    )
    // WC3 Row 2: Patrol
    place(4, 'p', t('巡逻', 'Patrol'), '', t('在当前点与目标点之间往返巡逻', 'Patrol between two points'), 7, () =>
      aim('patrol'),
    )
    // WC3 Peasant Row 3: Build [B] at (0,2), Repair [R] at (1,2), Gather [G] at (2,2)
    if (u.kind === 'worker') {
      place(
        8,
        'b',
        t('建造建筑', 'Build Structure'),
        '',
        t('打开建筑建造菜单', 'Open building construction menu'),
        'farm',
        () => {
          cardMenu = 'build'
          hudKey = ''
          hud()
        },
      )
      place(9, 'r', t('维修', 'Repair'), '', t('修复或加速建造建筑', 'Repair or power-build structures'), 11, () =>
        aim('repair'),
      )
      place(10, 'g', t('采集', 'Gather'), '', t('点击金矿或林场采集资源', 'Harvest gold or lumber'), 8, () =>
        aim('gather'),
      )
    }
    // WC3 Hero: Abilities submenu [O] at (3,1); Spells on Row 3 (0..2, 2)
    if (view.selection.includes(game.hero?.id ?? -1)) {
      const plusHeal = 115 + 55 * (game.ranks.heal - 1),
        duration = 10 + 4 * (game.ranks.haste - 1)
      const damage = 80 + game.level * 12 + 40 * (game.ranks.strike - 1)
      place(
        7,
        'o',
        t('英雄技能', 'Hero Abilities'),
        game.points ? t('可用技能点: ' + game.points, 'Skill points: ' + game.points) : '',
        t('打开技能升级菜单', 'Open skill upgrade menu'),
        12,
        () => {
          cardMenu = 'skills'
          hudKey = ''
          hud()
        },
        game.points > 0 ? 'glow-pts' : '',
      )
      place(
        8,
        'q',
        t('圣光斩', 'Smite'),
        t('35 法力 · 冷却 7 秒', '35 mana · 7s cooldown'),
        t('对目标区域造成 ' + damage + ' 点神圣伤害', 'Deals ' + damage + ' holy damage in target area'),
        4,
        () => aim('strike'),
      )
      place(
        9,
        'w',
        t('圣疗', 'Mend'),
        t('45 法力 · 冷却 15 秒', '45 mana · 15s cooldown'),
        t('治疗附近友军 ' + plusHeal + ' 点生命', 'Restores ' + plusHeal + ' HP to nearby allies'),
        5,
        () => issue({ type: 'cast', skill: 'heal', p: { x: 0, y: 0 } }),
      )
      place(
        10,
        'e',
        t('战吼', 'War Cry'),
        t('30 法力 · 冷却 21 秒', '30 mana · 21s cooldown'),
        t('全军攻击加速，持续 ' + duration + ' 秒', 'Boosts army attack speed for ' + duration + 's'),
        6,
        () => issue({ type: 'cast', skill: 'haste', p: { x: 0, y: 0 } }),
      )
      if (!o.gridKeys) {
        ;(['strike', 'heal', 'haste'] as const).forEach((sk, i) => {
          if (game.points > 0 && game.ranks[sk] < 3)
            bindings['tyu'[i]] = () => issue({ type: 'talent', skill: sk })
        })
      }
    }
  } else if (u && (u.kind === 'keep' || u.kind === 'barracks' || u.kind === 'altar')) {
    if (u.kind === 'keep') {
      place(0, 'p', t('训练农民', 'Train Peasant'), price('worker'), t('采集资源与建造建筑', 'Gathers resources and builds'), 15, () =>
        issue({ type: 'train', kind: 'worker', id: u.id }),
      )
      if (game.research === 0)
        place(
          8,
          'b',
          t('研究攻城术', 'Research Siegecraft'),
          t('160 金 · 90 木 · 15 秒', '160 gold · 90 lumber · 15s'),
          t('解锁兵营建造弩炮', 'Unlocks Ballistas at the Barracks'),
          11,
          () => issue({ type: 'research' }),
        )
    } else if (u.kind === 'barracks') {
      const barracksKeys: Record<'guard' | 'archer' | 'ballista', string> = {
        guard: 'f',
        archer: 'a',
        ballista: 'b',
      }
      ;(['guard', 'archer', 'ballista'] as const).forEach((k, idx) =>
        place(
          idx,
          barracksKeys[k],
          t('训练 ', 'Train ') + kindName(k),
          price(k),
          k === 'ballista' ? t('对建筑造成 4 倍伤害', 'Deals 4× siege damage vs buildings') : '',
          unitIcon(k),
          () => issue({ type: 'train', kind: k, id: u.id }),
        ),
      )
    } else if (u.kind === 'altar') {
      const reviving = game.heroDead
      const gCost = reviving ? game.heroReviveCost() : 0
      const costStr = reviving
        ? gCost + t(' 金 · 5 人口 · 12s', ' gold · 5 food · 12s')
        : t('免费 (首位英雄) · 5 人口 · 10s', 'Free (first Hero) · 5 food · 10s')
      place(
        0,
        'h',
        (reviving ? t('复活 ', 'Revive ') : t('召唤 ', 'Summon ')) + names()[game.history.champion],
        costStr,
        traits()[game.history.champion],
        12,
        () => issue({ type: 'train', kind: 'hero', id: u.id }),
        game.hero ? 'waiting' : '',
      )
    }
    // Authentic WC3 Set Rally Point [Y] at (3,1) and Cancel Training [Esc] at (3,2)
    place(7, 'y', t('设置集结点', 'Set Rally Point'), '', t('新单位将自动前往集结点', 'Trained units march to this point'), 0, () =>
      aim('rally'),
    )
    if (u.queue.length)
      place(11, 'escape', t('取消队尾', 'Cancel Last'), t('全额退款', 'Full refund'), t('取消最后一个排队的单位', 'Refund last queued unit'), 2, () =>
        issue({ type: 'cancel', id: u.id }),
      )
  }

  for (let i = 0; i < 12; i++) {
    if (slots[i]) panel.append(slots[i]!)
    else {
      const empty = document.createElement('div')
      empty.className = 'slot empty'
      panel.append(empty)
    }
  }
}

function renderInventory(u?: Entity) {
  const grid = $('inv-grid')
  grid.replaceChildren()
  const showItems = !!u && u.kind === 'hero'
  for (let i = 0; i < 6; i++) {
    const slot = showItems ? game.items[i] : null
    const b = document.createElement('button')
    b.dataset.slot = String(i)
    if (slot) {
      const meta = itemInfo(slot.id)
      const badge = NUMPAD_BADGES[i]
      b.className = 'inv-slot filled'
      b.title = meta.name + ' [' + badge + '] · ' + meta.desc
      b.innerHTML = meta.icon + '<em>' + slot.charges + '</em><kbd>' + badge + '</kbd>'
      b.onmouseenter = () =>
        showTip(
          meta.name + ' [' + badge + ']',
          t('剩余次数: ', 'Charges: ') + slot.charges,
          meta.desc,
        )
      b.onmouseleave = () => ($('tip').hidden = true)
      b.onclick = () => {
        sound('click')
        issue({ type: 'useItem', slot: i })
      }
    } else {
      b.className = 'inv-slot empty'
      b.disabled = true
    }
    grid.append(b)
  }
}

function hero() {
  if (game.hero) {
    select([game.hero.id])
    view.panTo(game.hero)
  } else if (game.revive > 0) {
    notice(t('英雄召唤/复活中 ', 'Hero ready in ') + Math.ceil(game.revive) + 's')
  } else {
    notice(t('请建造国王祭坛以召唤/复活英雄', 'Build an Altar of Kings to summon/revive your Hero'))
  }
}

function hud() {
  view.selection = view.selection.filter((id) => game.find(id))
  const u = selected(),
    n = view.selection.length
  $('gold').innerText = String(game.gold)
  $('wood').innerText = String(game.wood)
  $('food').innerText = game.supply + ' / ' + game.capacity
  $('supply-wrap').classList.toggle('warn', game.supply >= game.capacity)
  const upk = game.upkeep
  const upkEl = $('upkeep')
  upkEl.className = upk
  upkEl.innerText =
    upk === 'none'
      ? t('无维护费', 'No Upkeep')
      : upk === 'low'
        ? t('低维护费 70%', 'Low Upkeep')
        : t('高维护费 40%', 'High Upkeep')

  const day = game.daylight
  $('clock').innerText = (day > 0.45 ? '☀ ' : '☾ ') + fmt(game.time)
  $('dial-ring').style.setProperty(
    '--dial-glow',
    day > 0.45 ? 'rgba(255, 214, 110, 0.4)' : 'rgba(110, 165, 255, 0.4)',
  )

  // Hero Portrait Rail: ONLY visible after Hero is summoned or queued at Altar
  const h = game.hero
  const heroQueued = game.units.some((v) => v.team === 0 && v.kind === 'altar' && v.queue.includes('hero'))
  $('hero-rail').hidden = !game.heroSummoned && !heroQueued
  $('hero-lvl').textContent = String(game.level)
  $('hero-pts').hidden = !game.points || !h
  $('hero-revive').hidden = !!h
  if (!h) $('hero-revive').textContent = game.revive > 0 ? Math.ceil(game.revive) + 's' : '✝'
  $('hero-hp').style.width = h ? Math.min(100, (100 * h.hp) / h.max) + '%' : '0%'
  $('hero-mp').style.width = h ? Math.min(100, (100 * game.mana) / 150) + '%' : '0%'

  // Bottom-left Idle Peasant button
  const idleCount = game.units.filter((w) => w.team === 0 && w.kind === 'worker' && w.order === 'idle').length
  $('idle-btn').hidden = idleCount === 0
  $('idle-count').textContent = String(idleCount)

  const itemsSig = game.items.map((s) => (s ? s.id + s.charges : '_')).join(',')
  const key = [
    u?.id,
    cardMenu,
    Math.sign(game.research),
    game.points,
    game.level,
    itemsSig,
    n,
    u?.queue.join(','),
    !!u?.progress,
    game.heroDead,
    !!game.hero,
    view.selection.join(','),
    o.english,
    o.gridKeys,
    speed,
  ].join(':')
  if (key !== hudKey) {
    hudKey = key
    commands(u)
    renderInventory(u)
    const panel = $('selected')
    if (!u && mode) resetMode()
    if (!u) {
      panel.innerHTML = t('左键点选或框选部队', 'Click or drag to select units')
    } else if (n > 1) {
      // Authentic WC3 2x6 (12-unit) Selection Grid
      panel.innerHTML = '<div class="info"><div class="sel-grid"></div></div>'
      const sg = panel.querySelector('.sel-grid')!
      const leadKind = u.kind
      for (const id of view.selection) {
        const unit = game.find(id)
        if (!unit) continue
        const card = document.createElement('button')
        card.className = 'sel-card' + (unit.kind === leadKind ? ' active-sub' : '')
        const ico = document.createElement('div')
        ico.className = 'sel-ico'
        if (unit.kind === 'hero') tile(ico, 'lords', game.history.champion)
        else if (unit.mobile) tile(ico, 'icons', unitIcon(unit.kind))
        else tile(ico, ...sprite(unit.kind))
        const hp = document.createElement('div')
        hp.className = 'sel-hp'
        const hpFrac = unit.hp / unit.max
        const fill = document.createElement('div')
        fill.style.width = Math.min(100, hpFrac * 100) + '%'
        if (hpFrac < 0.35) fill.className = 'low'
        else if (hpFrac < 0.7) fill.className = 'mid'
        hp.append(fill)
        card.append(ico, hp)
        card.title = kindName(unit.kind) + ' (' + Math.ceil(unit.hp) + '/' + unit.max + ')'
        card.onclick = (ev) => {
          sound('click')
          if (ev.shiftKey) select(view.selection.filter((x) => x !== unit.id))
          else select([unit.id])
        }
        sg.append(card)
      }
    } else {
      // Single-unit / building portrait + Info Panel
      const isHero = u.kind === 'hero'
      const meta = unitMeta[u.kind]
      panel.innerHTML =
        '<div class="portrait-wrap"><button class="portrait"></button><div class="portrait-nums"><span class="hp-txt"></span><span class="mp-txt"></span></div></div><div class="info"></div>'
      const art = panel.querySelector<HTMLButtonElement>('.portrait')!
      if (isHero) tile(art, 'lords', game.history.champion)
      else if (u.mobile) tile(art, 'icons', unitIcon(u.kind))
      else tile(art, ...sprite(u.kind))
      art.onclick = () => view.panTo(u)
      const info = panel.querySelector<HTMLElement>('.info')!

      if (u.progress > 0) {
        info.innerHTML =
          '<div class="name"></div><div class="bar prog"><div class="pbar"></div><b class="ptxt"></b></div><div class="detail"></div>'
      } else if (u.queue.length > 0 && (u.kind === 'keep' || u.kind === 'barracks' || u.kind === 'altar')) {
        // Authentic WC3 7-Slot Production Queue
        info.innerHTML =
          '<div class="name"></div><div class="wc3-queue"><div class="q-top"><button class="qslot q-cur"></button><div class="q-prog"><div class="q-label"></div><div class="bar prog"><div class="pbar"></div><b class="ptxt"></b></div></div></div><div class="q-row"></div></div>'
        const curBtn = info.querySelector<HTMLButtonElement>('.q-cur')!
        const first = u.queue[0]
        if (first === 'hero') tile(curBtn, 'lords', game.history.champion)
        else tile(curBtn, 'icons', unitIcon(first))
        curBtn.title = t('点击取消', 'Click to cancel')
        curBtn.onclick = () => {
          sound('click')
          issue({ type: 'cancel', id: u.id, index: 0 })
        }
        const row = info.querySelector('.q-row')!
        for (let qi = 1; qi < 7; qi++) {
          const qk = u.queue[qi]
          const qb = document.createElement('button')
          qb.className = qk ? 'qslot' : 'qslot empty'
          if (qk) {
            if (qk === 'hero') tile(qb, 'lords', game.history.champion)
            else tile(qb, 'icons', unitIcon(qk))
            qb.innerHTML = '<kbd>' + (qi + 1) + '</kbd>'
            qb.title = t('点击取消 ', 'Click to cancel ') + kindName(qk)
            qb.onclick = () => {
              sound('click')
              issue({ type: 'cancel', id: u.id, index: qi })
            }
          } else qb.disabled = true
          row.append(qb)
        }
      } else {
        // Single-unit WC3 stats panel (Attack, Armor, Hero STR/AGI/INT & XP)
        const baseAtk = game.power(u)
        const atkLine = baseAtk
          ? '<div class="wc3-stat">⚔ <b>' +
            Math.max(1, baseAtk - meta.spread) +
            '-' +
            (baseAtk + meta.spread) +
            '</b> ' +
            meta.attackType +
            '</div>'
          : ''
        const armorLine =
          '<div class="wc3-stat">🛡 <b>' +
          (meta.armor + (isHero ? game.level - 1 : 0)) +
          '</b> ' +
          meta.armorType +
          '</div>'
        const heroAttrs = isHero
          ? '<div class="wc3-stat">💪 <b>' +
            ((meta.str ?? 20) + (game.level - 1) * 3) +
            '</b> · 🏃 <b>' +
            ((meta.agi ?? 14) + (game.level - 1) * 2) +
            '</b> · 🔮 <b>' +
            ((meta.int ?? 16) + (game.level - 1) * 2) +
            '</b></div>'
          : ''
        info.innerHTML =
          '<div class="name"></div>' +
          (isHero ? '<div class="bar xp"><div class="xpbar"></div><b class="xptxt"></b></div>' : '') +
          '<div class="wc3-stats">' +
          atkLine +
          armorLine +
          heroAttrs +
          '</div><div class="detail"></div>'
      }
      if (isHero && !o.gridKeys) bindings.r = () => issue({ type: 'potion' })
    }
  }

  // Live numeric & progress updates
  if (u && n === 1) {
    const isHero = u.kind === 'hero'
    const nameEl = document.querySelector('.name')
    if (nameEl)
      nameEl.textContent =
        kindName(u.kind) + (isHero ? ' · Lv ' + game.level : '')
    const hpTxt = document.querySelector('.hp-txt')
    const mpTxt = document.querySelector('.mp-txt')
    if (hpTxt) hpTxt.textContent = Math.ceil(u.hp) + '/' + u.max
    if (mpTxt) mpTxt.textContent = isHero ? Math.floor(game.mana) + '/150' : ''
    const pbar = document.querySelector<HTMLElement>('.pbar')
    const ptxt = document.querySelector<HTMLElement>('.ptxt')
    if (u.progress > 0 && pbar && ptxt) {
      const total = stats[u.kind][6]
      const pct = Math.min(100, Math.round((1 - u.progress / total) * 100))
      pbar.style.width = pct + '%'
      ptxt.textContent = pct + '%'
      const det = document.querySelector('.detail')
      if (det) det.textContent = t('建造中 · 可增派农民加速', 'Constructing · Add Peasants to power-build')
    } else if (u.queue.length > 0 && pbar && ptxt) {
      const qk = u.queue[0]
      const needed = game.buildTime(qk, game.heroDead)
      const pct = Math.min(100, Math.round((u.work / needed) * 100))
      pbar.style.width = pct + '%'
      ptxt.textContent = pct + '%'
      const ql = document.querySelector('.q-label')
      if (ql) ql.textContent = t('正在训练 ', 'Training ') + kindName(qk)
    } else {
      const xpbar = document.querySelector<HTMLElement>('.xpbar')
      const xptxt = document.querySelector<HTMLElement>('.xptxt')
      if (xpbar && xptxt) {
        xpbar.style.width = game.xp + '%'
        xptxt.textContent = 'XP ' + game.xp + ' / 100'
      }
      const det = document.querySelector('.detail')
      if (det) {
        det.textContent = isHero
          ? (game.points ? '★ ' + t('可升级技能 [O]: ', 'Skill pts [O]: ') + game.points + ' ' : '') +
            (game.haste > 0 ? '⚡ ' + Math.ceil(game.haste) + 's' : '')
          : u.kind === 'keep' && game.research !== 0
            ? game.research > 0
              ? t('攻城术研究中 ', 'Siegecraft ') + Math.ceil(game.research) + 's'
              : t('已解锁弩炮', 'Ballistas unlocked')
            : u.kind === 'worker'
              ? t('按 B 建造建筑 · 右键采集/维修', 'Press B to build · Right-click gather/repair')
              : u.kind === 'farm'
                ? t('提供 6 点人口上限', 'Provides +6 Food')
                : u.kind === 'altar'
                  ? game.hero
                    ? t('英雄已在战场', 'Hero is on the battlefield')
                    : game.heroDead
                      ? t('可复活英雄 (', 'Revive Hero (') + game.heroReviveCost() + t(' 金)', ' gold)')
                      : t('可免费召唤首位英雄', 'Summon first Hero for free')
                  : !u.mobile && u.kind !== 'tower'
                    ? t('右键设置集结点', 'Right-click to set rally point')
                    : t('射程 ', 'Range ') + game.reach(u)
      }
    }
  }
  if (u?.mobile) {
    const maxCd = { strike: 7, heal: 15, haste: 21 }
    for (const [i, s] of (['strike', 'heal', 'haste'] as const).entries()) {
      const b = document.querySelector<HTMLButtonElement>('#commands [data-slot="' + (8 + i) + '"]')
      if (b && cardMenu === 'main' && view.selection.includes(game.hero?.id ?? -1)) {
        const cd = game.cds[s]
        const noMana = game.mana < cost[s] && cd <= 0
        b.classList.toggle('waiting', cd > 0)
        b.classList.toggle('nomana', noMana)
        b.style.setProperty('--cd', cd > 0 ? Math.min(100, (cd / maxCd[s]) * 100) + '%' : '0%')
        b.querySelector('strong')!.innerText = cd > 0 ? String(Math.ceil(cd)) : ''
      }
    }
  }

  if (tutorial === 5 && game.time > tutorialEnd) tutorial = 0
  const steps = [
    '',
    t('① 按 F8 选中农民，右键金矿或林场采集', '① Press F8 for a Peasant, right-click Gold Mine or Grove'),
    t('② 选中农民按 B → A 建造国王祭坛', '② Select a Peasant, press B → A to build Altar of Kings'),
    t('③ 选中农民按 B → B 建造兵营', '③ Select a Peasant, press B → B to build Barracks'),
    t('④ 祭坛建成后按 H 免费召唤英雄', '④ Select Altar and press H to summon your Hero free'),
    t('利用小地图进攻橙色营地获取经验与药水！', 'Attack-move (A) to an orange camp for XP & potions!'),
  ]
  $('hint').innerText = replay
    ? t('录像 · X 切换速度 ', 'Replay · X for speed ') + speed + '×'
    : mode
      ? t('左键确定 · 右键取消', 'Left-click to confirm · Right-click to cancel')
      : tutorial
        ? steps[tutorial]
        : ''
}

function miniPoint(e: PointerEvent | MouseEvent) {
  const r = view.mini.getBoundingClientRect()
  return { x: ((e.clientX - r.left) / r.width) * W, y: ((e.clientY - r.top) / r.height) * H }
}
view.mini.onpointerdown = (e) => {
  if (e.button === 2 && mode) {
    resetMode()
    return
  }
  if (e.button === 2 || mode) {
    if (!replay) order(miniPoint(e), e.button === 2, e.shiftKey)
    return
  }
  view.panTo(miniPoint(e))
}
view.mini.onpointermove = (e) => {
  if (e.buttons === 1 && !mode) view.panTo(miniPoint(e))
}
window.oncontextmenu = (e) => e.preventDefault()

window.addEventListener('pointermove', (e) => {
  pointer = { x: e.clientX, y: e.clientY }
  pointerInside = true
  const el = e.target as HTMLElement | null
  pointerOverControl = !!el?.closest('button, input, #map, #dialog')
})
document.addEventListener('mouseleave', () => {
  pointerInside = false
})

function cursor(e: PointerEvent) {
  pointer = { x: e.clientX, y: e.clientY }
  pointerInside = true
  view.cursor = view.world(pointer.x, pointer.y)
  view.hover = view.hit(game, view.cursor)
}
const field = view.canvas
field.onpointerdown = (e) => {
  if (view.menu || modal()) return
  cursor(e)
  field.setPointerCapture(e.pointerId)
  if (e.button === 1) {
    pan = pointer
    return
  }
  if (e.button === 2) {
    if (mode) resetMode()
    else if (!replay) order(view.cursor, true, e.shiftKey)
    return
  }
  if (mode) order(view.cursor, false, e.shiftKey)
  else drag = view.cursor
}
field.onpointermove = (e) => {
  if (view.menu || modal()) return
  cursor(e)
  if (pan) {
    view.pan((pan.x - pointer.x) / view.scale, (pan.y - pointer.y) / view.scale)
    pan = pointer
  }
  if (drag && distance(drag, view.cursor) > 4) view.box = drag
  if (!mode) field.style.cursor = view.hover ? 'pointer' : 'default'
}
field.onpointerup = (e) => {
  pan = undefined
  if (!drag || view.menu || modal()) return
  cursor(e)
  const p = view.cursor,
    b = drag
  let ids = e.shiftKey ? view.selection : []
  if (view.box) {
    const units = game.units.filter((u) => !u.team && u.mobile && view.enclosed(u, b, p))
    const army = units.filter((u) => u.kind !== 'worker')
    ids = ids.concat((army.length ? army : units).map((u) => u.id))
  } else if (view.hover && !view.hover.team) {
    const u = view.hover
    const now = performance.now()
    if (u.mobile && u.id === lastClickUnitId && now - lastClickTime < 340) {
      ids = game.units
        .filter((v) => {
          if (v.team !== 0 || v.kind !== u.kind) return false
          const sp = view.project(v, 14)
          return sp.x >= 0 && sp.x <= innerWidth && sp.y >= 44 && sp.y <= $('bottom').offsetTop + 20
        })
        .map((v) => v.id)
      lastClickUnitId = -1
    } else {
      lastClickUnitId = u.id
      lastClickTime = now
      ids =
        u.mobile && e.shiftKey && selected()?.mobile
          ? ids.includes(u.id)
            ? ids.filter((id) => id !== u.id)
            : ids.concat(u.id)
          : [u.id]
    }
  }
  select(ids)
  sound('click')
}
field.onpointerleave = () => {
  view.hover = undefined
}
field.onwheel = (e) => {
  if (view.menu || modal()) return
  view.zoom = clamp(view.zoom * Math.exp(-e.deltaY * 0.001), 0.65, 2)
}
window.onkeydown = (e) => {
  const k = e.key.toLowerCase()
  if (k === 'escape') {
    if (modal()) closeDialog()
    else if (mode) resetMode()
    else if (cardMenu !== 'main') {
      cardMenu = 'main'
      hudKey = ''
      hud()
    } else if (selected()?.progress && !replay) {
      issue({ type: 'cancelBuild', id: selected()!.id })
    } else if (
      selected() &&
      !selected()!.mobile &&
      selected()!.queue.length > 0 &&
      !replay
    ) {
      issue({ type: 'cancel', id: selected()!.id })
    } else if (!view.menu) pause()
    return
  }
  if (k === 'f10' && !view.menu) {
    e.preventDefault()
    if (modal()) closeDialog()
    else pause()
    return
  }
  if (k === 'f9' && !view.menu) {
    e.preventDefault()
    help()
    return
  }
  if (k === 'f11' && !view.menu) {
    e.preventDefault()
    allies()
    return
  }
  if (k === 'f12' && !view.menu) {
    e.preventDefault()
    logDialog()
    return
  }
  if (modal() || view.menu) return
  if (k === 'pageup' || k === 'pagedown') {
    view.zoom = clamp(view.zoom + (k === 'pageup' ? 0.15 : -0.15), 0.65, 2)
    e.preventDefault()
  }
  if (['f1', 'f2', 'f8', 'tab', ' '].includes(k) || (e.ctrlKey && /^\d$/.test(k))) e.preventDefault()
  held.add(k)
  if (e.repeat) return
  if (k === 'f1') hero()
  else if (k === 'f2') army()
  else if (k === 'f8' || k === '.') idleWorker()
  else if (k === 'tab') cycleSubgroup()
  else if (k === ' ') {
    view.yaw = 0
    view.zoom = 1
    view.panTo({ x: 361, y: 424 })
  } else if (e.code in NUMPAD_SLOT && view.selection.includes(game.hero?.id ?? -1)) {
    if (!replay) issue({ type: 'useItem', slot: NUMPAD_SLOT[e.code] })
  } else if (/^\d$/.test(k)) {
    if (e.ctrlKey || e.metaKey) groups[k] = [...view.selection]
    else if (groups[k]) {
      select(groups[k])
      const now = performance.now()
      if (lastGroupKey === k && now - lastGroupTime < 340) {
        const lead = game.find(groups[k][0])
        if (lead) view.panTo(lead)
      }
      lastGroupKey = k
      lastGroupTime = now
    }
  } else bindings[k]?.()
}
window.onkeyup = (e) => {
  held.delete(e.key.toLowerCase())
}
window.onblur = () => {
  held.clear()
  pointerInside = false
  drag = pan = view.box = undefined
}
document.onfullscreenchange = menu
$('pause').onclick = pause
$('help').onclick = help
$('allies').onclick = allies
$('log').onclick = logDialog
$('hero-btn').onclick = () => {
  sound('click')
  hero()
}
$('idle-btn').onclick = () => {
  sound('click')
  idleWorker()
}
$('btn-home').onclick = () => {
  sound('click')
  view.yaw = 0
  view.zoom = 1
  view.panTo({ x: 361, y: 424 })
}
$('btn-ping').onclick = () => {
  sound('click')
  const p = camps[campPingIdx++ % camps.length]
  view.pingAt(p)
  notice(t('已在小地图标记中立营地', 'Neutral camp pinged on minimap'))
}
$('btn-fog').onclick = () => {
  sound('click')
  view.fogTint = !view.fogTint
  $('btn-fog').classList.toggle('active', view.fogTint)
}
$('btn-army').onclick = () => {
  sound('click')
  army()
}
$('btn-bars').onclick = () => {
  sound('click')
  o.bars = !o.bars
  persist()
  $('btn-bars').classList.toggle('active', o.bars)
}

function edgeVector(): [number, number] {
  const speedSetting = o.edgeScroll ?? 0.55
  if (speedSetting <= 0 || !pointerInside || pan || pointer.x < 0 || pointer.y < 0) return [0, 0]
  const margin = pointerOverControl ? 6 : 18
  const w = innerWidth
  const h = innerHeight
  let ex = 0
  let ey = 0
  if (pointer.x < margin) ex = -(0.35 + 0.65 * (1 - clamp(pointer.x / margin, 0, 1)))
  else if (pointer.x > w - margin) ex = 0.35 + 0.65 * (1 - clamp((w - pointer.x) / margin, 0, 1))
  if (pointer.y < margin) ey = -(0.35 + 0.65 * (1 - clamp(pointer.y / margin, 0, 1)))
  else if (pointer.y > h - margin) ey = 0.35 + 0.65 * (1 - clamp((h - pointer.y) / margin, 0, 1))
  return [ex, ey]
}

let last = performance.now(),
  acc = 0,
  lastHud = 0,
  frames = 0,
  lastFps = 0
const fps = document.createElement('div')
fps.style.cssText =
  'position:fixed;left:0;top:0;background:#080a15ac;padding:5px;color:white;font:12px monospace;pointer-events:none;z-index:5'
document.body.append(fps)
function frame(now: number) {
  const delta = clamp((now - last) / 1000, 0, 0.2)
  last = now
  frames++
  if (now - lastFps > 600) {
    fps.innerText = Math.round((frames * 1000) / (now - lastFps)) + ' FPS'
    frames = 0
    lastFps = now
  }
  fps.hidden = !o.fps
  fps.style.top = view.menu ? '0' : '46px'
  if (view.menu) menuTime += delta
  else if (!modal()) {
    const kx = Number(held.has('arrowright')) - Number(held.has('arrowleft'))
    const ky = Number(held.has('arrowdown')) - Number(held.has('arrowup'))
    const [ex, ey] = edgeVector()
    const keyMag = Math.hypot(kx, ky)
    const edgeMag = Math.hypot(ex, ey)
    if (keyMag > 0 || edgeMag > 0) {
      const kScale = (delta * 560) / view.scale
      const eSpeed = 220 + 900 * (o.edgeScroll ?? 0.55)
      const eScale = (delta * eSpeed) / view.scale
      const mx = kx * kScale + ex * eScale
      const my = ky * kScale + ey * eScale
      const maxLen = Math.max(kScale * Math.min(1, keyMag), eScale * Math.min(1, edgeMag))
      const len = Math.hypot(mx, my)
      if (len > 0) {
        const s = len > maxLen ? maxLen / len : 1
        view.pan(mx * s, my * s)
      }
    }
    view.yaw += delta * 1.45 * (Number(held.has(']')) - Number(held.has('[')))
    view.cursor = view.world(pointer.x, pointer.y)
    view.hover = view.hit(game, view.cursor)
    acc += delta * speed
    while (acc >= dt) {
      acc -= dt
      if (replay) playback(replay)
      if (replay && game.tick >= replay.length) {
        end()
        break
      }
      game.step()
      if (game.result) {
        end()
        break
      }
      if (game.message) {
        notice(
          game.message === 'research'
            ? t('研究完成 · 兵营可训练弩炮', 'Siegecraft complete · train Ballistas at Barracks')
            : game.message === 'camp'
              ? t('营地已清除 · 获得 120 金币、生命药水与法力药水', 'Camp cleared · +120 gold, HP & Mana potions')
              : game.message === 'defend'
                ? t('敌方援军抵达', 'Enemy reinforcements have arrived')
                : game.message === 'raid'
                  ? t('敌军正向王城进发！', 'A raiding party approaches!')
                  : game.message === 'heroDead'
                    ? t('英雄已阵亡！可在国王祭坛复活', 'Your Hero fell! Revive at Altar of Kings')
                    : t('英雄已降临战场！', 'Your Hero has entered the battlefield!'),
        )
        game.message = ''
      }
    }
    if (now - lastHud > 90 || !hudKey) {
      hud()
      lastHud = now
    }
    if (view.hover && !mode && !drag && pointer.y > 46 && pointer.y < innerHeight - 120) {
      const v = view.hover
      const name =
        v.team === 3
          ? t('荒野守卫', 'Wild guard')
          : v.team === 1
            ? (
                {
                  keep: t('幽冥主城', 'Dusk Keep'),
                  tower: t('魂塔', 'Soul spire'),
                  barracks: t('地穴', 'Crypt'),
                  guard: t('掠夺者', 'Raider'),
                  archer: t('术士', 'Warlock'),
                  worker: t('侍从', 'Thrall'),
                } as Partial<Record<Kind, string>>
              )[v.kind]
            : kindName(v.kind)
      $('hover').innerText =
        name +
        (isResource(v)
          ? t(' · 派遣农民采集', ' · Send a Peasant')
          : ' · ' + Math.ceil(v.hp) + ' / ' + v.max)
      $('hover').style.left = clamp(pointer.x, 110, innerWidth - 110) + 'px'
      $('hover').style.top = pointer.y - 44 + 'px'
      $('hover').hidden = false
    } else $('hover').hidden = true
  }
  view.quality = o.quality
  view.bars = o.bars
  view.render(game, view.menu ? menuTime : game.time + acc)
  requestAnimationFrame(frame)
}
function fit() {
  $('menu').style.setProperty('--scale', String(Math.min(innerHeight / 850, innerWidth / 415, 1.55)))
}
window.onresize = fit
fit()
home()
$('loading').hidden = true
requestAnimationFrame(frame)
