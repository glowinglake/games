/**
 * Core type contract for the Legend of Cao Cao remake.
 *
 * Design rule: everything in `core/` is pure TypeScript (no DOM, no React).
 * Content lives in `data/` and only depends on the types in this file.
 *
 * Numbers follow the original 1998 Windows game as documented in
 * sosoden-research/01-gameplay.md (see docs/FIDELITY.md).
 */

// ---------------------------------------------------------------------------
// Fundamental enums
// ---------------------------------------------------------------------------

/** Growth grade. S=4, A=3, B=2, C=1 growth per level. */
export type Grade = 'S' | 'A' | 'B' | 'C';

/** Class family — used by terrain affinities and class lines. */
export type Family =
  | 'lord' // 君主
  | 'infantry' // 步兵
  | 'cavalry' // 骑兵
  | 'archer' // 弓兵
  | 'horseArcher' // 弓骑兵
  | 'siege' // 炮车
  | 'martial' // 武道家
  | 'bandit' // 贼兵
  | 'strategist' // 策士
  | 'taoist' // 道士
  | 'fengshui' // 风水士
  | 'horseStrategist' // 骑马策士
  | 'dancer' // 舞娘
  | 'xiliang' // 西凉骑兵
  | 'navy' // 海盗
  | 'beast' // 驯兽
  | 'puppet' // 木人/土偶
  | 'supply' // 辎重/粮秣
  | 'civilian' // 百姓
  | 'emperor' // 皇帝
  | 'wizard'; // 仙人/咒术士

/** Movement class for terrain cost lookup. */
export type MoveClass = 'foot' | 'horse' | 'siege' | 'bandit' | 'aquatic';

export type WeaponType = 'sword' | 'spear' | 'bow' | 'staff' | 'fan' | 'cannon' | 'none';

export type Faction = 'cao' | 'enemy' | 'ally';

export type Weather = 'sunny' | 'cloudy' | 'rain' | 'snow';

/** Status ailments from the original game. */
export type StatusId = 'poison' | 'confuse' | 'paralyze' | 'seal';

export type AiType =
  | 'aggressive' // 主动出击
  | 'guard' // 坚守原地
  | 'ranged' // 保持距离射击
  | 'healer' // 优先治疗
  | 'boss' // 主帅：主动但优先保命
  | 'ally' // 友军 AI

export interface Cell {
  x: number;
  y: number;
}

export interface Stats {
  /** 武力 -> attack */
  str: number;
  /** 智力 -> magic power */
  int: number;
  /** 统率 -> defense */
  lead: number;
  /** 敏捷 -> agility (hit / combo) */
  agi: number;
  /** 运气 -> morale (crit) */
  luck: number;
}

// ---------------------------------------------------------------------------
// Data definitions (content pack)
// ---------------------------------------------------------------------------

export interface TacticLearn {
  level: number;
  tacticId: string;
}

export interface ClassDef {
  id: string;
  /** Display name, e.g. 「轻骑兵」. */
  name: string;
  family: Family;
  tier: 1 | 2 | 3;
  /** Class id of the same line, used to resolve promotions. */
  lineId: string;
  moveClass: MoveClass;
  move: number;
  weapon: WeaponType;
  /** Inclusive attack range in tiles. Archers cannot attack range 0 (adjacent). */
  range: { min: number; max: number };
  directions: 4 | 8;
  grades: {
    atk: Grade; // from 武力
    mag: Grade; // from 智力
    def: Grade; // from 统率
    spd: Grade; // from 敏捷
    mor: Grade; // from 运气
  };
  hp: { base: number; growth: number };
  mp: { base: number; growth: number };
  /** Tactics learned automatically at a given level. */
  tactics: TacticLearn[];
  canChangeWeather?: boolean;
  description?: string;
}

export interface UnitDef {
  id: string;
  name: string;
  classId: string;
  stats: Stats;
  /** Default level when spawned without an override (campaign join level). */
  level?: number;
  faction?: Faction;
  ai?: AiType;
  equip?: {
    weapon?: string;
    armor?: string;
    accessory?: string;
  };
  commander?: boolean;
  /** Optional flavour text shown in the unit panel. */
  bio?: string;
  /** Where the numbers come from: 'original' | 'approx' | 'demo'. */
  source?: 'original' | 'approx' | 'demo';
}

export type TacticCategory =
  | 'fire'
  | 'water'
  | 'earth'
  | 'wind'
  | 'buff'
  | 'debuff'
  | 'heal'
  | 'weather'
  | 'summon';

export type TacticTarget = 'enemy' | 'ally' | 'self' | 'tile' | 'allEnemies';

export type TacticArea = 'single' | 'cross' | 'square3' | 'line' | 'all';

export interface TacticEffect {
  kind:
    | 'damage'
    | 'heal'
    | 'buff'
    | 'debuff'
    | 'status'
    | 'drain'
    | 'weather'
    | 'summon'
    | 'special';
  /** Damage coefficient C from the original formula. */
  power?: number;
  healKind?: 'small' | 'large' | 'mp' | 'area' | 'all';
  status?: StatusId;
  /** Chance (0..1) to apply status on top of damage. */
  statusChance?: number;
  stat?: 'atk' | 'mag' | 'def' | 'spd' | 'mor';
  /** Buff/debuff amount, e.g. 0.2 = +20%. */
  amount?: number;
  turns?: number;
  /** For summon tactics (four gods). */
  summon?: 'qinglong' | 'zhuque' | 'xuanwu' | 'baihu';
  /** Weather set by a weather tactic. */
  weather?: Weather;
  /** Removes all status ailments (觉醒). */
  cleanse?: boolean;
  /** Gives an already-acted ally another action (回归). */
  extraTurn?: boolean;
  special?: 'retreat' | 'absorbMp' | 'confuseAll' | 'random8';
}

export interface TacticDef {
  id: string;
  name: string;
  category: TacticCategory;
  mp: number;
  /** Cast range from the caster, in tiles. */
  range: number;
  area: TacticArea;
  target: TacticTarget;
  /** Original success coefficient alpha (0..1). Buffs/heals are 1. */
  accuracy: number;
  effect: TacticEffect;
  /** Weather in which the tactic cannot be used. */
  forbiddenWeather?: Weather[];
  /** Target must stand on one of these terrains. */
  requiredTargetTerrain?: string[];
  /** Target must NOT stand on these terrains. */
  forbiddenTargetTerrain?: string[];
  /** Requires a jade treasure in the caster's accessory slot. */
  requiresJade?: 'qinglong' | 'zhuque' | 'xuanwu' | 'baihu';
  desc: string;
}

export type ItemKind = 'weapon' | 'armor' | 'accessory' | 'consumable' | 'promotion';

export interface ItemEffect {
  critAlways?: boolean;
  preventCrit?: boolean;
  preventCombo?: boolean;
  counterAfterCounter?: boolean;
  denyCounter?: boolean;
  ignoreTerrain?: boolean;
  ignoreBlocking?: boolean;
  moveBonus?: number;
  rangeBonus?: number;
  /** Flat hit-rate bonus as a fraction, e.g. 0.15 for 倚天剑. */
  hitBonus?: number;
  /** Flat evasion (reduces enemy hit rate) as a fraction. */
  evasion?: number;
  /** Flat resistance vs tactic damage (reduces success/damage). */
  tacticResist?: number;
  /** Weapon pierces a line (蛇矛 / 驯虎师). */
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
  tacticDamageBonus?: { category: TacticCategory; multiplier: number };
  copyAdjacentTactic?: boolean;
  autoPotion?: boolean;
  summon?: 'qinglong' | 'zhuque' | 'xuanwu' | 'baihu';
}

export interface ItemDef {
  id: string;
  name: string;
  kind: ItemKind;
  weaponType?: WeaponType;
  /** 3 for ordinary shop gear, 9 for treasures. */
  maxLevel: number;
  /** Flat bonuses at gear level 1. For ordinary gear, add bonusPerLevel*(level-1). */
  bonus?: Partial<{
    atk: number;
    def: number;
    mag: number;
    spd: number;
    mor: number;
    hp: number;
    mp: number;
  }>;
  /** Ordinary shop gear only: incremental bonus per level above 1. */
  bonusPerLevel?: Partial<{
    atk: number;
    def: number;
    mag: number;
    spd: number;
    mor: number;
    hp: number;
    mp: number;
  }>;
  effect?: ItemEffect;
  /** Consumable behaviour. */
  consume?: {
    hp?: number;
    mp?: number;
    cure?: StatusId[];
    cureAll?: boolean;
  };
  /** 果子: permanently raises a base stat (original: +2). */
  fruit?: {
    stat: 'str' | 'int' | 'lead' | 'agi' | 'luck';
    amount: number;
  };
  /** 经验果: EXP granted on use. */
  expBoost?: number;
  price?: number;
  treasure?: boolean;
  desc: string;
}

export interface TerrainDef {
  id: string;
  name: string;
  /** Single character used in stage map strings. */
  char: string;
  /** Default movement cost. */
  moveCost: number;
  moveCostByFamily?: Partial<Record<Family, number>>;
  /** Attack/defence multiplier, e.g. 1.2 for ◎. */
  atkMul: number;
  defMul: number;
  atkMulByFamily?: Partial<Record<Family, number>>;
  defMulByFamily?: Partial<Record<Family, number>>;
  /** Recovery terrain: heal per turn. */
  healHp?: number;
  healMp?: number;
  blocked?: boolean;
  /** Counts as water for water tactics. */
  water?: boolean;
}

// ---------------------------------------------------------------------------
// Stage / dialogue
// ---------------------------------------------------------------------------

export interface DialogueChoice {
  text: string;
  /** Ambition delta applied when chosen. */
  ambition?: number;
  /** Campaign flag set when chosen. */
  flag?: string;
}

export interface DialogueLine {
  speaker?: string;
  /** Speaker unit id, used to pick a sprite portrait. */
  speakerUnit?: string;
  text: string;
  choice?: {
    prompt: string;
    options: DialogueChoice[];
  };
}

export type DialogueScript = DialogueLine[];

export interface VictoryCondition {
  kind: 'defeatAll' | 'defeatBosses' | 'defeatUnit' | 'surviveTurns' | 'escape';
  unitIds?: string[];
  turns?: number;
}

export interface DefeatCondition {
  kind: 'commanderDies' | 'turnLimit' | 'defendTile';
  unitIds?: string[];
  turns?: number;
  cell?: Cell;
}

export interface StageSpawn {
  unitId: string;
  cell: Cell;
  level?: number;
  ai?: AiType;
}

export interface StageEvent {
  id: string;
  trigger: {
    kind: 'turnStart' | 'unitDeath' | 'battleStart' | 'hpBelow';
    turn?: number;
    unitId?: string;
    hpFraction?: number;
  };
  dialogue?: DialogueScript;
  spawn?: StageSpawn[];
  loot?: string[];
  once?: boolean;
}

export interface StageDef {
  id: string;
  name: string;
  chapter: string;
  /** Row strings, one char per tile. The legend maps chars to terrain ids. */
  map: string[];
  legend: Record<string, string>;
  weather?: Weather;
  /** Deployment slots. `unitId` is only a suggested default; the campaign picks the actual units. */
  deploy: Array<{ unitId?: string; cell: Cell }>;
  enemies: StageSpawn[];
  allies?: StageSpawn[];
  turnLimit?: number;
  intro: DialogueScript;
  victory: VictoryCondition;
  defeat: DefeatCondition;
  /** Gold awarded on victory. */
  rewardGold?: number;
  /** Conditional next stage: flag set -> ifSet, otherwise ifUnset. */
  branch?: { flag: string; ifSet: string; ifUnset: string };
  events?: StageEvent[];
  loot?: string[];
  /** Unit ids that join the roster after this battle. */
  recruits?: string[];
  outro: DialogueScript;
  /** Stage id played after this one (campaign shell). */
  next?: string;
}

// ---------------------------------------------------------------------------
// Runtime battle model
// ---------------------------------------------------------------------------

export interface EquipState {
  itemId: string;
  level: number;
  exp: number;
}

export interface BuffEntry {
  id: string;
  stat?: 'atk' | 'mag' | 'def' | 'spd' | 'mor';
  amount: number;
  turns: number;
  sourceTacticId?: string;
}

export interface Unit {
  uid: string;
  defId: string;
  name: string;
  classId: string;
  faction: Faction;
  level: number;
  exp: number;
  stats: Stats;
  /** Number of promotions used (印绶) — adds to HP/MP formula. */
  promotions: number;
  hp: number;
  maxHp: number;
  mp: number;
  maxMp: number;
  pos: Cell;
  acted: boolean;
  statuses: StatusId[];
  buffs: BuffEntry[];
  equip: {
    weapon?: EquipState;
    armor?: EquipState;
    accessory?: EquipState;
  };
  ai: AiType;
  commander: boolean;
  /** Sprite key resolved by the renderer, e.g. 'cao-cavalry'. */
  spriteKey: string;
  levelUpPending?: boolean;
  moved?: boolean;
  /** Last movement path, consumed by the renderer for smooth animation. */
  lastPath?: Cell[];
}

export interface CombatResult {
  attackerUid: string;
  defenderUid: string;
  hit: boolean;
  crit: boolean;
  combo: boolean;
  counter: boolean;
  damage: number;
  counterDamage: number;
  defenderDead: boolean;
  attackerDead: boolean;
  healed?: number;
  statusesApplied?: StatusId[];
  tacticId?: string;
  formula?: string;
}

export interface CombatPreview {
  hitChance: number;
  critChance: number;
  comboChance: number;
  damageMin: number;
  damageMax: number;
  counterChance: number;
  counterDamageMin: number;
  counterDamageMax: number;
  lethal: boolean;
  canCounter: boolean;
}

export interface PathStep {
  x: number;
  y: number;
}

export interface ReachableTile {
  cell: Cell;
  cost: number;
  path: PathStep[];
}

export type BattleStatus = 'deploy' | 'player' | 'enemy' | 'ally' | 'victory' | 'defeat';

export interface BattleSide {
  faction: Faction;
  label: string;
}

export interface BattleEvent {
  type:
    | 'move'
    | 'attack'
    | 'tactic'
    | 'died'
    | 'turnStart'
    | 'turnEnd'
    | 'unitActed'
    | 'victory'
    | 'defeat'
    | 'spawn'
    | 'dialogue'
    | 'levelUp'
    | 'log';
  unitUid?: string;
  targetUid?: string;
  data?: unknown;
  message?: string;
}

// ---------------------------------------------------------------------------
// Campaign
// ---------------------------------------------------------------------------

export type Difficulty = 'normal' | 'hard' | 'nightmare';

export interface CampaignState {
  ambition: number;
  roster: string[];
  inventory: Record<string, number>;
  gold: number;
  stageIndex: number;
  stageId?: string;
  flags: string[];
  difficulty?: Difficulty;
  stageStars?: Record<string, number>;
  /** Deployment chosen by the player for the next stage. */
  deployment?: Record<string, Cell>;
  weather?: Weather;
  turn?: number;
}

export interface SaveSlot {
  version: 1;
  savedAt: number;
  campaign: CampaignState;
  rosterUnits: Array<{
    defId: string;
    level: number;
    exp: number;
    promotions: number;
    equip: Unit['equip'];
  }>;
}
