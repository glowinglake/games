// Melee attack for players and monsters: TBaseObject.AttackDir (ObjBase.pas:18697-18866) and _Attack (21967-22405).
// Durability wear (DoDamageWeapon Random(5)+2, StruckDamage Random(10)+5, ObjBase.pas:18966-19012, 22461-22562) is not
// rolled yet: it comes with the repair NPCs (M5); without repair it would only destroy the starter items.
import { attackDir as neighbourDir, attackPower, frontPosition, hitLands, playerPower, struckDamage } from '@mir2/shared/game/combat';
import {
  canTrain, fireHitPower, halfMoonPower, powerHitPlus, roll, SKILL_BANWOL, SKILL_ERGUM, SKILL_FIRESWORD, SKILL_ILKWANG,
  SKILL_ONESWORD, SKILL_YEDO, spellPoint, thrustPower, trainPoints, WIDE_ATTACK, type UserMagic,
} from '@mir2/shared/game/magic';
import { U_WEAPON } from '@mir2/shared/game/items';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  SM_BIGHIT, SM_FIREHIT, SM_HEAVYHIT, SM_HIT, SM_LONGHIT, SM_POWERHIT, SM_STRUCK, SM_WIDEHIT,
} from '@mir2/shared/protocol/idents';
import { encodeStruck } from '@mir2/shared/protocol/bodies';
import { LIFESTEAL_PERCENT } from '../data/customItems';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { healthSpellChanged } from './life';
import { isProperFriend, isProperTarget } from './pk';
import type { Player } from './player';
import { LVEXP_MELEE_DELAY_MS, trainMagic } from './skills';
import { nextPosition } from './spellCore';
import { shieldDamage } from './status';
import { checkWeaponUpgrade } from './upgradeWeapon';

export { isProperFriend, isProperTarget };

/** Hit modes of AttackDir / _Attack (ObjBase.pas:8862-8868): CM_HIT 0, HEAVY 1, BIG 2, POWER 3, LONG 4, WIDE 5, FIRE 7. */
export const HIT_NORMAL = 0;
export const HIT_POWER = 3;
export const HIT_LONG = 4;
export const HIT_WIDE = 5;
export const HIT_FIRE = 7;
/** DirectAttack: SendDelayMsg(RM_STRUCK via RM_10101, ..., 500) (ObjBase.pas:21980). */
export const DIRECT_STRUCK_DELAY_MS = 500;

/** _Attack: SendDelayMsg(RM_STRUCK via RM_10101, ..., 200) (ObjBase.pas:22253). */
export const STRUCK_DELAY_MS = 200;

/** GetPoseCreate (ObjBase.pas:15875-15882): the living object on the cell in front. */
export function poseCreature(c: Creature): Creature | null {
  const f = frontPosition(c.x, c.y, c.dir, c.envir.width, c.envir.height);
  for (const o of c.envir.objectsAt(f.x, f.y)) if (o !== c && !o.death && !o.ghost) return o;
  return null;
}

/** GetMovingObject(x, y, True) (Envir.pas:1203-1230): the first living object on the cell. */
export function movingObject(c: Creature, x: number, y: number): Creature | null {
  for (const o of c.envir.objectsAt(x, y)) if (!o.death && !o.ghost) return o;
  return null;
}

/** m_MagicOneSwordSkill: Fencing (3) and Spirit Sword (4) share the slot; the later one in the list wins (18586-18630). */
function oneSwordSkill(p: Player): UserMagic | undefined {
  let found: UserMagic | undefined;
  for (const m of p.magics) if (m.id === SKILL_ONESWORD || m.id === SKILL_ILKWANG) found = m;
  return found;
}

/** _Attack training (ObjBase.pas:22290-22390): when the skill may train, Random(3) + 1 (or 1) points, LVEXP after 3 s. */
function trainHit(ctx: GameContext, p: Player, m: UserMagic | undefined, points: () => number, now: number): void {
  const def = m ? p.magicDef(m.id) : undefined;
  if (!m || !def || !canTrain(def, m, p.level)) return;
  trainMagic(ctx, p, m, points(), LVEXP_MELEE_DELAY_MS, now);
}

/**
 * DirectAttack (ObjBase.pas:21969-22000): Random(SpeedPoint) < HitPoint lands the side hit; no AC, no shield. SM_STRUCK
 * after 500 ms; a non-player gets its own RM_STRUCK at once.
 */
function directAttack(ctx: GameContext, attacker: Creature, o: Creature, power: number, now: number): boolean {
  if (!isProperTarget(attacker, o, now, ctx)) return false;
  if (roll(ctx.rng, o.speedPoint) >= attacker.hitPoint) return false;
  if (power > 0) o.setLastHiter(attacker, now);
  const before = o.hp;
  o.struckDamage(power);
  if (attacker.isPlayer) lifesteal(ctx, attacker as Player, before - o.hp);
  ctx.later(now + DIRECT_STRUCK_DELAY_MS, (at) => deliverStruck(ctx, o, power, attacker, at));
  if (!o.isPlayer) o.onStruck(ctx, attacker, now);
  return true;
}

/**
 * Not Delphi: worn items in LIFESTEAL_PERCENT (吸血手镯) heal the player by that percent of the HP a melee hit (main hit,
 * Thrusting, Half Moon side hits) really took from the target; capped at max HP.
 */
export function lifesteal(ctx: GameContext, p: Player, hpTaken: number): void {
  if (hpTaken <= 0 || p.death || p.hp >= p.maxHp) return;
  let percent = 0;
  for (const ui of p.useItems) {
    const name = ui ? ctx.data.stdByIndex.get(ui.index)?.name : undefined;
    if (name) percent += LIFESTEAL_PERCENT.get(name) ?? 0;
  }
  const heal = Math.floor((hpTaken * percent) / 100);
  if (heal <= 0) return;
  p.hp = Math.min(p.maxHp, p.hp + heal);
  healthSpellChanged(p);
}

/** SwordLongAttack (ObjBase.pas:22001-22020): Thrusting hits the object 2 cells ahead. */
function swordLongAttack(ctx: GameContext, p: Player, power: number, now: number): void {
  const n = nextPosition(p.envir, p.x, p.y, p.dir, 2);
  const o = n ? movingObject(p, n.x, n.y) : null;
  if (o && power > 0 && isProperTarget(p, o, now, ctx)) {
    directAttack(ctx, p, o, power, now);
    p.setTarget(o, now);
  }
}

/** SwordWideAttack (ObjBase.pas:22021-22042): Half Moon hits the cells at dir + 7, dir + 1 and dir + 2. */
function swordWideAttack(ctx: GameContext, p: Player, power: number, now: number): void {
  for (const d of WIDE_ATTACK) {
    const n = nextPosition(p.envir, p.x, p.y, (p.dir + d) % 8, 1);
    const o = n ? movingObject(p, n.x, n.y) : null;
    if (power > 0 && o && isProperTarget(p, o, now, ctx)) {
      directAttack(ctx, p, o, power, now);
      p.setTarget(o, now);
    }
  }
}

/**
 * _Attack: rolls the power; a player adds Slaying (mode 3 with m_boPowerHit: + 5 + level) or Flaming Sword (mode 7
 * with m_boFireHitSkill; the flag goes and the 10 s lock starts even without a target), runs the Thrusting (mode 4) and
 * Half Moon (mode 5) side hits, then hits the target (accuracy, AC, Magic Shield). When the main hit does damage, a
 * player trains Fencing / Spirit Sword (Random(3) + 1), Slaying after a power hit (Random(3) + 1), Thrusting (1),
 * Half Moon (1) and Flaming Sword (1). Returns true when damage > 0.
 */
function hit(ctx: GameContext, attacker: Creature, target: Creature | null, mode: number, now: number): boolean {
  let power = attackPower(ctx.rng, attacker.dc, attacker.luck);
  if (attacker.isPlayer) power = playerPower(power);
  const p = attacker.isPlayer ? (attacker as Player) : null;
  let slaying = false;
  if (p && mode === HIT_POWER && p.powerHit) {
    p.powerHit = false;
    power += powerHitPlus(p.getMagic(SKILL_YEDO)?.level ?? 0);
    slaying = true;
  }
  if (p && mode === HIT_FIRE && p.fireHitSkill) {
    p.fireHitSkill = false;
    p.latestFireHitTick = now;
    if (target) power = fireHitPower(power, p.getMagic(SKILL_FIRESWORD)?.level ?? 0);
  }
  if (p && mode === HIT_LONG) {
    const m = p.getMagic(SKILL_ERGUM);
    const sec = m ? thrustPower(power, m.level) : 0;
    if (sec > 0) swordLongAttack(ctx, p, sec, now);
  }
  if (p && mode === HIT_WIDE) {
    const m = p.getMagic(SKILL_BANWOL);
    const sec = m ? halfMoonPower(power, m.level) : 0;
    if (sec > 0) swordWideAttack(ctx, p, sec, now);
  }
  if (!target) return false;
  if (isProperTarget(attacker, target, now, ctx)) {
    if (!hitLands(ctx.rng, attacker.hitPoint, target.speedPoint, target.hitPoint)) power = 0;
  } else {
    power = 0;
  }
  if (power > 0) power = shieldDamage(target, struckDamage(ctx.rng, target.ac, power, target.undead, attacker.undeadBonus));
  let ok = false;
  if (power > 0) {
    target.setLastHiter(attacker, now);
    const before = target.hp;
    target.struckDamage(power);
    if (p) lifesteal(ctx, p, before - target.hp);
    const dmg = power;
    ctx.later(now + STRUCK_DELAY_MS, (at) => deliverStruck(ctx, target, dmg, attacker, at));
    ok = true;
    if (p) {
      trainHit(ctx, p, oneSwordSkill(p), () => trainPoints(ctx.rng), now);
      if (slaying) trainHit(ctx, p, p.getMagic(SKILL_YEDO), () => trainPoints(ctx.rng), now);
      if (mode === HIT_LONG) trainHit(ctx, p, p.getMagic(SKILL_ERGUM), () => 1, now);
      if (mode === HIT_WIDE) trainHit(ctx, p, p.getMagic(SKILL_BANWOL), () => 1, now);
      // ObjBase.pas:22352-22362: wHitMode 7 trains Flaming Sword by 1.
      if (mode === HIT_FIRE) trainHit(ctx, p, p.getMagic(SKILL_FIRESWORD), () => 1, now);
    }
  }
  // RM_STRUCK to a non-player at once (ObjBase.pas:22399), also after a miss.
  if (!target.isPlayer) target.onStruck(ctx, attacker, now);
  return ok;
}

/** RM_10101 (ObjBase.pas:4542-4556) then RM_STRUCK (5468-5521): SM_STRUCK to everyone in range, the victim too. */
export function deliverStruck(ctx: GameContext, victim: Creature, damage: number, attacker: Creature, now: number): void {
  if (victim.ghost) return;
  const body = encodeStruck({ feature: victim.feature(), status: victim.charStatus, attackerId: attacker.id, magic: false });
  ctx.sendRef(victim, makeMessage(SM_STRUCK, { recog: victim.id, param: victim.hp, tag: victim.maxHp, series: damage }, body), true);
  // The victim's own RM_STRUCK: players (5470-5490) and, a second time, monsters (4550-4556).
  victim.onStruck(ctx, attacker, now);
}

/**
 * AttackDir (ObjBase.pas:18697-18866): Half Moon first costs DefSpell + Round(Spell / (TrainLv + 1) * (level + 1)) MP,
 * or turns into a plain hit at 0 MP; face dir, hit `target` (or the object in front when null), broadcast the swing.
 * Players send SM_HIT / SM_HEAVYHIT / SM_BIGHIT for modes 0 / 1 / 2, SM_POWERHIT for a Slaying hit, SM_LONGHIT /
 * SM_WIDEHIT when the skill is known and SM_FIREHIT for a Flaming Sword hit; monsters always SM_HIT.
 */
export function attackDir(ctx: GameContext, attacker: Creature, target: Creature | null, mode: number, dir: number, now: number): void {
  const p = attacker.isPlayer ? (attacker as Player) : null;
  if (p && mode === HIT_WIDE) {
    const m = p.getMagic(SKILL_BANWOL);
    const def = m ? p.magicDef(m.id) : undefined;
    if (m && def) {
      if (p.mp > 0) {
        p.mp = Math.max(0, p.mp - spellPoint(def, m.level));
        healthSpellChanged(p);
      } else {
        mode = HIT_NORMAL;
      }
    }
  }
  attacker.dir = dir;
  const t = target ?? poseCreature(attacker);
  // ObjBase.pas:18820-18824: a 武器修炼 result is applied (or the weapon breaks) on the first hit at something.
  if (p && t && p.useItems[U_WEAPON]) checkWeaponUpgrade(ctx, p);
  const powerHit = p?.powerHit ?? false;
  const fireHit = p?.fireHitSkill ?? false;
  if (hit(ctx, attacker, t, mode, now) && t) attacker.setTarget(t, now);
  let ident = SM_HIT;
  if (p) {
    if (mode === 1) ident = SM_HEAVYHIT;
    else if (mode === 2) ident = SM_BIGHIT;
    else if (mode === HIT_POWER && powerHit) ident = SM_POWERHIT;
    else if (mode === HIT_LONG && p.getMagic(SKILL_ERGUM)) ident = SM_LONGHIT;
    else if (mode === HIT_WIDE && p.getMagic(SKILL_BANWOL)) ident = SM_WIDEHIT;
    else if (mode === HIT_FIRE && fireHit) ident = SM_FIREHIT;
  }
  ctx.sendRef(attacker, makeMessage(ident, { recog: attacker.id, param: attacker.x, tag: attacker.y, series: dir }), p?.autoAction ?? false);
}

/** Re-exported for the AI: GetAttackDir from a creature to another. */
export function attackDirTo(a: Creature, b: Creature): number | null {
  return neighbourDir(a.x, a.y, b.x, b.y);
}
