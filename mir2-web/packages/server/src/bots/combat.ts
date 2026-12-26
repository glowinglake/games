// Not Delphi: how an AI bot of each job fights. Every action goes through the player queue like a client action
// (CM_HIT family, CM_SPELL with the magic id and target id); the server rules (MP, amulets, range, cooldowns) decide.
//   warrior: Slaying (攻杀) when charged, Flaming Sword (烈火, cast when its 10 s lock is over), Half Moon (半月) with 2+ monsters next to
//            it, Thrusting (刺杀) otherwise.
//   wizard:  the strongest attack spell it has MP for (an area spell with 3+ monsters), Magic Shield (魔法盾); keeps a
//            step away from the target while it is hurt.
//   taoist:  heals itself (治愈术), summons (召唤神兽 / 召唤骷髅), shields (幽灵盾 / 神圣战甲术), Soul Fire Ball (灵魂火符);
//            hits with the weapon when it has no amulet.
import { getNextDirection } from '@mir2/shared/game/direction';
import {
  getPower, MAGIC_ATTACK_RANGE, POISON_DECHEALTH, spellPoint, STATE_BUBBLEDEFENCEUP, STATE_DEFENCEUP, STATE_MAGDEFENCEUP, type MagicDef,
} from '@mir2/shared/game/magic';
import { JOB_TAOIST, JOB_WIZARD } from '@mir2/shared/game/rules';
import { U_BUJUK } from '@mir2/shared/game/items';
import type { UserItem } from '@mir2/shared/game/spawns';
import { CM_FIREHIT, CM_HIT, CM_LONGHIT, CM_POWERHIT, CM_SPELL, CM_WIDEHIT, CM_WALK } from '@mir2/shared/protocol/idents';
import type { Creature } from '../game/creature';
import type { Player } from '../game/player';
import { magCanHitTarget } from '../game/spellCore';
import { checkAmulet } from '../game/spells/taoist';
import { FIRE_HIT_LOCK_MS } from '../game/spells/warrior';

const cheb = (ax: number, ay: number, bx: number, by: number): number => Math.max(Math.abs(ax - bx), Math.abs(ay - by));
const DIR_X = [0, 1, 1, 1, 0, -1, -1, -1];
const DIR_Y = [-1, -1, 0, 1, 1, 1, 0, -1];

/** Wizard attack spells, strongest first: 冰咆哮 and 爆裂火焰 (area), 雷电术, 大火球, 火球术. */
const WIZARD_AREA = [33, 23];
const WIZARD_SINGLE = [11, 5, 1];
const LIGHTNING = 11;
const POISONING = 6;
/** Not Delphi (user decision 2026-12-02): a taoist's attacks are mixed: this share of its turns poisons a fresh target
 * (when it has 施毒术 and powder), this share of the rest hits with the weapon when next to the target. */
export const TAOIST_POISON_PCT = 20;
export const TAOIST_MELEE_PCT = 40;
const SOUL_FIRE_BALL = 13;
const HEALING = 2;
const SUMMONS = [30, 17];
const SHIELDS: readonly [number, number][] = [[15, STATE_DEFENCEUP], [14, STATE_MAGDEFENCEUP]];
const MAGIC_SHIELD = 31;
const SKILL_FIRESWORD = 26;
const SKILL_BANWOL = 25;
const SKILL_ERGUM = 12;
/** A caster casts from at most this far (inside MAGIC_ATTACK_RANGE). */
export const CAST_RANGE = 6;

/** Average damage of a learned attack spell (GetPower with the average roll, plus the average MC). */
export function spellDamage(p: Player, def: MagicDef, level: number): number {
  const avg = { next: () => 0.5, random: (n: number) => Math.floor(n / 2) };
  const base = getPower(avg, def, level, (def.power + def.maxPower) / 2);
  const stat = def.job === 2 ? p.sc : p.mc;
  return base + (stat.lo + stat.hi) / 2;
}

/** The learned spell from `ids` with the most damage that the bot has MP for (null = none). */
function bestSpell(p: Player, ids: readonly number[]): { id: number; def: MagicDef; dmg: number } | null {
  let best: { id: number; def: MagicDef; dmg: number } | null = null;
  for (const id of ids) {
    const m = p.getMagic(id);
    const def = m ? p.magicDef(id) : undefined;
    if (!m || !def || p.mp < spellPoint(def, m.level)) continue;
    const dmg = spellDamage(p, def, m.level);
    if (!best || dmg > best.dmg) best = { id, def, dmg };
  }
  return best;
}

/** The damage the fight model uses: the best attack spell of a caster, else the weapon. */
export function attackPowerRange(p: Player): { lo: number; hi: number; magic: boolean } {
  const ids = p.job === JOB_WIZARD ? [...WIZARD_SINGLE] : p.job === JOB_TAOIST ? [SOUL_FIRE_BALL] : [];
  let best = 0;
  for (const id of ids) {
    const m = p.getMagic(id);
    const def = m ? p.magicDef(id) : undefined;
    if (m && def) best = Math.max(best, spellDamage(p, def, m.level));
  }
  const weapon = (p.dc.lo + p.dc.hi) / 2;
  if (best > weapon) return { lo: best * 0.8, hi: best * 1.2, magic: true };
  return { lo: p.dc.lo, hi: p.dc.hi, magic: false };
}

function cast(p: Player, id: number, x: number, y: number, target: Creature | null, now: number): true {
  p.enqueue(CM_SPELL, x, y, 0, now, { magicId: id, targetId: target?.id ?? 0 });
  return true;
}

/**
 * Self care before fighting: heal, summon, shields. Returns true when a spell was queued. `nearMonsters` tells a
 * summon it is worth it now.
 */
export function selfCare(p: Player, nearMonsters: number, now: number): boolean {
  if (p.job === JOB_WIZARD) {
    const m = p.getMagic(MAGIC_SHIELD);
    const def = m ? p.magicDef(MAGIC_SHIELD) : undefined;
    if (m && def && nearMonsters > 0 && p.statusTimes[STATE_BUBBLEDEFENCEUP] === 0 && p.mp >= spellPoint(def, m.level) + 20) {
      return cast(p, MAGIC_SHIELD, p.x, p.y, p, now);
    }
    return false;
  }
  if (p.job !== JOB_TAOIST) return false;
  const heal = p.getMagic(HEALING);
  const healDef = heal ? p.magicDef(HEALING) : undefined;
  if (heal && healDef && p.hp < p.maxHp * 0.65 && p.mp >= spellPoint(healDef, heal.level)) return cast(p, HEALING, p.x, p.y, p, now);
  // A hurt summon gets a heal too.
  const pet = p.slaves.find((s) => !s.death && s.hp < s.maxHp * 0.5 && cheb(p.x, p.y, s.x, s.y) <= CAST_RANGE);
  if (pet && heal && healDef && p.mp >= spellPoint(healDef, heal.level) + 10) return cast(p, HEALING, pet.x, pet.y, pet, now);
  if (checkAmulet(p, 1, 1) < 0) return false;
  if (p.slaves.every((s) => s.death || s.ghost)) {
    for (const id of SUMMONS) {
      const m = p.getMagic(id);
      const def = m ? p.magicDef(id) : undefined;
      if (m && def && p.mp >= spellPoint(def, m.level)) return cast(p, id, p.x, p.y, null, now);
    }
  }
  if (nearMonsters > 0) {
    for (const [id, state] of SHIELDS) {
      const m = p.getMagic(id);
      const def = m ? p.magicDef(id) : undefined;
      if (m && def && p.statusTimes[state] === 0 && p.mp >= spellPoint(def, m.level) + 15) return cast(p, id, p.x, p.y, p, now);
    }
  }
  return false;
}

/**
 * A warrior's hit toward `t` (next to the bot): the strongest move its skills allow now. Flaming Sword is charged with
 * a cast (as a Delphi player does) when it is not charged, its lock is over and the bot has the MP.
 */
function warriorHit(p: Player, t: Creature, adjacent: number, now: number): void {
  const dir = getNextDirection(p.x, p.y, t.x, t.y);
  const fire = p.getMagic(SKILL_FIRESWORD);
  const fireDef = fire ? p.magicDef(SKILL_FIRESWORD) : undefined;
  if (fire && fireDef && !p.fireHitSkill && !p.autoFireSword && now - p.latestFireHitTick > FIRE_HIT_LOCK_MS
    && p.mp >= spellPoint(fireDef, fire.level)) {
    cast(p, SKILL_FIRESWORD, p.x, p.y, null, now);
    return;
  }
  let ident = CM_HIT;
  if (p.fireHitSkill && p.getMagic(SKILL_FIRESWORD)) ident = CM_FIREHIT;
  else if (p.powerHit) ident = CM_POWERHIT;
  else if (adjacent >= 2 && p.getMagic(SKILL_BANWOL) && p.useHalfMoon) ident = CM_WIDEHIT;
  else if (p.getMagic(SKILL_ERGUM) && p.useThrusting) ident = CM_LONGHIT;
  p.enqueue(ident, p.x, p.y, dir, now);
}

/** A step away from `t` (a free cell farther from it), or false. */
function stepAway(p: Player, t: Creature, now: number): boolean {
  const back = (getNextDirection(t.x, t.y, p.x, p.y) + 8) & 7;
  for (const d of [back, (back + 1) & 7, (back + 7) & 7]) {
    const x = p.x + DIR_X[d];
    const y = p.y + DIR_Y[d];
    if (p.envir.canWalk(x, y) && cheb(x, y, t.x, t.y) > cheb(p.x, p.y, t.x, t.y)) {
      p.enqueue(CM_WALK, x, y, d, now);
      return true;
    }
  }
  return false;
}

/**
 * One fight action against `t`. 'acted' = an action was queued; 'approach' = the bot must walk closer (a warrior,
 * or a caster without a spell for it or without a clear line).
 */
export function fightStep(
  p: Player, t: Creature, around: readonly Creature[], now: number, tactics?: FightTactics,
): 'acted' | 'approach' {
  const d = cheb(p.x, p.y, t.x, t.y);
  const adjacent = around.filter((o) => cheb(p.x, p.y, o.x, o.y) <= 1).length;
  if (p.job === JOB_TAOIST && tactics) {
    const r = taoistStep(p, t, d, now, tactics);
    if (r) return r;
  }
  if (p.job === JOB_WIZARD || p.job === JOB_TAOIST) {
    let spell: { id: number } | null = null;
    if (p.job === JOB_WIZARD) {
      // Not Delphi (user decision 2026-12-02): 雷电术 is the farming spell; 冰咆哮 / 爆裂火焰 when 3 or more monsters
      // stand together (the target and 2+ next to it); else the strongest other single spell.
      const crowd = around.filter((o) => cheb(o.x, o.y, t.x, t.y) <= 1).length;
      spell = (crowd >= 3 ? bestSpell(p, WIZARD_AREA) : null) ?? bestSpell(p, [LIGHTNING]) ?? bestSpell(p, WIZARD_SINGLE);
      // A wizard that knows an attack spell never hits with its weapon: with no MP it keeps away (the brain drinks
      // a MP potion or goes to town).
      if (!spell && knowsWizardAttack(p)) {
        if (d <= 1) stepAway(p, t, now);
        return 'acted';
      }
    } else if (checkAmulet(p, 1, 1) >= 0) {
      spell = bestSpell(p, [SOUL_FIRE_BALL]);
    }
    if (spell) {
      // Hurt and the target is next to it: a step back first (it casts from the new cell).
      if (d <= 1 && p.hp < p.maxHp * 0.8 && stepAway(p, t, now)) return 'acted';
      if (d <= Math.min(CAST_RANGE, MAGIC_ATTACK_RANGE) && magCanHitTarget(p.envir, p.x, p.y, t)) {
        cast(p, spell.id, t.x, t.y, t, now);
        return 'acted';
      }
      return 'approach';
    }
  }
  if (d > 1) return 'approach';
  if (p.job === 0) warriorHit(p, t, adjacent, now);
  else p.enqueue(CM_HIT, p.x, p.y, getNextDirection(p.x, p.y, t.x, t.y), now);
  return 'acted';
}

/** The distance a bot wants to its target: a wizard stays at range; a taoist closes in (it mixes melee and spells). */
export function wantRange(p: Player): number {
  if (p.job === JOB_WIZARD && knowsWizardAttack(p)) return 4;
  return 1;
}

/** A wizard that knows an attack spell (it then never fights with its weapon). */
export function knowsWizardAttack(p: Player): boolean {
  return p.job === JOB_WIZARD && [...WIZARD_SINGLE, ...WIZARD_AREA].some((id) => p.getMagic(id) !== undefined);
}

/** A wizard that knows an attack spell but has the MP for none of them. */
export function wizardOutOfMana(p: Player): boolean {
  return knowsWizardAttack(p) && !bestSpell(p, [...WIZARD_SINGLE, ...WIZARD_AREA]);
}

/** What the brain gives fightStep for the taoist mix: a die (0..n-1) and the swap of charm-slot items. */
export interface FightTactics {
  pick: (n: number) => number;
  /** Wears the bag item in the charm slot (U_BUJUK); false when it cannot. */
  wearCharm: (u: UserItem) => boolean;
}

/** Is this poison powder (StdMode 25, Shape 1 grey or 2 yellow)? */
export function isPoisonPowder(std: { stdMode: number; shape: number }): boolean {
  return std.stdMode === 25 && (std.shape === 1 || std.shape === 2);
}

/**
 * Not Delphi (user decision 2026-12-02): the taoist mix. Now and then it poisons a fresh target (powder swapped into
 * the charm slot for the cast, the amulet back after), next to the target it often hits with its weapon, and else it
 * casts 灵魂火符. null = the plain rules of fightStep decide.
 */
function taoistStep(p: Player, t: Creature, d: number, now: number, x: FightTactics): 'acted' | 'approach' | null {
  const charm = p.useItems[U_BUJUK];
  const charmStd = charm ? p.stdItem(charm.index) : undefined;
  const powderWorn = charmStd !== undefined && isPoisonPowder(charmStd);
  const fresh = t.statusTimes[POISON_DECHEALTH] === 0 && t.hp > t.maxHp * 0.5;
  const poison = p.getMagic(POISONING);
  const poisonDef = poison ? p.magicDef(POISONING) : undefined;
  if (poison && poisonDef && fresh && d <= CAST_RANGE && p.mp >= spellPoint(poisonDef, poison.level) && x.pick(100) < TAOIST_POISON_PCT) {
    if (powderWorn || wearFromBag(p, (s) => isPoisonPowder(s), x)) {
      if (!magCanHitTarget(p.envir, p.x, p.y, t)) return 'approach';
      return cast(p, POISONING, t.x, t.y, t, now) && 'acted';
    }
  }
  // The amulet back in the charm slot after a poison cast.
  if (powderWorn && wearFromBag(p, (s) => s.stdMode === 25 && s.shape === 5, x)) return 'acted';
  if (d <= 1 && x.pick(100) < TAOIST_MELEE_PCT) {
    p.enqueue(CM_HIT, p.x, p.y, getNextDirection(p.x, p.y, t.x, t.y), now);
    return 'acted';
  }
  return null;
}

/** Wears the first bag item matching `ok` (with uses left) in the charm slot. */
function wearFromBag(p: Player, ok: (std: { stdMode: number; shape: number }) => boolean, x: FightTactics): boolean {
  const u = p.bag.find((b) => {
    const std = p.stdItem(b.index);
    return std !== undefined && ok(std) && b.dura >= 100;
  });
  return u !== undefined && x.wearCharm(u);
}
