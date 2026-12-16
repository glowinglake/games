/**
 * Runtime units: materialisation from data, derived stats, equipment, EXP,
 * promotions and tactic access.
 */
import {
  CLASSES_BY_ID,
  ITEMS_BY_ID,
  TACTICS_BY_ID,
  UNITS_BY_ID,
} from '../data';
import {
  abilityValue,
  computeHp,
  computeMp,
  effectiveGrade,
  EXP_PER_LEVEL,
  MAX_LEVEL,
  PROMOTE_LEVEL_2,
  PROMOTE_LEVEL_3,
} from './formulas';
import type {
  AiType,
  Cell,
  ClassDef,
  EquipState,
  Faction,
  Family,
  ItemDef,
  Stats,
  StatusId,
  TacticDef,
  Unit,
  UnitDef,
} from './types';

export interface AbilitySet {
  atk: number;
  mag: number;
  def: number;
  spd: number;
  mor: number;
}

export interface BonusSet {
  atk: number;
  def: number;
  mag: number;
  spd: number;
  mor: number;
  hp: number;
  mp: number;
}

const BONUS_KEYS = ['atk', 'def', 'mag', 'spd', 'mor', 'hp', 'mp'] as const;

let uidCounter = 0;
export function resetUidCounter(): void {
  uidCounter = 0;
}
export function nextUid(defId: string): string {
  uidCounter += 1;
  return `${defId}-${uidCounter}`;
}

export function classOf(unit: Pick<Unit, 'classId'>): ClassDef {
  const cls = CLASSES_BY_ID[unit.classId];
  if (!cls) throw new Error(`Unknown class "${unit.classId}"`);
  return cls;
}

export function itemOf(id: string): ItemDef | undefined {
  return ITEMS_BY_ID[id];
}

/** Flat bonus of a single piece of equipment at its current level. */
export function equipmentBonus(equip: EquipState | undefined): BonusSet {
  const total: BonusSet = { atk: 0, def: 0, mag: 0, spd: 0, mor: 0, hp: 0, mp: 0 };
  if (!equip) return total;
  const item = ITEMS_BY_ID[equip.itemId];
  if (!item) return total;
  const base = item.bonus ?? {};
  const per = item.bonusPerLevel ?? {};
  for (const key of BONUS_KEYS) {
    total[key] +=
      ((base as Record<string, number | undefined>)[key] ?? 0) +
      ((per as Record<string, number | undefined>)[key] ?? 0) * Math.max(0, equip.level - 1);
  }
  return total;
}

export function equipBonuses(unit: Unit): BonusSet {
  const total: BonusSet = { atk: 0, def: 0, mag: 0, spd: 0, mor: 0, hp: 0, mp: 0 };
  for (const slot of ['weapon', 'armor', 'accessory'] as const) {
    const bonus = equipmentBonus(unit.equip[slot]);
    for (const key of BONUS_KEYS) total[key] += bonus[key];
  }
  return total;
}

export function baseAbilities(unit: Unit): AbilitySet {
  const cls = classOf(unit);
  const eb = equipBonuses(unit);
  const stats = unit.stats;
  return {
    atk: abilityValue(
      stats.str,
      effectiveGrade(cls.grades.atk, stats.str),
      unit.level,
      eb.atk,
    ),
    mag: abilityValue(
      stats.int,
      effectiveGrade(cls.grades.mag, stats.int),
      unit.level,
      eb.mag,
    ),
    def: abilityValue(
      stats.lead,
      effectiveGrade(cls.grades.def, stats.lead),
      unit.level,
      eb.def,
    ),
    spd: abilityValue(
      stats.agi,
      effectiveGrade(cls.grades.spd, stats.agi),
      unit.level,
      eb.spd,
    ),
    mor: abilityValue(
      stats.luck,
      effectiveGrade(cls.grades.mor, stats.luck),
      unit.level,
      eb.mor,
    ),
  };
}

/** Abilities with active buffs/debuffs applied (additive percentages). */
export function abilities(unit: Unit): AbilitySet {
  const base = baseAbilities(unit);
  const modifiers: Record<string, number> = { atk: 0, mag: 0, def: 0, spd: 0, mor: 0 };
  for (const buff of unit.buffs) {
    if (!buff.stat) continue;
    modifiers[buff.stat] += buff.amount;
  }
  for (const key of Object.keys(base) as Array<keyof AbilitySet>) {
    base[key] = Math.max(1, Math.floor(base[key] * (1 + modifiers[key])));
  }
  return base;
}

export function recomputeVitals(unit: Unit, opts: { keepRatio?: boolean } = {}): void {
  const cls = classOf(unit);
  const eb = equipBonuses(unit);
  const isEnemy = unit.faction === 'enemy';
  const oldMaxHp = unit.maxHp;
  const oldMaxMp = unit.maxMp;
  unit.maxHp = Math.max(
    1,
    computeHp(cls.hp.base, cls.hp.growth, unit.level, unit.promotions, eb.hp, isEnemy),
  );
  unit.maxMp = Math.max(
    0,
    computeMp(cls.mp.base, cls.mp.growth, unit.level, unit.promotions, eb.mp, isEnemy),
  );
  if (opts.keepRatio) {
    const ratioHp = oldMaxHp > 0 ? unit.hp / oldMaxHp : 1;
    const ratioMp = oldMaxMp > 0 ? unit.mp / oldMaxMp : 1;
    unit.hp = Math.max(1, Math.round(unit.maxHp * ratioHp));
    unit.mp = Math.round(unit.maxMp * ratioMp);
  } else {
    unit.hp = Math.min(unit.hp, unit.maxHp);
    unit.mp = Math.min(unit.mp, unit.maxMp);
  }
}

export interface MaterializeOptions {
  uid?: string;
  level?: number;
  faction?: Faction;
  ai?: AiType;
  pos?: Cell;
  promotions?: number;
  equip?: Unit['equip'];
}

export function materializeUnit(
  defId: string,
  options: MaterializeOptions = {},
): Unit {
  const def: UnitDef | undefined = UNITS_BY_ID[defId];
  if (!def) throw new Error(`Unknown unit "${defId}"`);
  const level = Math.max(1, options.level ?? def.level ?? 3);
  const faction: Faction = options.faction ?? def.faction ?? 'enemy';
  const promotions = Math.max(0, options.promotions ?? 0);

  let classId = def.classId;
  if (promotions > 0) {
    const baseClass = CLASSES_BY_ID[classId];
    const targetTier = Math.min(3, baseClass.tier + promotions);
    const target = Object.values(CLASSES_BY_ID).find(
      (cls) => cls.lineId === baseClass.lineId && cls.tier === targetTier,
    );
    if (target) classId = target.id;
  }

  const equip: Unit['equip'] = options.equip ?? {
    weapon: def.equip?.weapon
      ? { itemId: def.equip.weapon, level: 1, exp: 0 }
      : undefined,
    armor: def.equip?.armor
      ? { itemId: def.equip.armor, level: 1, exp: 0 }
      : undefined,
    accessory: def.equip?.accessory
      ? { itemId: def.equip.accessory, level: 1, exp: 0 }
      : undefined,
  };

  const unit: Unit = {
    uid: options.uid ?? nextUid(defId),
    defId,
    name: def.name,
    classId,
    faction,
    level,
    exp: 0,
    stats: { ...def.stats },
    promotions,
    hp: 1,
    maxHp: 1,
    mp: 0,
    maxMp: 0,
    pos: options.pos ?? { x: 0, y: 0 },
    acted: false,
    statuses: [],
    buffs: [],
    equip,
    ai: options.ai ?? def.ai ?? 'aggressive',
    commander: def.commander ?? false,
    spriteKey: `${faction}-${classOf({ classId }).family}`,
  };

  recomputeVitals(unit, { keepRatio: false });
  unit.hp = unit.maxHp;
  unit.mp = unit.maxMp;
  return unit;
}

export function unitTactics(unit: Unit): TacticDef[] {
  const cls = classOf(unit);
  // Promotions keep every tactic learned along the class line (learn levels are
  // absolute, e.g. 策士1 / 参謀17), so merge all tiers up to the current one.
  const lineClasses = Object.values(CLASSES_BY_ID).filter(
    (candidate) => candidate.lineId === cls.lineId && candidate.tier <= cls.tier,
  );
  const seen = new Set<string>();
  const result: TacticDef[] = [];
  for (const lineClass of lineClasses) {
    for (const learn of lineClass.tactics ?? []) {
      if (learn.level > unit.level) continue;
      if (seen.has(learn.tacticId)) continue;
      const tactic = TACTICS_BY_ID[learn.tacticId];
      if (!tactic) continue;
      seen.add(learn.tacticId);
      result.push(tactic);
    }
  }
  return result.sort((a, b) => a.mp - b.mp);
}

export function canPromote(unit: Unit): boolean {
  const cls = classOf(unit);
  if (cls.tier >= 3) return false;
  if (cls.tier === 1 && unit.level >= PROMOTE_LEVEL_2) return true;
  if (cls.tier === 2 && unit.level >= PROMOTE_LEVEL_3) return true;
  return false;
}

/** Promote along the class line. Returns true when a promotion happened. */
export function promoteUnit(unit: Unit): boolean {
  if (!canPromote(unit)) return false;
  const cls = classOf(unit);
  const target = Object.values(CLASSES_BY_ID).find(
    (candidate) => candidate.lineId === cls.lineId && candidate.tier === cls.tier + 1,
  );
  if (!target) return false;
  unit.classId = target.id;
  unit.promotions += 1;
  unit.spriteKey = `${unit.faction}-${target.family}`;
  recomputeVitals(unit, { keepRatio: true });
  unit.hp = unit.maxHp;
  unit.mp = unit.maxMp;
  return true;
}

export interface ExpResult {
  levels: number;
  gained: number;
}

export function gainExp(unit: Unit, amount: number): ExpResult {
  if (amount <= 0) return { levels: 0, gained: 0 };
  const before = unit.level;
  unit.exp += amount;
  while (unit.exp >= EXP_PER_LEVEL && unit.level < MAX_LEVEL) {
    unit.exp -= EXP_PER_LEVEL;
    unit.level += 1;
    unit.levelUpPending = true;
  }
  if (unit.level >= MAX_LEVEL) unit.exp = Math.min(unit.exp, EXP_PER_LEVEL - 1);
  const levels = unit.level - before;
  if (levels > 0) recomputeVitals(unit, { keepRatio: true });
  return { levels, gained: amount };
}

export function hasStatus(unit: Unit, status: StatusId): boolean {
  return unit.statuses.includes(status);
}

export function canAct(unit: Unit): boolean {
  return !hasStatus(unit, 'confuse') && !hasStatus(unit, 'paralyze');
}

export function canCounter(unit: Unit): boolean {
  return !hasStatus(unit, 'confuse') && !hasStatus(unit, 'paralyze');
}

export function addStatus(unit: Unit, status: StatusId): void {
  if (!unit.statuses.includes(status)) unit.statuses.push(status);
}

export function removeStatus(unit: Unit, status: StatusId): void {
  unit.statuses = unit.statuses.filter((entry) => entry !== status);
}

export function clearStatuses(unit: Unit): void {
  unit.statuses = [];
}

export function isAlive(unit: Unit): boolean {
  return unit.hp > 0;
}

export function healUnit(unit: Unit, amount: number): number {
  const healed = Math.min(Math.max(0, amount), unit.maxHp - unit.hp);
  unit.hp += healed;
  return healed;
}

export function restoreMp(unit: Unit, amount: number): number {
  const restored = Math.min(Math.max(0, amount), unit.maxMp - unit.mp);
  unit.mp += restored;
  return restored;
}

export function familyOf(unit: Unit): Family {
  return classOf(unit).family;
}

/** Aggregated equipment effects (weapon + armor + accessory). */
export function unitEffects(unit: Unit) {
  const merged: Record<string, unknown> = {};
  const add = (key: string, value: unknown) => {
    if (value === undefined || value === null || value === false) return;
    if (typeof value === 'number') {
      merged[key] = ((merged[key] as number | undefined) ?? 0) + value;
    } else {
      merged[key] = value;
    }
  };
  for (const slot of ['weapon', 'armor', 'accessory'] as const) {
    const equip = unit.equip[slot];
    if (!equip) continue;
    const item = ITEMS_BY_ID[equip.itemId];
    if (!item?.effect) continue;
    for (const [key, value] of Object.entries(item.effect)) {
      if (key === 'tacticDamageBonus') {
        const existing = merged[key] as { category: string; multiplier: number }[] | undefined;
        merged[key] = [...(existing ?? []), value];
      } else if (typeof value === 'boolean') {
        if (value) merged[key] = true;
      } else {
        add(key, value);
      }
    }
  }
  return merged as {
    critAlways?: boolean;
    preventCrit?: boolean;
    preventCombo?: boolean;
    counterAfterCounter?: boolean;
    denyCounter?: boolean;
    ignoreTerrain?: boolean;
    ignoreBlocking?: boolean;
    moveBonus?: number;
    rangeBonus?: number;
    hitBonus?: number;
    evasion?: number;
    tacticResist?: number;
    pierce?: boolean;
    damageVsCavalry?: number;
    poison?: boolean;
    confuse?: boolean;
    paralyze?: boolean;
    seal?: boolean;
    preventRanged?: boolean;
    magicDamageTakenMult?: number;
    mpInsteadOfHp?: boolean;
    healHpPerTurn?: number;
    healMpPerTurn?: number;
    cleansePerTurn?: boolean;
    expMultiplier?: number;
    weaponExpPerTurn?: number;
    armorExpPerTurn?: number;
    expPerTurn?: number;
    tacticCostMultiplier?: number;
    tacticHitBonus?: number;
    tacticDamageBonus?: Array<{ category: string; multiplier: number }>;
    copyAdjacentTactic?: boolean;
    autoPotion?: boolean;
    summon?: string;
  };
}

export function moveRangeOf(unit: Unit): number {
  const effects = unitEffects(unit);
  return Math.max(1, classOf(unit).move + (effects.moveBonus ?? 0));
}

export function attackRangeOf(unit: Unit): { min: number; max: number; directions: 4 | 8 } {
  const cls = classOf(unit);
  const effects = unitEffects(unit);
  return {
    min: cls.range.min,
    max: cls.range.max + (effects.rangeBonus ?? 0),
    directions: cls.directions,
  };
}

/** Tactic ids granted by equipment (four-god jade). */
export function hasJade(unit: Unit, jade: 'qinglong' | 'zhuque' | 'xuanwu' | 'baihu'): boolean {
  return (
    unit.equip.accessory?.itemId === `jade-${jade}` ||
    unitEffects(unit).summon === jade
  );
}

export function statsSummary(stats: Stats): string {
  return `武${stats.str} 智${stats.int} 统${stats.lead} 敏${stats.agi} 运${stats.luck}`;
}
