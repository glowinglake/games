/**
 * Physical combat resolution: hit / crit / combo / counter, damage application,
 * equipment effects. Tactics live in tactics.ts.
 */
import {
  comboChance,
  counterMultiplier,
  critChance,
  hitChance,
  physicalDamage,
} from './formulas';
import { chebyshev } from './grid';
import { Rng } from './rng';
import { terrainMods } from './terrain';
import type {
  Cell,
  CombatPreview,
  CombatResult,
  StatusId,
  TerrainDef,
  Unit,
} from './types';
import {
  abilities,
  addStatus,
  attackRangeOf,
  canCounter,
  classOf,
  familyOf,
  hasStatus,
  healUnit,
  unitEffects,
} from './unit';

export interface CombatContext {
  rng: Rng;
  terrainAt(cell: Cell): TerrainDef;
}

export function isRangedAttacker(unit: Unit): boolean {
  const cls = classOf(unit);
  const effects = unitEffects(unit);
  return (
    cls.weapon === 'bow' ||
    cls.weapon === 'cannon' ||
    (effects.rangeBonus ?? 0) > 0
  );
}

/** Does `defender`'s tile lie inside `attacker`'s attack pattern from `from`? */
export function canTargetFrom(attacker: Unit, from: Cell, defender: Unit): boolean {
  const { min, max, directions } = attackRangeOf(attacker);
  const distance = chebyshev(from, defender.pos);
  if (distance < min || distance > max) return false;
  if (
    distance === 1 &&
    directions === 4 &&
    from.x !== defender.pos.x &&
    from.y !== defender.pos.y
  ) {
    return false;
  }
  return true;
}

/** Does `defender`'s tile lie inside `attacker`'s attack pattern? */
export function canTargetCell(attacker: Unit, defender: Unit): boolean {
  return canTargetFrom(attacker, attacker.pos, defender);
}


export function hitChanceAgainst(attacker: Unit, defender: Unit): number {
  if (hasStatus(defender, 'confuse')) return 100;
  if (isRangedAttacker(attacker) && unitEffects(defender).preventRanged) return 0;
  const a = abilities(attacker);
  const d = abilities(defender);
  const bonus =
    (unitEffects(attacker).hitBonus ?? 0) - (unitEffects(defender).evasion ?? 0);
  return hitChance(a.spd, d.spd, bonus);
}

export function critChanceAgainst(attacker: Unit, defender: Unit): number {
  const a = abilities(attacker);
  const d = abilities(defender);
  const attackerEffects = unitEffects(attacker);
  const defenderEffects = unitEffects(defender);
  return critChance(
    a.mor,
    d.mor,
    attackerEffects.critAlways ?? false,
    defenderEffects.preventCrit ?? false,
  );
}

export function comboChanceAgainst(attacker: Unit, defender: Unit): number {
  const a = abilities(attacker);
  const d = abilities(defender);
  return comboChance(a.spd, d.spd, unitEffects(defender).preventCombo ?? false);
}

function weaponDamageMultiplier(attacker: Unit, defender: Unit): number {
  const effects = unitEffects(attacker);
  const family = familyOf(defender);
  let multiplier = 1;
  if (
    effects.damageVsCavalry &&
    (family === 'cavalry' || family === 'xiliang')
  ) {
    multiplier *= effects.damageVsCavalry;
  }
  return multiplier;
}

export function attackDamage(
  attacker: Unit,
  defender: Unit,
  ctx: CombatContext,
  options: { crit?: boolean; counter?: boolean; jitter?: number } = {},
): number {
  const a = abilities(attacker);
  const d = abilities(defender);
  const attackerTerrain = ctx.terrainAt(attacker.pos);
  const defenderTerrain = ctx.terrainAt(defender.pos);
  const attackerMods = terrainMods(attackerTerrain, familyOf(attacker));
  const defenderMods = terrainMods(defenderTerrain, familyOf(defender));
  return physicalDamage({
    attack: a.atk,
    defense: d.def,
    attackerLevel: attacker.level,
    terrainAtkMul: attackerMods.atkMul,
    terrainDefMul: defenderMods.defMul,
    typeMultiplier: counterMultiplier(familyOf(attacker), familyOf(defender)),
    weaponMultiplier: weaponDamageMultiplier(attacker, defender),
    crit: options.crit,
    counter: options.counter,
    jitter: options.jitter ?? ctx.rng.int(-2, 4),
  });
}

export function canCounterAgainst(defender: Unit, attacker: Unit): boolean {
  if (!canCounter(defender)) return false;
  if (unitEffects(attacker).denyCounter) return false;
  return canTargetCell(defender, attacker);
}

export function previewAttack(
  attacker: Unit,
  defender: Unit,
  ctx: CombatContext,
): CombatPreview {
  const canCounterBack = canCounterAgainst(defender, attacker);
  const damageMin = attackDamage(attacker, defender, ctx, { jitter: -2 });
  const damageMax = attackDamage(attacker, defender, ctx, { jitter: 4 });
  const counterMin = canCounterBack
    ? attackDamage(defender, attacker, ctx, { counter: true, jitter: -2 })
    : 0;
  const counterMax = canCounterBack
    ? attackDamage(defender, attacker, ctx, { counter: true, jitter: 4 })
    : 0;
  return {
    hitChance: hitChanceAgainst(attacker, defender),
    critChance: critChanceAgainst(attacker, defender),
    comboChance: comboChanceAgainst(attacker, defender),
    damageMin,
    damageMax,
    counterChance: canCounterBack ? hitChanceAgainst(defender, attacker) : 0,
    counterDamageMin: counterMin,
    counterDamageMax: counterMax,
    lethal: damageMin >= defender.hp,
    canCounter: canCounterBack,
  };
}

export interface DamageApplication {
  hpLost: number;
  mpLost: number;
  healedByPotion: number;
  dead: boolean;
}

/** Apply damage, honouring 龙鳞铠 (MP instead of HP) and 豆袋 (auto potion). */
export function applyDamage(unit: Unit, amount: number): DamageApplication {
  const effects = unitEffects(unit);
  let remaining = Math.max(0, amount);
  let mpLost = 0;
  if (effects.mpInsteadOfHp && unit.mp > 0) {
    mpLost = Math.min(unit.mp, remaining);
    unit.mp -= mpLost;
    remaining -= mpLost;
  }
  const hpBefore = unit.hp;
  unit.hp = Math.max(0, unit.hp - remaining);
  let healedByPotion = 0;
  if (effects.autoPotion && unit.hp > 0 && unit.hp < hpBefore) {
    healedByPotion = healUnit(unit, 30);
  }
  return {
    hpLost: hpBefore - unit.hp - healedByPotion,
    mpLost,
    healedByPotion,
    dead: unit.hp <= 0,
  };
}

export function applyMagicDamage(
  unit: Unit,
  amount: number,
  resistance = 0,
): DamageApplication {
  const effects = unitEffects(unit);
  const magicMult = effects.magicDamageTakenMult ?? 1;
  const finalAmount = Math.max(1, Math.floor(amount * magicMult * (1 - resistance)));
  return applyDamage(unit, finalAmount);
}

function weaponStatuses(attacker: Unit): StatusId[] {
  const effects = unitEffects(attacker);
  const statuses: StatusId[] = [];
  if (effects.poison) statuses.push('poison');
  if (effects.confuse) statuses.push('confuse');
  if (effects.paralyze) statuses.push('paralyze');
  if (effects.seal) statuses.push('seal');
  return statuses;
}

function singleStrike(
  attacker: Unit,
  defender: Unit,
  ctx: CombatContext,
  options: { counter?: boolean } = {},
): { hit: boolean; crit: boolean; damage: number } {
  const hit = ctx.rng.chance(hitChanceAgainst(attacker, defender));
  if (!hit) return { hit: false, crit: false, damage: 0 };
  const crit = ctx.rng.chance(critChanceAgainst(attacker, defender));
  const damage = attackDamage(attacker, defender, ctx, {
    crit,
    counter: options.counter,
  });
  return { hit: true, crit, damage };
}

/**
 * Resolve a full physical exchange:
 *  - attacker->defender (possibly miss / crit / combo)
 *  - defender->attacker counter if still alive and in range
 *  - attacker->defender counter-counter (雌雄双剑 / 双鞭)
 */
export function resolveAttack(
  attacker: Unit,
  defender: Unit,
  ctx: CombatContext,
): CombatResult {
  const result: CombatResult = {
    attackerUid: attacker.uid,
    defenderUid: defender.uid,
    hit: false,
    crit: false,
    combo: false,
    counter: false,
    damage: 0,
    counterDamage: 0,
    defenderDead: false,
    attackerDead: false,
    statusesApplied: [],
  };

  const first = singleStrike(attacker, defender, ctx);
  result.hit = first.hit;
  result.crit = first.crit;
  if (first.hit) {
    const application = applyDamage(defender, first.damage);
    result.damage += application.hpLost + application.mpLost;
    for (const status of weaponStatuses(attacker)) {
      if (!hasStatus(defender, status)) {
        addStatus(defender, status);
        result.statusesApplied!.push(status);
      }
    }
  }

  if (defender.hp > 0 && first.hit) {
    const comboRoll = ctx.rng.chance(comboChanceAgainst(attacker, defender));
    if (comboRoll) {
      result.combo = true;
      const second = singleStrike(attacker, defender, ctx);
      if (second.hit) {
        const application = applyDamage(defender, second.damage);
        result.damage += application.hpLost + application.mpLost;
      }
    }
  }

  if (defender.hp > 0 && canCounterAgainst(defender, attacker)) {
    const counter = singleStrike(defender, attacker, ctx, { counter: true });
    if (counter.hit) {
      result.counter = true;
      const application = applyDamage(attacker, counter.damage);
      result.counterDamage += application.hpLost + application.mpLost;
      if (
        attacker.hp > 0 &&
        unitEffects(attacker).counterAfterCounter &&
        canTargetCell(attacker, defender)
      ) {
        const reply = singleStrike(attacker, defender, ctx, { counter: true });
        if (reply.hit) {
          const replyApplication = applyDamage(defender, reply.damage);
          result.counterDamage += replyApplication.hpLost + replyApplication.mpLost;
        }
      }
    }
  }

  result.defenderDead = defender.hp <= 0;
  result.attackerDead = attacker.hp <= 0;
  return result;
}

/** Weapon / armour experience gained from an exchange. */
export function grantEquipmentExp(attacker: Unit, defender: Unit, hit: boolean): void {
  const award = (unit: Unit, slot: 'weapon' | 'armor', amount: number) => {
    const equip = unit.equip[slot];
    if (!equip) return;
    equip.exp += amount;
    const maxLevel = 3;
    while (equip.exp >= 100 && equip.level < maxLevel) {
      equip.exp -= 100;
      equip.level += 1;
    }
  };
  if (hit) award(attacker, 'weapon', 3);
  award(defender, 'armor', 3);
}
