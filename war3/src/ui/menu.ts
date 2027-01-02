import { wildSide, factionNames } from '../factions/wild/rosters.ts'
import type { Faction } from '../factions/types.ts'
import { MAP_IDS, MAPS, getMap, type MapId } from '../maps.ts'
import { guide, wildInfo } from './wild.ts'
import { createExplore } from './explore.ts'
import { parseRecord, Playback, restoreGame } from '../simulation/replay.ts'
import { Game, dt, type Difficulty, type RecordData } from '../game.ts'
import { $, options as o, t, persist, sound } from '../preferences.ts'
import { type Session } from '../session.ts'
import { button } from './common.ts'
import { restoreGroups } from './selection.ts'
import type { createLabels } from './labels.ts'
import type { createOrders } from '../input/targeting.ts'
import type { createHud } from './hud.ts'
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
          app.hudKey = ''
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
    if (typeof document.body.requestPointerLock === 'function') {
      const label = document.createElement('label')
      const enabled = document.createElement('input')
      enabled.type = 'checkbox'
      enabled.checked = o.lockCursor
      enabled.onchange = () => {
        o.lockCursor = enabled.checked
        persist()
        if (view.menu && parent.id !== 'settings') menu()
      }
      enabled.id = parent.id === 'settings' ? 'lock-cursor' : 'dialog-lock-cursor'
      label.append(enabled, t('锁定鼠标 · Esc 释放', 'Lock cursor · Esc to release'))
      const r = row()
      r.append(label)
      if (parent.id === 'settings' && window === window.top)
        button(r, t('小窗口', 'Play in frame'), () => location.assign('./frame.html'))
      else if (parent.id === 'settings' && window.frameElement?.id === 'emberfall-frame')
        button(r, t('铺满标签页', 'Fill tab'), () => window.parent.location.assign('./'))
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
          app.hudKey = ''
        },
        o.english === en,
      )
  }
  function dialog(title: string, body: string, actions: [string, () => void][] = []) {
    app.held.clear()
    app.drag = app.pan = view.box = undefined
    $('overlay').hidden = false
    const el = $('dialog')
    el.classList.remove('explore-dialog')
    delete el.dataset.exploreFaction
    el.innerHTML = '<h2>' + title + '</h2><div class="rule"></div>' + body
    for (const [text, fn] of actions) button(el, text, fn)
    button(el, t('返回', 'Back'), closeDialog)
  }
  function closeDialog() {
    if ((app.game.result || (app.replay && app.game.tick >= app.replay.length)) && !view.menu) {
      home()
      return
    }
    const el = $('dialog')
    el.classList.remove('explore-dialog')
    delete el.dataset.exploreFaction
    $('overlay').hidden = true
  }
  const explore = createExplore(labels, closeDialog)
  function preferences() {
    dialog(t('设置', 'Settings'), '<div class="options"></div>')
    settings(document.querySelector('.options')!, preferences)
  }
  function help() {
    const side = app.game.faction
    const groups = t(
      '<p><b>编队</b>　Ctrl 或 Option + 0–9 编队，Shift + 数字追加。按数字或点击编队头像选中，双击定位，右键清除。Tab / Shift + Tab 切换子组。</p>',
      '<p><b>Groups</b>　Ctrl or Option + 0–9 assigns up to 12 units. Shift + number adds units. Press the number or click the portrait to select, twice to center. Right-click to clear. Tab / Shift + Tab cycles subgroups.</p>',
    )
    if (wildSide(side)) return dialog(t(...factionNames[side]) + ' · ' + labels.kindName('keep'), guide(side) + groups)
    if (app.game.undead)
      return dialog(
        t('亡灵 · 幽冥王庭', 'Undead · Night Court'),
        t(
          '<p>选中守墓人，右键金矿驻守采金，或右键林场伐木。按 B 建造，守墓人到达后会启动仪式，建筑自行完成。</p><p>用 B → A 建造回魂祭坛，免费召唤第一位英雄。B → F 建墓园增加人口，B → B 建白骨地宫。王庭和墓园会治疗附近亡灵，夜间视野更远。</p><p>附近地面部队阵亡可获得灵魂，上限 12。选择王庭、祭坛或引魂师按 V 消耗 2 个灵魂召出两只游魂。升级王庭解锁法师、攻城部队和骸龙。攻破东岸人族王城获胜。</p>',
          '<p>Send Gravetenders to channel gold at a mine or carry lumber from a grove. Press B to build. Once the worker reaches a site the ritual finishes on its own.</p><p>Build an Altar of Echoes (B → A) for a free first hero, Graveyards (B → F) for food and an Ossuary (B → B) for troops. Courts and Graveyards restore 4 HP/s. Undead see farther at night.</p><p>Nearby ground deaths yield souls, up to 12. At a Court, Altar or Soulkeeper press V to spend two souls on two temporary Shades. Upgrade your Court for casters, siege and flight. Destroy the eastern Human hall to win.</p>',
        ) + groups,
      )

    dialog(
      t('任务与说明 (F9)', 'Quests & Guide (F9)'),
      t(
        '<p><strong>魔兽争霸 3 经典开局：</strong>开局仅拥有 1 座王城与 5 名农民（500 金 / 150 木 / 5/12 人口）。请先派遣农民采集金矿与林场。</p><p><strong>建造与英雄：</strong>选中农民按 <b>B</b> 打开建造菜单：农舍(F)、兵营(B)、国王祭坛(A)、日辉塔(T)。多名农民可协作加速建造，Esc 可取消施工/训练并退款。建成国王祭坛后可免费召唤首位英雄（占 5 人口），阵亡后需在祭坛花金币复活。</p><p><strong>热键与物品栏：</strong>可在设置中切换 <b>经典</b> 与 <b>网格 (QWER/ASDF/ZXCV)</b>。经典模式下：王城训练农民 <b>P</b>、兵营训练步兵 <b>F</b>、集结点 <b>Y</b>、取消 <b>Esc</b>；农民维修 <b>R</b>、采集 <b>G</b>；英雄技能升级 <b>O</b>。物品栏使用小键盘 <b>Numpad 7/8/4/5/1/2</b>（或点击使用，经典模式下 <b>R</b> 喝血瓶）。</p>',
        '<p><strong>Classic Warcraft III Opening:</strong> Start with 1 Town Hall and 5 Peasants (500 Gold / 150 Lumber / 5/12 Food). Send Peasants to gather gold and lumber first.</p><p><strong>Building & Hero:</strong> Select a Peasant and press <b>B</b> for Build Structure: Farm (F), Barracks (B), Altar of Kings (A), Scout Tower (T). Multiple Peasants power-build faster; Esc cancels construction (75% refund) or queued units (100% refund). Summon your first Hero free at the Altar (5 Food); revive fallen Heroes there for gold.</p><p><strong>Hotkeys & Inventory:</strong> Toggle <b>Classic</b> or <b>Grid (QWER/ASDF/ZXCV)</b> in Settings. Classic: Town Hall Peasant <b>P</b>, Barracks Footman <b>F</b>, Rally <b>Y</b>, Cancel <b>Esc</b>; Peasant Repair <b>R</b>, Gather <b>G</b>; Hero Abilities <b>O</b>. Inventory slots map to <b>Numpad 7/8/4/5/1/2</b> (plus click, or <b>R</b> for Potion in Classic).</p>',
      ) + groups,
    )
  }
  const difficultyLabel = (d: Difficulty) =>
    d === 'relaxed' ? t('轻松', 'Relaxed') : d === 'hard' ? t('困难', 'Hard') : t('标准', 'Normal')
  const rivalOptionLabel = (r: Faction | 'auto') =>
    r === 'auto'
      ? t('自动', 'Auto')
      : r === 'human'
        ? t('人族', 'Hum')
        : r === 'undead'
          ? t('亡灵', 'Und')
          : r === 'orc'
            ? t('兽人', 'Orc')
            : t('暗夜', 'Elf')
  const mapButtonLabel = (id: MapId) =>
    id === 'valley'
      ? t('河谷', 'Valley')
      : id === 'lost_temple'
        ? t('失落神庙', 'Lost Temple')
        : id === 'turtle_rock'
          ? t('龟岩岛', 'Turtle Rock')
          : id === 'echo_isles'
            ? t('回音岛', 'Echo Isles')
            : t('扭曲草地', 'Twisted Meadows')
  const mapBadge = (id?: MapId) => {
    const spec = getMap(id)
    return t(spec.zh, spec.en) + ' · ' + spec.wc3Size + ' · ' + spec.players
  }
  const resolvedRival = (): Faction | undefined => (o.rival === 'auto' ? undefined : o.rival)
  function allies() {
    dialog(
      t('盟友与情报 (F11)', 'Allies & Intel (F11)'),
      '<p>' +
        t(...factionNames[app.game.faction]) +
        ' vs ' +
        t(...factionNames[app.game.rival]) +
        ' · ' +
        difficultyLabel(app.game.difficulty) +
        '</p><p>' +
        t('地图：', 'Map: ') +
        mapBadge(app.game.map.id) +
        '</p><p>' +
        t('当前维护费：', 'Upkeep: ') +
        (app.game.upkeep === 'none'
          ? t('无维护费 (100% 金矿收益)', 'No Upkeep (100% gold income)')
          : app.game.upkeep === 'low'
            ? t('低维护费 (70% 金矿收益)', 'Low Upkeep (70% gold income)')
            : t('高维护费 (40% 金矿收益)', 'High Upkeep (40% gold income)')) +
        '</p><p>' +
        t('已击杀：', 'Kills: ') +
        app.game.kills +
        ' · ' +
        t('敌方波次：', 'Enemy waves: ') +
        app.game.raids +
        '</p>',
    )
  }
  function logDialog() {
    const lines = app.battleLog.length
      ? app.battleLog.map((l) => '<div>' + l + '</div>').join('')
      : t('暂无消息记录', 'No messages yet')
    dialog(t('消息记录 (F12)', 'Message Log (F12)'), '<p>' + lines + '</p>')
  }
  function theme() {
    document.body.classList.toggle('undead', app.game.undead)
    const side = app.game.faction
    document.body.dataset.faction = side
    $('souls').hidden = side === 'human'
    $('souls').title = t(
      '附近阵亡的地面部队留下灵魂。消耗 2 灵魂召唤游魂。',
      'Nearby fallen ground troops yield souls. Spend two to summon Shades.',
    )
    if (wildSide(side)) $('souls').title = wildInfo(side, 'worker') + ' · ' + wildInfo(side, 'farm')
    $('objective').textContent = t('⚔ 摧毁', '⚔ Destroy ') + labels.kindName('keep', 1, undefined, app.game.rival)
    portrait($('idle-art'), 'worker')
  }
  function menu() {
    theme()
    const factionsEl = $('factions')
    factionsEl.replaceChildren()
    for (const side of ['human', 'undead', 'orc', 'nightelf'] as const) {
      const b = button(
        factionsEl,
        t(...factionNames[side]),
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
    for (const rv of ['auto', 'human', 'undead', 'orc', 'nightelf'] as const) {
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
      rb.title = rv === 'auto' ? t('自动匹配对手', 'Default rival') : t(...factionNames[rv])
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
    $('subtitle').innerText =
      app.game.faction === 'orc'
        ? t('烬牙氏族', 'Cinderjaw Clans')
        : app.game.faction === 'nightelf'
          ? t('星枝秘境', 'Starbough Enclave')
          : t('古冢边境之战', 'The Tomb Marches')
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
        (rec.rival ? ' vs ' + t(...factionNames[rec.rival]) : '') +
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
  function recordError(error: unknown) {
    dialog(t('无法读取战局', 'Cannot open match'), '<p></p>', [])
    $('dialog').querySelector('p')!.textContent =
      t('存档版本不兼容或指令无效。', 'Incompatible or invalid recording. ') +
      (error instanceof Error ? error.message : '')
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
    if (!teach && !watch && wildSide(app.game.faction))
      notice(wildInfo(app.game.faction, 'worker') + t(' · F9 指南', ' · F9 guide'))
    else if (!teach && !watch && app.game.undead)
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
