// Taoist skills of TMagicManager.DoSpell (M2Server/Magic.pas): Healing (299-312), Poisoning (316-355), the amulet
// group 13-19 (420-484: Soul Fireball, Soul Shield, Bless Armour, Trap Hexagon, Hide, Mass Hide), Spiritual
// Revelation (530-538) and Mass Healing (539-543), with CheckAmulet / UseAmulet (81-144), MagMakeDefenceArea
// (ObjBase.pas:24207-24250), MagMakeHolyCurtain (Magic.pas:1217-1285), MagMakePrivateTransparent (734-770) and
// MagMakeGroupTransparent (1287-1305). Power from SC. Summon Skeleton (17) is in the same amulet group (summon.ts).
import { attackPower } from '@mir2/shared/game/combat';
import { U_ARMRINGL, U_BUJUK } from '@mir2/shared/game/items';
import {
  amuletUses, getPower, getPower13, healPower, isAmuletKind, magicAttackPower, mPow, POISON_DAMAGEARMOR, POISON_DECHEALTH,
  rangePower, SKILL_AMYOUNSUL, SKILL_BIGCLOAK, SKILL_BIGHEALLING, SKILL_CLOAK, SKILL_DEJIWONHO, SKILL_FIRECHARM,
  SKILL_HANGMAJINBUB, SKILL_HEALLING, SKILL_HOLYSHIELD, SKILL_SHOWHP, STATE_DEFENCEUP, STATE_MAGDEFENCEUP, STATE_TRANSPARENT,
} from '@mir2/shared/game/magic';
import { encodeClientItem } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { ET_HOLYCURTAIN, SM_DELITEM, SM_DURACHANGE } from '@mir2/shared/protocol/idents';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import { isProperFriend, isProperTarget } from '../attack';
import type { GameContext } from '../context';
import type { Creature } from '../creature';
import { abilityMessage } from '../death';
import { toClientItem } from '../drops';
import { makeEvent, openHolySeize, type MagicEventGroup } from '../events';
import { onPlayerStruck } from '../pk';
import { Player } from '../player';
import { magCanHitTarget, mapCreatures, sendDelayMagic, type Cast, type SpellHandler } from '../spellCore';
import { defenceUp, greenPoisonPoint, magHealing, makePoison, openHealth, refreshStatus } from '../status';

/** RM_MAGHEALING and the group Hide reach the target 800 ms later; RM_POISON 1000 ms; RM_DOOPENHEALTH 1500 ms. */
export const HEAL_DELAY_MS = 800;
export const POISON_DELAY_MS = 1000;
export const OPEN_HEALTH_DELAY_MS = 1500;
/** Soul Fireball: RM_DELAYMAGIC after 1200 ms. */
export const FIRE_CHARM_DELAY_MS = 1200;
/** MagMakeDefenceArea range for Soul Shield / Bless Armour. */
export const DEFENCE_AREA_RANGE = 3;

/**
 * CheckAmulet: the item in U_ARMRINGL, then in U_BUJUK, with StdMode 25, the right Shape (kind 1: 5; kind 2: <= 2) and
 * Round(Dura / 100) >= count. Returns the slot or -1.
 */
export function checkAmulet(p: Player, count: number, kind: 1 | 2): number {
  for (const slot of [U_ARMRINGL, U_BUJUK]) {
    const u = p.useItems[slot];
    const std = u ? p.stdItem(u.index) : undefined;
    if (u && std && isAmuletKind(std.stdMode, std.shape, kind) && amuletUses(u.dura) >= count) return slot;
  }
  return -1;
}

/**
 * UseAmulet: Dura - count * 100 and SM_DURACHANGE (Recog dura, Param slot, Tag/Series lo/hi of DuraMax); at the end
 * the item goes (SM_DELITEM with the item, the slot empties).
 */
export function useAmulet(p: Player, count: number, slot: number): void {
  const u = p.useItems[slot];
  if (!u) return;
  if (u.dura > count * 100) {
    u.dura -= count * 100;
    p.send(makeMessage(SM_DURACHANGE, { recog: u.dura, param: slot, tag: loWord(u.duraMax), series: hiWord(u.duraMax) }));
    return;
  }
  u.dura = 0;
  const std = p.stdItem(u.index);
  if (std) p.send(makeMessage(SM_DELITEM, { recog: p.id, series: 1 }, encodeClientItem(toClientItem(std, u))));
  p.useItems[slot] = null;
}

/** GetAttackPower(base, spread) with the caster's luck: base + Random(spread + 1). */
function gap(c: Cast, base: number, spread: number): number {
  return attackPower(c.ctx.rng, { lo: base, hi: base + spread }, c.p.luck);
}

/** The Healing power: GetAttackPower(GetPower(MPow) + SC.lo * 2, (SC.hi - SC.lo) * 2 + 1). */
function healingPower(c: Cast): number {
  const { ctx, p, def, m } = c;
  return healPower(ctx.rng, getPower(ctx.rng, def, m.level, mPow(ctx.rng, def)), p.sc, p.luck);
}

/** Healing (2): no target = self; a friend below full HP gets RM_MAGHEALING after 800 ms; then it trains. */
function healing(c: Cast): void {
  const { ctx, p } = c;
  if (!c.target) {
    c.target = p;
    c.x = p.x;
    c.y = p.y;
  }
  const t = c.target;
  if (!isProperFriend(p, t, ctx)) return;
  const power = healingPower(c);
  if (t.hp < t.maxHp) {
    ctx.later(c.now + HEAL_DELAY_MS, () => magHealing(t, power));
    c.train = true;
  }
}

/** MagBigHealing (Mass Healing 29): every friend within 1 cell of the aimed cell below full HP. */
function massHealing(c: Cast): void {
  const { ctx, p } = c;
  const power = healingPower(c);
  for (const o of mapCreatures(p.envir, c.x, c.y, 1)) {
    if (!isProperFriend(p, o, ctx) || o.hp >= o.maxHp) continue;
    ctx.later(c.now + HEAL_DELAY_MS, () => magHealing(o, power));
    c.train = true;
  }
}

/**
 * RM_POISON on the victim (ObjBase.pas:4599-4617): it turns on the caster (SetTargetCreat, SetLastHiter) when the
 * caster is a proper target for it, then MakePosion.
 */
function poisonArrives(ctx: GameContext, victim: Creature, caster: Creature, slot: number, seconds: number, point: number, now: number): void {
  if (victim.ghost || victim.death) return;
  if (isProperTarget(victim, caster, now, ctx)) {
    victim.setTarget(caster, now);
    victim.setLastHiter(caster, now);
  }
  if (victim instanceof Player) onPlayerStruck(ctx, victim, caster, now);
  makePoison(ctx, victim, slot, seconds, point, now);
}

/**
 * Poisoning (6): fails (MP spent) without poison powder; one powder unit goes; the poison lands when
 * Random(antiPoison + 7) <= 6: grey powder (Shape 1) green poison GetPower13(40) + GetRPow(SC) * 2 s, yellow powder
 * (Shape 2) red poison GetPower13(30) + GetRPow(SC) * 2 s; the point is Round(level / 3 * (power / 10)).
 */
function poisoning(c: Cast): void {
  const { ctx, p, def, m } = c;
  c.fail = true;
  const t = c.target;
  if (!t || !isProperTarget(p, t, c.now, ctx)) return;
  const slot = checkAmulet(p, 1, 2);
  if (slot < 0) return;
  const std = p.stdItem(p.useItems[slot]!.index);
  if (!std) return;
  useAmulet(p, 1, slot);
  if (ctx.rng.random(t.antiPoison + 7) <= 6) {
    const green = std.shape === 1;
    const power = getPower13(ctx.rng, def, m.level, green ? 40 : 30) + rangePower(ctx.rng, p.sc) * 2;
    const point = greenPoisonPoint(m.level, power);
    ctx.later(c.now + POISON_DELAY_MS, (now) => poisonArrives(ctx, t, p, green ? POISON_DECHEALTH : POISON_DAMAGEARMOR, power, point, now));
    c.train = true;
  }
  p.setTarget(t, c.now);
  c.fail = false;
}

/** The amulet group (13-19): fails without an amulet; one amulet goes; then the skill. */
export function withAmulet(inner: SpellHandler): SpellHandler {
  return (c: Cast): void => {
    c.fail = true;
    const slot = checkAmulet(c.p, 1, 1);
    if (slot < 0) return;
    useAmulet(c.p, 1, slot);
    inner(c);
    c.fail = false;
  };
}

/** Soul Fireball (13): like Fireball with SC and a 1200 ms delay; only a blocked path drops the target. */
function fireCharm(c: Cast): void {
  const { ctx, p, def, m } = c;
  const t = c.target;
  if (!magCanHitTarget(p.envir, p.x, p.y, t)) {
    c.target = null;
    return;
  }
  if (!t || !isProperTarget(p, t, c.now, ctx) || !(ctx.rng.random(10) >= t.antiMagic)) return;
  if (Math.abs(t.x - c.x) > 1 || Math.abs(t.y - c.y) > 1) return;
  const power = magicAttackPower(ctx.rng, getPower(ctx.rng, def, m.level, mPow(ctx.rng, def)), p.sc, p.luck);
  sendDelayMagic(c, power, t, FIRE_CHARM_DELAY_MS);
  if (!t.isPlayer) c.train = true;
}

/**
 * Soul Shield (14, state 1 = MagDefenceUp) / Bless Armour (15, state 0 = DefenceUp): GetAttackPower(GetPower13(60) +
 * SC.lo * 10, SC.hi - SC.lo + 1) seconds for every friend within 3 cells of the aimed cell. Players get SM_ABILITY.
 */
function defenceArea(slot: number): SpellHandler {
  return (c: Cast): void => {
    const { ctx, p, def, m } = c;
    const seconds = gap(c, getPower13(ctx.rng, def, m.level, 60) + p.sc.lo * 10, p.sc.hi - p.sc.lo + 1);
    let n = 0;
    for (const o of p.envir.objectsInRange(c.x, c.y, DEFENCE_AREA_RANGE)) {
      if (o.ghost || !isProperFriend(p, o, ctx)) continue;
      defenceUp(ctx, o, slot, seconds, c.now);
      if (o instanceof Player) o.send(abilityMessage(o));
      n++;
    }
    if (n > 0) c.train = true;
  };
}

/** The 8 Trap Hexagon curtain cells around the aimed cell (MagMakeHolyCurtain). */
export const HOLY_CURTAIN_CELLS: readonly (readonly [number, number])[] = [
  [-1, -2], [1, -2], [-2, -1], [2, -1], [-2, 1], [2, 1], [-1, 2], [1, 2],
];

/**
 * MagMakeHolyCurtain (Trap Hexagon 16): on a walkable cell, every monster without a master within 1 cell is held for
 * GetPower13(40) + GetRPow(SC) * 3 seconds when Random(4) + caster level - 1 > its level. A creature that does not
 * qualify resets the count to 0 (sic, Magic.pas:1240). With a count > 0 the 8 curtain events open and it trains.
 */
function holyCurtain(c: Cast): void {
  const { ctx, p, def, m } = c;
  const seconds = getPower13(ctx.rng, def, m.level, 40) + rangePower(ctx.rng, p.sc) * 3;
  if (!p.envir.canWalk(c.x, c.y, true)) return;
  let n = 0;
  const held: Creature[] = [];
  for (const o of mapCreatures(p.envir, c.x, c.y, 1)) {
    if (!o.isPlayer && ctx.rng.random(4) + (p.level - 1) > o.level && o.master === null) {
      openHolySeize(o, seconds * 1000, c.now);
      held.push(o);
      n++;
    } else {
      n = 0;
    }
  }
  if (n <= 0 || held.length === 0) return;
  const g: MagicEventGroup = { creatures: held, startTick: c.now, durationMs: seconds * 1000, events: [] };
  for (const [dx, dy] of HOLY_CURTAIN_CELLS) {
    const e = makeEvent(ctx.nextEventId(), p.envir, c.x + dx, c.y + dy, ET_HOLYCURTAIN, seconds * 1000, c.now);
    g.events.push(e);
    ctx.addEvent(e);
  }
  ctx.addMagicEvent(g);
  c.train = true;
}

/**
 * MagMakePrivateTransparent (Hide 18, also RM_TRANSPARENT of Mass Hide): refused while hidden; monsters within 9 cells
 * that target the caster lose it when farther than 1 cell or on Random(2) = 0; the hide slot gets the time.
 * mir2-web restarts the slot's 1-second tick (Delphi keeps an old tick, so a stale tick would burn the time at once).
 */
export function makeTransparent(ctx: GameContext, c: Creature, seconds: number, now: number): boolean {
  if (c.statusTimes[STATE_TRANSPARENT] > 0) return false;
  for (const o of mapCreatures(c.envir, c.x, c.y, 9)) {
    if (o.isPlayer || o.target !== c) continue;
    if (Math.abs(o.x - c.x) > 1 || Math.abs(o.y - c.y) > 1 || ctx.rng.random(2) === 0) o.target = null;
  }
  c.statusTimes[STATE_TRANSPARENT] = seconds;
  c.statusTicks[STATE_TRANSPARENT] = now;
  refreshStatus(ctx, c);
  c.hideMode = true;
  c.transparent = true;
  return true;
}

function hide(c: Cast): void {
  const { ctx, p, def, m } = c;
  const seconds = getPower13(ctx.rng, def, m.level, 30) + rangePower(ctx.rng, p.sc) * 3;
  if (makeTransparent(ctx, p, seconds, c.now)) c.train = true;
}

/** MagMakeGroupTransparent (Mass Hide 19): friends within 1 cell of the aimed cell that are not hidden, 800 ms later. */
function massHide(c: Cast): void {
  const { ctx, p, def, m } = c;
  const seconds = getPower13(ctx.rng, def, m.level, 30) + rangePower(ctx.rng, p.sc) * 3;
  for (const o of mapCreatures(p.envir, c.x, c.y, 1)) {
    if (!isProperFriend(p, o, ctx) || o.statusTimes[STATE_TRANSPARENT] !== 0) continue;
    ctx.later(c.now + HEAL_DELAY_MS, (now) => makeTransparent(ctx, o, seconds, now));
    c.train = true;
  }
}

/**
 * Spiritual Revelation (28): a target whose HP is not shown yet; Random(6) <= level + 3; the bar shows for
 * GetPower13(GetRPow(SC) * 2 + 30) seconds from RM_DOOPENHEALTH 1500 ms later.
 */
function showHp(c: Cast): void {
  const { ctx, p, def, m } = c;
  const t = c.target;
  if (!t || t.showHp) return;
  if (!(ctx.rng.random(6) <= m.level + 3)) return;
  t.showHpTick = c.now;
  t.showHpMs = getPower13(ctx.rng, def, m.level, rangePower(ctx.rng, p.sc) * 2 + 30) * 1000;
  ctx.later(c.now + OPEN_HEALTH_DELAY_MS, () => {
    if (!t.ghost) openHealth(ctx, t);
  });
  c.train = true;
}

export const TAOIST_SPELLS: readonly (readonly [number, SpellHandler])[] = [
  [SKILL_HEALLING, healing],
  [SKILL_AMYOUNSUL, poisoning],
  [SKILL_FIRECHARM, withAmulet(fireCharm)],
  [SKILL_HANGMAJINBUB, withAmulet(defenceArea(STATE_MAGDEFENCEUP))],
  [SKILL_DEJIWONHO, withAmulet(defenceArea(STATE_DEFENCEUP))],
  [SKILL_HOLYSHIELD, withAmulet(holyCurtain)],
  [SKILL_CLOAK, withAmulet(hide)],
  [SKILL_BIGCLOAK, withAmulet(massHide)],
  [SKILL_SHOWHP, showHp],
  [SKILL_BIGHEALLING, massHealing],
];
