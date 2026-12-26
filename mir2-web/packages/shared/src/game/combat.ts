// Melee formulas shared by players and monsters (M2Server/ObjBase.pas, TBaseObject._Attack 21967-22405).
// Pure functions: the caller passes the server RNG. Delphi Random(n) = rng.random(n).
import { bankersRound } from '../util/delphi';
import type { Rng } from '../util/rng';
import { DR_DOWN, DR_DOWNLEFT, DR_DOWNRIGHT, DR_LEFT, DR_RIGHT, DR_UP, DR_UPLEFT, DR_UPRIGHT } from './direction';

export interface Range {
  lo: number;
  hi: number;
}

/** M2Share.pas:128-129 DEFHIT, DEFSPEED: player accuracy and agility without items. */
export const DEF_HIT = 5;
export const DEF_SPEED = 15;

/**
 * ObjBase.pas:2416-2449 GetAttackPower(nBasePower = lo, nPower = hi - lo). Luck > 0: Random(10 - min(9, luck)) = 0 gives
 * the maximum; luck < 0: Random(10 - max(0, -luck)) = 0 gives the minimum. Players then scale by m_nPowerRate
 * (100 by default, ObjBase.pas:15337): see playerPower.
 */
export function attackPower(rng: Rng, dc: Range, luck = 0): number {
  const spread = Math.max(0, dc.hi - dc.lo);
  if (luck > 0) {
    if (rng.random(10 - Math.min(9, luck)) === 0) return dc.lo + spread;
    return dc.lo + rng.random(spread + 1);
  }
  let power = dc.lo + rng.random(spread + 1);
  if (luck < 0 && rng.random(10 - Math.max(0, -luck)) === 0) power = dc.lo;
  return power;
}

/** ObjBase.pas:2442: Result := Round(Result * (m_nPowerRate / 100)) for RC_PLAYOBJECT. */
export function playerPower(power: number, powerRate = 100): number {
  return bankersRound(power * (powerRate / 100));
}

/**
 * ObjBase.pas:22233-22240: if the TARGET's m_btHitPoint > 0 (a quirk, true for all M2 data), the attack misses
 * when attacker.m_btHitPoint < Random(target.m_btSpeedPoint). So P(hit) = min(1, (hit + 1) / speed).
 */
export function hitLands(rng: Rng, attackerHit: number, targetSpeed: number, targetHit: number): boolean {
  if (targetHit <= 0) return true;
  return !(attackerHit < rng.random(targetSpeed));
}

/** The chance that hitLands returns true (for docs and tests). */
export function hitChance(attackerHit: number, targetSpeed: number): number {
  return targetSpeed <= 0 ? 1 : Math.min(1, (attackerHit + 1) / targetSpeed);
}

/**
 * ObjBase.pas:22414-22439 GetHitStruckDamage (on the target): armour = lo(AC) + Random(hi - lo + 1) (no roll when the
 * range is empty); damage = max(0, power - armour); an undead target (Monster.Undead = 1) adds the attacker's
 * AddAbil.btUndead (0 without items). The magic-bubble branch needs a skill (M4).
 */
export function struckDamage(rng: Rng, targetAc: Range, power: number, targetUndead = false, attackerUndeadBonus = 0): number {
  const n = targetAc.hi - targetAc.lo + 1;
  const armor = n > 0 ? targetAc.lo + rng.random(n) : targetAc.lo;
  let damage = Math.max(0, power - armor);
  if (damage > 0 && targetUndead) damage += attackerUndeadBonus;
  return damage;
}

/** ObjBase.pas:18449-18500 GetAttackDir: the direction to an object in one of the 8 neighbour cells, else null. */
export function attackDir(x: number, y: number, tx: number, ty: number): number | null {
  if (x - 1 > tx || x + 1 < tx || y - 1 > ty || y + 1 < ty || (x === tx && y === ty)) return null;
  if (x - 1 === tx && y === ty) return DR_LEFT;
  if (x + 1 === tx && y === ty) return DR_RIGHT;
  if (x === tx && y - 1 === ty) return DR_UP;
  if (x === tx && y + 1 === ty) return DR_DOWN;
  if (x - 1 === tx && y - 1 === ty) return DR_UPLEFT;
  if (x + 1 === tx && y - 1 === ty) return DR_UPRIGHT;
  if (x - 1 === tx && y + 1 === ty) return DR_DOWNLEFT;
  return DR_DOWNRIGHT;
}

/** ObjBase.pas:4298-4352 GetFrontPosition: one step in dir; at the map edge the position does not change on that move. */
export function frontPosition(x: number, y: number, dir: number, width: number, height: number): { x: number; y: number } {
  const canLeft = x > 0;
  const canRight = x < width - 1;
  const canUp = y > 0;
  const canDown = y < height - 1;
  switch (dir) {
    case DR_UP:
      return { x, y: canUp ? y - 1 : y };
    case DR_UPRIGHT:
      return canRight && canUp ? { x: x + 1, y: y - 1 } : { x, y };
    case DR_RIGHT:
      return { x: canRight ? x + 1 : x, y };
    case DR_DOWNRIGHT:
      return canRight && canDown ? { x: x + 1, y: y + 1 } : { x, y };
    case DR_DOWN:
      return { x, y: canDown ? y + 1 : y };
    case DR_DOWNLEFT:
      return canLeft && canDown ? { x: x - 1, y: y + 1 } : { x, y };
    case DR_LEFT:
      return { x: canLeft ? x - 1 : x, y };
    case DR_UPLEFT:
      return canLeft && canUp ? { x: x - 1, y: y - 1 } : { x, y };
    default:
      return { x, y };
  }
}
