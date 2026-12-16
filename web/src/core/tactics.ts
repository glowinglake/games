/**
 * Tactic (策略) resolution: range / weather / terrain checks, success rolls,
 * damage, healing, buffs, debuffs, status ailments and four-god summons.
 */
import { chebyshev, lineBetween, ring, type Grid } from './grid';
import { tacticDamage, tacticSuccess, tacticTypeMultiplier } from './formulas';
import { applyMagicDamage } from './combat';
import type { Rng } from './rng';
import type {
  Cell,
  StatusId,
  TacticDef,
  TerrainDef,
  Unit,
  Weather,
} from './types';
import {
  abilities,
  addStatus,
  classOf,
  clearStatuses,
  familyOf,
  healUnit,
  restoreMp,
  unitEffects,
} from './unit';

export interface TacticContext {
  units: Unit[];
  grid: Grid;
  terrainAt(cell: Cell): TerrainDef;
  weather: Weather;
  rng: Rng;
}

export interface TacticEffectResult {
  unitUid: string;
  hit: boolean;
  damage?: number;
  heal?: number;
  statuses?: StatusId[];
  buffed?: boolean;
  cleansed?: boolean;
  extraTurn?: boolean;
}

export interface TacticOutcome {
  tacticId: string;
  casterUid: string;
  target: Cell;
  results: TacticEffectResult[];
  weatherSet?: Weather;
  log: string[];
}

function mpCost(caster: Unit, tactic: TacticDef): number {
  const multiplier = unitEffects(caster).tacticCostMultiplier ?? 1;
  return Math.max(0, Math.ceil(tactic.mp * multiplier));
}

export function tacticCost(caster: Unit, tactic: TacticDef): number {
  return mpCost(caster, tactic);
}

function weatherBlocked(tactic: TacticDef, weather: Weather): boolean {
  return (tactic.forbiddenWeather ?? []).includes(weather);
}

function terrainAllowedFor(
  tactic: TacticDef,
  terrain: TerrainDef,
): boolean {
  const id = terrain.id;
  if (tactic.requiredTargetTerrain && !tactic.requiredTargetTerrain.includes(id)) {
    return false;
  }
  if (tactic.forbiddenTargetTerrain && tactic.forbiddenTargetTerrain.includes(id)) {
    return false;
  }
  return true;
}

export function jadeSatisfied(caster: Unit, tactic: TacticDef): boolean {
  if (!tactic.requiresJade) return true;
  return unitEffects(caster).summon === tactic.requiresJade;
}

/** Units of the opposing faction (or allies for friendly tactics). */
function sideFor(caster: Unit, tactic: TacticDef): 'enemy' | 'ally' | 'self' {
  if (tactic.target === 'ally') return 'ally';
  if (tactic.target === 'self') return 'self';
  return 'enemy';
}

function sameSide(a: Unit, b: Unit): boolean {
  return a.faction === b.faction;
}

export function canCastAt(
  caster: Unit,
  tactic: TacticDef,
  target: Cell,
  ctx: TacticContext,
): boolean {
  if (caster.mp < mpCost(caster, tactic)) return false;
  if (weatherBlocked(tactic, ctx.weather)) return false;
  if (!jadeSatisfied(caster, tactic)) return false;

  const distance = chebyshev(caster.pos, target);
  if (tactic.target === 'self') return distance === 0;
  if (tactic.target === 'allEnemies') return true;
  if (distance > tactic.range) return false;

  const targetUnit = ctx.units.find(
    (unit) => unit.hp > 0 && unit.pos.x === target.x && unit.pos.y === target.y,
  );
  if (tactic.target === 'tile') {
    return terrainAllowedFor(tactic, ctx.terrainAt(target));
  }
  if (!targetUnit) return false;
  const side = sideFor(caster, tactic);
  if (side === 'enemy' && sameSide(caster, targetUnit)) return false;
  if (side === 'ally' && !sameSide(caster, targetUnit)) return false;
  if (side === 'self') return targetUnit.uid === caster.uid;
  return terrainAllowedFor(tactic, ctx.terrainAt(targetUnit.pos));
}

/** All castable target cells for the UI range overlay. */
export function validTacticCells(
  caster: Unit,
  tactic: TacticDef,
  ctx: TacticContext,
): Cell[] {
  const cells: Cell[] = [];
  if (tactic.target === 'self') {
    return canCastAt(caster, tactic, caster.pos, ctx) ? [caster.pos] : [];
  }
  if (tactic.target === 'allEnemies') {
    return canCastAt(caster, tactic, caster.pos, ctx) ? [caster.pos] : [];
  }
  if (tactic.target === 'tile') {
    for (let y = 0; y < ctx.grid.rows; y++) {
      for (let x = 0; x < ctx.grid.cols; x++) {
        const cell = { x, y };
        if (canCastAt(caster, tactic, cell, ctx)) cells.push(cell);
      }
    }
    return cells;
  }
  for (const unit of ctx.units) {
    if (unit.hp <= 0) continue;
    if (tactic.target === 'enemy' && sameSide(caster, unit)) continue;
    if (tactic.target === 'ally' && !sameSide(caster, unit)) continue;
    if (canCastAt(caster, tactic, unit.pos, ctx)) cells.push(unit.pos);
  }
  return cells;
}

/** Cells covered by a tactic's AoE footprint when aimed at `target`. */
export function tacticAreaCells(
  caster: Unit,
  tactic: TacticDef,
  target: Cell,
  grid: Grid,
): Cell[] {
  const inBoundsCell = (c: Cell) =>
    c.x >= 0 && c.y >= 0 && c.x < grid.cols && c.y < grid.rows;

  if (tactic.target === 'self') return [caster.pos];
  switch (tactic.area) {
    case 'single':
      return inBoundsCell(target) ? [target] : [];
    case 'cross':
      return [
        target,
        { x: target.x + 1, y: target.y },
        { x: target.x - 1, y: target.y },
        { x: target.x, y: target.y + 1 },
        { x: target.x, y: target.y - 1 },
      ].filter(inBoundsCell);
    case 'square3':
      return ring(grid, target, 0, 1);
    case 'line':
      return lineBetween(caster.pos, target).filter(inBoundsCell);
    case 'all':
    default:
      return inBoundsCell(target) ? [target] : [];
  }
}

function affectedUnits(
  caster: Unit,
  tactic: TacticDef,
  target: Cell,
  ctx: TacticContext,
): Unit[] {
  const alive = ctx.units.filter((unit) => unit.hp > 0);
  const targetUnit = alive.find(
    (unit) => unit.pos.x === target.x && unit.pos.y === target.y,
  );

  if (tactic.target === 'self') return [caster];
  if (tactic.target === 'allEnemies') {
    return alive.filter(
      (unit) => !sameSide(caster, unit) && unit.faction !== 'ally',
    );
  }

  let cells: Cell[];
  switch (tactic.area) {
    case 'single':
      cells = targetUnit ? [target] : [];
      break;
    case 'cross':
      cells = [
        target,
        { x: target.x + 1, y: target.y },
        { x: target.x - 1, y: target.y },
        { x: target.x, y: target.y + 1 },
        { x: target.x, y: target.y - 1 },
      ];
      break;
    case 'square3':
      cells = ring(ctx.grid, target, 0, 1);
      break;
    case 'line':
      cells = lineBetween(caster.pos, target);
      break;
    case 'all':
      cells = alive.map((unit) => unit.pos);
      break;
    default:
      cells = [target];
  }

  const cellKeys = new Set(cells.map((cell) => `${cell.x},${cell.y}`));
  return alive.filter((unit) => {
    if (!cellKeys.has(`${unit.pos.x},${unit.pos.y}`)) return false;
    if (tactic.target === 'enemy') return !sameSide(caster, unit);
    if (tactic.target === 'ally') return sameSide(caster, unit);
    if (tactic.target === 'tile') return true;
    return true;
  });
}

function healAmount(caster: Unit, kind: string | undefined): number {
  const mag = abilities(caster).mag;
  switch (kind) {
    case 'large':
      return Math.floor(70 + mag / 2);
    case 'area':
      return Math.floor(20 + mag / 4);
    case 'all':
      return Math.floor(30 + mag / 5);
    default:
      return Math.floor(40 + mag / 10);
  }
}

function itemDamageMultiplier(caster: Unit, tactic: TacticDef): number {
  const bonuses = unitEffects(caster).tacticDamageBonus ?? [];
  let multiplier = 1;
  for (const bonus of bonuses) {
    if (bonus.category === tactic.category) multiplier *= bonus.multiplier;
  }
  return multiplier;
}

export function resolveTactic(
  caster: Unit,
  tactic: TacticDef,
  target: Cell,
  ctx: TacticContext,
): TacticOutcome {
  const outcome: TacticOutcome = {
    tacticId: tactic.id,
    casterUid: caster.uid,
    target,
    results: [],
    log: [],
  };

  const cost = mpCost(caster, tactic);
  caster.mp = Math.max(0, caster.mp - cost);

  const casterAbilities = abilities(caster);
  const hitBonus = unitEffects(caster).tacticHitBonus ?? 0;
  const targets = affectedUnits(caster, tactic, target, ctx);
  const isOffensive =
    tactic.effect.kind === 'damage' ||
    tactic.effect.kind === 'drain' ||
    tactic.effect.kind === 'debuff' ||
    tactic.effect.kind === 'status';

  for (const unit of targets) {
    const patch: TacticEffectResult = { unitUid: unit.uid, hit: true };

    if (tactic.effect.kind === 'weather') {
      if (tactic.effect.weather) outcome.weatherSet = tactic.effect.weather;
      continue;
    }

    if (tactic.effect.kind === 'summon') {
      // Simplified four-god handling: area damage / heal / status.
      if (tactic.effect.summon === 'baihu') {
        patch.heal = healAmount(caster, 'all');
        healUnit(unit, patch.heal);
        clearStatuses(unit);
        patch.cleansed = true;
      } else if (tactic.effect.summon === 'xuanwu') {
        patch.damage = Math.max(
          1,
          Math.floor((casterAbilities.mag + caster.level) / 3),
        );
        applyMagicDamage(unit, patch.damage, 0);
        if (ctx.rng.chance(40)) {
          addStatus(unit, ctx.rng.pick(['confuse', 'paralyze', 'poison'] as StatusId[]));
          patch.statuses = [unit.statuses[unit.statuses.length - 1]];
        }
      } else {
        patch.damage = Math.max(
          1,
          Math.floor((casterAbilities.mag + caster.level) / 2),
        );
        applyMagicDamage(unit, patch.damage, 0);
      }
      outcome.results.push(patch);
      continue;
    }

    if (tactic.effect.kind === 'heal') {
      if (tactic.effect.cleanse) {
        clearStatuses(unit);
        patch.cleansed = true;
      }
      if (tactic.effect.healKind === 'mp') {
        patch.heal = restoreMp(unit, 24);
      } else {
        patch.heal = healUnit(unit, healAmount(caster, tactic.effect.healKind));
      }
      outcome.results.push(patch);
      continue;
    }

    if (tactic.effect.kind === 'buff') {
      unit.buffs.push({
        id: tactic.id,
        stat: tactic.effect.stat,
        amount: tactic.effect.amount ?? 0.2,
        turns: tactic.effect.turns ?? 3,
        sourceTacticId: tactic.id,
      });
      patch.buffed = true;
      outcome.results.push(patch);
      continue;
    }

    if (tactic.effect.kind === 'special' && tactic.effect.extraTurn) {
      unit.acted = false;
      patch.extraTurn = true;
      outcome.results.push(patch);
      continue;
    }

    // Offensive tactics: success roll.
    const targetAbilities = abilities(unit);
    const resist = unitEffects(unit).tacticResist ?? 0;
    const success = tacticSuccess(
      tactic.accuracy,
      casterAbilities.mag,
      casterAbilities.mor,
      targetAbilities.mag,
      targetAbilities.mor,
      hitBonus,
      resist,
    );
    patch.hit = ctx.rng.chance(success);

    if (!patch.hit) {
      outcome.results.push(patch);
      continue;
    }

    if (tactic.effect.kind === 'damage' || tactic.effect.kind === 'drain') {
      const damage = tacticDamage({
        casterMag: casterAbilities.mag,
        targetMag: targetAbilities.mag,
        casterLevel: caster.level,
        typeMultiplier: tacticTypeMultiplier(familyOf(unit)),
        itemMultiplier: itemDamageMultiplier(caster, tactic),
        power: tactic.effect.power ?? 0.7,
        resistFraction: resist,
        jitter: ctx.rng.int(-2, 4),
      });
      const application = applyMagicDamage(unit, damage, resist);
      patch.damage = application.hpLost + application.mpLost;
      if (tactic.effect.kind === 'drain') {
        patch.heal = healUnit(caster, patch.damage);
      }
    }

    if (tactic.effect.kind === 'debuff') {
      unit.buffs.push({
        id: tactic.id,
        stat: tactic.effect.stat,
        amount: -(Math.abs(tactic.effect.amount ?? 0.3)),
        turns: tactic.effect.turns ?? 3,
        sourceTacticId: tactic.id,
      });
      patch.buffed = true;
    }

    if (tactic.effect.status) {
      const chance = tactic.effect.statusChance ?? 1;
      if (ctx.rng.chance(chance * 100)) {
        addStatus(unit, tactic.effect.status);
        patch.statuses = [tactic.effect.status];
      }
    }

    if (tactic.effect.kind === 'special' && tactic.effect.special === 'retreat') {
      if (!unit.commander && ctx.rng.chance(5)) {
        unit.hp = 0;
        patch.damage = (patch.damage ?? 0) + 1;
        outcome.log.push(`${unit.name} 被迫撤退！`);
      }
    }

    if (tactic.effect.special === 'absorbMp') {
      const drained = Math.min(unit.mp, 20);
      unit.mp -= drained;
      restoreMp(caster, drained);
      patch.damage = (patch.damage ?? 0) + drained;
    }

    outcome.results.push(patch);
  }

  return outcome;
}
