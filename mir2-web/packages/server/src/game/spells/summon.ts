// Summons and taming (decision 7): MakeSlave (M2Server/ObjBase.pas:7159-7186), MagMakeSlave (Summon Skeleton 17,
// Magic.pas:1387-1416), MagMakeSinSuSlave (Summon Shinsu 30, 1353-1385), RecallSlave and MagTamming (Taming 20,
// 773-900). Slave speeds: TWhiteSkeleton.sub_4AAD54 (ObjMon.pas:1348-1353), TElfWarriorMonster.ResetElfMon
// (ObjMon.pas:1739-1744). The shinsu does not change into its warrior form (神兽1, race 114): it fights as it is, with
// the warrior-form timing (deviation).
import { frontPosition } from '@mir2/shared/game/combat';
import { SKILL_SINSU, SKILL_SKELLETON, SKILL_TAMMING } from '@mir2/shared/game/magic';
import { encodeCharDesc } from '@mir2/shared/protocol/messages';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_DIGUP } from '@mir2/shared/protocol/idents';
import { makeWord } from '@mir2/shared/util/delphi';
import { isProperTarget } from '../attack';
import type { GameContext } from '../context';
import { breakHolySeize, openHolySeize } from '../events';
import { Monster } from '../monster';
import type { Player } from '../player';
import type { Cast, SpellHandler } from '../spellCore';
import { checkAmulet, useAmulet, withAmulet } from './taoist';

/** g_Config.sSkeleton / sDragon (M2Share.pas:2061-2066). */
export const SKELETON_NAME = '变异骷髅';
export const SHINSU_NAME = '神兽';
/** GeeM2 BoneFammCount = 1, DogzCount = 1 (setup 335, 366): both compare with the whole slave list. */
export const SKELETON_COUNT = 1;
export const SHINSU_COUNT = 1;
/** The summon royalty: 10 days. */
export const SUMMON_ROYALTY_MS = 10 * 24 * 60 * 60 * 1000;
/** GeeM2 MagTammingLevel 50, MagTammingTargetLevel 1, MagTammingHPRate 1000, MagTammingCount 5 (setup 881-884). */
export const TAMING_MAX_LEVEL = 50;
export const TAMING_TARGET_LEVEL = 1;
export const TAMING_HP_RATE = 1000;
export const TAMING_MAX_SLAVES = 5;

/**
 * MakeSlave: refused when the master has maxCount slaves (any kind); the monster appears on the cell in front of the
 * master (or the nearest free cell), belongs to it, gets the levels, RecalcAbilitys and half of its missing HP. The
 * summon classes then send RM_DIGUP (TWhiteSkeleton / TElfMonster Run, ObjMon.pas:1336-1344, 1673-1679).
 */
export function makeSlave(ctx: GameContext, p: Player, name: string, makeLevel: number, expLevel: number, maxCount: number, now: number): Monster | null {
  if (p.slaves.length >= maxCount) return null;
  const f = frontPosition(p.x, p.y, p.dir, p.envir.width, p.envir.height);
  const m = ctx.regenMonster(name, p.envir, f.x, f.y, now);
  if (!m) return null;
  m.master = p;
  m.masterRoyaltyTick = now + SUMMON_ROYALTY_MS;
  m.slaveMakeLevel = makeLevel;
  m.slaveExpLevel = expLevel;
  // An AI bot's summon keeps the Delphi DC (the summon options are for the human players).
  m.slaveDcMult = p.bot ? 1 : ctx.taoist?.summonDcMult ?? 1;
  m.recalcAbility();
  if (m.hp < m.maxHp) m.hp += Math.floor((m.maxHp - m.hp) / 2);
  m.applySlaveSpeeds(ctx.taoist);
  m.walkTick = now + 2000;
  p.slaves.push(m);
  m.dir = 5;
  const body = encodeCharDesc({ feature: m.feature(), status: m.charStatus });
  ctx.sendRef(m, makeMessage(SM_DIGUP, { recog: m.id, param: m.x, tag: m.y, series: makeWord(m.dir, 0) }, body));
  return m;
}

/** RecallSlave: the slave with this name comes to the cell in front of its master. */
export function recallSlave(ctx: GameContext, p: Player, name: string): void {
  for (const s of p.slaves) {
    if (s.name !== name || s.death || s.ghost) continue;
    const f = frontPosition(p.x, p.y, p.dir, p.envir.width, p.envir.height);
    if (!p.envir.canWalk(f.x, f.y)) continue;
    p.envir.relocate(s, f.x, f.y);
    ctx.sendRef(s, makeMessage(SM_DIGUP, { recog: s.id, param: s.x, tag: s.y, series: makeWord(s.dir, 0) },
      encodeCharDesc({ feature: s.feature(), status: s.charStatus })));
  }
}

/**
 * Not Delphi (MIR2_SUMMONS_PER_CAST, MIR2_MAX_SUMMONS): makes up to `summonsPerCast` slaves, while the master has
 * fewer than `maxSummons`. Delphi / GeeM2: one per cast, limit 1. An AI bot keeps the Delphi limits. Returns how many
 * came.
 */
function makeSlaves(c: Cast, name: string, delphiMax: number): number {
  const t = c.p.bot ? undefined : c.ctx.taoist;
  const max = t ? t.maxSummons : delphiMax;
  let made = 0;
  for (let i = 0; i < (t?.summonsPerCast ?? 1); i++) {
    if (!makeSlave(c.ctx, c.p, name, c.m.level, c.m.level, max, c.now)) break;
    made++;
  }
  return made;
}

/** Summon Skeleton (17, in the amulet group): one skeleton at the skill level. */
function summonSkeleton(c: Cast): void {
  if (makeSlaves(c, SKELETON_NAME, SKELETON_COUNT) > 0) c.train = true;
}

/** Summon Shinsu (30): 5 amulets (fails without); a second cast calls the living shinsu back instead. */
function summonShinsu(c: Cast): void {
  c.fail = true;
  const slot = checkAmulet(c.p, 5, 1);
  if (slot < 0) return;
  useAmulet(c.p, 5, slot);
  if (makeSlaves(c, SHINSU_NAME, SHINSU_COUNT) > 0) c.train = true;
  else recallSlave(c.ctx, c.p, SHINSU_NAME);
  c.fail = false;
}

/** Delphi RandomRange(a, b) = a + Random(b - a). */
function randomRange(ctx: GameContext, a: number, b: number): number {
  return a + ctx.rng.random(b - a);
}

/**
 * MagTamming (the "Davy" version of this source). Not on players. Random(4 - level) = 0: the target forgets its
 * target; then 1/2: a monster up to the caster's level + 2 with RandomRange(Lvl, Lvl + 20) + level * 5 > its level + 1,
 * tameable (not tamed before, not undead, level <= 50, the caster has < 5 slaves) becomes a slave on Random(n) = 0
 * (n = 2, or MaxHP div 1000 doubled); else 1/14 it dies; an undead that fails the tame check dies on 1/20. The other
 * half holds it for Random(level * 5 + 10) seconds. Crazy mode (the red name) is not ported. Returns true when the
 * first roll passed, else on Random(2) = 0.
 */
function magTamming(c: Cast, t: Monster): boolean {
  const { ctx, p, m } = c;
  const lv = m.level;
  if (ctx.rng.random(4 - lv) !== 0) return ctx.rng.random(2) === 0;
  t.target = null;
  if (ctx.rng.random(2) === 0) {
    if (t.level <= p.level + 2 && randomRange(ctx, p.level, p.level + 20) + lv * 5 > t.level + TAMING_TARGET_LEVEL) {
      if (!t.noTame && !t.undead && t.level <= TAMING_MAX_LEVEL && p.slaves.length < TAMING_MAX_SLAVES) {
        let n = Math.floor(t.maxHp / TAMING_HP_RATE);
        n = n <= 2 ? 2 : n + n;
        if (t.master !== p && ctx.rng.random(n) === 0) {
          if (t.master) t.hp = Math.floor(t.hp / 10);
          t.master = p;
          t.masterRoyaltyTick = c.now + (randomRange(ctx, 0, p.level) + 60 * Math.floor(p.level / 10) + (lv << 2) * 5) * 60_000;
          t.slaveMakeLevel = lv;
          breakHolySeize(t);
          if (1500 - lv * 200 < t.walkSpeed) t.walkSpeedMs = 1500 - lv * 200;
          if (2000 - lv * 200 < t.nextHitTime) t.nextHitMs = 2000 - lv * 200;
          t.noTame = true;
          p.slaves.push(t);
        } else if (ctx.rng.random(14) === 0) {
          t.hp = 0;
        }
      } else if (t.undead && ctx.rng.random(20) === 0) {
        t.hp = 0;
      }
    }
  } else {
    openHolySeize(t, ctx.rng.random(lv * 5 + 10) * 1000, c.now);
  }
  return true;
}

/** Taming (20): a proper monster target. */
function taming(c: Cast): void {
  const t = c.target;
  if (!(t instanceof Monster) || !isProperTarget(c.p, t, c.now, c.ctx)) return;
  if (magTamming(c, t)) c.train = true;
}

export const SUMMON_SPELLS: readonly (readonly [number, SpellHandler])[] = [
  [SKILL_SKELLETON, withAmulet(summonSkeleton)],
  [SKILL_SINSU, summonShinsu],
  [SKILL_TAMMING, taming],
];
