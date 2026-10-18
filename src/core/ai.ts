/**
 * Simple but competent AI: healers heal, attackers search all reachable tiles for
 * the best (move, attack) pair, ranged units try to stay out of melee, guards hold.
 */
import type { Battle } from './battle';
import { canTargetFrom, previewAttack } from './combat';
import { chebyshev } from './grid';
import { tacticCost } from './tactics';
import type { Cell, TacticDef, Unit } from './types';
import { canAct, classOf, unitTactics } from './unit';

function hostilesFor(battle: Battle, unit: Unit): Unit[] {
  return battle.activeUnits.filter((other) => {
    if (other.uid === unit.uid) return false;
    if (unit.faction === 'enemy') return other.faction !== 'enemy';
    return other.faction === 'enemy';
  });
}

function alliesOf(battle: Battle, unit: Unit): Unit[] {
  return battle.activeUnits.filter(
    (other) => other.uid !== unit.uid && other.faction === unit.faction,
  );
}

export function runAiSide(battle: Battle, faction: Unit['faction']): void {
  const actors = battle.units.filter(
    (unit) => unit.hp > 0 && unit.faction === faction,
  );
  for (const unit of actors) {
    if (battle.phase === 'victory' || battle.phase === 'defeat') return;
    if (unit.hp <= 0) continue;
    aiTakeTurn(battle, unit);
  }
}

function tryHeal(battle: Battle, unit: Unit): boolean {
  const healTactics = unitTactics(unit).filter(
    (tactic) => tactic.effect.kind === 'heal' && unit.mp >= tacticCost(unit, tactic),
  );
  if (!healTactics.length) return false;

  const wounded = alliesOf(battle, unit)
    .filter((ally) => ally.hp / ally.maxHp < 0.75)
    .sort((a, b) => a.hp / a.maxHp - b.hp / b.maxHp);
  if (!wounded.length) return false;

  for (const tactic of healTactics) {
    for (const ally of wounded) {
      if (battle.castTactic(unit, tactic.id, ally.pos)) return true;
    }
  }
  return false;
}

interface Plan {
  cell: Cell;
  kind: 'attack' | 'tactic';
  target?: Unit;
  tactic?: TacticDef;
  score: number;
}

function planScore(battle: Battle, unit: Unit, cell: Cell, target: Unit): number {
  const original = unit.pos;
  unit.pos = cell;
  const preview = previewAttack(unit, target, {
    rng: battle.rng,
    terrainAt: (c) => battle.terrainAt(c),
  });
  unit.pos = original;

  let score = (preview.damageMin + preview.damageMax) / 2;
  if (preview.lethal) score += 400;
  if (preview.hitChance < 60) score *= 0.6;
  score += (1 - target.hp / target.maxHp) * 40;
  if (target.commander) score += 25;
  score -= ((preview.counterDamageMin + preview.counterDamageMax) / 2) * 0.35;
  return score;
}

function tacticScore(battle: Battle, unit: Unit, tactic: TacticDef, target: Unit): number {
  const power = tactic.effect.power ?? 0.7;
  let score = 55 * power + (1 - target.hp / target.maxHp) * 45;
  if (tactic.effect.status) score += 18;
  if (target.commander) score += 15;
  return score;
}

export function aiTakeTurn(battle: Battle, unit: Unit): void {
  if (!canAct(unit)) {
    battle.wait(unit);
    return;
  }
  if (tryHeal(battle, unit)) return;

  const hostiles = hostilesFor(battle, unit);
  if (!hostiles.length) {
    battle.wait(unit);
    return;
  }

  const reachable = battle.reachable(unit);
  const plans: Plan[] = [];
  const attackTactics = unitTactics(unit).filter(
    (tactic) =>
      tactic.effect.kind === 'damage' && unit.mp >= tacticCost(unit, tactic),
  );

  for (const reach of reachable.values()) {
    for (const target of hostiles) {
      if (canTargetFrom(unit, reach.cell, target)) {
        plans.push({
          cell: reach.cell,
          kind: 'attack',
          target,
          score: planScore(battle, unit, reach.cell, target),
        });
      }
    }
  }

  // Tactics are only evaluated from the current tile (cheap and predictable).
  for (const tactic of attackTactics) {
    for (const target of hostiles) {
      const canCast = (() => {
        const original = unit.pos;
        unit.pos = unit.pos;
        const cells = battle.tacticCells(unit, tactic);
        unit.pos = original;
        return cells.some((cell) => cell.x === target.pos.x && cell.y === target.pos.y);
      })();
      if (canCast) {
        plans.push({
          cell: unit.pos,
          kind: 'tactic',
          target,
          tactic,
          score: tacticScore(battle, unit, tactic, target) + 10,
        });
      }
    }
  }

  plans.sort((a, b) => b.score - a.score);
  const best = plans[0];

  const cls = classOf(unit);
  const ranged = cls.range.min >= 2;

  if (best && best.score > 0) {
    if (best.cell.x !== unit.pos.x || best.cell.y !== unit.pos.y) {
      battle.moveUnit(unit, best.cell);
    }
    if (best.kind === 'attack' && best.target) {
      battle.attack(unit, best.target);
    } else if (best.kind === 'tactic' && best.tactic && best.target) {
      battle.castTactic(unit, best.tactic.id, best.target.pos);
    }
    if (!unit.acted) battle.wait(unit);
    return;
  }

  // No attack available: advance toward the closest hostile (aggressive / boss),
  // ranged units try to keep a 2-tile cushion, guards hold position.
  const nearest = hostiles.sort(
    (a, b) => chebyshev(unit.pos, a.pos) - chebyshev(unit.pos, b.pos),
  )[0];

  if (unit.ai === 'guard' && chebyshev(unit.pos, nearest.pos) > 8) {
    battle.wait(unit);
    return;
  }

  let bestCell: Cell | null = null;
  let bestDistance = chebyshev(unit.pos, nearest.pos);
  for (const reach of reachable.values()) {
    const distance = chebyshev(reach.cell, nearest.pos);
    const desired = ranged ? Math.max(2, cls.range.min) : 1;
    const distanceScore = Math.abs(distance - desired);
    if (
      distanceScore < Math.abs(bestDistance - desired) ||
      (distanceScore === Math.abs(bestDistance - desired) &&
        reach.cost < (bestCell ? Infinity : Infinity))
    ) {
      bestDistance = distance;
      bestCell = reach.cell;
    }
  }
  if (bestCell && (bestCell.x !== unit.pos.x || bestCell.y !== unit.pos.y)) {
    battle.moveUnit(unit, bestCell);
  }
  battle.wait(unit);
}
