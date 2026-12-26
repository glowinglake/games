// Skills shared by the server and the client: the Magic table row (TMagic, Common/Grobal2.pas:633-651; loader
// M2Server/LocalDB.pas:338-410), the skill ids (Common/Grobal2.pas:1270-1302), the power and MP formulas of
// M2Server/Magic.pas (TMagicManager.DoSpell 216-731), training (ObjBase.pas:21815-21848 TrainSkill/CheckMagicLevelup),
// the passive warrior bonuses (RecalcAbilitys 18586-18650) and the status slots (Common/Grobal2.pas:83-96,
// ObjBase.pas:20074-20088 GetCharStatus). Delphi Round = banker's rounding; Delphi Random(0) = 0.
import { bankersRound } from '../util/delphi';
import type { Rng } from '../util/rng';
import { attackPower, type Range } from './combat';

/** One Magic row (ids 1..33, the 1.76 set). needLevel = NeedL1..3 (TrainLevel), maxTrain = L1Train..L3Train. */
export interface MagicDef {
  id: number;
  name: string;
  /** Effect class on the client (TMagicType index, magiceff.pas:155-160); 0 = warrior skill. */
  effectType: number;
  /** Effect number: cast animation and sprites (magiceff.pas:46-81). */
  effect: number;
  spell: number;
  power: number;
  maxPower: number;
  defSpell: number;
  defPower: number;
  defMaxPower: number;
  /** 0 warrior, 1 wizard, 2 taoist, 99 any. */
  job: number;
  needLevel: readonly [number, number, number];
  maxTrain: readonly [number, number, number];
  /** ms: the client waits 200 + delay before the next spell; the server needs delay + MAGIC_HIT_INTERVAL_MS. */
  delay: number;
}

/** A learned skill (TUserMagic, Common/Grobal2.pas:813-819): level 0..3, training points, hotkey char code (0 = none). */
export interface UserMagic {
  id: number;
  level: number;
  train: number;
  key: number;
}

/** LocalDB.pas:409: btTrainLv := 3 for every row (the MaxTrainLv column is ignored). */
export const MAX_MAGIC_LEVEL = 3;
/** HOWMANYMAGICS (Common/Grobal2.pas:72): the client list size. */
export const MAX_MAGICS = 20;
/** TMagic.btJob 99: every class may learn it. */
export const JOB_ANY = 99;
/** GeeM2 !setup.txt:906 MagicAttackRage (Delphi default 8): the target cell may be this far from the caster. */
export const MAGIC_ATTACK_RANGE = 9;
/** GeeM2 !setup.txt:997 MagicHitIntervalTime (Delphi default 800): added to the skill Delay on the server. */
export const MAGIC_HIT_INTERVAL_MS = 450;

// Skill ids (Common/Grobal2.pas:1270-1302).
export const SKILL_FIREBALL = 1;
export const SKILL_HEALLING = 2;
export const SKILL_ONESWORD = 3;
export const SKILL_ILKWANG = 4;
export const SKILL_FIREBALL2 = 5;
export const SKILL_AMYOUNSUL = 6;
export const SKILL_YEDO = 7;
export const SKILL_FIREWIND = 8;
export const SKILL_FIRE = 9;
export const SKILL_SHOOTLIGHTEN = 10;
export const SKILL_LIGHTENING = 11;
export const SKILL_ERGUM = 12;
export const SKILL_FIRECHARM = 13;
export const SKILL_HANGMAJINBUB = 14;
export const SKILL_DEJIWONHO = 15;
export const SKILL_HOLYSHIELD = 16;
export const SKILL_SKELLETON = 17;
export const SKILL_CLOAK = 18;
export const SKILL_BIGCLOAK = 19;
export const SKILL_TAMMING = 20;
export const SKILL_SPACEMOVE = 21;
export const SKILL_EARTHFIRE = 22;
export const SKILL_FIREBOOM = 23;
export const SKILL_LIGHTFLOWER = 24;
export const SKILL_BANWOL = 25;
export const SKILL_FIRESWORD = 26;
export const SKILL_MOOTEBO = 27;
export const SKILL_SHOWHP = 28;
export const SKILL_BIGHEALLING = 29;
export const SKILL_SINSU = 30;
export const SKILL_SHIELD = 31;
export const SKILL_KILLUNDEAD = 32;
export const SKILL_SNOWWIND = 33;
/** The 1.76 set: ids 1..33 (decision 1). */
export const LAST_SKILL_ID = 33;
/** Not Delphi: custom wizard passive 魔法恢复 (far above GeeM2 Magic ids). */
export const SKILL_MANA_RECOVER = 10001;

/** IsWarrSkill (Magic.pas:30-40) for the 1.76 ids: these skip the spell interval and DoSpell. */
export const WARRIOR_SKILLS: ReadonlySet<number> = new Set([
  SKILL_ONESWORD, SKILL_ILKWANG, SKILL_YEDO, SKILL_ERGUM, SKILL_BANWOL, SKILL_FIRESWORD, SKILL_MOOTEBO,
]);

export function isWarriorSkill(id: number): boolean {
  return WARRIOR_SKILLS.has(id);
}

/** Not Delphi: passive non-warrior skills that cannot be cast directly. */
export function isPassiveMagic(id: number): boolean {
  return id === SKILL_MANA_RECOVER;
}

/** Delphi Random(n) with Random(0) = 0; no value is drawn for n <= 0 (so scripted tests list only real rolls). */
export function roll(rng: Rng, n: number): number {
  return n > 0 ? rng.random(n) : 0;
}

/** MPow (Magic.pas:55-58): Power + Random(MaxPower - Power). */
export function mPow(rng: Rng, def: MagicDef): number {
  return def.power + roll(rng, def.maxPower - def.power);
}

/** The DefPower + Random(DefMaxPower - DefPower) part of GetPower / GetPower13. */
function defBonus(rng: Rng, def: MagicDef): number {
  return def.defPower + roll(rng, def.defMaxPower - def.defPower);
}

/** GetPower (Magic.pas:59-63): Round(p / (btTrainLv + 1) * (level + 1)) + DefPower + Random(DefMax - DefPower). */
export function getPower(rng: Rng, def: MagicDef, level: number, p: number): number {
  const base = bankersRound((p / (MAX_MAGIC_LEVEL + 1)) * (level + 1));
  return base + defBonus(rng, def);
}

/** GetPower13 (Magic.pas:64-72): d10 = n / 3; Round((n - d10) / 4 * (level + 1) + d10 + DefPower + Random(...)). */
export function getPower13(rng: Rng, def: MagicDef, level: number, n: number): number {
  const d10 = n / 3;
  const d18 = n - d10;
  const bonus = defBonus(rng, def);
  return bankersRound((d18 / (MAX_MAGIC_LEVEL + 1)) * (level + 1) + d10 + bonus);
}

/** GetRPow (Magic.pas:73-79): Random(hi - lo + 1) + lo when hi > lo, else lo. */
export function rangePower(rng: Rng, r: Range): number {
  return r.hi > r.lo ? rng.random(r.hi - r.lo + 1) + r.lo : r.lo;
}

/**
 * GetAttackPower(base + LoWord(stat), SmallInt(HiWord(stat) - LoWord(stat)) + 1) (Magic.pas:281-282 and every damage
 * skill): the stat spread plus one, so a luck-free roll is base + lo + Random(hi - lo + 2).
 */
export function magicAttackPower(rng: Rng, base: number, stat: Range, luck = 0): number {
  const lo = base + stat.lo;
  return attackPower(rng, { lo, hi: lo + (stat.hi - stat.lo) + 1 }, luck);
}

/**
 * Healing (Magic.pas:299-312): GetAttackPower(GetPower(MPow) + LoWord(SC) * 2, SmallInt(HiWord(SC) - LoWord(SC)) * 2 + 1).
 */
export function healPower(rng: Rng, base: number, sc: Range, luck = 0): number {
  const lo = base + sc.lo * 2;
  return attackPower(rng, { lo, hi: lo + (sc.hi - sc.lo) * 2 + 1 }, luck);
}

/** TPlayObject.GetSpellPoint (ObjBase.pas:21698-21701): Round(Spell / 4 * (level + 1)) + DefSpell. */
export function spellPoint(def: MagicDef, level: number): number {
  return bankersRound((def.spell / (MAX_MAGIC_LEVEL + 1)) * (level + 1)) + def.defSpell;
}

/** The client MP gate (ClMain.pas:2362-2392): the level-0 cost Spell + DefSpell, or a warrior skill (EffectType 0). */
export function clientCanCast(def: MagicDef, mp: number): boolean {
  return def.effectType === 0 || def.spell + def.defSpell <= mp;
}

/**
 * Magic.pas:723-729 training gate: level < 3 and TrainLevel[level] (the NeedL of the NEXT level) <= the character
 * level. The same gate guards warrior hit training (ObjBase.pas:22290-22370).
 */
export function canTrain(def: MagicDef, m: UserMagic, charLevel: number): boolean {
  return m.level < MAX_MAGIC_LEVEL && def.needLevel[m.level] <= charLevel;
}

/** Random(3) + 1 training points per successful cast (Magic.pas:725). m_boFastTrain is off. */
export function trainPoints(rng: Rng): number {
  return rng.random(3) + 1;
}

/**
 * CheckMagicLevelup (ObjBase.pas:21822-21848): when MaxTrain[level] <= train (level < 3): train -= MaxTrain[level],
 * level + 1. One level per call. Returns true on a level-up.
 */
export function checkMagicLevelUp(def: MagicDef, m: UserMagic): boolean {
  if (m.level >= MAX_MAGIC_LEVEL) return false;
  const need = def.maxTrain[m.level];
  if (need > m.train) return false;
  m.train -= need;
  m.level++;
  return true;
}

/** Not Delphi: the fewest train points a level needs after scaleMagicTrain (it never raises a smaller table value). */
export const MIN_SCALED_TRAIN = 10;

/**
 * Not Delphi: server option MIR2_SKILL_TRAIN_DIVISOR. Each L1Train..L3Train becomes ceil(value / divisor), at least
 * MIN_SCALED_TRAIN (or the table value when that is smaller). The client shows the scaled numbers (SM_SENDMYMAGIC).
 */
export function scaleMagicTrain(def: MagicDef, divisor: number): MagicDef {
  if (!(divisor > 1)) return def;
  const scale = (v: number): number => Math.min(v, Math.max(MIN_SCALED_TRAIN, Math.ceil(v / divisor)));
  return { ...def, maxTrain: [scale(def.maxTrain[0]), scale(def.maxTrain[1]), scale(def.maxTrain[2])] };
}

/** The train points shown for the next level (FState.pas skill page): MaxTrain[level], none at level 3. */
export function nextTrain(def: MagicDef, level: number): number | null {
  return level >= MAX_MAGIC_LEVEL ? null : def.maxTrain[level];
}

/** RecalcAbilitys (ObjBase.pas:18586-18640): accuracy from Fencing Round(9/3*lv), Slaying Round(3/3*lv), Spirit Round(8/3*lv). */
export function passiveHitBonus(id: number, level: number): number {
  if (level <= 0) return 0;
  if (id === SKILL_ONESWORD) return bankersRound((9 / 3) * level);
  if (id === SKILL_YEDO) return bankersRound((3 / 3) * level);
  if (id === SKILL_ILKWANG) return bankersRound((8 / 3) * level);
  return 0;
}

/** DEFHIT (M2Share.pas:128) + level: the extra power of a Slaying hit (ObjBase.pas:18603 m_nHitPlus). */
export function powerHitPlus(level: number): number {
  return 5 + level;
}

/** m_nHitDouble = 4 + level * 4 (ObjBase.pas:18622): Flaming Sword adds Round(power / 100 * (hitDouble * 10)). */
export function fireHitPower(power: number, level: number): number {
  const hitDouble = 4 + level * 4;
  return power + bankersRound((power / 100) * (hitDouble * 10));
}

/** SwordLongAttack (ObjBase.pas:22168-22178): Round(power / (btTrainLv + 2) * (level + 2)), SwordLongPowerRate 100. */
export function thrustPower(power: number, level: number): number {
  return bankersRound((power / (MAX_MAGIC_LEVEL + 2)) * (level + 2));
}

/** Half Moon (ObjBase.pas:22186-22196): Round(power / (btTrainLv + 10) * (level + 2)). */
export function halfMoonPower(power: number, level: number): number {
  return bankersRound((power / (MAX_MAGIC_LEVEL + 10)) * (level + 2));
}

/** g_Config.WideAttack = (7, 1, 2) (M2Share.pas:1645): the Half Moon cells relative to the facing direction. */
export const WIDE_ATTACK: readonly number[] = [7, 1, 2];

// Status slots m_wStatusTimeArr (Common/Grobal2.pas:75, 83-93): remaining seconds.
export const STATUS_SLOTS = 12;
export const POISON_DECHEALTH = 0;
export const POISON_DAMAGEARMOR = 1;
export const POISON_LOCKSPELL = 2;
export const POISON_DONTMOVE = 4;
export const POISON_STONE = 5;
export const STATE_TRANSPARENT = 8;
export const STATE_DEFENCEUP = 9;
export const STATE_MAGDEFENCEUP = 10;
export const STATE_BUBBLEDEFENCEUP = 11;
/** m_nCharStatusEx low bits (Common/Grobal2.pas:95-96). */
export const STATE_STONE_MODE = 0x00000001;
export const STATE_OPENHEATH = 0x00000002;

/** The bit of status slot i in the 32-bit charStatus ($80000000 shr i). */
export function statusBit(slot: number): number {
  return (0x80000000 >>> slot) >>> 0;
}

/** GetCharStatus (ObjBase.pas:20074-20088): one bit per active slot, OR the low 20 bits of m_nCharStatusEx. */
export function charStatusOf(times: readonly number[], statusEx = 0): number {
  let s = 0;
  for (let i = 0; i < STATUS_SLOTS; i++) if ((times[i] ?? 0) > 0) s |= statusBit(i);
  return (s | (statusEx & 0xfffff)) >>> 0;
}

/** The status bits the client reads (Actor.pas:2043-2075, 3908-3920). */
export const CS_GREEN_POISON = statusBit(POISON_DECHEALTH);
export const CS_RED_POISON = statusBit(POISON_DAMAGEARMOR);
export const CS_STONE = statusBit(POISON_STONE);
export const CS_HIDE = statusBit(STATE_TRANSPARENT);
export const CS_BUBBLE = statusBit(STATE_BUBBLEDEFENCEUP);

/** PosionDecHealthTime (ObjBase.pas:4265-4278): green poison costs point + 1 HP every 2.5 s. */
export const POISON_TICK_MS = 2500;
/** g_Config.nAmyOunsulPoint (M2Share.pas): the green poison divisor. */
export const AMYOUNSUL_POINT = 10;
/** nPosionDamagarmor (ObjBase.pas:22458-22470): red poison multiplies the damage taken by 12 / 10. */
export const RED_POISON_RATE = 1.2;

/**
 * Not Delphi: Magic Shield damage taken by skill level.
 * Original Delphi (ObjBase.pas:22441-22456 and GetHitStruckDamage) used `Round(damage / 100 * (level + 2) * 8)`
 * (16 / 24 / 32 / 40 %, where higher levels took more damage). Here higher levels block more: `16 - level * 3` %
 * (16 / 13 / 10 / 7 % for levels 0..3).
 */
export function bubbleDamage(damage: number, level: number): number {
  const lv = Math.max(0, Math.min(MAX_MAGIC_LEVEL, level));
  return bankersRound((damage / 100) * (16 - lv * 3));
}

/**
 * Not Delphi: how many times larger the client draws the art of an area spell (Thunder Storm, Ice Storm) whose area a
 * player wizard made larger. The art of both is about 5 tiles wide; it is scaled to cover (2 * radius + 1) tiles, and
 * never smaller than the art itself. radius 0 (the spell's own size) gives 1.
 */
export function areaScale(radius: number): number {
  return radius > 0 ? Math.max(1, (2 * radius + 1) / 5) : 1;
}

/**
 * Not Delphi: 魔法恢复 (SKILL_MANA_RECOVER), levels 0..3: MP back in percent of the spell damage dealt (user decision
 * 2026-12-07: 25/33/50/67, was 1/7, 1/6, 1/5, 1/4), and HP back (new, 5/7/9/12).
 */
export const MANA_RECOVER_PCT: readonly [number, number, number, number] = [25, 33, 50, 67];
export const HP_RECOVER_PCT: readonly [number, number, number, number] = [5, 7, 9, 12];

function recoverPct(damage: number, level: number, pct: readonly number[]): number {
  if (damage <= 0) return 0;
  const lv = Math.max(0, Math.min(MAX_MAGIC_LEVEL, level));
  return Math.floor((damage * pct[lv]) / 100);
}

/** Not Delphi: MP regenerated by 魔法恢复 from spell damage dealt (MANA_RECOVER_PCT, rounded down). */
export function manaRecoverAmount(damage: number, level: number): number {
  return recoverPct(damage, level, MANA_RECOVER_PCT);
}

/** Not Delphi: HP regenerated by 魔法恢复 from spell damage dealt (HP_RECOVER_PCT, rounded down). */
export function hpRecoverAmount(damage: number, level: number): number {
  return recoverPct(damage, level, HP_RECOVER_PCT);
}

/** CheckAmulet (Magic.pas:81-132): an item counts Round(Dura / 100) uses. */
export function amuletUses(dura: number): number {
  return bankersRound(dura / 100);
}

/** Amulet kinds of CheckAmulet: 1 = amulet (StdMode 25, Shape 5), 2 = poison powder (StdMode 25, Shape <= 2). */
export function isAmuletKind(stdMode: number, shape: number, kind: 1 | 2): boolean {
  if (stdMode !== 25) return false;
  return kind === 1 ? shape === 5 : shape <= 2;
}
