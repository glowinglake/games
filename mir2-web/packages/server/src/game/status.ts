// Status slots on players and monsters (M2Server/ObjBase.pas): MakePosion (22731-22757), DefenceUp / MagDefenceUp
// (24255-24329), MagBubbleDefenceUp (24331-24348), DamageBubbleDefence (23838-23846), the 1-second status countdown and
// the green poison tick of TBaseObject.Run (4155-4290), GetMagStruckDamage (22441-22456), RM_MAGSTRUCK (4500-4527) and
// RM_MAGHEALING (4528-4541), StatusChanged (20139-20142) -> SM_CHARSTATUSCHANGED.
import {
  AMYOUNSUL_POINT, bubbleDamage, charStatusOf, hpRecoverAmount, manaRecoverAmount, POISON_DECHEALTH, POISON_TICK_MS, SKILL_MANA_RECOVER,
  STATE_BUBBLEDEFENCEUP, STATE_DEFENCEUP, STATE_MAGDEFENCEUP, STATE_OPENHEATH, STATE_TRANSPARENT, STATUS_SLOTS,
  trainPoints,
} from '@mir2/shared/game/magic';
import { encodeStruck } from '@mir2/shared/protocol/bodies';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { SM_CHARSTATUSCHANGED, SM_CLOSEHEALTH, SM_OPENHEALTH, SM_STRUCK, SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { bankersRound, hiWord, loWord } from '@mir2/shared/util/delphi';
import type { Rng } from '@mir2/shared/util/rng';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { healthSpellChanged } from './life';
import { Player } from './player';
import { LVEXP_SPELL_DELAY_MS, trainMagic } from './skills';

/** GeeM2 / M2Share.pas texts. */
export const MSG_POISONED = (sec: number, point: number): string => `你中毒了[时间:${sec}秒，点数:${point}点].`;
export const MSG_DEFENCE_UP = (sec: number): string => `防御力增加${sec}秒`;
export const MSG_MAG_DEFENCE_UP = (sec: number): string => `魔法防御力增加${sec}秒`;
export const MSG_DEFENCE_NORMAL = '防御力恢复正常';
export const MSG_MAG_DEFENCE_NORMAL = '魔法防御力恢复正常';
/** RM_MAGHEALING (ObjBase.pas:4528-4541): the Healing pool stops at 300. */
export const MAX_INC_HEALING = 300;
/** RM_MAGSTRUCK on a monster below level 50 delays its next walk by 800 + Random(1000) ms (ObjBase.pas:4503-4507). */
export const MAG_STRUCK_WALK_DELAY_MS = 800;

/** SysMsg to a player (green hints use the same SM_SYSMESSAGE in mir2-web). */
function sysMsg(c: Creature, text: string): void {
  if (c instanceof Player) c.send(makeMessage(SM_SYSMESSAGE, { recog: c.id }, encodeString(text)));
}

/**
 * SM_CHARSTATUSCHANGED (RM_CHARSTATUSCHANGED, ObjBase.pas:5966-5973): Recog id, Param/Tag lo/hi of m_nCharStatus,
 * Series = m_nHitSpeed (16-bit two's complement).
 */
export function charStatusMessage(c: Creature): GameMessage {
  return makeMessage(SM_CHARSTATUSCHANGED, { recog: c.id, param: loWord(c.charStatus), tag: hiWord(c.charStatus), series: c.hitSpeed & 0xffff });
}

/** m_nCharStatus := GetCharStatus; StatusChanged (SendRefMsg to everyone in view, the object too) when it changed. */
export function refreshStatus(ctx: GameContext, c: Creature): void {
  const s = charStatusOf(c.statusTimes, c.charStatusEx);
  if (s === c.charStatus) return;
  c.charStatus = s;
  ctx.sendRef(c, charStatusMessage(c), true);
}

/**
 * MakePosion (ObjBase.pas:22731-22757): a running slot only grows (a longer time replaces a shorter one) and the
 * countdown restarts now. Delphi unconditionally assigns `m_btGreenPoisoningPoint := nPoint` (Magic.pas:372 passes a
 * GetPower13(30) point for red poison, while paralyse passes 0); here only green poison (`POISON_DECHEALTH`, slot 0)
 * updates `greenPoisonPoint`, so red or stone poison with `point = 0` never zeroes an active green poison. A player
 * gets the "you are poisoned" text.
 */
export function makePoison(ctx: GameContext, c: Creature, slot: number, seconds: number, point: number, now: number): boolean {
  if (slot < 0 || slot >= STATUS_SLOTS) return false;
  if (c.statusTimes[slot] <= 0 || c.statusTimes[slot] < seconds) c.statusTimes[slot] = seconds;
  c.statusTicks[slot] = now;
  if (slot === POISON_DECHEALTH) c.greenPoisonPoint = point;
  refreshStatus(ctx, c);
  sysMsg(c, MSG_POISONED(seconds, point));
  return true;
}

/**
 * DefenceUp (slot 9, Bless Armour) / MagDefenceUp (slot 10, Soul Shield): the longer time wins, the countdown restarts,
 * a green text with the seconds, RecalcAbilitys and SM_ABILITY (the caller sends the ability messages). No status bit
 * reaches the client in Delphi because RecalcAbilitys does not call StatusChanged here; we send it (harmless).
 */
export function defenceUp(ctx: GameContext, c: Creature, slot: number, seconds: number, now: number): boolean {
  let changed = false;
  if (c.statusTimes[slot] <= 0 || c.statusTimes[slot] < seconds) {
    c.statusTimes[slot] = seconds;
    changed = true;
  }
  c.statusTicks[slot] = now;
  sysMsg(c, slot === STATE_DEFENCEUP ? MSG_DEFENCE_UP(seconds) : MSG_MAG_DEFENCE_UP(seconds));
  c.recalcAbility();
  refreshStatus(ctx, c);
  return changed;
}

/** MagBubbleDefenceUp: refused while the shield runs; sets the slot, the level and the shield flag. */
export function bubbleDefenceUp(ctx: GameContext, c: Creature, level: number, seconds: number, now: number): boolean {
  if (c.statusTimes[STATE_BUBBLEDEFENCEUP] !== 0) return false;
  c.statusTimes[STATE_BUBBLEDEFENCEUP] = seconds;
  c.statusTicks[STATE_BUBBLEDEFENCEUP] = now;
  c.bubble = true;
  c.bubbleLevel = level;
  refreshStatus(ctx, c);
  return true;
}

/** DamageBubbleDefence: every shielded hit takes 3 s off the shield (not below 1); not while the shield is locked. */
export function damageBubble(c: Creature): void {
  if (c.bubbleLock) return;
  const t = c.statusTimes[STATE_BUBBLEDEFENCEUP];
  if (t > 0) c.statusTimes[STATE_BUBBLEDEFENCEUP] = t > 3 ? t - 3 : 1;
}

/** The Magic Shield part of GetHitStruckDamage / GetMagStruckDamage: 16 / 13 / 10 / 7 % (levels 0..3) of a damage > 0. */
export function shieldDamage(c: Creature, damage: number): number {
  if (damage <= 0 || !c.bubble) return damage;
  const d = bubbleDamage(damage, c.bubbleLevel);
  damageBubble(c);
  return d;
}

/**
 * GetMagStruckDamage: damage - (MAC.lo + Random(MAC.hi - MAC.lo + 1)), not below 0; then the Magic Shield. (The undead
 * add-on reads the victim's own m_AddAbil.btUndead, which is 0 for monsters: left out.)
 */
export function magStruckDamage(rng: Rng, c: Creature, power: number): number {
  const spread = c.mac.hi - c.mac.lo + 1;
  const mac = c.mac.lo + (spread > 0 ? rng.random(spread) : 0);
  return shieldDamage(c, Math.max(0, power - mac));
}

/**
 * Not Delphi: 魔法恢复 (SKILL_MANA_RECOVER) regenerates MP (MANA_RECOVER_PCT) and a little HP (HP_RECOVER_PCT) from the
 * spell HP damage dealt (levels 0..3), and trains on monster hits. Returns the MP gained.
 */
export function manaRecover(ctx: GameContext, p: Player, target: Creature, hpTaken: number, now: number): number {
  if (hpTaken <= 0 || p.death || p.ghost) return 0;
  const m = p.getMagic(SKILL_MANA_RECOVER);
  if (!m) return 0;
  const gain = manaRecoverAmount(hpTaken, m.level);
  const heal = hpRecoverAmount(hpTaken, m.level);
  if (gain <= 0 && heal <= 0) return 0;
  const mpBefore = p.mp;
  const hpBefore = p.hp;
  p.mp = Math.min(p.maxMp, p.mp + gain);
  p.hp = Math.min(p.maxHp, p.hp + heal);
  if (p.mp !== mpBefore || p.hp !== hpBefore) healthSpellChanged(p);
  if (!target.isPlayer) trainMagic(ctx, p, m, trainPoints(ctx.rng), LVEXP_SPELL_DELAY_MS, now);
  return gain;
}

/**
 * RM_MAGSTRUCK / RM_MAGSTRUCK_MINE on `target` from `attacker`: a monster below level 50 walks later (RM_MAGSTRUCK
 * only), the MAC roll, StruckDamage, HealthSpellChanged, SM_STRUCK (magic flag, RM_STRUCK_MAG) to everyone in view and
 * the victim's own struck handling (players: SetLastHiter; monsters: RM_STRUCK -> target the attacker).
 */
export function magStruck(ctx: GameContext, target: Creature, attacker: Creature, power: number, now: number, mine = false): number {
  if (target.death || target.ghost) return 0;
  if (!mine && !target.isPlayer && target.level < 50) {
    const m = target as Creature & { walkTick?: number };
    if (m.walkTick !== undefined) m.walkTick += MAG_STRUCK_WALK_DELAY_MS + ctx.rng.random(1000);
  }
  const damage = magStruckDamage(ctx.rng, target, power);
  if (damage <= 0) return 0;
  const before = target.hp;
  target.struckDamage(damage);
  if (attacker instanceof Player) manaRecover(ctx, attacker, target, before - target.hp, now);
  healthSpellChanged(target);
  const body = encodeStruck({ feature: target.feature(), status: target.charStatus, attackerId: attacker.id, magic: true });
  ctx.sendRef(target, makeMessage(SM_STRUCK, { recog: target.id, param: target.hp, tag: target.maxHp, series: damage }, body), true);
  target.onStruck(ctx, attacker, now);
  return damage;
}

/** RM_MAGHEALING: the Healing pool grows by power (stops at 300), the step size restarts at 5. */
export function magHealing(c: Creature, power: number): void {
  if (c.death || c.ghost) return;
  if (c.incHealing + power < MAX_INC_HEALING) {
    c.incHealing += power;
    c.perHealing = 5;
  } else {
    c.incHealing = MAX_INC_HEALING;
  }
}

/**
 * TBaseObject.Run status part: every slot in 1..59999 s loses one second per 1000 ms. At 0: Hide ends, Bless Armour /
 * Soul Shield end with a green text and RecalcAbilitys (+ SM_ABILITY by the caller through `onRecalc`), the Magic
 * Shield flag goes. Any end refreshes the status. Every 2500 ms green poison costs point + 1 HP (no regeneration for a
 * while: m_nHealthTick = m_nSpellTick = 0).
 */
export function statusRun(ctx: GameContext, c: Creature, now: number, onRecalc?: (c: Creature) => void): void {
  let changed = false;
  let recalc = false;
  for (let i = 0; i < STATUS_SLOTS; i++) {
    const t = c.statusTimes[i];
    if (t <= 0 || t >= 60000 || now - c.statusTicks[i] <= 1000) continue;
    // Not Delphi (CM_SHIELD_LOCK): a locked Magic Shield stays at its time until the lock goes.
    if (i === STATE_BUBBLEDEFENCEUP && c.bubbleLock) {
      c.statusTicks[i] = now;
      continue;
    }
    c.statusTimes[i] = t - 1;
    c.statusTicks[i] += 1000;
    if (c.statusTimes[i] !== 0) continue;
    changed = true;
    if (i === STATE_TRANSPARENT) c.hideMode = false;
    if (i === STATE_DEFENCEUP) {
      recalc = true;
      sysMsg(c, MSG_DEFENCE_NORMAL);
    }
    if (i === STATE_MAGDEFENCEUP) {
      recalc = true;
      sysMsg(c, MSG_MAG_DEFENCE_NORMAL);
    }
    if (i === STATE_BUBBLEDEFENCEUP) c.bubble = false;
  }
  if (changed) refreshStatus(ctx, c);
  if (recalc) {
    c.recalcAbility();
    onRecalc?.(c);
  }
  // ObjBase.pas:4029-4032: Spiritual Revelation ends after its time.
  if (c.showHp && now - c.showHpTick > c.showHpMs) closeHealth(ctx, c);
  if (now - c.poisonTick > POISON_TICK_MS) {
    c.poisonTick = now;
    if (c.statusTimes[POISON_DECHEALTH] > 0 && !c.death) {
      c.damageHealth(c.greenPoisonPoint + 1);
      c.healthTick = 0;
      c.spellTick = 0;
      healthSpellChanged(c);
    }
  }
}

/** MakeOpenHealth (ObjBase.pas:3606-3612): STATE_OPENHEATH on, SM_OPENHEALTH (Recog id, Param HP, Tag MaxHP) to all in view. */
export function openHealth(ctx: GameContext, c: Creature): void {
  if (c.death || c.ghost) return;
  c.showHp = true;
  c.charStatusEx |= STATE_OPENHEATH;
  refreshStatus(ctx, c);
  ctx.sendRef(c, makeMessage(SM_OPENHEALTH, { recog: c.id, param: c.hp, tag: c.maxHp }), true);
}

/** BreakOpenHealth (ObjBase.pas:3595-3604): STATE_OPENHEATH off, SM_CLOSEHEALTH. */
export function closeHealth(ctx: GameContext, c: Creature): void {
  if (!c.showHp) return;
  c.showHp = false;
  c.charStatusEx &= ~STATE_OPENHEATH;
  refreshStatus(ctx, c);
  ctx.sendRef(c, makeMessage(SM_CLOSEHEALTH, { recog: c.id }), true);
}

/** The green poison point of Poisoning: Round(level / 3 * (power / AmyOunsulPoint)) (Magic.pas:330). */
export function greenPoisonPoint(skillLevel: number, power: number): number {
  return bankersRound((skillLevel / 3) * (power / AMYOUNSUL_POINT));
}
