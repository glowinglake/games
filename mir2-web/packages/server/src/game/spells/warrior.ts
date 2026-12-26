// Warrior skills: the CM_SPELL toggles of TPlayObject.ClientSpellXY (ObjBase.pas:9037-9135) for Thrusting (12),
// Half Moon (25), Flaming Sword (26, AllowFireHitSkill 9782-9795) and Shoulder Dash (27, DoMotaebo 21703-21815); the
// Slaying counter of ClientHitXY (8869-8881); Thrusting on at logon (16603-16607) and after a book (17378-17391).
// The hits themselves (hit modes 3, 4, 5, 7) are in attack.ts.
import { frontPosition, struckDamage } from '@mir2/shared/game/combat';
import { U_WEAPON } from '@mir2/shared/game/items';
import {
  roll, SKILL_BANWOL, SKILL_ERGUM, SKILL_FIRESWORD, SKILL_MOOTEBO, SKILL_YEDO, spellPoint, trainPoints, MAX_MAGIC_LEVEL,
  type UserMagic,
} from '@mir2/shared/game/magic';
import { encodeStruck } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  CM_FIREHIT, SKILL_FLAG_FIR, SKILL_FLAG_LNG, SKILL_FLAG_PWR, SKILL_FLAG_ULNG, SKILL_FLAG_UWID, SKILL_FLAG_WID, SM_RUSH, SM_RUSHKUNG,
  SM_SKILL_FLAG, SM_STRUCK, SM_SYSMESSAGE,
} from '@mir2/shared/protocol/idents';
import { actorHeader, encodeCharDesc, encodeString } from '@mir2/shared/protocol/messages';
import { isProperTarget, movingObject, poseCreature } from '../attack';
import type { GameContext } from '../context';
import type { Creature } from '../creature';
import { healthSpellChanged } from '../life';
import type { Player, QueuedAction } from '../player';
import { LVEXP_MELEE_DELAY_MS, trainMagic } from '../skills';
import { charPushed, nextPosition } from '../spellCore';
import { shieldDamage } from '../status';

/** Not Delphi (MIR2_AUTO_FIRE_SWORD): the toggle hints, the wait after a fire hit, and the MP per charge. */
export const MSG_AUTO_FIRE_SWORD_ON = '开启烈火剑法';
export const MSG_AUTO_FIRE_SWORD_OFF = '关闭烈火剑法';
export const AUTO_FIRE_SWORD_COOLDOWN_MS = 500;
export const AUTO_FIRE_SWORD_MP = 1;
/** The client sends CM_FIREHIT only with MP >= 7 (ClMain.pas:2691-2745), so a charge waits until that is still true after the cost. */
export const CLIENT_FIRE_HIT_MIN_MP = 7;

/** M2Share.pas:2953-2966 (sThrustingOn .. sMateDoTooweak). */
export const MSG_THRUSTING_ON = '启用刺杀剑法';
export const MSG_THRUSTING_OFF = '关闭刺杀剑法';
export const MSG_HALFMOON_ON = '开启半月弯刀';
export const MSG_HALFMOON_OFF = '关闭半月弯刀';
export const MSG_FIRE_SPIRITS_SUMMONED = '召唤烈火精灵成功...';
export const MSG_FIRE_SPIRITS_FAIL = '召唤烈火精灵失败...';
export const MSG_DASH_TOO_WEAK = '冲撞力不够...';
/** AllowFireHitSkill: one Flaming Sword charge per 10 s. */
export const FIRE_HIT_LOCK_MS = 10_000;
/** ClientSpellXY SKILL_MOOTEBO: one Shoulder Dash per 3 s. */
export const MOTAEBO_LOCK_MS = 3_000;

type WarriorSpell = (ctx: GameContext, p: Player, m: UserMagic, a: QueuedAction, now: number) => void;

/** SendSocket(nil, '+PWR' / '+LNG' / ...) as one SM_SKILL_FLAG message (Param = SKILL_FLAG_*). */
export function skillFlag(p: Player, flag: number): void {
  p.send(makeMessage(SM_SKILL_FLAG, { recog: p.id, param: flag }));
}

function sysMsg(p: Player, text: string): void {
  p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id }, encodeString(text)));
}

/** DamageSpell + HealthSpellChanged when the cost is above 0. */
function takeMp(p: Player, cost: number): void {
  if (cost <= 0) return;
  p.mp = Math.max(0, p.mp - cost);
  healthSpellChanged(p);
}

/** ThrustingOnOff / HalfMoonOnOff with the hint, then '+LNG' / '+ULNG' (or '+WID' / '+UWID'). */
function thrusting(p: Player, on: boolean): void {
  p.useThrusting = on;
  sysMsg(p, on ? MSG_THRUSTING_ON : MSG_THRUSTING_OFF);
  skillFlag(p, on ? SKILL_FLAG_LNG : SKILL_FLAG_ULNG);
}

function halfMoon(p: Player, on: boolean): void {
  p.useHalfMoon = on;
  sysMsg(p, on ? MSG_HALFMOON_ON : MSG_HALFMOON_OFF);
  skillFlag(p, on ? SKILL_FLAG_WID : SKILL_FLAG_UWID);
}

/** SKILL_FIRESWORD: AllowFireHitSkill sets the charge (even when the MP is short); '+FIR' only when the MP is paid. */
function flamingSword(ctx: GameContext, p: Player, m: UserMagic, _a: QueuedAction, now: number): void {
  // An AI bot charges each fire hit the Delphi way (with the 10 s lock), not with auto Flaming Sword.
  if (ctx.autoFireSword && !p.bot) {
    p.autoFireSword = !p.autoFireSword;
    sysMsg(p, p.autoFireSword ? MSG_AUTO_FIRE_SWORD_ON : MSG_AUTO_FIRE_SWORD_OFF);
    // Still charged from before: the client may have dropped its flag meanwhile (map change), so tell it again.
    if (p.autoFireSword && p.fireHitSkill) skillFlag(p, SKILL_FLAG_FIR);
    else if (p.autoFireSword) autoFireSwordTick(p, now);
    return;
  }
  if (now - p.latestFireHitTick <= FIRE_HIT_LOCK_MS) {
    sysMsg(p, MSG_FIRE_SPIRITS_FAIL);
    return;
  }
  p.latestFireHitTick = now;
  p.fireHitSkill = true;
  sysMsg(p, MSG_FIRE_SPIRITS_SUMMONED);
  const def = p.magicDef(m.id);
  const cost = def ? spellPoint(def, m.level) : 0;
  if (p.mp >= cost) {
    takeMp(p, cost);
    skillFlag(p, SKILL_FLAG_FIR);
  }
}

/**
 * Not Delphi (MIR2_AUTO_FIRE_SWORD): while auto Flaming Sword is on and no charge waits, charge again 0.5 s after the
 * last fire hit for 1 MP and send '+FIR', so the next hit of the client is a fire hit.
 */
export function autoFireSwordTick(p: Player, now: number): void {
  if (!p.autoFireSword || p.fireHitSkill || p.death) return;
  if (!p.getMagic(SKILL_FIRESWORD)) {
    p.autoFireSword = false;
    return;
  }
  if (now - p.latestFireHitTick < AUTO_FIRE_SWORD_COOLDOWN_MS) return;
  if (p.mp < CLIENT_FIRE_HIT_MIN_MP + AUTO_FIRE_SWORD_MP) return;
  p.latestFireHitTick = now;
  p.fireHitSkill = true;
  takeMp(p, AUTO_FIRE_SWORD_MP);
  skillFlag(p, SKILL_FLAG_FIR);
}

/**
 * Not Delphi (MIR2_AUTO_FIRE_SWORD): a swing that is not CM_FIREHIT while the server holds a charge means the client has
 * no '+FIR' (it clears its skill flags on a new map, and a refused CM_FIREHIT leaves it cleared). Without this the
 * charge would wait forever and auto Flaming Sword would stop, so the flag is sent again (no MP).
 */
export function autoFireSwordResync(p: Player, ident: number): void {
  if (ident === CM_FIREHIT || !p.autoFireSword || !p.fireHitSkill || p.mp < CLIENT_FIRE_HIT_MIN_MP) return;
  skillFlag(p, SKILL_FLAG_FIR);
}

/** SKILL_MOOTEBO: once per 3 s; the direction comes in the x of the cast; MP; DoMotaebo; trains when TrainLevel < level. */
function shoulderDash(ctx: GameContext, p: Player, m: UserMagic, a: QueuedAction, now: number): void {
  if (now - p.doMotaeboTick <= MOTAEBO_LOCK_MS) return;
  p.doMotaeboTick = now;
  p.dir = a.x & 7;
  const def = p.magicDef(m.id);
  if (!def) return;
  const cost = spellPoint(def, m.level);
  if (p.mp < cost) return;
  takeMp(p, cost);
  if (doMotaebo(ctx, p, p.dir, m.level, now) && m.level < MAX_MAGIC_LEVEL && def.needLevel[m.level] < p.level) {
    trainMagic(ctx, p, m, trainPoints(ctx.rng), LVEXP_MELEE_DELAY_MS, now);
  }
}

let table: Map<number, WarriorSpell> | null = null;

/** The warrior CM_SPELL handlers by skill id (Fencing, Slaying and Spirit Sword need no key: nothing happens). */
export function warriorSpells(): Map<number, WarriorSpell> {
  table ??= new Map<number, WarriorSpell>([
    [SKILL_ERGUM, (_c, p) => thrusting(p, !p.useThrusting)],
    [SKILL_BANWOL, (_c, p) => halfMoon(p, !p.useHalfMoon)],
    [SKILL_FIRESWORD, flamingSword],
    [SKILL_MOOTEBO, shoulderDash],
  ]);
  return table;
}

/**
 * ClientHitXY after the hit (ObjBase.pas:8869-8881): with Slaying and a weapon with durability the counter goes down;
 * at the rolled point the next hit is a power hit ('+PWR'); at 0 it restarts at 7 - level with a new Random point.
 */
export function slayingCounter(ctx: GameContext, p: Player): void {
  const m = p.getMagic(SKILL_YEDO);
  const weapon = p.useItems[U_WEAPON];
  if (!m || !weapon || weapon.dura <= 0) return;
  p.attackSkillCount--;
  if (p.attackSkillPointCount === p.attackSkillCount) {
    p.powerHit = true;
    skillFlag(p, SKILL_FLAG_PWR);
  }
  if (p.attackSkillCount <= 0) {
    p.attackSkillCount = 7 - m.level;
    p.attackSkillPointCount = roll(ctx.rng, p.attackSkillCount);
  }
}

/** Logon (ObjBase.pas:16603-16607): Thrusting goes on without a hint. */
export function warriorLogon(p: Player): void {
  if (p.getMagic(SKILL_ERGUM) && !p.useThrusting) {
    p.useThrusting = true;
    skillFlag(p, SKILL_FLAG_LNG);
  }
}

/** After a book (ObjBase.pas:17378-17391): Thrusting and Half Moon go on with the hint. */
export function warriorAfterBook(p: Player): void {
  if (p.getMagic(SKILL_ERGUM) && !p.useThrusting) thrusting(p, true);
  if (p.getMagic(SKILL_BANWOL) && !p.useHalfMoon) halfMoon(p, true);
}

/**
 * CanMotaebo (ObjBase.pas:21704-21718): a lower level, not m_boStickMode (stick monsters, nests, castle doors and walls
 * stay put), Random(20) < level * 4 + 6 + the level gap, and a proper target.
 */
function canMotaebo(ctx: GameContext, p: Player, o: Creature, level: number, now = 0): boolean {
  if (p.level <= o.level || (o as Creature & { stickMode?: boolean }).stickMode === true) return false;
  return ctx.rng.random(20) < level * 4 + 6 + (p.level - o.level) && isProperTarget(p, o, now, ctx);
}

/** RM_RUSH: SM_RUSH to everyone in view, the dasher too (Recog id, Param x, Tag y, Series MakeWord(dir, light)). */
function rush(ctx: GameContext, p: Player, dir: number): void {
  const body = encodeCharDesc({ feature: p.feature(), status: p.charStatus });
  ctx.sendRef(p, makeMessage(SM_RUSH, actorHeader(p.id, p.x, p.y, dir, p.light), body), true);
}

/** SendRefMsg(RM_STRUCK) at once (no 200 ms delay): SM_STRUCK to everyone in view, the victim too. */
function struckNow(ctx: GameContext, victim: Creature, damage: number, attacker: Creature | null, now: number): void {
  const body = encodeStruck({ feature: victim.feature(), status: victim.charStatus, attackerId: attacker?.id ?? 0, magic: false });
  ctx.sendRef(victim, makeMessage(SM_STRUCK, { recog: victim.id, param: victim.hp, tag: victim.maxHp, series: damage }, body), true);
  if (attacker) victim.onStruck(ctx, attacker, now);
}

/**
 * DoMotaebo: with a creature in front, up to Max(2, level + 1) + 1 pushes: CanMotaebo, at level 3 also push the one
 * behind it, push the front one 1 cell, step into its cell (SM_RUSH); the last pushed one takes
 * Random((n + 1) * 10) + (n + 1) * 10 (n = level + 1 - steps) through AC. Without a creature, rush up to that many cells;
 * a blocked cell ends the dash with SM_RUSHKUNG and the hint, and a dash that moved less than level + 1 cells hurts the
 * dasher (Random(n * 10) + (n + 1) * 3 through its own AC). Returns true when the dasher moved behind a pushed creature.
 */
export function doMotaebo(ctx: GameContext, p: Player, dir: number, level: number, now: number): boolean {
  let result = false;
  let blocked = true;
  p.dir = dir;
  let pushed: Creature | null = null;
  let n24 = level + 1;
  let n28 = n24;
  const steps = Math.max(2, level + 1);
  if (poseCreature(p)) {
    for (let i = 0; i <= steps; i++) {
      const pose = poseCreature(p);
      if (!pose) continue;
      n28 = 0;
      if (!canMotaebo(ctx, p, pose, level, now)) break;
      if (level >= 3) {
        const n = nextPosition(p.envir, p.x, p.y, p.dir, 2);
        const behind = n ? movingObject(p, n.x, n.y) : null;
        if (behind && canMotaebo(ctx, p, behind, level, now)) charPushed(ctx, behind, p.dir, 1);
      }
      pushed = pose;
      if (charPushed(ctx, pose, p.dir, 1) !== 1) break;
      const f = frontPosition(p.x, p.y, p.dir, p.envir.width, p.envir.height);
      if (p.envir.moveTo(p, f.x, f.y)) {
        rush(ctx, p, dir);
        blocked = false;
        result = true;
      }
      n24--;
    }
  } else {
    blocked = false;
    for (let i = 0; i <= steps; i++) {
      const f = frontPosition(p.x, p.y, p.dir, p.envir.width, p.envir.height);
      if (p.envir.moveTo(p, f.x, f.y)) {
        rush(ctx, p, dir);
        n28--;
      } else if (p.envir.canWalk(f.x, f.y)) {
        n28 = 0;
      } else {
        blocked = true;
        break;
      }
    }
  }
  if (pushed) {
    const n = Math.max(0, n24);
    let dmg = roll(ctx.rng, (n + 1) * 10) + (n + 1) * 10;
    dmg = shieldDamage(pushed, struckDamage(ctx.rng, pushed.ac, dmg, pushed.undead, p.undeadBonus));
    pushed.struckDamage(dmg);
    struckNow(ctx, pushed, dmg, p, now);
  }
  if (blocked) {
    const f = frontPosition(p.x, p.y, p.dir, p.envir.width, p.envir.height);
    ctx.sendRef(p, makeMessage(SM_RUSHKUNG, actorHeader(p.id, f.x, f.y, p.dir, p.light)), true);
    sysMsg(p, MSG_DASH_TOO_WEAK);
  }
  if (n28 > 0) {
    const n = Math.max(0, n24);
    let dmg = roll(ctx.rng, n * 10) + (n + 1) * 3;
    dmg = shieldDamage(p, struckDamage(ctx.rng, p.ac, dmg, p.undead, p.undeadBonus));
    p.struckDamage(dmg);
    struckNow(ctx, p, dmg, null, now);
  }
  return result;
}
