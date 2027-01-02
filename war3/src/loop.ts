import { wildSide } from './factions/wild/rosters.ts'
import { Game, dt, isResource } from './game.ts'
import { clamp } from './navigation.ts'
import { $, options as o, t, sound } from './preferences.ts'
import { type Session } from './session.ts'
import { modal, setText } from './ui/common.ts'
import type { createLabels } from './ui/labels.ts'
import type { createHud } from './ui/hud.ts'
import type { createMenus } from './ui/menu.ts'
import type { bindPointer } from './input/pointer.ts'
export function startLoop(
  app: Session,
  labels: ReturnType<typeof createLabels>,
  display: ReturnType<typeof createHud>,
  menus: ReturnType<typeof createMenus>,
  mouse: ReturnType<typeof bindPointer>,
  cursor: { draw(): void; flush(): void },
) {
  const { view } = app
  const { livePortrait } = app
  const { kindName, notice } = labels
  const { hud } = display
  const { home, end, recordError } = menus
  const { edgeVector } = mouse
  let last = performance.now(),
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
    if (!o.fps) {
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
    if (view.menu) app.menuTime += delta
    else if (!modal()) {
      if (document.pointerLockElement) cursor.flush()
      // Limit camera travel after a slow frame without dropping simulation time.
      const cameraDelta = Math.min(delta, 1 / 24)
      view.zoom += (app.targetZoom - view.zoom) * (1 - Math.exp(-cameraDelta * 17))
      if (Math.abs(view.zoom - app.targetZoom) < 0.0001) view.zoom = app.targetZoom
      const kx = Number(app.held.has('arrowright')) - Number(app.held.has('arrowleft'))
      const ky = Number(app.held.has('arrowdown')) - Number(app.held.has('arrowup'))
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
      view.yaw += cameraDelta * 1.45 * (Number(app.held.has(']')) - Number(app.held.has('[')))
      app.acc += delta * app.speed
      while (app.acc >= dt) {
        app.acc -= dt
        if (app.cursorLog) {
          try {
            app.cursorLog.apply(app.game)
          } catch (error) {
            home()
            recordError(error)
            break
          }
        }
        if (app.replay && app.game.tick >= app.replay.length) {
          end()
          break
        }
        view.beforeStep(app.game)
        app.game.step()
        if (app.game.result && app.replay && app.game.tick < app.replay.length) {
          home()
          recordError(new Error('Early replay termination'))
          break
        }
        if (app.game.result) {
          end()
          break
        }
        if (app.game.message) {
          const msg = app.game.message
          if (msg === 'underAttack' || msg === 'mineLow' || msg === 'mineCollapsed') {
            sound('alert')
            if (app.game.lastAlert) view.alertAt(app.game.lastAlert)
          }
          notice(
            msg === 'underAttack'
              ? t('我方部队正在遭受攻击！[Space]', 'Our forces are under attack! [Space]')
              : msg === 'mineLow'
                ? t('金矿储量不足！[Space]', 'Gold mine running low! [Space]')
                : msg === 'mineCollapsed'
                  ? t('金矿已枯竭！[Space]', 'Gold mine collapsed! [Space]')
                  : wildSide(app.game.faction) && msg === 'heroDead'
                    ? t('英雄阵亡 · 复活地点 ', 'Revive your hero at ') + kindName('altar')
                    : wildSide(app.game.faction) && ['tier2', 'tier3'].includes(msg)
                      ? kindName('keep', app.game.maxTier) + t(' · 升级完成', ' · Upgrade complete')
                      : msg === 'research'
                        ? app.game.undead
                          ? t('白骨地宫已解锁骨刺弩', 'Spine Throwers unlocked at the Ossuary')
                          : t('研究完成 · 兵营可训练弩炮', 'Siegecraft complete · train Ballistas at Barracks')
                        : msg === 'tier2'
                          ? app.game.undead
                            ? t(
                                '永夜堡建成 · 解锁哀歌教堂和缝骨工坊',
                                'Night Fortress · Chapel and Boneworks unlocked',
                              )
                            : t(
                                '王城已升级为要塞 · 解锁圣地与车间',
                                'Town Hall upgraded to Keep · Sanctum & Workshop unlocked',
                              )
                          : msg === 'tier3'
                            ? app.game.undead
                              ? t(
                                  '冥界帝宫建成 · 解锁龙墓、冥骑士与甲冢虫',
                                  'Death Palace · Tomb, Riders and Beetles unlocked',
                                )
                              : t(
                                  '要塞已升级为城堡 · 解锁狮鹫笼、骑士与坦克',
                                  'Keep upgraded to Castle · Aviary, Knights & Tanks unlocked',
                                )
                            : msg === 'upgradeDone'
                              ? t('科技研究完成！', 'Upgrade complete!')
                              : msg === 'camp'
                                ? t(
                                    '营地已清除 · 获得 120 金币、生命药水与法力药水',
                                    'Camp cleared · +120 gold, HP & Mana potions',
                                  )
                                : msg === 'defend'
                                  ? t('敌方援军抵达', 'Enemy reinforcements have arrived')
                                  : msg === 'raid'
                                    ? app.game.undead
                                      ? t('敌军正向王庭进发！', 'A raiding party approaches!')
                                      : t('敌军正向王城进发！', 'A raiding party approaches!')
                                    : msg === 'heroDead'
                                      ? app.game.undead
                                        ? t(
                                            '英雄已阵亡 · 可在回魂祭坛复活',
                                            'Revive your lord at the Altar of Echoes',
                                          )
                                        : t(
                                            '英雄已阵亡！可在国王祭坛复活',
                                            'Your Hero fell! Revive at Altar of Kings',
                                          )
                                      : t('英雄已降临战场！', 'Your Hero has entered the battlefield!'),
          )
          app.game.message = ''
        }
      }
      if (now - lastHud > 90 || !app.hudKey) {
        hud()
        lastHud = now
      }
    }
    const playing = !view.menu && !modal()
    // Retain the last battlefield frame behind a paused dialog. Invalidate on
    // resize, new matches and display settings so previews update immediately.
    const paused = !view.menu && !playing
    if (paused && pausedGame === app.game && view.quality === o.quality && view.bars === o.bars) {
      requestAnimationFrame(frame)
      return
    }
    pausedGame = paused ? app.game : undefined
    const locked = playing && !!document.pointerLockElement
    const budget = view.frameBudget
    if (view.menu || !o.lockCursor || view.quality !== o.quality) budget.reset()
    view.quality = o.quality
    view.bars = o.bars
    // If the GPU is behind, retain the last complete scene and picking pose.
    // The simulation, cursor and DOM controls keep running on every callback.
    if (!locked || budget.begin(delta, view.renderer.getPixelRatio())) {
      view.render(
        app.game,
        view.menu ? app.menuTime : app.game.time + app.acc,
        playing && app.pointerInside ? app.pointer : undefined,
      )
      if (locked) budget.submitted()
      if (playing) livePortrait.render(now)
      if (o.fps) frames++
    }
    if (playing) {
      if (locked) cursor.draw()
      if (!app.mode) {
        const cursorStyle = view.hover ? 'pointer' : 'default'
        if (view.canvas.style.cursor !== cursorStyle) view.canvas.style.cursor = cursorStyle
      }
      if (view.hover && !app.mode && !app.drag && app.pointer.y > 46 && app.pointer.y < innerHeight - 120) {
        const v = view.hover
        const name =
          v.team === 3 ? t('荒野守卫', 'Wild guard') : kindName(v.kind, v.tier, v.heroClass, v.faction)
        setText(
          $('hover'),
          name +
            (isResource(v)
              ? (v.kind === 'mine' && v.goldLeft !== undefined
                  ? ' · ' + Math.max(0, Math.ceil(v.goldLeft))
                  : '') + t(' · 派遣工人采集', ' · Send a worker')
              : ' · ' + Math.ceil(v.hp) + ' / ' + v.max),
        )
        $('hover').style.left = clamp(app.pointer.x, 110, innerWidth - 110) + 'px'
        $('hover').style.top = app.pointer.y - 44 + 'px'
        if ($('hover').hidden) $('hover').hidden = false
      } else if (!$('hover').hidden) $('hover').hidden = true
    }
    requestAnimationFrame(frame)
  }
  function fit() {
    view.frameBudget.reset()
    pausedGame = undefined
    $('menu').style.setProperty('--scale', String(Math.min(innerHeight / 850, innerWidth / 415, 1.55)))
  }
  window.onresize = fit
  fit()
  home()
  $('loading').hidden = true
  requestAnimationFrame(frame)
}
