/**
 * AI planner. Returns a plan (optional move + one action) instead of executing it,
 * so the battle can animate the move first and only then apply the action.
 */
import type { Battle } from './battle';
import { canTargetFrom, previewAttack } from './combat';
import { chebyshev } from './grid';
import { tacticCost } from './tactics';
import type { Cell, TacticDef, Unit } from './types';
import { canAct, classOf, unitTactics } from './unit';

export type AiAction =
  | { kind: 'attack'; targetUid: string }
  | { kind: 'tactic'; tacticId: string; target: Cell }
  | { kind: 'wait' };

export interface AiPlan {
  /** When set, the unit first moves there (and the action runs after the animation). */
  moveTo?: Cell;
  action: AiAction;
}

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

function planHeal(battle: Battle, unit: Unit): AiPlan | null {
  const healTactics = unitTactics(unit).filter(
    (tactic) => tactic.effect.kind === 'heal' && unit.mp >= tacticCost(unit, tactic),
  );
  if (!healTactics.length) return null;

  const wounded = alliesOf(battle, unit)
    .filter((ally) => ally.hp / ally.maxHp < 0.75)
    .sort((a, b) => a.hp / a.maxHp - b.hp / b.maxHp);
  if (!wounded.length) return null;

  for (const tactic of healTactics) {
    const cells = battle.tacticCells(unit, tactic);
    for (const ally of wounded) {
      if (cells.some((cell) => cell.x === ally.pos.x && cell.y === ally.pos.y)) {
        return {
          action: { kind: 'tactic', tacticId: tactic.id, target: { ...ally.pos } },
        };
      }
    }
  }
  return null;
}

interface ScoredPlan {
  cell: Cell;
  kind: 'attack' | 'tactic';
  target: Unit;
  tactic?: TacticDef;
  score: number;
}

function attackScore(battle: Battle, unit: Unit, cell: Cell, target: Unit): number {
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

function tacticScore(tactic: TacticDef, target: Unit): number {
  const power = tactic.effect.power ?? 0.7;
  let score = 55 * power + (1 - target.hp / target.maxHp) * 45;
  if (tactic.effect.status) score += 18;
  if (target.commander) score += 15;
  return score;
}

/** Decide what this unit wants to do this turn. Pure: does not mutate battle state. */
export function planAiTurn(battle: Battle, unit: Unit): AiPlan {
  if (!canAct(unit)) return { action: { kind: 'wait' } };

  const heal = planHeal(battle, unit);
  if (heal) return heal;

  const hostiles = hostilesFor(battle, unit);
  if (!hostiles.length) return { action: { kind: 'wait' } };

  const cls = classOf(unit);
  const ranged = cls.range.min >= 2;
  const reachable = battle.reachable(unit);
  const scored: ScoredPlan[] = [];
  const attackTactics = unitTactics(unit).filter(
    (tactic) =>
      tactic.effect.kind === 'damage' && unit.mp >= tacticCost(unit, tactic),
  );

  for (const reach of reachable.values()) {
    for (const target of hostiles) {
      if (canTargetFrom(unit, reach.cell, target)) {
        scored.push({
          cell: reach.cell,
          kind: 'attack',
          target,
          score: attackScore(battle, unit, reach.cell, target),
        });
      }
    }
  }

  // Tactics are only evaluated from the current tile (cheap and predictable).
  for (const tactic of attackTactics) {
    const cells = battle.tacticCells(unit, tactic);
    for (const target of hostiles) {
      if (cells.some((cell) => cell.x === target.pos.x && cell.y === target.pos.y)) {
        scored.push({
          cell: unit.pos,
          kind: 'tactic',
          target,
          tactic,
          score: tacticScore(tactic, target) + 10,
        });
      }
    }
  }

  scored.sort((a, b) => b.score - a.score);
  const best = scored[0];
  if (best && best.score > 0) {
    const moveTo =
      best.cell.x === unit.pos.x && best.cell.y === unit.pos.y
        ? undefined
        : { ...best.cell };
    if (best.kind === 'attack') {
      return { moveTo, action: { kind: 'attack', targetUid: best.target.uid } };
    }
    if (best.tactic) {
      return {
        moveTo,
        action: {
          kind: 'tactic',
          tacticId: best.tactic.id,
          target: { ...best.target.pos },
        },
      };
    }
  }

  // No attack available: advance toward the closest hostile (aggressive / boss),
  // ranged units try to keep a 2-tile cushion, guards hold position.
  const nearest = [...hostiles].sort(
    (a, b) => chebyshev(unit.pos, a.pos) - chebyshev(unit.pos, b.pos),
  )[0];

  if (unit.ai === 'guard' && chebyshev(unit.pos, nearest.pos) > 8) {
    return { action: { kind: 'wait' } };
  }

  let bestCell: Cell | null = null;
  let bestDistanceScore = Infinity;
  for (const reach of reachable.values()) {
    const distance = chebyshev(reach.cell, nearest.pos);
    const desired = ranged ? Math.max(2, cls.range.min) : 1;
    const distanceScore = Math.abs(distance - desired);
    if (distanceScore < bestDistanceScore) {
      bestDistanceScore = distanceScore;
      bestCell = reach.cell;
    }
  }

  const moveTo =
    bestCell && (bestCell.x !== unit.pos.x || bestCell.y !== unit.pos.y)
      ? { ...bestCell }
      : undefined;
  return { moveTo, action: { kind: 'wait' } };
}

/** Synchronous helper (tests / auto-battle). Prefer planAiTurn + stepped execution. */
export function aiTakeTurn(battle: Battle, unit: Unit): void {
  const plan = planAiTurn(battle, unit);
  if (plan.moveTo) battle.moveUnit(unit, plan.moveTo);
  const action = plan.action;
  if (action.kind === 'attack') {
    const target = battle.units.find((entry) => entry.uid === action.targetUid);
    if (target && target.hp > 0) battle.attack(unit, target);
  } else if (action.kind === 'tactic') {
    battle.castTactic(unit, action.tacticId, action.target);
  }
  if (!unit.acted) battle.wait(unit);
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
