import { court, halls, ritualRadius, soulCap, tombInfo, tombNames, tombResearch, tombTech } from './undead.ts'
import {
  Game,
  HERO_CLASSES,
  HERO_DEFS,
  ITEM_DEFS,
  ITEM_SHOP_ORDER,
  UPGRADE_DEFS,
  dt,
  foodCost,
  isResource,
  stats,
  unitMeta,
  cost,
  camps,
  type Command,
  type Entity,
  type HeroClass,
  type ItemId,
  type Kind,
  type RecordData,
  type Structure,
  type UpgradeId,
  type Order,
} from './game.ts'
import { clamp, distance, W, H, type Point } from './navigation.ts'
import { View, loaded, sprite } from './view.ts'
import { LivePortrait } from './scene/portrait.ts'
import { courtArt, champions, staticPortrait } from './scene/portraitArt.ts'
import { applyCustomIcon } from './icons.ts'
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
const livePortrait = new LivePortrait()
let game = new Game(o.champion, true, o.faction)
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
  menuTime = 0,
  targetZoom = 1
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
const names = (undead = game.undead) =>
  undead
    ? court.map((id) => t(HERO_DEFS[id].zh, HERO_DEFS[id].en))
    : [
        t('曙光骑士', 'Dawn Knight'),
        t('赤盾卫士', 'Crimson Guard'),
        t('幽冥领主', 'Wraith Lord'),
        t('夜影女王', 'Night Queen'),
      ]
const traits = () =>
  game.undead
    ? court.map((id) => t(HERO_DEFS[id].traitZh, HERO_DEFS[id].traitEn))
    : [
        t('法力回复加快', 'Faster mana regeneration'),
        t('额外 170 生命', '170 extra health'),
        t('额外 8 攻击', '8 extra damage'),
        t('远程攻击', 'Ranged attacks'),
      ]
const kindName = (k: Kind, tier = 1, heroClass?: HeroClass, undead = game.undead): string => {
  if (undead && k === 'keep') return t(...halls[tier - 1])
  if (undead && tombNames[k]) return t(...tombNames[k]!)
  if (k === 'keep')
    return tier === 3 ? t('城堡', 'Castle') : tier === 2 ? t('要塞', 'Keep') : t('王城', 'Town Hall')
  if (k === 'hero' && heroClass) return t(HERO_DEFS[heroClass].zh, HERO_DEFS[heroClass].en)
  return (
    {
      keep: t('王城', 'Town Hall'),
      altar: t('国王祭坛', 'Altar of Kings'),
      barracks: t('兵营', 'Barracks'),
      mill: t('伐木场', 'Lumber Mill'),
      blacksmith: t('铁匠铺', 'Blacksmith'),
      scout_tower: t('侦察塔', 'Scout Tower'),
      tower: t('箭塔', 'Guard Tower'),
      cannon_tower: t('炮塔', 'Cannon Tower'),
      arcane_tower: t('奥术塔', 'Arcane Tower'),
      vault: t('神秘藏宝室', 'Arcane Vault'),
      sanctum: t('神秘圣地', 'Arcane Sanctum'),
      workshop: t('车间', 'Workshop'),
      aviary: t('狮鹫笼', 'Gryphon Aviary'),
      farm: t('农舍', 'Farm'),
      mine: t('金矿', 'Gold Mine'),
      grove: t('林场', 'Timber Grove'),
      worker: t('农民', 'Peasant'),
      militia: t('民兵', 'Militia'),
      guard: t('步兵', 'Footman'),
      archer: t('火枪手', 'Rifleman'),
      knight: t('骑士', 'Knight'),
      priest: t('牧师', 'Priest'),
      sorceress: t('女巫', 'Sorceress'),
      breaker: t('破法者', 'Spell Breaker'),
      copter: t('飞行机器', 'Flying Machine'),
      mortar: t('迫击炮小队', 'Mortar Team'),
      tank: t('蒸汽坦克', 'Siege Engine'),
      ballista: t('弩炮', 'Ballista'),
      gryphon: t('狮鹫骑士', 'Gryphon Rider'),
      dragonhawk: t('龙鹰骑士', 'Dragonhawk Rider'),
      elemental: t('水元素', 'Water Elemental'),
      phoenix: t('凤凰', 'Phoenix'),
      hero: names()[game.history.champion],
    } as Record<Kind, string>
  )[k]
}
const itemInfo = (id: ItemId) => {
  const def = ITEM_DEFS[id]
  const icons: Record<ItemId, string> = {
    soul_jar: '✦',
    hp_potion: '🧪',
    mp_potion: '💧',
    scroll_regen: '💚',
    scroll_speed: '📜',
    scroll_tp: '🌀',
    orb_fire: '🔥',
  }
  return { icon: icons[id], name: t(def.zh, def.en), desc: t(def.descZh, def.descEn) }
}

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
  const n = atlas === 'icons' ? 4 : 3
  el.classList.add(n === 4 ? 'icon' : 'art')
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
  if (game.undead)
    return dialog(
      t('亡灵 · 幽冥王庭', 'Undead · Night Court'),
      t(
        '<p>选中守墓人，右键金矿驻守采金，或右键林场伐木。按 B 建造，守墓人到达后会启动仪式，建筑自行完成。</p><p>用 B → A 建造回魂祭坛，免费召唤第一位英雄。B → F 建墓园增加人口，B → B 建白骨地宫。王庭和墓园会治疗附近亡灵，夜间视野更远。</p><p>附近地面部队阵亡可获得灵魂，上限 12。选择王庭、祭坛或引魂师按 V 消耗 2 个灵魂召出两只游魂。升级王庭解锁法师、攻城部队和骸龙。攻破东岸人族王城获胜。</p>',
        '<p>Send Gravetenders to channel gold at a mine or carry lumber from a grove. Press B to build. Once the worker reaches a site the ritual finishes on its own.</p><p>Build an Altar of Echoes (B → A) for a free first hero, Graveyards (B → F) for food and an Ossuary (B → B) for troops. Courts and Graveyards restore 4 HP/s. Undead see farther at night.</p><p>Nearby ground deaths yield souls, up to 12. At a Court, Altar or Soulkeeper press V to spend two souls on two temporary Shades. Upgrade your Court for casters, siege and flight. Destroy the eastern Human hall to win.</p>',
      ),
    )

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
      (game.undead
        ? t('西岸亡灵王庭 对抗 东岸人族', 'Undead Court (West) vs Human Alliance (East)')
        : t(
            '阵营：人族远征军（西岸） vs 幽冥军团（东岸）',
            'Factions: Human Alliance (West) vs Undead Court (East)',
          )) +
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
function theme() {
  document.body.classList.toggle('undead', game.undead)
  $('souls').hidden = !game.undead
  $('souls').title = t(
    '附近阵亡的地面部队留下灵魂。消耗 2 灵魂召唤游魂。',
    'Nearby fallen ground troops yield souls. Spend two to summon Shades.',
  )
  $('objective').textContent = game.undead
    ? t('⚔ 摧毁东岸王城', '⚔ Destroy the eastern hall')
    : t('⚔ 摧毁幽冥主城', '⚔ Destroy the eastern keep')
  portrait($('idle-art'), 'worker')
}
function menu() {
  theme()
  $('factions').replaceChildren()
  for (const side of ['human', 'undead'] as const) {
    const b = button(
      $('factions'),
      side === 'human' ? t('人族', 'Humans') : t('亡灵', 'Undead'),
      () => {
        if (side === o.faction) return
        o.faction = side
        o.champion = 0
        persist()
        home()
      },
      side === o.faction,
    )
    b.dataset.faction = side
    b.setAttribute('aria-pressed', String(side === o.faction))
  }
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
        game = new Game(i, true, o.faction)
        menuTime = game.undead ? 2 + i * 2 : i < 2 ? 3 : 21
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

  $('btn-bars').classList.toggle('active', o.bars)
  $('btn-fog').classList.toggle('active', view.fogTint)
  ;['gold', 'wood', 'food'].forEach(
    (k, i) =>
      ($(k).parentElement!.title = [t('黄金', 'Gold'), t('木材', 'Lumber'), t('人口', 'Food')][i]),
  )
  portrait($('hero-art'), 'hero')
}
function home() {
  view.menu = true
  game = new Game(o.champion, true, o.faction)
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
    '<p>' + names(rec.faction === 'undead')[rec.champion] + ' · ' + fmt(rec.length * dt) + '</p>',
    [[watch ? t('播放', 'Play') : t('继续', 'Continue'), () => begin(false, rec, watch)]],
  )
}
function playback(rec: RecordData) {
  while (replayIndex < rec.commands.length && rec.commands[replayIndex].tick <= game.tick)
    game.issue(rec.commands[replayIndex++].action, false)
}
function begin(teach = false, rec?: RecordData, watch = false) {
  game = new Game(rec?.champion ?? o.champion, false, rec ? (rec.faction ?? 'legacy') : o.faction)
  theme()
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
  targetZoom = view.zoom = 1
  view.panTo({ x: 361, y: 424 })
  $('menu').hidden = $('shade').hidden = $('overlay').hidden = $('toast').hidden = true
  $('play').hidden = false
  tutorial = teach ? 1 : 0
  acc = 0
  portrait($('hero-art'), 'hero')
  const keep = game.units.find((u) => u.team === 0 && u.kind === 'keep')
  select(keep ? [keep.id] : [])
  hudKey = ''
  hud()
  if (!teach && !watch && game.undead)
    notice(
      t(
        '守墓人可驻矿采金 · B → A 建祭坛 · F9 查看亡灵指南',
        'Channel gold at mines · B → A for an Altar · F9 for Undead guide',
      ),
    )
  else if (!teach && !watch)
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
  view.ritual = undefined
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
  const caster = selected()
  if (caster?.undead && which.startsWith('ability:')) {
    const ab = which.slice('ability:'.length)
    const spec: Record<string, [number, number]> = {
      dispel: [200, 90],
      flare: [500, 220],
      cloud: [220, 105],
      shackles: [200, 22],
      spell_steal: [180, 22],
      heal: [180, 22],
      inner_fire: [180, 22],
      slow: [180, 22],
      invis: [180, 22],
      polymorph: [180, 22],
    }
    if (ab in spec) {
      const [range, radius] = spec[ab]
      view.ritual = { caster, range, radius }
    }
  }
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
      research: game.undead
        ? t('请先研究相应科技', 'Research the required technology first')
        : t('请先在王城研究攻城术', 'Research siegecraft at your Town Hall first'),
      potion: t('无法使用该物品', 'Cannot use that item right now'),
      range: t('超出施法距离', 'Out of range'),
      funds: t('黄金或木材不足', 'Not enough gold or lumber'),
      souls: t('灵魂不足 · 击杀附近部队或使用封魂瓶', 'Not enough souls. Fight nearby or use a Soul Jar.'),
      supply: game.undead
        ? t('建造墓园增加人口', 'Build a Graveyard for more food')
        : t('人口不足，请建造农舍', 'Build a Farm for more food'),
      queue: t('队列已满（最多 7 个）', 'Queue full (max 7)'),
      site: t('请选择西岸的空地', 'Choose open ground west of the river'),
      cooldown: t('冷却中或法力不足', 'Recharging or low mana'),
      tech: game.undead
        ? t('需要前置建筑或主城升级', 'Requires another structure or a higher Court tier')
        : t('前置建筑或主城等级未满足', 'Prerequisite building or Town Hall tier required'),
      level: t('需要英雄达到 6 级', 'Requires Hero Level 6'),
    }
    notice(
      messages[error] ??
        (game.undead && ['tier2', 'tier3', 'workshop', 'aviary', 'knight'].includes(error)
          ? messages.tech
          : t('指令无效', 'Unavailable')),
    )
    return
  }
  // Tutorial progression
  if (tutorial === 1 && cmd.type === 'order' && cmd.order === 'gather') tutorial = 2
  if (tutorial === 2 && cmd.type === 'place' && cmd.kind === 'altar') tutorial = 3
  if (tutorial === 3 && cmd.type === 'place' && cmd.kind === 'barracks') tutorial = 4
  if (tutorial === 4 && (cmd.type === 'summonHero' || (cmd.type === 'train' && cmd.kind === 'hero'))) {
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
  if (!workers.length) return notice(t('没有闲置工人', 'No idle workers'))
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
  const u = selected()
  if (!u) return
  if (view.placing) return issue({ type: 'place', id: u.id, kind: view.placing, p })
  if (mode === 'strike') return issue({ type: 'cast', skill: 'strike', p })
  const hit = p === view.cursor ? view.hover : undefined
  if (mode.startsWith('heroSpell:')) {
    const [, hIdStr, slotStr] = mode.split(':')
    return issue({
      type: 'heroSpell',
      heroId: Number(hIdStr),
      slot: Number(slotStr) as 0 | 1 | 2 | 3,
      p,
      target: hit?.id,
    })
  }
  if (mode.startsWith('ability:')) {
    const ab = mode.slice('ability:'.length)
    return issue({ type: 'unitAbility', ids: view.selection, ability: ab, p, target: hit?.id })
  }
  if (!u.mobile) {
    if (['keep', 'barracks', 'altar', 'sanctum', 'workshop', 'aviary'].includes(u.kind))
      issue({ type: 'rally', id: u.id, p, target: hit?.id })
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
function portrait(el: HTMLElement, kind: Kind, champion = game.history.champion) {
  if (game.undead && courtArt(el, kind === 'hero' ? court[champion] : kind)) return
  if (staticPortrait(el, kind === 'hero' ? champions[champion] : kind)) return
  if (
    kind === 'keep' ||
    kind === 'barracks' ||
    kind === 'altar' ||
    kind === 'tower' ||
    kind === 'farm' ||
    kind === 'mine' ||
    kind === 'grove'
  )
    tile(el, ...sprite(kind))
  else applyCustomIcon(el, kind)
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
    icon: number | Kind | string,
    fn: () => void,
    extraClass = '',
  ) {
    const key = classicKey === 'escape' ? 'escape' : o.gridKeys ? GRID_KEYS[slot] : classicKey
    const labelKey = key === 'escape' ? 'Esc' : key.toUpperCase()
    if (game.undead && typeof icon === 'string') {
      const trainable = [
        'worker',
        'guard',
        'archer',
        'knight',
        'ballista',
        'priest',
        'sorceress',
        'breaker',
        'copter',
        'mortar',
        'tank',
        'gryphon',
        'dragonhawk',
      ]
      if (tombInfo[icon as Kind] && !u?.mobile) body = t(...tombInfo[icon as Kind]!)
      if (tombNames[icon as Kind] && !u?.mobile && icon !== 'keep') {
        titleBase = trainable.includes(icon)
          ? t('训练 ', 'Train ') + kindName(icon as Kind)
          : kindName(icon as Kind)
      }
      if (icon === 'call_to_arms') {
        titleBase = t('化身收割者', 'Become Reaper')
        body = t('变身近战部队 45 秒', 'Fight as a Reaper for 45s.')
      }
      if (icon === 'back_to_work') {
        titleBase = t('回归守墓', 'Return to Gravetender')
        body = t('变回守墓人', 'Return to Gravetender form.')
      }
      if (
        icon === 'slow' ||
        icon === 'invis' ||
        icon === 'polymorph' ||
        icon === 'heal' ||
        icon === 'inner_fire' ||
        icon === 'dispel'
      )
        costLine += t(' · 射程 ', ' · Range ') + (icon === 'dispel' ? 200 : 180)
      if (icon === 'flare') costLine = t('射程 500 · 冷却 20 秒', 'Range 500 · 20s cooldown')
      if (icon === 'cloud') costLine = t('射程 220 · 冷却 25 秒', 'Range 220 · 25s cooldown')
      if (icon === 'spell_steal') costLine = t('射程 180 · 冷却 10 秒', 'Range 180 · 10s cooldown')
      if (icon === 'shackles') costLine = t('射程 200 · 冷却 15 秒', 'Range 200 · 15s cooldown')
      if (icon === 'defend' && u?.mobile) {
        titleBase = t('骨盾', 'Bone Shield')
        costLine = u?.defending ? t('已开启', 'Active') : t('白骨地宫研究', 'Research at the Ossuary')
      }
      if (icon === 'keep_up') {
        titleBase = t('升级至 ', 'Upgrade to ') + kindName('keep', (u?.tier ?? 1) + 1)
        body =
          u?.tier === 1
            ? t('解锁哀歌教堂、缝骨工坊和第二位英雄', 'Unlock Chapel, Boneworks and a second hero.')
            : t(
                '解锁龙墓、冥骑士、甲冢虫和第三位英雄',
                'Unlock Dragon Tomb, Riders, Beetles and a third hero.',
              )
      }
    }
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
    else if (icon in stats) portrait(b, icon as Kind)
    else if (!(game.undead && courtArt(b, icon)) && !staticPortrait(b, icon)) applyCustomIcon(b, icon)
    b.innerHTML = '<strong></strong><kbd>' + labelKey + '</kbd>'
    b.onmouseenter = () => showTip(title, costLine, body)
    b.onmouseleave = () => {
      $('tip').hidden = true
    }
    slots[slot] = b
  }

  const placeUpgrade = (slot: number, upId: UpgradeId, bld: Entity) => {
    const def = UPGRADE_DEFS[upId]
    const lv = game.upgrades[upId]
    if (lv >= def.maxLevel) return
    const locked = !!def.reqTier && game.maxTier < def.reqTier
    const g = def.gold + def.goldStep * lv
    const w = def.wood + def.woodStep * lv
    const costText =
      g + t(' 金 · ', ' gold · ') + w + t(' 木 · ', ' lumber · ') + def.time + 's' + (locked ? t(' (需升本)', ' (Need Tier ' + def.reqTier + ')') : '')
    place(
      slot,
      def.key,
      (game.undead ? t(...tombTech[upId]) : t(def.zh, def.en)) +
        (def.maxLevel > 1 ? ' (' + (lv + 1) + ')' : ''),
      costText,
      game.undead && tombResearch[upId] ? t(...tombResearch[upId]!) : t(def.descZh, def.descEn),
      upId === 'siegecraft' ? 11 : upId,
      () => issue({ type: 'startUpgrade', id: bld.id, upgrade: upId }),
      locked || bld.researching ? 'waiting' : '',
    )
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
    // Eleven structures plus the return command.
    const buildGrid: [number, Structure, string, string][] = [
      [0, 'keep', 'h', t('基地与农民训练', 'Main hall & Peasant drop-off')],
      [1, 'farm', 'f', t('人口上限 +6', '+6 Food cap')],
      [2, 'barracks', 'b', t('训练步兵、火枪手、骑士与弩炮', 'Train Footmen, Riflemen, Knights & Ballistas')],
      [3, 'mill', 'l', t('木材交回与强化伐木/石工', 'Lumber drop-off & upgrades')],
      [4, 'blacksmith', 's', t('武器与护甲升级', 'Weapon & armor upgrades')],
      [5, 'scout_tower', 't', t('可升级为箭塔/炮塔/奥术塔', 'Upgrades to Guard/Cannon/Arcane Tower')],
      [6, 'altar', 'a', t('召唤并复活 4 位人族英雄', 'Summon & revive all 4 Human Heroes')],
      [7, 'vault', 'v', t('购买人族英雄装备与卷轴', 'Human Item Shop')],
      [8, 'sanctum', 'r', t('训练牧师、女巫与破法者 (需 2 本)', 'Train casters (Requires Keep)')],
      [9, 'workshop', 'w', t('制造飞行器、迫击炮与坦克 (需 2 本+铁匠)', 'Mechanical units (Requires Keep + Blacksmith)')],
      [10, 'aviary', 'g', t('训练狮鹫与龙鹰 (需 3 本+伐木场)', 'Air units (Requires Castle + Lumber Mill)')],
    ]
    for (const [slot, k, hk, info] of buildGrid) {
      const req = game.buildingReq(k)
      place(
        slot,
        hk,
        kindName(k),
        price(k) + (req ? t(' (前置未满足)', ' (Locked)') : ''),
        game.undead && tombInfo[k] ? t(...tombInfo[k]!) : info,
        k,
        () => aim('build', k),
        req ? 'waiting' : '',
      )
    }
    place(11, 'escape', t('返回', 'Cancel'), '', t('返回主指令面板', 'Return to main commands'), 2, () => {
      cardMenu = 'main'
      hudKey = ''
      hud()
    })
  } else if (u?.mobile && u.kind === 'hero' && u.heroClass && cardMenu === 'skills') {
    const hDef = HERO_DEFS[u.heroClass]
    hDef.spells.forEach((sp, i) => {
      const rank = u.skillRanks[i]
      const canUp = u.points > 0 && rank < sp.maxRank && (!sp.ultimate || u.level >= 6)
      place(
        i,
        sp.key,
        t(sp.zh, sp.en) + ' (' + rank + '/' + sp.maxRank + ')',
        sp.ultimate && u.level < 6
          ? t('需要 6 级解锁', 'Requires Level 6')
          : canUp
            ? t('消耗 1 技能点', '1 Skill Point')
            : t('已满级或无点数', 'Max rank or no points'),
        t(sp.descZh, sp.descEn),
        sp.id === 'phoenix' ? 'phoenix_spell' : sp.id,
        () => {
          issue({ type: 'learnSkill', heroId: u.id, slot: i as 0 | 1 | 2 | 3 })
          if (u.points === 0) cardMenu = 'main'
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
    place(0, 'm', t('移动', 'Move'), '', t('前往目标位置', 'Move to target location'), 0, () => aim('walk'))
    place(1, 's', t('停止', 'Stop'), '', t('停止当前动作', 'Cancel current action'), 2, () => immediate('idle'))
    place(2, 'h', t('坚守', 'Hold Position'), '', t('原地防御，不追击', 'Hold ground without chasing'), 3, () =>
      immediate('hold'),
    )
    place(3, 'a', t('攻击移动', 'Attack'), '', t('沿途攻击任何敌人', 'Attack target or advance'), 1, () =>
      aim('march'),
    )
    place(4, 'p', t('巡逻', 'Patrol'), '', t('在当前点与目标点之间往返巡逻', 'Patrol between two points'), 7, () =>
      aim('patrol'),
    )
    if (u.kind === 'worker') {
      place(
        8,
        'b',
        t('建造建筑', 'Build Structure'),
        '',
        t('打开建筑菜单', 'Open build menu'),
        'farm',
        () => {
          cardMenu = 'build'
          hudKey = ''
          hud()
        },
      )
      place(
        9,
        'r',
        t('维修', 'Repair'),
        '',
        game.undead
          ? t('修复建筑或启动仪式', 'Repair or start a ritual')
          : t('修复或加速建造建筑', 'Repair or power-build structures'),
        11,
        () => aim('repair'),
      )
      place(10, 'g', t('采集', 'Gather'), '', t('点击金矿或林场采集资源', 'Harvest gold or lumber'), 8, () =>
        aim('gather'),
      )
      place(11, 'c', t('全民皆兵', 'Call to Arms'), '', t('农民转化为战斗民兵 45 秒', 'Transform Peasant into Militia (45s)'), 'call_to_arms', () =>
        issue({ type: 'unitAbility', ids: view.selection, ability: 'call_to_arms' }),
      )
    } else if (u.kind === 'militia') {
      place(11, 'w', t('恢复劳作', 'Back to Work'), '', t('变回农民继续采集建造', 'Return Militia to Peasant'), 'back_to_work', () =>
        issue({ type: 'unitAbility', ids: view.selection, ability: 'back_to_work' }),
      )
    } else if (u.kind === 'guard') {
      place(
        8,
        'd',
        t('防御姿态', 'Defend'),
        u.defending ? t('已开启', 'Active') : t('需在兵营研究', 'Research at Barracks'),
        t('减少 50% 穿刺伤害，移速略降', '-50% piercing damage taken'),
        'defend',
        () => issue({ type: 'unitAbility', ids: view.selection, ability: 'defend' }),
        game.upgrades.defend ? (u.defending ? 'active' : '') : 'waiting',
      )
    } else if (u.kind === 'priest') {
      place(8, 'e', t('治疗', 'Heal'), t('5 法力', '5 mana'), t('自动或手动治疗友军 25 生命', 'Heal friendly unit 25 HP'), 'heal', () =>
        aim('ability:heal'),
      )
      place(
        9,
        'd',
        t('驱散魔法', 'Dispel Magic'),
        game.undead
          ? t('75 法力 · 引魂术 1', '75 mana · Soulkeeping 1')
          : t('75 法力 · 需牧师训练 1 级', '75 mana · Priest Training 1'),
        t('驱散区域负面状态并重创召唤物', 'Dispel debuffs & damage summons'),
        'dispel',
        () => aim('ability:dispel'),
        game.upgrades.priestTrain >= 1 ? '' : 'waiting',
      )
      place(
        10,
        'f',
        t('心灵之火', 'Inner Fire'),
        game.undead
          ? t('35 法力 · 引魂术 2', '35 mana · Soulkeeping 2')
          : t('35 法力 · 需牧师训练 2 级', '35 mana · Priest Training 2'),
        t('友军攻击 +10%、护甲 +5', '+10% damage & +5 armor'),
        'inner_fire',
        () => aim('ability:inner_fire'),
        game.upgrades.priestTrain >= 2 ? '' : 'waiting',
      )
    } else if (u.kind === 'sorceress') {
      place(8, 'w', t('减速', 'Slow'), t('50 法力', '50 mana'), t('大幅降低敌军移速与攻速', 'Slows enemy movement & attack speed'), 'slow', () =>
        aim('ability:slow'),
      )
      place(
        9,
        'i',
        t('隐形术', 'Invisibility'),
        game.undead
          ? t('50 法力 · 哀歌 1', '50 mana · Dirges 1')
          : t('50 法力 · 需女巫训练 1 级', '50 mana · Sorceress Training 1'),
        t('隐身友军 30 秒', 'Turn ally invisible for 30s'),
        'invis',
        () => aim('ability:invis'),
        game.upgrades.sorcTrain >= 1 ? '' : 'waiting',
      )
      place(
        10,
        'o',
        t('变形术', 'Polymorph'),
        game.undead
          ? t('220 法力 · 哀歌 2', '220 mana · Dirges 2')
          : t('220 法力 · 需女巫训练 2 级', '220 mana · Sorceress Training 2'),
        t('将敌军变成绵羊 15 秒', 'Turn enemy into a sheep (15s)'),
        'polymorph',
        () => aim('ability:polymorph'),
        game.upgrades.sorcTrain >= 2 ? '' : 'waiting',
      )
    } else if (u.kind === 'breaker') {
      place(8, 't', t('法术窃取', 'Spell Steal'), '', t('盗取魔法效果并造成额外伤害', 'Steal buffs & burn target'), 'spell_steal', () =>
        aim('ability:spell_steal'),
      )
    } else if (u.kind === 'mortar') {
      place(8, 'f', t('照明弹', 'Flare'), '', t('照亮目标区域战争迷雾 15 秒', 'Reveals Fog of War for 15s'), 'flare', () =>
        aim('ability:flare'),
      )
    } else if (u.kind === 'dragonhawk') {
      place(8, 'c', t('迷雾之云', 'Cloud'), '', t('使区域内敌方防御塔无法攻击', 'Prevents enemy towers from attacking'), 'cloud', () =>
        aim('ability:cloud'),
      )
      place(9, 'e', t('空中锁链', 'Aerial Shackles'), '', t('束缚并伤害空中或地面敌人', 'Bind & damage target enemy'), 'shackles', () =>
        aim('ability:shackles'),
      )
    } else if (u.kind === 'hero' && u.heroClass) {
      const hDef = HERO_DEFS[u.heroClass]
      place(
        7,
        'o',
        t('英雄技能', 'Hero Abilities'),
        u.points ? t('可用技能点: ' + u.points, 'Skill points: ' + u.points) : '',
        t('打开技能升级菜单', 'Open skill upgrade menu'),
        u.heroClass,
        () => {
          cardMenu = 'skills'
          hudKey = ''
          hud()
        },
        u.points > 0 ? 'glow-pts' : '',
      )
      hDef.spells.forEach((sp, i) => {
        const rank = u.skillRanks[i]
        const iconKey = sp.id === 'phoenix' ? 'phoenix_spell' : sp.id
        const costText = sp.passive
          ? t('被动光环 / 特技', 'Passive')
          : sp.mana + t(' 法力 · 冷却 ', ' mana · ') + sp.cd + 's'
        place(
          8 + i,
          sp.key,
          t(sp.zh, sp.en) + (rank ? ' (Lv ' + rank + ')' : ''),
          costText,
          t(sp.descZh, sp.descEn),
          iconKey,
          () => {
            if (sp.passive || rank <= 0) return
            if (sp.targeted === 'none') {
              issue({ type: 'heroSpell', heroId: u.id, slot: i as 0 | 1 | 2 | 3, p: { x: u.x, y: u.y } })
            } else {
              aim('heroSpell:' + u.id + ':' + i)
              if (u.undead) view.ritual = { caster: u, range: sp.range, radius: ritualRadius(sp.id) }
            }
          },
          rank <= 0 ? 'waiting' : '',
        )
      })
    }
  } else if (u && !u.mobile) {
    if (u.kind === 'keep') {
      place(0, 'p', t('训练农民', 'Train Peasant'), price('worker'), t('采集资源与建造建筑', 'Gathers resources and builds'), 'worker', () =>
        issue({ type: 'train', kind: 'worker', id: u.id }),
      )
      if (u.tier < 3) {
        const nextTier = u.tier === 1 ? 'keep2' : 'keep3'
        place(
          8,
          'u',
          u.tier === 1 ? t('升级为要塞', 'Upgrade to Keep') : t('升级为城堡', 'Upgrade to Castle'),
          u.tier === 1 ? t('320 金 · 210 木 · 22s', '320 gold · 210 lumber · 22s') : t('360 金 · 210 木 · 25s', '360 gold · 210 lumber · 25s'),
          u.tier === 1 ? t('解锁圣地、车间与第 2 位英雄', 'Unlocks Sanctum, Workshop & 2nd Hero') : t('解锁狮鹫笼、骑士、坦克与第 3 位英雄', 'Unlocks Aviary, Knights, Tanks & 3rd Hero'),
          'keep_up',
          () => issue({ type: 'upgradeBuilding', id: u.id, to: nextTier }),
          u.upgradingTo ? 'waiting' : '',
        )
      }
      place(
        7,
        'y',
        t('设置集结点', 'Set Rally Point'),
        '',
        t(
          '可指向空地、金矿/林场、建筑或友军/英雄，新单位将自动前往并工作或跟随',
          'Target ground, Gold Mine/Grove, buildings, or allied units/Heroes',
        ),
        0,
        () => aim('rally'),
      )
      if (u.queue.length)
        place(11, 'escape', t('取消队尾', 'Cancel Last'), t('全额退款', 'Full refund'), t('取消最后一个排队的单位', 'Refund last queued unit'), 2, () =>
          issue({ type: 'cancel', id: u.id }),
        )
    } else if (u.kind === 'barracks') {
      const bUnits: [number, 'guard' | 'archer' | 'knight' | 'ballista', string][] = [
        [0, 'guard', 'f'],
        [1, 'archer', 'r'],
        [2, 'knight', 'k'],
        [3, 'ballista', 'b'],
      ]
      for (const [slot, k, hk] of bUnits) {
        const req = game.recruitReq(k)
        place(
          slot,
          hk,
          t('训练 ', 'Train ') + kindName(k),
          price(k) + (req ? t(' (前置未满足)', ' (Locked)') : ''),
          k === 'ballista' ? t('对建筑造成 4 倍伤害', 'Deals 4× vs buildings') : k === 'knight' ? t('需 3 本 + 铁匠铺', 'Requires Castle + Blacksmith') : '',
          k,
          () => issue({ type: 'train', kind: k, id: u.id }),
          req ? 'waiting' : '',
        )
      }
      placeUpgrade(8, 'defend', u)
      placeUpgrade(9, 'longRifles', u)
      placeUpgrade(10, 'animalWar', u)
      place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', 0, () => aim('rally'))
      if (u.queue.length)
        place(11, 'escape', t('取消队尾', 'Cancel Last'), t('全额退款', 'Full refund'), '', 2, () =>
          issue({ type: 'cancel', id: u.id }),
        )
    } else if (u.kind === 'altar') {
      const available = game.undead
        ? [game.chosenHero, ...court.filter((k) => k !== game.chosenHero)]
        : HERO_CLASSES
      available.forEach((hc, idx) => {
        const def = HERO_DEFS[hc]
        const rec = game.heroRecords.get(hc)
        const alive = game.heroes.some((h) => h.heroClass === hc)
        const queued = game.units.some((v) => v.team === 0 && v.kind === 'altar' && v.queueHeroes.includes(hc))
        const isRevive = !!rec?.dead
        const costStr = isRevive
          ? game.heroReviveCost(hc) + t(' 金 · 5 人口 · 12s', ' gold · 5 food · 12s')
          : !game.heroSummoned && game.heroCountAll() === 0
            ? t('免费 (首位英雄) · 5 人口 · 10s', 'Free (1st Hero) · 5 food · 10s')
            : t('425 金 · 100 木 · 5 人口', '425 gold · 100 lumber · 5 food')
        const locked = !isRevive && !alive && !queued && game.heroCountAll() >= game.maxTier
        place(
          idx,
          def.hotkey,
          (isRevive ? t('复活 ', 'Revive ') : t('召唤 ', 'Summon ')) + t(def.zh, def.en),
          costStr + (locked ? t(' (需升本)', ' (Upgrade base)') : ''),
          t(def.traitZh, def.traitEn),
          hc,
          () => issue({ type: 'summonHero', id: u.id, heroClass: hc }),
          alive || queued || locked ? 'waiting' : '',
        )
      })
      place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', 0, () => aim('rally'))
      if (u.queue.length)
        place(11, 'escape', t('取消队尾', 'Cancel Last'), '', '', 2, () =>
          issue({ type: 'cancel', id: u.id }),
        )
    } else if (u.kind === 'mill') {
      placeUpgrade(0, 'lumber', u)
      placeUpgrade(1, 'masonry', u)
    } else if (u.kind === 'blacksmith') {
      placeUpgrade(0, 'meleeAtk', u)
      placeUpgrade(1, 'rangedAtk', u)
      placeUpgrade(4, 'plateArmor', u)
      placeUpgrade(5, 'leatherArmor', u)
    } else if (u.kind === 'scout_tower') {
      place(0, 'g', t('升级为箭塔', 'Guard Tower'), t('70 金 · 50 木 · 7s', '70 gold · 50 lumber · 7s'), t('对空对地穿刺防御', 'Anti-ground & anti-air tower'), 'tower', () =>
        issue({ type: 'upgradeBuilding', id: u.id, to: 'tower' }),
      )
      place(1, 'c', t('升级为炮塔', 'Cannon Tower'), t('170 金 · 100 木 · 10s', '170 gold · 100 lumber · 10s'), t('重型溅射攻城塔 (需车间)', 'Splash siege tower (Requires Workshop)'), 'cannon_tower', () =>
        issue({ type: 'upgradeBuilding', id: u.id, to: 'cannon_tower' }),
        game.hasFinished('workshop') ? '' : 'waiting',
      )
      place(2, 'n', t('升级为奥术塔', 'Arcane Tower'), t('70 金 · 50 木 · 7s', '70 gold · 50 lumber · 7s'), t('削蓝、克制召唤物并反隐', 'Feedback, anti-summon & true sight'), 'arcane_tower', () =>
        issue({ type: 'upgradeBuilding', id: u.id, to: 'arcane_tower' }),
      )
    } else if (u.kind === 'vault') {
      const shop: ItemId[] = game.undead ? [...ITEM_SHOP_ORDER, 'soul_jar'] : ITEM_SHOP_ORDER
      shop.forEach((itemId, idx) => {
        const def = ITEM_DEFS[itemId]
        const locked = game.maxTier < def.reqTier || !game.hero
        place(
          idx,
          def.key,
          t(def.zh, def.en),
          def.gold + t(' 金', ' gold') + (locked ? t(' (需英雄/升本)', ' (Need Hero / Tier ' + def.reqTier + ')') : ''),
          t(def.descZh, def.descEn),
          itemId,
          () => {
            if (!game.hero) return notice(t('请先召唤英雄以购买物品', 'Summon a Hero to buy items'))
            issue({ type: 'buyItem', shopId: u.id, heroId: game.hero.id, item: itemId })
          },
          locked ? 'waiting' : '',
        )
      })
    } else if (u.kind === 'sanctum') {
      place(0, 'p', t('训练牧师', 'Train Priest'), price('priest'), t('治疗、驱散与心灵之火', 'Heal, Dispel & Inner Fire'), 'priest', () =>
        issue({ type: 'train', kind: 'priest', id: u.id }),
      )
      place(1, 's', t('训练女巫', 'Train Sorceress'), price('sorceress'), t('减速、隐身与变形术', 'Slow, Invisibility & Polymorph'), 'sorceress', () =>
        issue({ type: 'train', kind: 'sorceress', id: u.id }),
      )
      place(2, 'b', t('训练破法者', 'Train Spell Breaker'), price('breaker'), t('魔免、反馈与法术窃取', 'Spell Immune, Feedback & Steal'), 'breaker', () =>
        issue({ type: 'train', kind: 'breaker', id: u.id }),
      )
      placeUpgrade(8, 'priestTrain', u)
      placeUpgrade(9, 'sorcTrain', u)
      placeUpgrade(10, 'controlMagic', u)
      place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', 0, () => aim('rally'))
      if (u.queue.length)
        place(11, 'escape', t('取消队尾', 'Cancel Last'), '', '', 2, () =>
          issue({ type: 'cancel', id: u.id }),
        )
    } else if (u.kind === 'workshop') {
      place(0, 'f', t('飞行机器', 'Flying Machine'), price('copter'), t('高速对空侦察飞行器', 'Fast anti-air scout'), 'copter', () =>
        issue({ type: 'train', kind: 'copter', id: u.id }),
      )
      place(1, 'm', t('迫击炮小队', 'Mortar Team'), price('mortar'), t('超远溅射攻城与照明弹', 'Long-range splash & Flare'), 'mortar', () =>
        issue({ type: 'train', kind: 'mortar', id: u.id }),
      )
      place(2, 'e', t('蒸汽坦克', 'Siege Engine'), price('tank') + (game.maxTier < 3 ? t(' (需三阶主城)', ' (Tier 3)') : ''), t('重甲魔免拆楼坦克 (需 3 本)', 'Heavy siege tank (Requires Castle)'), 'tank', () =>
        issue({ type: 'train', kind: 'tank', id: u.id }),
        game.maxTier >= 3 ? '' : 'waiting',
      )
      placeUpgrade(8, 'flak', u)
      placeUpgrade(9, 'barrage', u)
      placeUpgrade(10, 'siegecraft', u)
      place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', 0, () => aim('rally'))
      if (u.queue.length)
        place(11, 'escape', t('取消队尾', 'Cancel Last'), '', '', 2, () =>
          issue({ type: 'cancel', id: u.id }),
        )
    } else if (u.kind === 'aviary') {
      place(0, 'g', t('狮鹫骑士', 'Gryphon Rider'), price('gryphon'), t('重型魔法攻击飞行单位', 'Heavy magic air unit'), 'gryphon', () =>
        issue({ type: 'train', kind: 'gryphon', id: u.id }),
      )
      place(1, 'd', t('龙鹰骑士', 'Dragonhawk Rider'), price('dragonhawk'), t('迷雾之云与空中锁链', 'Cloud & Aerial Shackles'), 'dragonhawk', () =>
        issue({ type: 'train', kind: 'dragonhawk', id: u.id }),
      )
      placeUpgrade(8, 'stormHammers', u)
      place(7, 'y', t('设置集结点', 'Set Rally Point'), '', '', 0, () => aim('rally'))
      if (u.queue.length)
        place(11, 'escape', t('取消队尾', 'Cancel Last'), '', '', 2, () =>
          issue({ type: 'cancel', id: u.id }),
        )
    }
  }

  if (!replay && u?.undead && cardMenu === 'main' && ['guard', 'knight', 'sorceress'].includes(u.kind)) {
    const wail = u.kind === 'sorceress'
    const cd = u.skillCds[0]
    const skill = wail ? 'wail' : 'feast'
    place(
      6,
      'v',
      wail ? t('恸哭', 'Wail') : t('吞魂', 'Feast'),
      wail
        ? t('1 灵魂 · 60 法力 · 14 秒', '1 soul · 60 mana · 14s')
        : t('每人 1 灵魂 · 10 秒', '1 soul each · 10s'),
      wail
        ? t('震慑附近敌军 2 秒并造成 45 伤害', 'Stun nearby foes for 2s and deal 45 damage.')
        : t(
            '每名受伤的骷髅卫士或冥骑士回复 100 生命',
            'Each wounded Boneguard or Grave Rider restores 100 HP.',
          ),
      skill,
      () => issue({ type: 'unitAbility', ids: view.selection, ability: skill }),
      !game.souls[0] || cd > 0 ? 'waiting' : '',
    )
  }
  if (!replay && u?.undead && !u.progress && ['keep', 'altar', 'priest'].includes(u.kind)) {
    const cd = u.skillCds[0]
    place(
      6,
      'v',
      t('唤起游魂', 'Raise Shades'),
      t('2 灵魂 · 冷却 12 秒', '2 souls · 12s cooldown'),
      t(
        '附近阵亡的地面部队提供灵魂。召唤两只游魂，持续 30 秒。',
        'Nearby ground deaths grant souls. Call two Shades for 30s.',
      ),
      'raise',
      () => issue({ type: 'unitAbility', ids: [u.id], ability: 'raise' }),
      game.souls[0] < 2 || cd > 0 ? 'waiting' : '',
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
    const slot = showItems ? u.items[i] : null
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
        issue({ type: 'useItem', slot: i, heroId: u!.id })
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
    notice(
      game.undead
        ? t('请在回魂祭坛召唤或复活英雄', 'Summon or revive a lord at the Altar of Echoes.')
        : t('请建造国王祭坛以召唤/复活英雄', 'Build an Altar of Kings to summon/revive your Hero'),
    )
  }
}

function setText(el: Element | null, text: string) {
  if (el && el.textContent !== text) el.textContent = text
}

function hud() {
  view.selection = view.selection.filter((id) => game.find(id))
  const u = selected(),
    n = view.selection.length
  if (game.undead) setText($('souls'), '✦ ' + game.souls[0] + ' / ' + soulCap)
  setText($('gold'), String(game.gold))
  setText($('wood'), String(game.wood))
  setText($('food'), game.supply + ' / ' + game.capacity)
  $('supply-wrap').classList.toggle('warn', game.supply >= game.capacity)
  const upk = game.upkeep
  const upkEl = $('upkeep')
  if (upkEl.className !== upk) upkEl.className = upk
  setText(
    upkEl,
    upk === 'none'
      ? t('无维护费', 'No Upkeep')
      : upk === 'low'
        ? t('低维护费 70%', 'Low Upkeep')
        : t('高维护费 40%', 'High Upkeep'),
  )

  const day = game.daylight
  setText($('clock'), fmt(game.time))
  $('dial').classList.toggle('night', day <= 0.45)

  // Hero Portrait Rail: ONLY visible after Hero is summoned or queued at Altar
  const h = game.hero
  const allHeroes = game.heroes
  const heroQueued = game.units.find((v) => v.team === 0 && v.kind === 'altar' && v.queue.includes('hero'))
  const primary = h?.heroClass ?? heroQueued?.queueHeroes[0]
  if (primary) staticPortrait($('hero-art'), primary)
  $('hero-rail').hidden = !game.heroSummoned && !heroQueued
  setText($('hero-lvl'), String(h ? h.level : game.level))
  $('hero-pts').hidden = !h || !h.points
  $('hero-revive').hidden = !!h
  if (!h) setText($('hero-revive'), game.revive > 0 ? Math.ceil(game.revive) + 's' : '✝')
  $('hero-hp').style.width = h ? Math.min(100, (100 * h.hp) / h.max) + '%' : '0%'
  $('hero-mp').style.width = h ? Math.min(100, (100 * h.mana) / Math.max(1, h.maxMana)) + '%' : '0%'
  // Render additional summoned heroes (2nd and 3rd heroes) in the rail
  const extraRail = $('hero-extra')
  if (extraRail) {
    const extraHeroes = allHeroes.slice(1)
    const extraSig = extraHeroes.map((eh) => eh.id + ':' + eh.heroClass).join(',')
    if (extraRail.dataset.sig !== extraSig) {
      extraRail.dataset.sig = extraSig
      extraRail.replaceChildren()
      extraHeroes.forEach((eh, idx) => {
        const btn = document.createElement('button')
        btn.className = 'hero-extra-btn'
        btn.dataset.hid = String(eh.id)
        btn.setAttribute('aria-label', kindName('hero', 1, eh.heroClass))
        const art = document.createElement('div')
        art.className = 'hero-extra-art'
        if (eh.heroClass) staticPortrait(art, eh.heroClass)
        else portrait(art, 'hero')
        const lvl = document.createElement('span')
        lvl.className = 'hero-extra-lvl'
        const pts = document.createElement('em')
        pts.className = 'hero-extra-pts'
        pts.textContent = '+'
        pts.hidden = !eh.points
        const hpBar = document.createElement('div')
        hpBar.className = 'mini-bar hp'
        hpBar.innerHTML = '<div></div>'
        const mpBar = document.createElement('div')
        mpBar.className = 'mini-bar mp'
        mpBar.innerHTML = '<div></div>'
        btn.append(art, lvl, pts, hpBar, mpBar)
        btn.title = kindName('hero', 1, eh.heroClass) + ' [F' + (idx + 3) + ']'
        btn.onclick = () => {
          sound('click')
          select([eh.id])
          view.panTo(eh)
        }
        extraRail.append(btn)
      })
    }
    extraHeroes.forEach((eh) => {
      const btn = extraRail.querySelector<HTMLElement>('[data-hid="' + eh.id + '"]')
      if (!btn) return
      setText(btn.querySelector('.hero-extra-lvl'), String(eh.level))
      const pts = btn.querySelector<HTMLElement>('.hero-extra-pts')
      if (pts) pts.hidden = !eh.points
      const hpFill = btn.querySelector<HTMLElement>('.mini-bar.hp div')
      const mpFill = btn.querySelector<HTMLElement>('.mini-bar.mp div')
      if (hpFill) hpFill.style.width = Math.min(100, (100 * eh.hp) / eh.max) + '%'
      if (mpFill) mpFill.style.width = Math.min(100, (100 * eh.mana) / Math.max(1, eh.maxMana)) + '%'
    })
  }

  // Bottom-left Idle Peasant button
  const idleCount = game.units.filter((w) => w.team === 0 && w.kind === 'worker' && w.order === 'idle').length
  $('idle-btn').hidden = idleCount === 0
  setText($('idle-count'), String(idleCount))

  const activeItems = u && u.kind === 'hero' ? u.items : game.items
  const itemsSig = activeItems.map((s) => (s ? s.id + s.charges : '_')).join(',')
  const upSig = Object.values(game.upgrades).join(',')
  const key = [
    u?.id,
    u?.kind,
    u?.tier,
    u?.heroClass,
    u?.upgradingTo,
    u?.researching,
    u?.defending,
    game.undead ? game.souls[0] : 0,
    game.maxTier,
    game.hasFinished('workshop'),
    game.hasFinished('mill'),
    game.hasFinished('blacksmith'),
    cardMenu,
    Math.sign(game.research),
    upSig,
    u?.points ?? game.points,
    u?.level ?? game.level,
    itemsSig,
    n,
    u?.queue.join(','),
    u?.queueHeroes.join(','),
    !!u?.progress,
    game.heroDead,
    allHeroes.length,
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
        if (unit.heroClass) staticPortrait(ico, unit.heroClass)
        else portrait(ico, unit.kind)
        const hp = document.createElement('div')
        hp.className = 'sel-hp'
        const hpFrac = unit.hp / unit.max
        const fill = document.createElement('div')
        fill.style.width = Math.min(100, hpFrac * 100) + '%'
        if (hpFrac < 0.35) fill.className = 'low'
        else if (hpFrac < 0.7) fill.className = 'mid'
        hp.append(fill)
        card.append(ico, hp)
        card.title = kindName(unit.kind, unit.tier, unit.heroClass) + ' (' + Math.ceil(unit.hp) + '/' + unit.max + ')'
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
      if (u.heroClass) staticPortrait(art, u.heroClass)
      else portrait(art, u.kind)
      art.setAttribute('aria-label', t('定位 ', 'Center on ') + kindName(u.kind, u.tier, u.heroClass))
      if (u.mobile) livePortrait.attach(art, u, game.history.champion)
      art.onclick = () => view.panTo(u)
      const info = panel.querySelector<HTMLElement>('.info')!

      if (u.progress > 0 || u.upgradingTo || u.researching) {
        info.innerHTML =
          '<div class="name"></div><div class="bar prog"><div class="pbar"></div><b class="ptxt"></b></div><div class="detail"></div>'
      } else if (
        u.queue.length > 0 &&
        ['keep', 'barracks', 'altar', 'sanctum', 'workshop', 'aviary'].includes(u.kind)
      ) {
        // Authentic WC3 7-Slot Production Queue
        info.innerHTML =
          '<div class="name"></div><div class="wc3-queue"><div class="q-top"><button class="qslot q-cur"></button><div class="q-prog"><div class="q-label"></div><div class="bar prog"><div class="pbar"></div><b class="ptxt"></b></div></div></div><div class="q-row"></div></div>'
        const curBtn = info.querySelector<HTMLButtonElement>('.q-cur')!
        const first = u.queue[0]
        const firstHero = u.kind === 'altar' ? u.queueHeroes[0] : undefined
        if (firstHero) staticPortrait(curBtn, firstHero)
        else portrait(curBtn, first)
        curBtn.title = t('点击取消', 'Click to cancel')
        curBtn.onclick = () => {
          sound('click')
          issue({ type: 'cancel', id: u.id, index: 0 })
        }
        const row = info.querySelector('.q-row')!
        for (let qi = 1; qi < 7; qi++) {
          const qk = u.queue[qi]
          const qh = u.kind === 'altar' ? u.queueHeroes[qi] : undefined
          const qb = document.createElement('button')
          qb.className = qk ? 'qslot' : 'qslot empty'
          if (qk) {
            if (qh) staticPortrait(qb, qh)
            else portrait(qb, qk)
            qb.innerHTML = '<kbd>' + (qi + 1) + '</kbd>'
            qb.title = t('点击取消 ', 'Click to cancel ') + kindName(qk, 1, qh)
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
          ? '<div class="wc3-stat"><i class="icon attack"></i><b>' +
            Math.max(1, baseAtk - meta.spread) +
            '-' +
            (baseAtk + meta.spread) +
            '</b> ' +
            meta.attackType +
            '</div>'
          : ''
        const armorLine =
          '<div class="wc3-stat"><i class="icon defense"></i><b>' +
          game.armorOf(u) +
          '</b> ' +
          meta.armorType +
          '</div>'
        const hDef = isHero && u.heroClass ? HERO_DEFS[u.heroClass] : undefined
        const heroAttrs = isHero
          ? '<div class="wc3-stat attributes">' +
            t('力量', 'STR') +
            ' <b>' +
            Math.floor((hDef?.str ?? meta.str ?? 20) + (u.level - 1) * (hDef?.strPerLv ?? 3)) +
            '</b> · ' +
            t('敏捷', 'AGI') +
            ' <b>' +
            Math.floor((hDef?.agi ?? meta.agi ?? 14) + (u.level - 1) * (hDef?.agiPerLv ?? 2)) +
            '</b> · ' +
            t('智力', 'INT') +
            ' <b>' +
            Math.floor((hDef?.int ?? meta.int ?? 16) + (u.level - 1) * (hDef?.intPerLv ?? 2)) +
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
      if (isHero && !o.gridKeys && !u.heroClass) bindings.r = () => issue({ type: 'potion' })
    }
  }

  // Live numeric & progress updates
  if (u && n === 1) {
    const isHero = u.kind === 'hero'
    const nameEl = document.querySelector('.name')
    setText(nameEl, kindName(u.kind, u.tier, u.heroClass) + (isHero ? ' · Lv ' + u.level : ''))
    const hpTxt = document.querySelector('.hp-txt')
    const mpTxt = document.querySelector('.mp-txt')
    setText(hpTxt, Math.ceil(u.hp) + '/' + u.max)
    setText(mpTxt, isHero || u.maxMana > 0 ? Math.floor(u.mana) + '/' + u.maxMana : '')
    const pbar = document.querySelector<HTMLElement>('.pbar')
    const ptxt = document.querySelector<HTMLElement>('.ptxt')
    if (u.progress > 0 && pbar && ptxt) {
      const total = stats[u.kind][6]
      const pct = Math.min(100, Math.round((1 - u.progress / total) * 100))
      pbar.style.width = pct + '%'
      setText(ptxt, pct + '%')
      const det = document.querySelector('.detail')
      setText(
        det,
        u.undead
          ? u.manifesting
            ? t('仪式进行中 · 工人已释放', 'Ritual active · Worker released')
            : t('等待守墓人', 'Awaiting Gravetender')
          : t('建造中 · 可增派农民加速', 'Constructing · Add Peasants to power-build'),
      )
    } else if (u.upgradingTo && pbar && ptxt) {
      const total =
        u.upgradingTo === 'keep2' ? 22 : u.upgradingTo === 'keep3' ? 25 : u.upgradingTo === 'cannon_tower' ? 10 : 7
      const pct = Math.min(100, Math.round((1 - u.researchLeft / total) * 100))
      pbar.style.width = pct + '%'
      setText(ptxt, pct + '%')
      const det = document.querySelector('.detail')
      const targetName =
        u.upgradingTo === 'keep2'
          ? kindName('keep', 2)
          : u.upgradingTo === 'keep3'
            ? kindName('keep', 3)
            : kindName(u.upgradingTo)
      setText(det, t('升级为 ', 'Upgrading to ') + targetName + ' · ' + Math.ceil(u.researchLeft) + 's')
    } else if (u.researching && pbar && ptxt) {
      const def = UPGRADE_DEFS[u.researching]
      const pct = Math.min(100, Math.round((1 - u.researchLeft / def.time) * 100))
      pbar.style.width = pct + '%'
      setText(ptxt, pct + '%')
      const det = document.querySelector('.detail')
      setText(
        det,
        t('研究中: ', 'Researching: ') +
          (game.undead ? t(...tombTech[u.researching]) : t(def.zh, def.en)) +
          ' · ' +
          Math.ceil(u.researchLeft) +
          's',
      )
    } else if (u.queue.length > 0 && pbar && ptxt) {
      const qk = u.queue[0]
      const qh = u.kind === 'altar' ? u.queueHeroes[0] : undefined
      const needed = game.buildTime(qk, qh ? !!game.heroRecords.get(qh)?.dead : game.heroDead)
      const pct = Math.min(100, Math.round((u.work / needed) * 100))
      pbar.style.width = pct + '%'
      setText(ptxt, pct + '%')
      const ql = document.querySelector('.q-label')
      setText(ql, t('正在训练 ', 'Training ') + kindName(qk, 1, qh))
    } else {
      const xpbar = document.querySelector<HTMLElement>('.xpbar')
      const xptxt = document.querySelector<HTMLElement>('.xptxt')
      if (xpbar && xptxt) {
        xpbar.style.width = u.xp + '%'
        setText(xptxt, 'XP ' + u.xp + ' / 100')
      }
      const det = document.querySelector('.detail')
      if (det) {
        setText(
          det,
          isHero
            ? (u.points ? '★ ' + t('可升级技能 [O]: ', 'Skill pts [O]: ') + u.points + ' ' : '') +
                (game.haste > 0 ? '⚡ ' + Math.ceil(game.haste) + 's' : '')
            : game.undead && tombInfo[u.kind]
              ? t(...tombInfo[u.kind]!)
              : u.kind === 'keep' && game.research !== 0
                ? game.research > 0
                  ? t('攻城术研究中 ', 'Siegecraft ') + Math.ceil(game.research) + 's'
                  : t('已解锁弩炮', 'Ballistas unlocked')
                : u.kind === 'worker'
                  ? t('按 B 建造建筑 · 右键采集/维修', 'Press B to build · Right-click gather/repair')
                  : u.kind === 'farm'
                    ? t('提供 6 点人口上限', 'Provides +6 Food')
                    : u.kind === 'mill'
                      ? t('木材交回处 · 可升级伐木/石工', 'Lumber drop-off · Lumber & Masonry upgrades')
                      : u.kind === 'blacksmith'
                        ? t('研究近战/远程武器与护甲', 'Weapon & armor upgrades')
                        : u.kind === 'vault'
                          ? t('选择英雄后点击物品购买', 'Buy items for your Hero')
                          : u.kind === 'altar'
                            ? t('可召唤/复活 4 位人族英雄', 'Summon or revive 4 Human Heroes')
                            : !u.mobile &&
                                !['tower', 'cannon_tower', 'arcane_tower', 'scout_tower'].includes(u.kind)
                              ? t('右键设置集结点', 'Right-click to set rally point')
                              : t('射程 ', 'Range ') + game.reach(u),
        )
      }
    }
  }
  if (u?.undead && cardMenu === 'main') {
    const slot6 = document.querySelector<HTMLButtonElement>('#commands [data-slot="6"]')
    if (slot6 && !replay && !u.progress) {
      const raise = ['keep', 'altar', 'priest'].includes(u.kind)
      const wail = u.kind === 'sorceress'
      const feast = u.kind === 'guard' || u.kind === 'knight'
      if (raise || wail || feast) {
        const maxCd = raise ? 12 : wail ? 14 : 10
        const cd = u.skillCds[0]
        const needSouls = raise ? 2 : 1
        const noMana = wail && u.mana < 60 && cd <= 0
        slot6.classList.toggle('waiting', cd > 0 || game.souls[0] < needSouls)
        slot6.classList.toggle('nomana', noMana)
        slot6.style.setProperty('--cd', cd > 0 ? Math.min(100, (cd / maxCd) * 100) + '%' : '0%')
        setText(slot6.querySelector('strong'), cd > 0 ? String(Math.ceil(cd)) : '')
      }
    }
    const unitCds: [number, number, number][] =
      u.kind === 'dragonhawk'
        ? [
            [8, 1, 25],
            [9, 0, 15],
          ]
        : u.kind === 'breaker'
          ? [[8, 0, 10]]
          : u.kind === 'mortar'
            ? [[8, 0, 20]]
            : []
    for (const [slot, index, maxCd] of unitCds) {
      const button = document.querySelector<HTMLButtonElement>('#commands [data-slot="' + slot + '"]')
      if (!button) continue
      const cd = u.skillCds[index]
      button.classList.toggle('waiting', cd > 0)
      button.style.setProperty('--cd', cd > 0 ? Math.min(100, (cd / maxCd) * 100) + '%' : '0%')
      setText(button.querySelector('strong'), cd > 0 ? String(Math.ceil(cd)) : '')
    }
  }
  if (u?.mobile && u.kind === 'hero' && cardMenu === 'main') {
    if (u.heroClass) {
      const hDef = HERO_DEFS[u.heroClass]
      hDef.spells.forEach((sp, i) => {
        const b = document.querySelector<HTMLButtonElement>('#commands [data-slot="' + (8 + i) + '"]')
        if (!b) return
        const rank = u.skillRanks[i]
        const cd = u.skillCds[i]
        const noMana = !sp.passive && rank > 0 && u.mana < sp.mana && cd <= 0
        b.classList.toggle('waiting', rank <= 0 || cd > 0)
        b.classList.toggle('nomana', noMana)
        b.style.setProperty('--cd', cd > 0 ? Math.min(100, (cd / Math.max(1, sp.cd)) * 100) + '%' : '0%')
        setText(b.querySelector('strong'), cd > 0 ? String(Math.ceil(cd)) : '')
      })
    } else {
      const maxCd = { strike: 7, heal: 15, haste: 21 }
      for (const [i, s] of (['strike', 'heal', 'haste'] as const).entries()) {
        const b = document.querySelector<HTMLButtonElement>('#commands [data-slot="' + (8 + i) + '"]')
        if (b && view.selection.includes(game.hero?.id ?? -1)) {
          const cd = game.cds[s]
          const noMana = game.mana < cost[s] && cd <= 0
          b.classList.toggle('waiting', cd > 0)
          b.classList.toggle('nomana', noMana)
          b.style.setProperty('--cd', cd > 0 ? Math.min(100, (cd / maxCd[s]) * 100) + '%' : '0%')
          setText(b.querySelector('strong'), cd > 0 ? String(Math.ceil(cd)) : '')
        }
      }
    }
  }

  if (tutorial === 5 && game.time > tutorialEnd) tutorial = 0
  const steps = game.undead
    ? [
        '',
        t('① F8 选守墓人，右键金矿驻守采金', '① F8 selects a Gravetender. Right-click a mine.'),
        t('② 按 B → A 建回魂祭坛，仪式启动后可离开', '② B → A builds an Altar. Leave once the rite starts.'),
        t('③ 按 B → B 建白骨地宫', '③ B → B builds an Ossuary.'),
        t('④ 选中祭坛，点击第一位英雄免费召唤', '④ At the Altar click the first hero to summon for free.'),
        t(
          '⑤ 附近地面部队死亡留下灵魂。主城按 V 唤起游魂',
          '⑤ Nearby deaths give souls. Press V at your Court to raise Shades.',
        ),
      ]
    : [
        '',
        t('① 按 F8 选中农民，右键金矿或林场采集', '① Press F8 for a Peasant, right-click Gold Mine or Grove'),
        t('② 选中农民按 B → A 建造国王祭坛', '② Select a Peasant, press B → A to build Altar of Kings'),
        t('③ 选中农民按 B → B 建造兵营', '③ Select a Peasant, press B → B to build Barracks'),
        t('④ 祭坛建成后按 H 免费召唤英雄', '④ Select Altar and press H to summon your Hero free'),
        t('利用小地图进攻橙色营地获取经验与药水！', 'Attack-move (A) to an orange camp for XP & potions!'),
      ]
  setText(
    $('hint'),
    replay
      ? t('录像 · X 切换速度 ', 'Replay · X for speed ') + speed + '×'
      : mode
        ? t('左键确定 · 右键取消', 'Left-click to confirm · Right-click to cancel')
        : tutorial
          ? steps[tutorial]
          : '',
  )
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
  view.hover = view.hit(game, view.cursor, pointer)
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
  else if (e.button === 0) drag = { x: e.clientX, y: e.clientY }
}
field.onpointermove = (e) => {
  if (view.menu || modal()) return
  // Pointer events may arrive much faster than the display. Only clicks
  // need a synchronous mesh pick. Hover is resolved once in the frame loop.
  if (!pan && !drag) return
  pointer = { x: e.clientX, y: e.clientY }
  if (pan) {
    view.pan((pan.x - pointer.x) / view.scale, (pan.y - pointer.y) / view.scale)
    pan = pointer
  }
  if (drag && (view.box || distance(drag, pointer) >= 8))
    view.box = { x0: drag.x, y0: drag.y, x1: pointer.x, y1: pointer.y }
}
field.onpointerup = (e) => {
  if (e.button === 1) {
    pan = undefined
    return
  }
  if (e.button !== 0 || !drag || view.menu || modal()) return
  pan = undefined
  cursor(e)
  const box = view.box
  if (box) {
    box.x1 = pointer.x
    box.y1 = pointer.y
  }
  let ids = e.shiftKey ? view.selection : []
  if (box) {
    const units = game.units.filter(
      (u) => !u.team && u.mobile && view.actors.get(u.id)?.model.visible && view.enclosedBox(u, box),
    )
    if (units.length === 0) {
      if (Math.hypot(box.x1 - box.x0, box.y1 - box.y0) < 24 && view.hover && !view.hover.team) {
        ids = ids.concat(view.hover.id)
      } else {
        resetMode()
        return
      }
    } else {
      const army = units.filter((u) => u.kind !== 'worker')
      ids = ids.concat((army.length ? army : units).map((u) => u.id))
    }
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
  targetZoom = clamp(targetZoom * Math.exp(-e.deltaY * 0.001), 0.65, 2)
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
    targetZoom = clamp(targetZoom + (k === 'pageup' ? 0.15 : -0.15), 0.65, 2)
    e.preventDefault()
  }
  if (['f1', 'f2', 'f3', 'f4', 'f8', 'tab', ' '].includes(k) || (e.ctrlKey && /^\d$/.test(k)))
    e.preventDefault()
  held.add(k)
  if (e.repeat) return
  if (k === 'f1') hero()
  else if (k === 'f2') army()
  else if (k === 'f3' || k === 'f4') {
    const lord = game.heroes[k === 'f3' ? 1 : 2]
    if (lord) {
      select([lord.id])
      view.panTo(lord)
    }
  } else if (k === 'f8' || k === '.') idleWorker()
  else if (k === 'tab') cycleSubgroup()
  else if (k === ' ') {
    view.yaw = 0
    targetZoom = view.zoom = 1
    view.panTo({ x: 361, y: 424 })
  } else if (e.code in NUMPAD_SLOT && selected()?.kind === 'hero') {
    if (!replay) issue({ type: 'useItem', slot: NUMPAD_SLOT[e.code], heroId: selected()!.id })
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
portrait($('idle-art'), 'worker')
$('idle-btn').onclick = () => {
  sound('click')
  idleWorker()
}
$('btn-home').onclick = () => {
  sound('click')
  view.yaw = 0
  targetZoom = view.zoom = 1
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
  if (speedSetting <= 0 || !pointerInside || pan || drag || pointer.x < 0 || pointer.y < 0) return [0, 0]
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
let pausedGame: Game | undefined
function frame(now: number) {
  const delta = clamp((now - last) / 1000, 0, 0.2)
  last = now
  if (o.fps) frames++
  else {
    lastFps = now
    frames = 0
  }
  if (o.fps && now - lastFps > 600) {
    fps.innerText = Math.round((frames * 1000) / (now - lastFps)) + ' FPS'
    frames = 0
    lastFps = now
  }
  if (fps.hidden === o.fps) fps.hidden = !o.fps
  if (o.fps) fps.style.top = view.menu ? '0' : '46px'
  if (view.menu) menuTime += delta
  else if (!modal()) {
    // Limit camera travel after a slow frame without dropping simulation time.
    const cameraDelta = Math.min(delta, 1 / 24)
    view.zoom += (targetZoom - view.zoom) * (1 - Math.exp(-cameraDelta * 17))
    if (Math.abs(view.zoom - targetZoom) < 0.0001) view.zoom = targetZoom
    const kx = Number(held.has('arrowright')) - Number(held.has('arrowleft'))
    const ky = Number(held.has('arrowdown')) - Number(held.has('arrowup'))
    const [ex, ey] = edgeVector()
    const keyMag = Math.hypot(kx, ky)
    const edgeMag = Math.hypot(ex, ey)
    if (keyMag > 0 || edgeMag > 0) {
      const kScale = (cameraDelta * 560) / view.scale
      const eSpeed = 220 + 900 * (o.edgeScroll ?? 0.55)
      const eScale = (cameraDelta * eSpeed) / view.scale
      const mx = kx * kScale + ex * eScale
      const my = ky * kScale + ey * eScale
      const maxLen = Math.max(kScale * Math.min(1, keyMag), eScale * Math.min(1, edgeMag))
      const len = Math.hypot(mx, my)
      if (len > 0) {
        const s = len > maxLen ? maxLen / len : 1
        view.pan(mx * s, my * s)
      }
    }
    view.yaw += cameraDelta * 1.45 * (Number(held.has(']')) - Number(held.has('[')))
    acc += delta * speed
    while (acc >= dt) {
      acc -= dt
      if (replay) playback(replay)
      if (replay && game.tick >= replay.length) {
        end()
        break
      }
      view.beforeStep(game)
      game.step()
      if (game.result) {
        end()
        break
      }
      if (game.message) {
        notice(
          game.message === 'research'
            ? game.undead
              ? t('白骨地宫已解锁骨刺弩', 'Spine Throwers unlocked at the Ossuary')
              : t('研究完成 · 兵营可训练弩炮', 'Siegecraft complete · train Ballistas at Barracks')
            : game.message === 'tier2'
              ? game.undead
                ? t('永夜堡建成 · 解锁哀歌教堂和缝骨工坊', 'Night Fortress · Chapel and Boneworks unlocked')
                : t(
                    '王城已升级为要塞 · 解锁圣地与车间',
                    'Town Hall upgraded to Keep · Sanctum & Workshop unlocked',
                  )
              : game.message === 'tier3'
                ? game.undead
                  ? t(
                      '冥界帝宫建成 · 解锁龙墓、冥骑士与甲冢虫',
                      'Death Palace · Tomb, Riders and Beetles unlocked',
                    )
                  : t(
                      '要塞已升级为城堡 · 解锁狮鹫笼、骑士与坦克',
                      'Keep upgraded to Castle · Aviary, Knights & Tanks unlocked',
                    )
                : game.message === 'upgradeDone'
                  ? t('科技研究完成！', 'Upgrade complete!')
                  : game.message === 'camp'
                    ? t(
                        '营地已清除 · 获得 120 金币、生命药水与法力药水',
                        'Camp cleared · +120 gold, HP & Mana potions',
                      )
                    : game.message === 'defend'
                      ? t('敌方援军抵达', 'Enemy reinforcements have arrived')
                      : game.message === 'raid'
                        ? game.undead
                          ? t('敌军正向王庭进发！', 'A raiding party approaches!')
                          : t('敌军正向王城进发！', 'A raiding party approaches!')
                        : game.message === 'heroDead'
                          ? game.undead
                            ? t('英雄已阵亡 · 可在回魂祭坛复活', 'Revive your lord at the Altar of Echoes')
                            : t('英雄已阵亡！可在国王祭坛复活', 'Your Hero fell! Revive at Altar of Kings')
                          : t('英雄已降临战场！', 'Your Hero has entered the battlefield!'),
        )
        game.message = ''
      }
    }
    if (now - lastHud > 90 || !hudKey) {
      hud()
      lastHud = now
    }
  }
  const playing = !view.menu && !modal()
  // Retain the last battlefield frame behind a paused dialog. Invalidate on
  // resize, new matches and display settings so previews update immediately.
  const paused = !view.menu && !playing
  if (paused && pausedGame === game && view.quality === o.quality && view.bars === o.bars) {
    requestAnimationFrame(frame)
    return
  }
  pausedGame = paused ? game : undefined
  view.quality = o.quality
  view.bars = o.bars
  view.render(
    game,
    view.menu ? menuTime : game.time + acc,
    playing && pointerInside ? pointer : undefined,
  )
  if (playing) {
    livePortrait.render(now)
    if (!mode) {
      const cursorStyle = view.hover ? 'pointer' : 'default'
      if (field.style.cursor !== cursorStyle) field.style.cursor = cursorStyle
    }
    if (view.hover && !mode && !drag && pointer.y > 46 && pointer.y < innerHeight - 120) {
      const v = view.hover
      const name =
        v.team === 3 ? t('荒野守卫', 'Wild guard') : kindName(v.kind, v.tier, v.heroClass, v.undead)
      setText(
        $('hover'),
        name +
          (isResource(v)
            ? t(' · 派遣工人采集', ' · Send a worker')
            : ' · ' + Math.ceil(v.hp) + ' / ' + v.max),
      )
      $('hover').style.left = clamp(pointer.x, 110, innerWidth - 110) + 'px'
      $('hover').style.top = pointer.y - 44 + 'px'
      if ($('hover').hidden) $('hover').hidden = false
    } else if (!$('hover').hidden) $('hover').hidden = true
  }
  requestAnimationFrame(frame)
}
function fit() {
  pausedGame = undefined
  $('menu').style.setProperty('--scale', String(Math.min(innerHeight / 850, innerWidth / 415, 1.55)))
}
window.onresize = fit
fit()
home()
$('loading').hidden = true
requestAnimationFrame(frame)
