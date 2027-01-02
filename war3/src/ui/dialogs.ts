import { getFaction, type Faction } from '../factions/index.ts'
import type { Difficulty } from '../game.ts'
import { getMap, type MapId } from '../maps.ts'
import { $, t } from '../preferences.ts'
import type { Session } from '../session.ts'
import { button } from './common.ts'
import { renderSettings } from './settings.ts'

export const difficultyLabel = (d: Difficulty) =>
  d === 'relaxed' ? t('轻松', 'Relaxed') : d === 'hard' ? t('困难', 'Hard') : t('标准', 'Normal')

export const rivalOptionLabel = (r: Faction | 'auto') =>
  r === 'auto' ? t('自动', 'Auto') : t(...getFaction(r).shortName)

export const mapButtonLabel = (id: MapId) => {
  const m = getMap(id)
  return id === 'valley' ? t('河谷', 'Valley') : t(m.zh.replace('失落的神庙', '失落神庙'), m.en)
}

export const mapBadge = (id?: MapId) => {
  const spec = getMap(id)
  return t(spec.zh, spec.en) + ' · ' + spec.wc3Size + ' · ' + spec.players
}

export function createDialogs(app: Session, onHome: () => void, onMenuRefresh: () => void) {
  const { view } = app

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
      onHome()
      return
    }
    const el = $('dialog')
    el.classList.remove('explore-dialog')
    delete el.dataset.exploreFaction
    $('overlay').hidden = true
  }

  function preferences() {
    dialog(t('设置', 'Settings'), '<div class="options"></div>')
    renderSettings(document.querySelector('.options')!, app, onMenuRefresh, preferences)
  }

  function help() {
    const f = getFaction(app.game.faction)
    const groups = t(
      '<p><b>编队</b>　Ctrl 或 Option + 0–9 编队，Shift + 数字追加。按数字或点击编队头像选中，双击定位，右键清除。Tab / Shift + Tab 切换子组。</p>',
      '<p><b>Groups</b>　Ctrl or Option + 0–9 assigns up to 12 units. Shift + number adds units. Press the number or click the portrait to select, twice to center. Right-click to clear. Tab / Shift + Tab cycles subgroups.</p>',
    )
    dialog(t(...f.guide.title), t(...f.guide.body) + groups)
  }

  function allies() {
    dialog(
      t('盟友与情报 (F11)', 'Allies & Intel (F11)'),
      '<p>' +
        t(...getFaction(app.game.faction).name) +
        ' vs ' +
        t(...getFaction(app.game.rival).name) +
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

  function credits() {
    dialog(
      t('制作鸣谢', 'Credits'),
      t(
        '<p>烬落 · 古冢边境之战</p><p>根据您提供的游戏实录改编。音乐取自原实录，插画使用 OpenAI 图像生成工具创作。网页版使用 TypeScript 和 Three.js WebGL。</p>',
        '<p>Emberfall · The Tomb Marches</p><p>Adapted from your original game footage, with audio from your recording and art created with OpenAI image generation. Built with TypeScript and Three.js WebGL.</p>',
      ),
    )
  }

  function recordError(error: unknown) {
    dialog(t('无法读取战局', 'Cannot open match'), '<p></p>', [])
    $('dialog').querySelector('p')!.textContent =
      t('存档版本不兼容或指令无效。', 'Incompatible or invalid recording. ') +
      (error instanceof Error ? error.message : '')
  }

  return { dialog, closeDialog, preferences, help, allies, logDialog, credits, recordError }
}
