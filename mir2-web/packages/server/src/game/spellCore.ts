// Shared parts of the skill code (M2Server/ObjBase.pas, Magic.pas): the Cast state of TMagicManager.DoSpell,
// CretInNearXY (ObjBase.pas:16854-16890), MagCanHitTarget (24055-24089), MagPassThroughMagic (2536-2574) and
// RM_DELAYMAGIC (4565-4584). spell.ts runs the casts; spells/*.ts hold the per-skill code.
import { frontPosition } from '@mir2/shared/game/combat';
import { getNextDirection } from '@mir2/shared/game/direction';
import type { MagicDef, UserMagic } from '@mir2/shared/game/magic';
import { encodeCharDesc } from '@mir2/shared/protocol/messages';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_BACKSTEP } from '@mir2/shared/protocol/idents';
import { bankersRound, makeWord } from '@mir2/shared/util/delphi';
import { VIEW_RANGE } from '../config';
import { isProperTarget } from './attack';
import type { GameContext } from './context';
import type { Creature } from './creature';
import type { Envir } from './envir';
import type { Player } from './player';
import { magStruck, magStruckDamage } from './status';

/** Delays of the delayed hits (Magic.pas: RM_DELAYMAGIC 600 ms bolts, 1200 ms Soul Fireball). */
export const BOLT_DELAY_MS = 600;
/** MagPassThroughMagic: SendDelayMsg(RM_MAGSTRUCK, ..., 600) per creature on the line. */
export const PASS_THROUGH_DELAY_MS = 600;

/** One cast in progress: the inputs and the boTrain / boSpellFail / boSpellFire flags of DoSpell. */
export interface Cast {
  readonly ctx: GameContext;
  readonly p: Player;
  readonly m: UserMagic;
  readonly def: MagicDef;
  /** The aimed cell (the target's cell when the target was near the click). */
  x: number;
  y: number;
  /** TargeTBaseObject; the SM_MAGICFIRE body carries its id (0 when null). */
  target: Creature | null;
  readonly now: number;
  train: boolean;
  fail: boolean;
  fire: boolean;
  /** Not Delphi: the area radius of a spell a player wizard cast bigger (SM_MAGICFIRE tells the client to draw it larger). */
  radius?: number;
}

export type SpellHandler = (c: Cast) => void;

/** The object with this id near the player (Delphi passes the object pointer in CM_SPELL). */
export function findNear(p: Player, id: number): Creature | null {
  if (id === 0) return null;
  for (const o of p.envir.objectsInRange(p.x, p.y, VIEW_RANGE)) if (o.id === id && !o.ghost) return o;
  return null;
}

/** CretInNearXY (ObjBase.pas:16854-16890): the target stands within 1 cell of (x, y). */
export function cretInNearXY(target: Creature | null, x: number, y: number): boolean {
  return target !== null && !target.ghost && Math.abs(target.x - x) <= 1 && Math.abs(target.y - y) <= 1;
}

/** Envir.GetNextPosition: one or more steps in dir; false outside the map. */
export function nextPosition(envir: Envir<Creature>, x: number, y: number, dir: number, steps: number): { x: number; y: number } | null {
  const DX = [0, 1, 1, 1, 0, -1, -1, -1];
  const DY = [-1, -1, 0, 1, 1, 1, 0, -1];
  const nx = x + DX[dir & 7] * steps;
  const ny = y + DY[dir & 7] * steps;
  if (nx < 0 || ny < 0 || nx >= envir.width || ny >= envir.height) return null;
  return { x: nx, y: ny };
}

/**
 * MagCanHitTarget: walk from (x, y) toward the target up to 13 steps through valid cells. True when the walk reaches
 * the target, or when a step ends farther away (by |dx| + |dy|) than the start distance (the Delphi code never updates
 * that distance: `n1C := n20` instead of `n20 := n1C`; ported as is).
 */
export function magCanHitTarget(envir: Envir<Creature>, x: number, y: number, target: Creature | null): boolean {
  if (!target) return false;
  const start = Math.abs(x - target.x) + Math.abs(y - target.y);
  let cx = x;
  let cy = y;
  for (let i = 0; i < 13; i++) {
    const dir = getNextDirection(cx, cy, target.x, target.y);
    const n = nextPosition(envir, cx, cy, dir, 1);
    if (!n || !envir.isValidCell(n.x, n.y)) return false;
    cx = n.x;
    cy = n.y;
    if (cx === target.x && cy === target.y) return true;
    if (Math.abs(cx - target.x) + Math.abs(cy - target.y) > start) return true;
  }
  return false;
}

/**
 * RM_DELAYMAGIC on the caster: GetMagStruckDamage(target, power) > 0 is only a check (its roll and the Magic Shield
 * time loss happen as in Delphi); then SetTargetCreat; a monster takes power / 1.2 (Round); the hit lands when the
 * target is still within `rage` cells of the aimed cell (RM_MAGSTRUCK at once).
 */
export function delayMagic(ctx: GameContext, caster: Creature, power: number, x: number, y: number, rage: number, target: Creature, now: number): void {
  if (caster.ghost || target.ghost || target.death) return;
  if (magStruckDamage(ctx.rng, target, power) <= 0) return;
  caster.setTarget(target, now);
  if (!target.isPlayer) power = bankersRound(power / 1.2);
  if (Math.abs(x - target.x) <= rage && Math.abs(y - target.y) <= rage) magStruck(ctx, target, caster, power, now);
}

/** SendDelayMsg(RM_DELAYMAGIC, ..., delayMs) from the caster. */
export function sendDelayMagic(c: Cast, power: number, target: Creature, delayMs: number, rage = 2): void {
  const { ctx, p, x, y } = c;
  ctx.later(c.now + delayMs, (t) => delayMagic(ctx, p, power, x, y, rage, target, t));
}

/**
 * MagPassThroughMagic: from (sx, sy) toward (tx, ty), at most 13 cells: every proper target that passes the anti-magic
 * roll gets RM_MAGSTRUCK after 600 ms. With `undeadAttack` the power grows by 1.5 for every creature hit (sic: the
 * Delphi code reassigns magpwr; Lightning Beam passes True for every target). Returns the count of creatures hit.
 */
export function magPassThroughMagic(c: Cast, sx: number, sy: number, tx: number, ty: number, power: number, undeadAttack: boolean): number {
  const { ctx, p } = c;
  let count = 0;
  let x = sx;
  let y = sy;
  for (let i = 0; i <= 12; i++) {
    const o = p.envir.objectsAt(x, y).find((b) => !b.death && !b.ghost) ?? null;
    if (o && isProperTarget(p, o, c.now, ctx) && ctx.rng.random(10) >= o.antiMagic) {
      if (undeadAttack) power = bankersRound(power * 1.5);
      const pw = power;
      ctx.later(c.now + PASS_THROUGH_DELAY_MS, (t) => magStruck(ctx, o, p, pw, t));
      count++;
    }
    if (x === tx && y === ty) break;
    const n = nextPosition(p.envir, x, y, getNextDirection(x, y, tx, ty), 1);
    if (!n) break;
    x = n.x;
    y = n.y;
  }
  return count;
}


/** GetMapBaseObjects (ObjBase.pas:19545-19590): the living creatures within `range` cells of (x, y). */
export function mapCreatures(envir: Envir<Creature>, x: number, y: number, range: number): Creature[] {
  return envir.objectsInRange(x, y, range).filter((o) => !o.death && !o.ghost);
}

/** CharPushed walk delay for monsters (ObjBase.pas:2524): m_dwWalkTick + 800 per pushed cell. */
export const PUSH_WALK_DELAY_MS = 800;

/**
 * CharPushed (ObjBase.pas:2504-2532): up to `count` cells in dir while the cell in front passes CanWalk; every cell
 * sends SM_BACKSTEP (RM_PUSH: Recog id, Param x, Tag y, Series MakeWord(back dir, light), body TCharDesc) to everyone in
 * view, the pushed one too. The creature ends facing back (toward the pusher), or keeps its direction when it did not
 * move. Returns the cells moved.
 */
export function charPushed(ctx: GameContext, c: Creature, dir: number, count: number): number {
  const oldDir = c.dir;
  const back = (dir + 4) % 8;
  c.dir = dir;
  let moved = 0;
  for (let i = 0; i < count; i++) {
    const f = frontPosition(c.x, c.y, dir, c.envir.width, c.envir.height);
    if (!c.envir.moveTo(c, f.x, f.y)) break;
    const body = encodeCharDesc({ feature: c.feature(), status: c.charStatus });
    ctx.sendRef(c, makeMessage(SM_BACKSTEP, { recog: c.id, param: c.x, tag: c.y, series: makeWord(back, 0) }, body), true);
    moved++;
    const m = c as Creature & { walkTick?: number };
    if (!c.isPlayer && m.walkTick !== undefined) m.walkTick += PUSH_WALK_DELAY_MS;
  }
  c.dir = moved === 0 ? oldDir : back;
  return moved;
}
