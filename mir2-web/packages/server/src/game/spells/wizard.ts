// Wizard skills of TMagicManager.DoSpell (M2Server/Magic.pas): Fireball / Great Fireball (272-298), Repulsion (378,
// MagPushArround 146-170), Hellfire (382-394), Lightning Beam (395-406), Thunderbolt (407-419), Teleport (494-499,
// MagSaceMove 951-970), Fire Explosion (510-517, MagBigExplosion 1170-1189), Thunder Storm (518-521, MagElecBlizzard
// 1191-1216), Magic Shield (568-571), Turn Undead (572-577, MagTurnUndead 901-925) and Ice Storm (578-585). Power =
// GetAttackPower(GetPower(MPow) + MC.lo, MC.hi - MC.lo + 1). Bolts train only on monsters (race >= RC_ANIMAL).
// Fire Wall (22, MagMakeFireCross 1135-1169) makes ET_FIRE ground events (events.ts). Taming (20) needs slaves (summon.ts).
import { getNextDirection } from '@mir2/shared/game/direction';
import {
  getPower, magicAttackPower, mPow, rangePower, SKILL_EARTHFIRE, SKILL_FIRE, SKILL_FIREBALL, SKILL_FIREBALL2, SKILL_FIREBOOM,
  SKILL_FIREWIND,
  SKILL_KILLUNDEAD, SKILL_LIGHTENING, SKILL_LIGHTFLOWER, SKILL_SHIELD, SKILL_SHOOTLIGHTEN, SKILL_SNOWWIND, SKILL_SPACEMOVE,
} from '@mir2/shared/game/magic';
import { encodeMagicFire } from '@mir2/shared/protocol/bodies';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { ET_FIRE, SM_MAGICFIRE } from '@mir2/shared/protocol/idents';
import { bankersRound, makeWord } from '@mir2/shared/util/delphi';
import { isProperTarget } from '../attack';
import {
  BOLT_DELAY_MS, charPushed, magCanHitTarget, magPassThroughMagic, mapCreatures, nextPosition, sendDelayMagic, type Cast,
  type SpellHandler,
} from '../spellCore';
import { makeEvent } from '../events';
import { bubbleDefenceUp, magStruck } from '../status';

/** M2Share.pas:2077-2079 nFireBoomRage, nSnowWindRange, nElecBlizzardRange; GeeM2 MagTurnUndeadLevel (setup 879). */
export const FIRE_BOOM_RANGE = 1;
export const SNOW_WIND_RANGE = 1;
export const ELEC_BLIZZARD_RANGE = 2;
export const TURN_UNDEAD_MAX_LEVEL = 60;

/**
 * Not Delphi (user decisions 2026-12-11): stronger spells for player wizards (a human caster; AI bots keep the Delphi
 * values). Fire Wall: a (2r + 1) square of fire instead of the plus of 5 cells (r 3 = 7x7, 49 cells; fire on a
 * blocked map cell is skipped) lasting 7 times as long; Thunder Storm (地狱雷光): radius 5 (11x11) around the caster, and
 * non-undead MONSTERS take full power instead of 1/10 (players still take 1/10); Ice Storm (冰咆哮): radius 3 (7x7).
 */
export const HUMAN_FIRE_WALL_RADIUS = 3;
export const HUMAN_FIRE_WALL_TIME_MULT = 7;
export const HUMAN_ELEC_BLIZZARD_RANGE = 5;
export const HUMAN_SNOW_WIND_RANGE = 3;

/** GetAttackPower(GetPower(MPow) + LoWord(MC), HiWord(MC) - LoWord(MC) + 1) with the caster's luck. */
export function mcPower(c: Cast): number {
  const { ctx, p, def, m } = c;
  return magicAttackPower(ctx.rng, getPower(ctx.rng, def, m.level, mPow(ctx.rng, def)), p.mc, p.luck);
}

/**
 * Fireball (1) / Great Fireball (5): the path must reach the target (MagCanHitTarget), a proper target that passes
 * the anti-magic roll and stands within 1 cell of the aimed cell; the hit lands 600 ms later (RM_DELAYMAGIC, rage 2).
 * Otherwise the fire message carries no target.
 */
function fireball(c: Cast): void {
  const { ctx, p } = c;
  const t = c.target;
  if (t && magCanHitTarget(p.envir, p.x, p.y, t) && isProperTarget(p, t, c.now, ctx) && t.antiMagic <= ctx.rng.random(10) &&
      Math.abs(t.x - c.x) <= 1 && Math.abs(t.y - c.y) <= 1) {
    sendDelayMagic(c, mcPower(c), t, BOLT_DELAY_MS);
    if (!t.isPlayer) c.train = true;
  } else {
    c.target = null;
  }
}

/** Thunderbolt (11): no path check; anti-magic roll; undead take 1.5 times the power. */
function thunderbolt(c: Cast): void {
  const { ctx, p } = c;
  const t = c.target;
  if (t && isProperTarget(p, t, c.now, ctx) && ctx.rng.random(10) >= t.antiMagic) {
    let power = mcPower(c);
    if (t.undead) power = bankersRound(power * 1.5);
    sendDelayMagic(c, power, t, BOLT_DELAY_MS);
    if (!t.isPlayer) c.train = true;
  } else {
    c.target = null;
  }
}

/**
 * Hellfire (9) / Lightning Beam (10): a line from the cell next to the caster toward the aimed cell; the fire message
 * points at the cell 5 (Hellfire) or 8 (Beam) steps ahead. Trains when a creature was hit.
 */
function line(steps: number, undeadAttack: boolean): SpellHandler {
  return (c: Cast): void => {
    const { p } = c;
    const dir = getNextDirection(p.x, p.y, c.x, c.y);
    const first = nextPosition(p.envir, p.x, p.y, dir, 1);
    if (!first) return;
    const end = nextPosition(p.envir, p.x, p.y, dir, steps);
    if (end) {
      c.x = end.x;
      c.y = end.y;
    }
    if (magPassThroughMagic(c, first.x, first.y, c.x, c.y, mcPower(c), undeadAttack) > 0) c.train = true;
  };
}

/**
 * MagPushArround (Repulsion 8): every creature in view within 1 cell, alive, below the caster's level: pushed when
 * Random(20) < 6 + level * 3 + level gap and it is a proper target; 1 + max(0, level - 1) + Random(2) cells away from
 * the caster. Trains when one was pushed. (m_boStickMode monsters do not exist in M4.)
 */
function repulsion(c: Cast): void {
  const { ctx, p, m } = c;
  let pushed = 0;
  for (const o of p.envir.objectsInRange(p.x, p.y, 1)) {
    if (o.death || o.ghost || o === p || p.level <= o.level) continue;
    const gap = p.level - o.level;
    if (!(ctx.rng.random(20) < 6 + m.level * 3 + gap)) continue;
    if (!isProperTarget(p, o, c.now, ctx)) continue;
    const n = 1 + Math.max(0, m.level - 1) + ctx.rng.random(2);
    charPushed(ctx, o, getNextDirection(p.x, p.y, o.x, o.y), n);
    pushed++;
  }
  if (pushed > 0) c.train = true;
}

/**
 * MagSaceMove (Teleport 21): SM_MAGICFIRE goes out first (boSpellFire off); succeeds when Random(11) < level * 2 + 4,
 * then SM_SPACEMOVE_HIDE2 and a random cell. Decision 1: a random cell of the CURRENT map (Delphi: the home map).
 */
function teleport(c: Cast): void {
  const { ctx, p } = c;
  ctx.sendRef(p, fireMessage(c), true);
  c.fire = false;
  if (ctx.rng.random(11) < c.m.level * 2 + 4) {
    ctx.spaceMove(p, p.envir.name, null, null, c.now, true);
    c.train = true;
  }
}

/** MagBigExplosion (Fire Explosion 23 / Ice Storm 33): every proper target within `range` of the aimed cell, at once. */
function explosion(range: number, humanRange = range): SpellHandler {
  return (c: Cast): void => {
    const { ctx, p } = c;
    const power = mcPower(c);
    const r = p.bot ? range : humanRange;
    if (r > range) c.radius = r;
    for (const o of mapCreatures(p.envir, c.x, c.y, r)) {
      if (!isProperTarget(p, o, c.now, ctx)) continue;
      p.setTarget(o, c.now);
      magStruck(ctx, o, p, power, c.now);
      c.train = true;
    }
  };
}

/**
 * MagElecBlizzard (Thunder Storm 24): around the caster; non-undead targets take power div 10 (sic). A player wizard
 * (not a bot) casts it over HUMAN_ELEC_BLIZZARD_RANGE and non-undead monsters take the full power.
 */
function thunderStorm(c: Cast): void {
  const { ctx, p } = c;
  const power = mcPower(c);
  const r = p.bot ? ELEC_BLIZZARD_RANGE : HUMAN_ELEC_BLIZZARD_RANGE;
  if (r > ELEC_BLIZZARD_RANGE) c.radius = r;
  for (const o of mapCreatures(p.envir, p.x, p.y, r)) {
    const pw = o.undead || (!p.bot && !o.isPlayer) ? power : Math.floor(power / 10);
    if (!isProperTarget(p, o, c.now, ctx)) continue;
    magStruck(ctx, o, p, pw, c.now);
    c.train = true;
  }
}

/** Magic Shield (31): GetPower(GetRPow(MC) + 15) seconds; refused while it runs. */
function magicShield(c: Cast): void {
  const { ctx, p, def, m } = c;
  const seconds = getPower(ctx.rng, def, m.level, rangePower(ctx.rng, p.mc) + 15);
  if (bubbleDefenceUp(ctx, p, m.level, seconds, c.now)) c.train = true;
}

/**
 * MagTurnUndead (32): a proper undead target is struck (it targets the caster; the 10 s run-away mode is not ported);
 * killed when Random(2) + caster level - 1 > its level, its level < 60 and Random(100) < level * 7 + 15 + level gap.
 */
function turnUndead(c: Cast): void {
  const { ctx, p, m } = c;
  const t = c.target;
  if (!t || !isProperTarget(p, t, c.now, ctx) || !t.undead) return;
  const monster = t as typeof t & { struck?: (ctx: Cast['ctx'], hiter: typeof p, now: number) => void };
  monster.struck?.(ctx, p, c.now);
  p.setTarget(t, c.now);
  if (ctx.rng.random(2) + (p.level - 1) > t.level && t.level < TURN_UNDEAD_MAX_LEVEL) {
    const gap = p.level - t.level;
    if (ctx.rng.random(100) < (m.level << 3) - m.level + 15 + gap) {
      t.setLastHiter(p, c.now);
      t.hp = 0;
      c.train = true;
    }
  }
}

/**
 * MagMakeFireCross (Fire Wall 22): a fire event on the aimed cell and its 4 neighbours where no event is open (a player
 * wizard: the HUMAN_FIRE_WALL_RADIUS square on walkable cells, HUMAN_FIRE_WALL_TIME_MULT times as long); time
 * GetPower(10) + (GetRPow(MC) shr 1) seconds; damage per burn = the MC power. (DisableInSafeZoneFireCross is off in
 * GeeM2.) Always trains (the function returns 1).
 */
function fireWall(c: Cast): void {
  const { ctx, p, def, m } = c;
  const damage = mcPower(c);
  const base = getPower(ctx.rng, def, m.level, 10) + (rangePower(ctx.rng, p.mc) >> 1);
  const seconds = p.bot ? base : base * HUMAN_FIRE_WALL_TIME_MULT;
  const r = p.bot ? 1 : HUMAN_FIRE_WALL_RADIUS;
  const cells: [number, number][] = [];
  for (let dy = -r; dy <= r; dy++) {
    for (let dx = -r; dx <= r; dx++) {
      // A bot (and the centre plus of a player) keeps the Delphi cells: the plus of 5.
      const plus = Math.abs(dx) + Math.abs(dy) <= 1;
      if (p.bot ? plus : plus || p.envir.isWalkable(c.x + dx, c.y + dy)) cells.push([dx, dy]);
    }
  }
  for (const [dx, dy] of cells) {
    const x = c.x + dx;
    const y = c.y + dy;
    if (ctx.eventAt(p.envir, x, y)) continue;
    const e = makeEvent(ctx.nextEventId(), p.envir, x, y, ET_FIRE, seconds * 1000, c.now);
    e.damage = damage;
    e.owner = p;
    ctx.addEvent(e);
  }
  c.train = true;
}

/** SM_MAGICFIRE as DoSpell sends it (Teleport sends it early). */
function fireMessage(c: Cast): GameMessage {
  return makeMessage(SM_MAGICFIRE, { recog: c.p.id, param: c.x, tag: c.y, series: makeWord(c.def.effectType, c.def.effect) },
    encodeMagicFire(c.target?.id ?? 0));
}

export const WIZARD_SPELLS: readonly (readonly [number, SpellHandler])[] = [
  [SKILL_FIREBALL, fireball],
  [SKILL_FIREBALL2, fireball],
  [SKILL_FIREWIND, repulsion],
  [SKILL_LIGHTENING, thunderbolt],
  [SKILL_FIRE, line(5, false)],
  [SKILL_SHOOTLIGHTEN, line(8, true)],
  [SKILL_SPACEMOVE, teleport],
  [SKILL_EARTHFIRE, fireWall],
  [SKILL_FIREBOOM, explosion(FIRE_BOOM_RANGE)],
  [SKILL_LIGHTFLOWER, thunderStorm],
  [SKILL_SHIELD, magicShield],
  [SKILL_KILLUNDEAD, turnUndead],
  [SKILL_SNOWWIND, explosion(SNOW_WIND_RANGE, HUMAN_SNOW_WIND_RANGE)],
];
