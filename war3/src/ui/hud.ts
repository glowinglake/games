import { wildSide, resource, reserveCap, techLabel } from '../factions/wild/rosters.ts'
import { wildInfo } from './wild.ts'
import { skillsFor } from '../factions/abilities.ts'
import { subgroup } from './selection.ts'
import { createControlGroups } from './controlGroups.ts'
import { soulCap, tombInfo, tombTech } from '../factions/undead/index.ts'
import { HERO_DEFS, UPGRADE_DEFS, stats, unitMeta, cost } from '../game.ts'

import { staticPortrait } from '../scene/portraitArt.ts'
import { $, options as o, t, sound } from '../preferences.ts'
import { type Session } from '../session.ts'
import { setText } from './common.ts'
import type { createLabels } from './labels.ts'
import type { createOrders } from '../input/targeting.ts'
import { isAutoCastAbility, isAutoCastOn, type createCard } from './commandCard.ts'
import type { createInventory } from './inventory.ts'
export function createHud(
  app: Session,
  labels: ReturnType<typeof createLabels>,
  orders: ReturnType<typeof createOrders>,
  card: ReturnType<typeof createCard>,
  inventory: ReturnType<typeof createInventory>,
) {
  const { view } = app
  const { livePortrait } = app
  const { kindName, fmt, portrait } = labels
  const { resetMode, issue, selected, select, rallyToHero } = orders
  const { commands } = card
  const { renderInventory } = inventory
  const groups = createControlGroups(app, labels, select)
  function hud() {
    view.selection = view.selection.filter((id) => app.game.find(id))
    groups.render()
    const u = selected(),
      n = view.selection.length
    const side = app.game.faction
    if (wildSide(side))
      setText($('souls'), t(...resource[side]) + ' ' + app.game.reserve[0] + ' / ' + reserveCap)
    if (app.game.undead) setText($('souls'), '✦ ' + app.game.souls[0] + ' / ' + soulCap)
    setText($('gold'), String(app.game.gold))
    setText($('wood'), String(app.game.wood))
    setText($('food'), app.game.supply + ' / ' + app.game.capacity)
    $('supply-wrap').classList.toggle('warn', app.game.supply >= app.game.capacity)
    const upk = app.game.upkeep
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

    const day = app.game.daylight
    setText($('clock'), fmt(app.game.time))
    $('dial').classList.toggle('night', day <= 0.45)

    // Hero Portrait Rail: ONLY visible after Hero is summoned or queued at Altar
    const h = app.game.hero
    const allHeroes = app.game.heroes
    const heroQueued = app.game.units.find(
      (v) => v.team === 0 && v.kind === 'altar' && v.queue.some((entry) => entry.kind === 'hero'),
    )
    const primary = h?.heroClass ?? heroQueued?.queue[0]?.heroClass
    if (primary) staticPortrait($('hero-art'), primary)
    $('hero-rail').hidden = !app.game.heroSummoned && !heroQueued
    setText($('hero-lvl'), String(h ? h.level : app.game.level))
    $('hero-pts').hidden = !h || !h.points
    $('hero-revive').hidden = !!h
    if (!h) setText($('hero-revive'), app.game.revive > 0 ? Math.ceil(app.game.revive) + 's' : '✝')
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
            const live = app.game.find(eh.id)
            if (app.mode === 'rally' && rallyToHero(live)) return
            sound('click')
            if (live) {
              select([live.id])
              view.panTo(live)
            }
          }
          btn.oncontextmenu = (e) => {
            e.preventDefault()
            rallyToHero(app.game.find(eh.id))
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
    const idleCount = app.game.units.filter(
      (w) => w.team === 0 && w.kind === 'worker' && w.order === 'idle',
    ).length
    $('idle-btn').hidden = idleCount === 0
    setText($('idle-count'), String(idleCount))

    const activeItems = u && u.kind === 'hero' ? u.items : app.game.items
    const itemsSig = activeItems.map((s) => (s ? s.id + s.charges : '_')).join(',')
    const upSig = Object.values(app.game.upgrades).join(',')
    const key = [
      u?.id,
      u?.kind,
      u?.tier,
      u?.heroClass,
      u?.upgradingTo,
      u?.researching,
      u?.defending,
      u?.autoCast?.heal,
      u?.autoCast?.slow,
      u?.autoCast?.inner_fire,
      app.game.undead ? app.game.souls[0] : 0,
      app.game.maxTier,
      app.game.hasFinished('workshop'),
      app.game.hasFinished('mill'),
      app.game.hasFinished('blacksmith'),
      app.cardMenu,
      Math.sign(app.game.research),
      upSig,
      u?.points ?? app.game.points,
      u?.level ?? app.game.level,
      itemsSig,
      n,
      u?.queue.map((q) => q.heroClass ?? q.kind).join(','),
      !!u?.progress,
      app.game.heroDead,
      allHeroes.length,
      view.selection.join(','),
      o.english,
      o.gridKeys,
      app.speed,
    ].join(':')
    if (key !== app.hudKey) {
      app.hudKey = key
      commands(u)
      renderInventory(u, app, labels)
      const panel = $('selected')
      if (!u && app.mode) resetMode()
      if (!u) {
        panel.innerHTML = t('左键点选或框选部队', 'Click or drag to select units')
      } else if (n > 1) {
        // Authentic WC3 2x6 (12-unit) Selection Grid
        panel.innerHTML = '<div class="info"><div class="sel-grid"></div></div>'
        const sg = panel.querySelector('.sel-grid')!
        for (const id of view.selection) {
          const unit = app.game.find(id)
          if (!unit) continue
          const card = document.createElement('button')
          card.className = 'sel-card' + (subgroup(u) === subgroup(unit) ? ' active-sub' : '')
          const ico = document.createElement('div')
          ico.className = 'sel-ico'
          if (unit.heroClass) staticPortrait(ico, unit.heroClass)
          else portrait(ico, unit.kind)
          const hp = document.createElement('div')
          hp.className = 'sel-hp'
          const fill = document.createElement('div')
          hp.append(fill)
          card.append(ico, hp)
          card.title =
            kindName(unit.kind, unit.tier, unit.heroClass) + ' (' + Math.ceil(unit.hp) + '/' + unit.max + ')'
          card.onclick = (ev) => {
            sound('click')
            if (ev.ctrlKey || ev.altKey)
              select(view.selection.filter((id) => {
                const other = app.game.find(id)
                return other && (subgroup(other) === subgroup(unit)) !== ev.shiftKey
              }))
            else if (ev.shiftKey) select(view.selection.filter((x) => x !== unit.id))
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
        if (u.mobile) livePortrait.attach(art, u, app.game.history.champion)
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
          const first = u.queue[0]?.kind
          const firstHero = u.queue[0]?.heroClass
          if (firstHero) staticPortrait(curBtn, firstHero)
          else portrait(curBtn, first)
          curBtn.title = t('点击取消', 'Click to cancel')
          curBtn.onclick = () => {
            sound('click')
            issue({ type: 'cancel', id: u.id, index: 0 })
          }
          const row = info.querySelector('.q-row')!
          for (let qi = 1; qi < 7; qi++) {
            const qk = u.queue[qi]?.kind
            const qh = u.queue[qi]?.heroClass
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
          const baseAtk = app.game.power(u)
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
            app.game.armorOf(u) +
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
        if (isHero && !o.gridKeys && !u.heroClass) app.bindings.r = () => issue({ type: 'potion' })
      }
    }

    // Health can change without a structural selection change.
    if (n > 1) {
      const cards = $('selected').querySelectorAll<HTMLElement>('.sel-card')
      cards.forEach((card, index) => {
        const unit = app.game.find(view.selection[index])
        const bar = card.querySelector<HTMLElement>('.sel-hp > div')
        if (!unit || !bar) return
        const fraction = unit.hp / unit.max
        bar.style.width = Math.min(100, fraction * 100) + '%'
        bar.className = fraction < 0.35 ? 'low' : fraction < 0.7 ? 'mid' : ''
        card.title =
          kindName(unit.kind, unit.tier, unit.heroClass) + ' (' + Math.ceil(unit.hp) + '/' + unit.max + ')'
      })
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
          wildSide(side)
            ? t('建造中 · 可增派工人加速', 'Building · Add workers to speed up')
            : u.undead
              ? u.manifesting
                ? t('仪式进行中 · 工人已释放', 'Ritual active · Worker released')
                : t('等待守墓人', 'Awaiting Gravetender')
              : t('建造中 · 可增派农民加速', 'Constructing · Add Peasants to power-build'),
        )
      } else if (u.upgradingTo && pbar && ptxt) {
        const total =
          u.upgradingTo === 'keep2'
            ? 22
            : u.upgradingTo === 'keep3'
              ? 25
              : u.upgradingTo === 'cannon_tower'
                ? 10
                : 7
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
            (wildSide(side)
              ? t(...techLabel(side, u.researching))
              : app.game.undead
                ? t(...tombTech[u.researching])
                : t(def.zh, def.en)) +
            ' · ' +
            Math.ceil(u.researchLeft) +
            's',
        )
      } else if (u.queue.length > 0 && pbar && ptxt) {
        const qk = u.queue[0]?.kind
        const qh = u.queue[0]?.heroClass
        const needed = app.game.buildTime(qk, qh ? !!app.game.heroRecords.get(qh)?.dead : app.game.heroDead)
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
                  (app.game.haste > 0 ? '⚡ ' + Math.ceil(app.game.haste) + 's' : '')
              : wildSide(side) && wildInfo(side, u.kind)
                ? wildInfo(side, u.kind)
                : app.game.undead && tombInfo[u.kind]
                  ? t(...tombInfo[u.kind]!)
                  : u.kind === 'keep' && app.game.research !== 0
                    ? app.game.research > 0
                      ? t('攻城术研究中 ', 'Siegecraft ') + Math.ceil(app.game.research) + 's'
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
                                  : t('射程 ', 'Range ') + app.game.reach(u),
          )
        }
      }
    }
    if (u && !app.replay && !u.progress && app.cardMenu === 'main') {
      for (const [ability, spec] of skillsFor(u)) {
        const { slot, cd: maxCd, mana, souls, index, research } = spec
        if (!maxCd && !mana && !souls) continue
        const b = document.querySelector<HTMLButtonElement>('#commands [data-slot="' + slot + '"]')
        if (!b) continue
        const cd = maxCd ? u.skillCds[index] : 0
        b.classList.toggle(
          'waiting',
          cd > 0 ||
            app.game.reserve[0] < spec.reserve ||
            app.game.souls[0] < souls ||
            (!!research && app.game.upgrades[research[0]] < research[1]),
        )
        b.classList.toggle('nomana', u.mana < mana && cd <= 0)
        if (isAutoCastAbility(ability)) b.classList.toggle('autocast', isAutoCastOn(u, ability))
        b.style.setProperty('--cd', cd > 0 ? Math.min(100, (cd / maxCd) * 100) + '%' : '0%')
        setText(b.querySelector('strong'), cd > 0 ? String(Math.ceil(cd)) : '')
      }
    }
    if (u?.mobile && u.kind === 'hero' && app.cardMenu === 'main') {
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
          if (b && view.selection.includes(app.game.hero?.id ?? -1)) {
            const cd = app.game.cds[s]
            const noMana = app.game.mana < cost[s] && cd <= 0
            b.classList.toggle('waiting', cd > 0)
            b.classList.toggle('nomana', noMana)
            b.style.setProperty('--cd', cd > 0 ? Math.min(100, (cd / maxCd[s]) * 100) + '%' : '0%')
            setText(b.querySelector('strong'), cd > 0 ? String(Math.ceil(cd)) : '')
          }
        }
      }
    }

    if (app.tutorial === 5 && app.game.time > app.tutorialEnd) app.tutorial = 0
    const steps = wildSide(side)
      ? [
          '',
          t('① F8 选择工人，右键金矿或林场', '① F8 selects a worker. Right-click a mine or grove.'),
          '② B → A · ' + kindName('altar'),
          '③ B → B · ' + kindName('barracks'),
          t('④ 在祭坛免费召唤第一位英雄', '④ Select your altar and summon a free hero.'),
          '⑤ ' + wildInfo(side, 'keep'),
        ]
      : app.game.undead
        ? [
            '',
            t('① F8 选守墓人，右键金矿驻守采金', '① F8 selects a Gravetender. Right-click a mine.'),
            t(
              '② 按 B → A 建回魂祭坛，仪式启动后可离开',
              '② B → A builds an Altar. Leave once the rite starts.',
            ),
            t('③ 按 B → B 建白骨地宫', '③ B → B builds an Ossuary.'),
            t(
              '④ 选中祭坛，点击第一位英雄免费召唤',
              '④ At the Altar click the first hero to summon for free.',
            ),
            t(
              '⑤ 附近地面部队死亡留下灵魂。主城按 V 唤起游魂',
              '⑤ Nearby deaths give souls. Press V at your Court to raise Shades.',
            ),
          ]
        : [
            '',
            t(
              '① 按 F8 选中农民，右键金矿或林场采集',
              '① Press F8 for a Peasant, right-click Gold Mine or Grove',
            ),
            t('② 选中农民按 B → A 建造国王祭坛', '② Select a Peasant, press B → A to build Altar of Kings'),
            t('③ 选中农民按 B → B 建造兵营', '③ Select a Peasant, press B → B to build Barracks'),
            t('④ 祭坛建成后按 H 免费召唤英雄', '④ Select Altar and press H to summon your Hero free'),
            t(
              '利用小地图进攻橙色营地获取经验与药水！',
              'Attack-move (A) to an orange camp for XP & potions!',
            ),
          ]
    setText(
      $('hint'),
      app.replay
        ? t('录像 · X 切换速度 ', 'Replay · X for speed ') + app.speed + '×'
        : app.mode
          ? t('左键确定 · 右键取消', 'Left-click to confirm · Right-click to cancel')
          : app.tutorial
            ? steps[app.tutorial]
            : '',
    )
  }

  return { hud, group: groups.group }
}
