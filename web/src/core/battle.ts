/**
 * Battle state machine: deployment, turn phases, movement, attacks, tactics,
 * AI phases, stage events, victory/defeat.
 */
import { CLASSES_BY_ID, ITEMS_BY_ID, TERRAIN_BY_CHAR, TACTICS_BY_ID } from '../data';
import { findStageDuel, type DuelDef } from '../data/duels';
import { planAiTurn, type AiAction } from './ai';
import {
  applyDamage,
  canTargetCell,
  grantEquipmentExp,
  previewAttack,
  resolveAttack,
  type CombatContext,
} from './combat';
import {
  expForHit,
  expForKill,
} from './formulas';
import {
  attackRangeCells,
  buildGrid,
  cellKey,
  chebyshev,
  inBounds,
  ring,
  type Grid,
} from './grid';
import { computeReachable, type Reach, type WalkContext } from './pathfinding';
import { Rng } from './rng';
import { resolveTactic, tacticAreaCells, tacticCost, validTacticCells, canCastAt } from './tactics';
import { moveCostFor } from './terrain';
import type {
  BattleEvent,
  BattleStatus,
  Cell,
  CombatPreview,
  CombatResult,
  DialogueLine,
  Difficulty,
  StageDef,
  StageEvent,
  StatusId,
  TacticDef,
  TerrainDef,
  Unit,
  Weather,
} from './types';
import {
  abilities,
  addStatus,
  canAct,
  classOf,
  clearStatuses,
  familyOf,
  gainExp,
  healUnit,
  isAlive,
  itemOf,
  materializeUnit,
  moveRangeOf,
  nextUid,
  recomputeVitals,
  unitEffects,
  unitTactics,
} from './unit';

export interface BattleDeployment {
  unit: Unit;
  cell: Cell;
}

export interface BattleOptions {
  stage: StageDef;
  /** Player units with their assigned deployment slot. */
  deployments: BattleDeployment[];
  seed?: number;
  ambition?: number;
  difficulty?: Difficulty;
  /** Skip intro, in-battle event, and outro dialogues (used by debug quick-battle mode). */
  skipDialogue?: boolean;
}

export interface BattleStarSummary {
  stars: number;
  parTurns: number;
  fastClear: boolean;
  zeroRetreats: boolean;
}

export interface ActiveDuel {
  duel: DuelDef;
  weiUnit: Unit;
  enemyUnit: Unit;
}

export interface BattleOutcome {
  kind: 'victory' | 'defeat';
  turns: number;
  loot: string[];
  reason?: string;
}

export class Battle {
  readonly stage: StageDef;
  readonly grid: Grid;
  readonly rng: Rng;
  readonly units: Unit[] = [];
  readonly loot: string[] = [];
  readonly log: string[] = [];
  readonly ambition: number;
  readonly difficulty: Difficulty;
  readonly skipDialogue: boolean;
  bonusGold = 0;
  pendingDuel: ActiveDuel | null = null;
  private readonly treasureSpots = new Map<string, { itemId?: string; gold?: number; label: string }>();
  private readonly firedDuels = new Set<string>();

  turn = 1;
  phase: BattleStatus = 'player';
  weather: Weather;
  version = 0;
  pendingDialogue: DialogueLine[] = [];
  dialogueIndex = 0;
  outcome: BattleOutcome | null = null;
  private readonly eventHistory: BattleEvent[] = [];
  private readonly firedEvents = new Set<string>();
  /** AI units still waiting to act this phase (allies first, then enemies). */
  private aiQueue: Unit[] = [];
  private aiFaction: 'ally' | 'enemy' | null = null;
  /** A move already animated; its action waits for the next AI step (after the animation). */
  private pendingAi: { unit: Unit; action: AiAction } | null = null;

  constructor(options: BattleOptions) {
    this.stage = options.stage;
    this.grid = buildGrid(options.stage, TERRAIN_BY_CHAR);
    this.rng = new Rng(options.seed ?? 0x51a0c0de);
    this.weather = options.stage.weather ?? 'sunny';
    this.ambition = options.ambition ?? 50;
    this.difficulty = options.difficulty ?? 'normal';
    this.skipDialogue = !!options.skipDialogue;

    // Populate searchable battlefield supply/treasure spots on treasure/camp/house tiles
    const lootCycle: Array<{ itemId?: string; gold?: number; label: string }> = [
      { itemId: 'restore-bean', label: '恢复用豆' },
      { gold: 80, label: '军资 80 金' },
      { itemId: 'mystery-water', label: '神秘水' },
      { itemId: 'restore-rice', label: '恢复用米' },
      { itemId: 'str-fruit', label: '武力果' },
    ];
    let spotIdx = 0;
    for (let y = 0; y < this.grid.rows; y += 1) {
      for (let x = 0; x < this.grid.cols; x += 1) {
        const tid = this.grid.cells[y][x].id;
        if (tid === 'treasure') {
          this.treasureSpots.set(cellKey({ x, y }), { itemId: 'str-fruit', label: '武力果' });
        } else if (tid === 'camp' || tid === 'house') {
          const reward = lootCycle[spotIdx % lootCycle.length];
          spotIdx += 1;
          this.treasureSpots.set(cellKey({ x, y }), reward);
        }
      }
    }

    // Player deployment.
    for (const deployment of options.deployments) {
      const unit = deployment.unit;
      unit.faction = 'cao';
      unit.acted = false;
      unit.moved = false;
      unit.lastPath = undefined;
      this.addUnit(unit, deployment.cell);
    }

    // Enemies (scaled by difficulty tier: normal +0, hard +1, nightmare +2).
    const diffBonus = this.difficulty === 'nightmare' ? 2 : this.difficulty === 'hard' ? 1 : 0;
    for (const spawn of options.stage.enemies) {
      const baseLevel = spawn.level ?? 3;
      this.spawnUnit(spawn.unitId, spawn.cell, {
        level: baseLevel + diffBonus,
        faction: 'enemy',
        ai: spawn.ai,
      });
    }

    // Allied NPCs.
    for (const spawn of options.stage.allies ?? []) {
      this.spawnUnit(spawn.unitId, spawn.cell, {
        level: spawn.level,
        faction: 'ally',
        ai: spawn.ai ?? 'ally',
      });
    }

    // Story intro plays before the in-battle event dialogue.
    if (!this.skipDialogue && options.stage.intro?.length) {
      this.pendingDialogue.push(...options.stage.intro);
    }

    this.pushLog(`第 ${this.turn} 回合开始。`);
    this.triggerEvent('battleStart');
  }

  // -------------------------------------------------------------------------
  // Spawning / occupancy
  // -------------------------------------------------------------------------

  /** Spawn a unit, nudging it to the nearest free tile if the target is occupied. */
  spawnUnit(
    defId: string,
    cell: Cell,
    options: { level?: number; faction?: Unit['faction']; ai?: Unit['ai'] } = {},
  ): Unit {
    const unit = materializeUnit(defId, {
      level: options.level,
      faction: options.faction ?? 'enemy',
      ai: options.ai,
      pos: cell,
    });
    this.addUnit(unit, cell);
    this.emit({ type: 'spawn', unitUid: unit.uid });
    return unit;
  }

  private addUnit(unit: Unit, desired: Cell): void {
    const cell = this.findFreeCell(desired);
    unit.pos = { ...cell };
    this.units.push(unit);
    if (cell.x !== desired.x || cell.y !== desired.y) {
      this.pushLog(`${unit.name} 被安置在空位 (${cell.x + 1}, ${cell.y + 1})。`);
    }
  }

  private isCellFree(cell: Cell): boolean {
    if (!inBounds(this.grid, cell)) return false;
    if (this.terrainAt(cell).blocked) return false;
    return !this.unitAt(cell);
  }

  private findFreeCell(desired: Cell): Cell {
    if (this.isCellFree(desired)) return desired;
    for (let radius = 1; radius <= 8; radius += 1) {
      const candidates = ring(this.grid, desired, radius, radius)
        .filter((cell) => this.isCellFree(cell))
        .sort(
          (a, b) =>
            Math.abs(a.x - desired.x) + Math.abs(a.y - desired.y) -
            (Math.abs(b.x - desired.x) + Math.abs(b.y - desired.y)),
        );
      if (candidates.length) return candidates[0];
    }
    return desired;
  }

  /** Throws when two living units share a tile (invariant used by tests). */
  assertUniquePositions(): void {
    const seen = new Map<string, string>();
    for (const unit of this.activeUnits) {
      const key = cellKey(unit.pos);
      const previous = seen.get(key);
      if (previous) {
        throw new Error(`Overlap at ${key}: ${previous} and ${unit.name}`);
      }
      seen.set(key, unit.name);
    }
  }

  // -------------------------------------------------------------------------
  // Queries
  // -------------------------------------------------------------------------

  get activeUnits(): Unit[] {
    return this.units.filter((unit) => unit.hp > 0);
  }

  unitsOf(faction: Unit['faction']): Unit[] {
    return this.activeUnits.filter((unit) => unit.faction === faction);
  }

  unitAt(cell: Cell): Unit | undefined {
    return this.units.find(
      (unit) => unit.hp > 0 && unit.pos.x === cell.x && unit.pos.y === cell.y,
    );
  }

  terrainAt(cell: Cell): TerrainDef {
    return this.grid.cells[cell.y]?.[cell.x] ?? this.grid.cells[0][0];
  }

  get playerCommander(): Unit | undefined {
    return this.units.find(
      (unit) => unit.faction === 'cao' && unit.commander && unit.hp > 0,
    );
  }

  get combatContext(): CombatContext {
    return { rng: this.rng, terrainAt: (cell) => this.terrainAt(cell) };
  }

  moveContext(unit: Unit): WalkContext {
    const effects = unitEffects(unit);
    return {
      grid: this.grid,
      maxMove: moveRangeOf(unit),
      canEnter: (cell) => {
        if (!inBounds(this.grid, cell)) return false;
        const terrain = this.terrainAt(cell);
        if (terrain.blocked) return false;
        const occupant = this.unitAt(cell);
        if (!occupant) return true;
        if (occupant.uid === unit.uid) return true;
        if (effects.ignoreBlocking) return true;
        return occupant.faction === unit.faction || occupant.faction === 'cao'
          ? true
          : false;
      },
      canEnd: (cell) => {
        if (!inBounds(this.grid, cell)) return false;
        const terrain = this.terrainAt(cell);
        if (terrain.blocked) return false;
        const occupant = this.unitAt(cell);
        return !occupant || occupant.uid === unit.uid;
      },
      moveCost: (cell) => moveCostFor(this.terrainAt(cell), familyOf(unit)),
    };
  }

  reachable(unit: Unit): Map<string, Reach> {
    if (unit.moved) return new Map();
    return computeReachable(this.moveContext(unit), unit.pos);
  }

  canActivate(unit: Unit): boolean {
    return (
      this.phase === 'player' &&
      unit.faction === 'cao' &&
      unit.hp > 0 &&
      !unit.acted &&
      canAct(unit)
    );
  }

  attackTargets(unit: Unit): Unit[] {
    return this.activeUnits.filter(
      (other) =>
        other.faction !== unit.faction &&
        (other.faction === 'enemy' || unit.faction === 'enemy'
          ? true
          : false) &&
        canTargetCell(unit, other),
    );
  }

  tacticsAvailable(unit: Unit): TacticDef[] {
    return unitTactics(unit);
  }

  tacticCells(unit: Unit, tactic: TacticDef): Cell[] {
    return validTacticCells(unit, tactic, {
      units: this.units,
      grid: this.grid,
      terrainAt: (cell) => this.terrainAt(cell),
      weather: this.weather,
      rng: this.rng,
    });
  }

  tacticFootprint(unit: Unit, tactic: TacticDef, target: Cell): Cell[] {
    if (tactic.target === 'allEnemies' || tactic.area === 'all') {
      return this.activeUnits
        .filter((other) => other.faction === 'enemy')
        .map((other) => other.pos);
    }
    return tacticAreaCells(unit, tactic, target, this.grid);
  }

  /** Union of cells that any living enemy can attack on its next turn. */
  enemyThreatCells(): Set<string> {
    const threat = new Set<string>();
    for (const enemy of this.unitsOf('enemy')) {
      const cls = classOf(enemy);
      const maxR = cls.range.max + (unitEffects(enemy).rangeBonus ?? 0);
      const reach = computeReachable(this.moveContext(enemy), enemy.pos);
      const origins: Cell[] = [enemy.pos];
      for (const entry of reach.values()) {
        origins.push(entry.cell);
      }
      for (const origin of origins) {
        for (const cell of attackRangeCells(this.grid, origin, cls.range.min, maxR, cls.directions)) {
          threat.add(cellKey(cell));
        }
      }
    }
    return threat;
  }

  /** Read-only event stream for renderer animations & SFX. */
  get events(): readonly BattleEvent[] {
    return this.eventHistory;
  }

  /** Unclaimed searchable battlefield supply/treasure tile keys. */
  unclaimedTreasureCells(): Set<string> {
    return new Set(this.treasureSpots.keys());
  }

  /** Claim hidden loot if a Wei unit finishes an action on an unclaimed spot. */
  private claimTreasureIfAny(unit: Unit): void {
    if (unit.faction !== 'cao' || unit.hp <= 0) return;
    const key = cellKey(unit.pos);
    const spot = this.treasureSpots.get(key);
    if (!spot) return;
    this.treasureSpots.delete(key);
    if (spot.itemId) this.loot.push(spot.itemId);
    if (spot.gold) this.bonusGold += spot.gold;
    const msg = `【寻宝】${unit.name} 寻获 ${spot.label}！`;
    this.log.push(msg);
    if (this.log.length > 200) this.log.shift();
    this.emit({ type: 'log', unitUid: unit.uid, message: msg });
  }

  /** Check & resolve a one-time historical officer duel when iconic rivals fight. */
  private maybeTriggerDuel(attacker: Unit, defender: Unit): void {
    const duel = findStageDuel(this.stage.id, attacker, defender);
    if (!duel || this.firedDuels.has(duel.id)) return;
    const weiUnit = attacker.faction === 'cao' ? attacker : defender;
    const enemyUnit = attacker.faction === 'enemy' ? attacker : defender;
    if (weiUnit.hp <= 0 || enemyUnit.hp <= 0) return;
    this.firedDuels.add(duel.id);
    applyDamage(enemyUnit, duel.bonusDamage);
    gainExp(weiUnit, duel.bonusExp);
    this.pendingDuel = { duel, weiUnit, enemyUnit };
    this.pushLog(`【单挑】${duel.title}：${weiUnit.name} 力压 ${enemyUnit.name}（额外 ${duel.bonusDamage} 伤害）！`);
  }

  clearDuel(): void {
    this.pendingDuel = null;
    this.version += 1;
  }

  /** 3-star challenge rating for the current stage. */
  starSummary(): BattleStarSummary {
    const parTurns = 10;
    const fastClear = this.turn <= parTurns;
    const zeroRetreats = this.units
      .filter((u) => u.faction === 'cao')
      .every((u) => u.hp > 0);
    const won = this.phase === 'victory';
    const stars = won ? 1 + (fastClear ? 1 : 0) + (zeroRetreats ? 1 : 0) : 0;
    return { stars, parTurns, fastClear, zeroRetreats };
  }

  preview(attacker: Unit, defender: Unit): CombatPreview {
    return previewAttack(attacker, defender, this.combatContext);
  }

  // -------------------------------------------------------------------------
  // Player / AI actions
  // -------------------------------------------------------------------------

  moveUnit(unit: Unit, target: Cell): boolean {
    if (unit.hp <= 0 || unit.moved) return false;
    const occupant = this.unitAt(target);
    if (occupant && occupant.uid !== unit.uid) return false;
    const reachable = this.reachable(unit);
    const reach = reachable.get(cellKey(target));
    if (!reach) return false;
    unit.pos = { x: target.x, y: target.y };
    unit.moved = true;
    unit.lastPath = reach.path.map((step) => ({ x: step.x, y: step.y }));
    this.emit({ type: 'move', unitUid: unit.uid });
    return true;
  }

  /** Undo a player unit's move before an action has been committed. */
  undoMove(unit: Unit, origin: Cell): boolean {
    if (unit.hp <= 0 || unit.acted || !unit.moved) return false;
    if (!inBounds(this.grid, origin)) return false;
    const occupant = this.unitAt(origin);
    if (occupant && occupant.uid !== unit.uid) return false;
    unit.pos = { x: origin.x, y: origin.y };
    unit.moved = false;
    unit.lastPath = undefined;
    this.emit({ type: 'move', unitUid: unit.uid });
    return true;
  }

  attack(attacker: Unit, defender: Unit): CombatResult | null {
    if (attacker.hp <= 0 || defender.hp <= 0) return null;
    if (attacker.acted) return null;
    if (!canTargetCell(attacker, defender)) return null;

    const result = resolveAttack(attacker, defender, this.combatContext);
    attacker.acted = true;
    grantEquipmentExp(attacker, defender, result.hit);

    const attackerExp = result.defenderDead
      ? expForKill(attacker.level, defender.level)
      : expForHit(attacker.level, defender.level);
    gainExp(attacker, attackerExp);

    if (result.counter) {
      gainExp(defender, expForHit(defender.level, attacker.level));
    }

    this.pushLog(
      `${attacker.name} 攻击 ${defender.name}：` +
        (result.hit ? `${result.damage} 伤害` : '未命中') +
        (result.crit ? '（会心）' : '') +
        (result.combo ? '（连击）' : '') +
        (result.counter ? `，遭反击 ${result.counterDamage}` : ''),
    );

    this.emit({ type: 'attack', unitUid: attacker.uid, targetUid: defender.uid, data: result });
    this.maybeTriggerDuel(attacker, defender);
    this.claimTreasureIfAny(attacker);
    this.processDeaths();
    this.checkOutcome();
    return result;
  }

  castTactic(caster: Unit, tacticId: string, target: Cell): boolean {
    if (caster.hp <= 0 || caster.acted) return false;
    const tactic = TACTICS_BY_ID[tacticId];
    if (!tactic) return false;
    if (!unitTactics(caster).some((entry) => entry.id === tacticId)) return false;

    const context = {
      units: this.units,
      grid: this.grid,
      terrainAt: (cell: Cell) => this.terrainAt(cell),
      weather: this.weather,
      rng: this.rng,
    };
    if (!canCastAt(caster, tactic, target, context)) return false;

    const outcome = resolveTactic(caster, tactic, target, context);
    caster.acted = true;
    gainExp(caster, 4);
    if (outcome.weatherSet) this.weather = outcome.weatherSet;

    const totalDamage = outcome.results.reduce(
      (sum, entry) => sum + (entry.damage ?? 0),
      0,
    );
    const totalHeal = outcome.results.reduce(
      (sum, entry) => sum + (entry.heal ?? 0),
      0,
    );
    this.pushLog(
      `${caster.name} 使用「${tactic.name}」` +
        (totalDamage ? `，造成 ${totalDamage} 伤害` : '') +
        (totalHeal ? `，回复 ${totalHeal}` : ''),
    );
    this.emit({
      type: 'tactic',
      unitUid: caster.uid,
      data: outcome,
    });
    this.claimTreasureIfAny(caster);
    this.processDeaths();
    this.checkOutcome();
    return true;
  }

  useConsumable(unit: Unit, itemId: string): boolean {
    if (unit.hp <= 0 || unit.acted) return false;
    const item = ITEMS_BY_ID[itemId];
    if (!item?.consume) return false;
    if (item.consume.hp) healUnit(unit, item.consume.hp);
    if (item.consume.mp) {
      unit.mp = Math.min(unit.maxMp, unit.mp + item.consume.mp);
    }
    if (item.consume.cureAll) clearStatuses(unit);
    if (item.consume.cure) {
      for (const status of item.consume.cure) {
        unit.statuses = unit.statuses.filter((entry) => entry !== status);
      }
    }
    unit.acted = true;
    this.claimTreasureIfAny(unit);
    this.emit({ type: 'unitActed', unitUid: unit.uid });
    return true;
  }

  wait(unit: Unit): void {
    unit.acted = true;
    this.claimTreasureIfAny(unit);
    this.emit({ type: 'unitActed', unitUid: unit.uid });
  }

  canPromote(unit: Unit): boolean {
    const cls = classOf(unit);
    if (cls.tier >= 3) return false;
    if (cls.tier === 1) return unit.level >= 15 && unit.promotions < 1;
    return unit.level >= 30 && unit.promotions < 2;
  }

  /** Begin the AI phases: allied NPCs act first, then enemies, one unit at a time. */
  endPlayerTurn(): void {
    if (this.phase !== 'player') return;
    if (this.checkOutcome()) return;
    this.emit({ type: 'turnEnd' });
    this.beginAiPhase();
  }

  get aiUnitsPending(): boolean {
    return this.aiQueue.length > 0 || this.aiFaction !== null;
  }

  private beginAiPhase(): void {
    const allies = this.unitsOf('ally');
    const enemies = this.unitsOf('enemy');
    this.aiQueue = [];
    if (allies.length) {
      this.aiFaction = 'ally';
      this.phase = 'ally';
      this.aiQueue = [...allies];
    } else if (enemies.length) {
      this.aiFaction = 'enemy';
      this.phase = 'enemy';
      this.aiQueue = [...enemies];
    } else {
      this.aiFaction = null;
      this.startNewRound();
    }
  }

  /**
   * Execute exactly one AI unit's turn. Returns true while the AI phase continues
   * (i.e. the caller should schedule another step). Allied units go first.
   */
  stepAi(): boolean {
    if (this.phase !== 'ally' && this.phase !== 'enemy') return false;
    if (this.outcome) return false;

    // 1) Finish the action of a unit that already spent its step moving.
    if (this.pendingAi) {
      const { unit, action } = this.pendingAi;
      this.pendingAi = null;
      this.executeAiAction(unit, action);
      return this.finishAiUnit();
    }

    // 2) Switch from the ally phase to the enemy phase when the ally queue is empty.
    if (!this.aiQueue.length) {
      if (this.aiFaction === 'ally') {
        const enemies = this.unitsOf('enemy');
        if (enemies.length) {
          this.aiFaction = 'enemy';
          this.phase = 'enemy';
          this.aiQueue = [...enemies];
          return true;
        }
      }
      this.aiFaction = null;
      this.startNewRound();
      return false;
    }

    // 3) Pick the next living unit of the active faction.
    let unit: Unit | undefined;
    while (this.aiQueue.length) {
      const candidate = this.aiQueue.shift()!;
      const matchesFaction =
        (this.phase === 'ally' && candidate.faction === 'ally') ||
        (this.phase === 'enemy' && candidate.faction === 'enemy');
      if (candidate.hp > 0 && matchesFaction) {
        unit = candidate;
        break;
      }
    }
    if (!unit) return this.finishAiUnit();

    // 4) Plan. If the plan starts with a move, spend this step moving only; the
    //    action is executed on the next step (after the movement animation).
    const plan = planAiTurn(this, unit);
    if (plan.moveTo) {
      const moved = this.moveUnit(unit, plan.moveTo);
      this.pendingAi = {
        unit,
        action: plan.action ?? { kind: 'wait' },
      };
      if (!moved) {
        this.pendingAi = null;
        this.wait(unit);
        return this.finishAiUnit();
      }
      return true;
    }

    this.executeAiAction(unit, plan.action ?? { kind: 'wait' });
    return this.finishAiUnit();
  }

  private executeAiAction(unit: Unit, action: AiAction): void {
    if (unit.hp <= 0 || unit.acted) return;
    if (action.kind === 'attack') {
      const target = this.units.find(
        (entry) => entry.uid === action.targetUid && entry.hp > 0,
      );
      if (target) this.attack(unit, target);
    } else if (action.kind === 'tactic') {
      this.castTactic(unit, action.tacticId, action.target);
    }
    if (!unit.acted) this.wait(unit);
  }

  private finishAiUnit(): boolean {
    if (this.outcome) {
      this.aiQueue = [];
      this.aiFaction = null;
      this.pendingAi = null;
      return false;
    }
    if (!this.aiQueue.length) {
      if (this.aiFaction === 'ally') {
        const enemies = this.unitsOf('enemy');
        if (enemies.length) {
          this.aiFaction = 'enemy';
          this.phase = 'enemy';
          this.aiQueue = [...enemies];
          return true;
        }
      }
      this.aiFaction = null;
      this.startNewRound();
      return false;
    }
    return true;
  }

  /** Run the whole AI phase immediately (tests / auto-battle). */
  runAllAi(): void {
    let guard = 0;
    while (this.stepAi()) {
      guard += 1;
      if (guard > 1000) break;
    }
  }

  private startNewRound(): void {
    this.turn += 1;
    this.phase = 'player';
    this.tickRoundStart();
    for (const unit of this.activeUnits) {
      unit.acted = false;
      unit.moved = false;
    }
    this.triggerEvent('turnStart');
    this.pushLog(`第 ${this.turn} 回合开始。`);
    this.emit({ type: 'turnStart' });
    this.checkOutcome();
  }

  private tickRoundStart(): void {
    for (const unit of this.activeUnits) {
      if (unit.statuses.includes('poison')) {
        const damage = Math.max(1, Math.floor(unit.maxHp * 0.08));
        applyDamage(unit, damage);
        this.pushLog(`${unit.name} 中毒，损失 ${damage} HP。`);
      }
      unit.buffs = unit.buffs
        .map((buff) => ({ ...buff, turns: buff.turns - 1 }))
        .filter((buff) => buff.turns > 0);

      const terrain = this.terrainAt(unit.pos);
      if (terrain.healHp) healUnit(unit, terrain.healHp);
      if (terrain.healMp) unit.mp = Math.min(unit.maxMp, unit.mp + terrain.healMp);
      if (unitEffects(unit).cleansePerTurn) clearStatuses(unit);
      if (unitEffects(unit).healHpPerTurn) {
        healUnit(unit, Math.floor(unit.maxHp * (unitEffects(unit).healHpPerTurn ?? 0)));
      }
      if (unitEffects(unit).healMpPerTurn) {
        unit.mp = Math.min(
          unit.maxMp,
          unit.mp + (unitEffects(unit).healMpPerTurn ?? 0),
        );
      }
    }
    this.processDeaths();
  }

  // -------------------------------------------------------------------------
  // Events, deaths, outcome
  // -------------------------------------------------------------------------

  private processDeaths(): void {
    for (const unit of this.units) {
      if (unit.hp > 0) continue;
      if (this.firedEvents.has(`death:${unit.uid}`)) continue;
      this.firedEvents.add(`death:${unit.uid}`);
      this.pushLog(`${unit.name} 撤退。`);
      this.emit({ type: 'died', unitUid: unit.uid });
      this.triggerEvent('unitDeath', { unitId: unit.defId, unit });
    }
  }

  private triggerEvent(
    kind: StageEvent['trigger']['kind'],
    data: { unitId?: string; unit?: Unit } = {},
  ): void {
    for (const event of this.stage.events ?? []) {
      if (event.trigger.kind !== kind) continue;
      if (this.firedEvents.has(event.id)) continue;
      if (kind === 'turnStart' && event.trigger.turn !== this.turn) continue;
      if (
        (kind === 'unitDeath') &&
        event.trigger.unitId &&
        event.trigger.unitId !== data.unitId
      ) {
        continue;
      }
      this.firedEvents.add(event.id);
      if (!this.skipDialogue && event.dialogue?.length) {
        this.pendingDialogue.push(...event.dialogue);
        this.emit({ type: 'dialogue' });
      }
      for (const spawn of event.spawn ?? []) {
        this.spawnUnit(spawn.unitId, spawn.cell, {
          level: spawn.level,
          faction: 'enemy',
          ai: spawn.ai,
        });
      }
      if (event.loot?.length) this.loot.push(...event.loot);
    }
  }

  checkOutcome(): boolean {
    if (this.phase === 'victory' || this.phase === 'defeat') return true;

    const commander = this.playerCommander;
    if (!commander) {
      this.finish('defeat', '曹操撤退');
      return true;
    }

    const condition = this.stage.victory;
    const enemies = this.unitsOf('enemy');
    let won = false;
    switch (condition.kind) {
      case 'defeatAll':
        won = enemies.length === 0;
        break;
      case 'defeatBosses':
        won = (condition.unitIds ?? []).every((defId) =>
          this.units.every((unit) => unit.defId !== defId || unit.hp <= 0),
        );
        break;
      case 'defeatUnit':
        won = (condition.unitIds ?? []).some((defId) =>
          this.units.every((unit) => unit.defId !== defId || unit.hp <= 0),
        );
        break;
      case 'surviveTurns':
        won = this.turn > (condition.turns ?? 999);
        break;
      default:
        break;
    }

    if (won) {
      for (const item of this.stage.loot ?? []) this.loot.push(item);
      this.finish('victory');
      return true;
    }

    if (this.stage.defeat.kind === 'turnLimit' && this.turn > (this.stage.defeat.turns ?? 999)) {
      this.finish('defeat', '超过回合限制');
      return true;
    }
    return false;
  }

  private finish(kind: 'victory' | 'defeat', reason?: string): void {
    this.phase = kind;
    this.outcome = { kind, turns: this.turn, loot: [...this.loot], reason };
    this.pushLog(kind === 'victory' ? '战斗胜利！' : `战斗失败：${reason ?? ''}`);
    this.emit({ type: kind });
    if (!this.skipDialogue && this.stage.outro?.length) {
      this.pendingDialogue.push(...this.stage.outro);
      this.emit({ type: 'dialogue' });
    }
  }

  // -------------------------------------------------------------------------
  // Dialogue queue (driven by the React overlay)
  // -------------------------------------------------------------------------

  get currentDialogueLine(): DialogueLine | undefined {
    return this.pendingDialogue[this.dialogueIndex];
  }

  advanceDialogue(choiceIndex?: number): void {
    const line = this.currentDialogueLine;
    if (line?.choice && choiceIndex !== undefined) {
      // Ambition deltas are surfaced to the campaign by the UI.
    }
    this.dialogueIndex += 1;
    this.emit({ type: 'dialogue' });
  }

  clearDialogue(): void {
    if (this.dialogueIndex >= this.pendingDialogue.length) {
      this.pendingDialogue = [];
      this.dialogueIndex = 0;
    }
    this.emit({ type: 'dialogue' });
  }

  // -------------------------------------------------------------------------
  // Misc helpers used by AI
  // -------------------------------------------------------------------------

  nearestEnemy(unit: Unit): Unit | undefined {
    const hostiles = this.units.filter(
      (other) =>
        other.hp > 0 &&
        other.faction !== unit.faction &&
        (unit.faction === 'enemy' ? other.faction !== 'enemy' : other.faction === 'enemy'),
    );
    return hostiles.sort(
      (a, b) =>
        chebyshev(unit.pos, a.pos) - chebyshev(unit.pos, b.pos) ||
        a.hp - b.hp,
    )[0];
  }

  enemiesWithin(unit: Unit, range: number): Unit[] {
    return this.units.filter(
      (other) =>
        other.hp > 0 &&
        other.faction !== unit.faction &&
        (unit.faction === 'enemy' ? other.faction !== 'enemy' : other.faction === 'enemy') &&
        chebyshev(unit.pos, other.pos) <= range,
    );
  }

  cellsInRange(center: Cell, radius: number): Cell[] {
    return ring(this.grid, center, 0, radius);
  }

  attackPattern(unit: Unit): Cell[] {
    const cls = classOf(unit);
    return attackRangeCells(
      this.grid,
      unit.pos,
      cls.range.min,
      cls.range.max + (unitEffects(unit).rangeBonus ?? 0),
      cls.directions,
    );
  }

  emit(event: BattleEvent): void {
    this.eventHistory.push(event);
    this.version += 1;
  }

  pushLog(message: string): void {
    this.log.push(message);
    if (this.log.length > 200) this.log.shift();
    this.emit({ type: 'log', message });
  }
}
