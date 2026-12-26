// CM_TURN / CM_WALK / CM_RUN / CM_HIT family on the server. Ported from TPlayObject (M2Server/ObjBase.pas).
// Not ported: the m_boClientFlag gold anti-cheat in ClientWalkXY (ObjBase.pas:9643-9690), SpeedControlMode 1,
// KickOverSpeed, mining with CM_HEAVYHIT (8823-8850).
import { getNextDirection, nextPos } from '@mir2/shared/game/direction';
import { U_WEAPON } from '@mir2/shared/game/items';
import { STATE_TRANSPARENT } from '@mir2/shared/game/magic';
import { gateKey, type MapInfoData } from '@mir2/shared/game/mapInfo';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_BIGHIT, CM_FIREHIT, CM_HEAVYHIT, CM_HIT, CM_LONGHIT, CM_PICKUP, CM_POWERHIT, CM_RUN, CM_SPELL, CM_TURN, CM_WALK, CM_WIDEHIT,
  SM_ACTION_FAIL, SM_ACTION_GOOD, SM_RUN, SM_TURN, SM_WALK,
} from '@mir2/shared/protocol/idents';
import { actorHeader, encodeCharDesc, encodeTurn } from '@mir2/shared/protocol/messages';
import {
  ACTION_INTERVAL_MS, DROP_OVER_SPEED_MS, HIT_INTERVAL_MS, ITEM_SPEED, MAX_HIT_MSG_COUNT, MAX_RUN_MSG_COUNT, MAX_SPELL_MSG_COUNT,
  MAX_TURN_MSG_COUNT, MAX_WALK_MSG_COUNT, RUN_INTERVAL_MS, STRUCK_TIME_MS, TURN_INTERVAL_MS, WALK_INTERVAL_MS,
} from '../config';
import { attackDir } from './attack';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { pickUp } from './drops';
import { PICKAXE_SHAPE, pileStones } from './mining';
import { actorNameColorFor, actorShowNameFor } from './pk';
import type { Player, QueuedAction } from './player';
import { clientSpellXY } from './spell';
import { autoFireSwordResync, slayingCounter } from './spells/warrior';

/** ObjBase.pas:1223 default name colour index. */
export const DEFAULT_NAME_COLOR = 255;

export const HIT_IDENTS: readonly number[] = [CM_HIT, CM_HEAVYHIT, CM_BIGHIT, CM_POWERHIT, CM_LONGHIT, CM_WIDEHIT, CM_FIREHIT];

/** ClientHitXY (ObjBase.pas:8862-8868): the hit mode of each hit ident. */
export const HIT_MODES: ReadonlyMap<number, number> = new Map([
  [CM_HIT, 0], [CM_HEAVYHIT, 1], [CM_BIGHIT, 2], [CM_POWERHIT, 3], [CM_LONGHIT, 4], [CM_WIDEHIT, 5], [CM_FIREHIT, 7],
]);

export type ActionContext = GameContext;

export interface ActionResult {
  ok: boolean;
  /** > 0: too early; re-queue after this many ms (dwDelayTime). */
  delay: number;
}

/** Not Delphi: for an AI bot the SM_TURN slow flag, level, job and status code (shown over its HP bar). */
function botInfo(c: Creature): { slow: boolean; level: number; job: number; botState: number } {
  const b = c as { bot?: boolean; level?: number; job?: number; botState?: number };
  return b.bot === true
    ? { slow: true, level: b.level ?? 0, job: b.job ?? 0, botState: b.botState ?? 0 }
    : { slow: false, level: 0, job: 0, botState: 0 };
}

/** SM_TURN / SM_WALK / SM_RUN about c (ObjBase.pas:5292-5320, 5430-5463). withName: for new viewers (25704-25728). */
export function actorMessage(
  ident: number,
  c: Creature,
  withName = false,
  viewer: Creature | null = null,
  ctx?: GameContext,
): GameMessage {
  const desc = { feature: c.feature(), status: c.charStatus };
  const body = ident === SM_TURN
    ? encodeTurn({
      ...desc, name: withName ? actorShowNameFor(c, ctx) : '', nameColor: actorNameColorFor(viewer, c, ctx),
      ...botInfo(c),
    })
    : encodeCharDesc(desc);
  return makeMessage(ident, actorHeader(c.id, c.x, c.y, c.dir), body);
}

/**
 * ObjBase.pas:25225-25360 CheckActionStatus. Returns 0 (go ahead) or the delay. The struck pause comes first; the same
 * action as last time needs no gap; hits count as CM_HIT. All GeeM2 combination intervals are 200 ms.
 */
export function checkActionStatus(p: Player, ident: number, now: number): number {
  const sinceStruck = now - p.struckTick;
  if (STRUCK_TIME_MS > sinceStruck) {
    p.oldDir = p.dir;
    return STRUCK_TIME_MS - sinceStruck;
  }
  if (p.oldIdent === ident) return 0;
  const id = HIT_IDENTS.includes(ident) ? CM_HIT : ident;
  const elapsed = now - p.actionTick;
  const interval = byPlayerSpeed(p, ACTION_INTERVAL_MS);
  let delay = 0;
  if (elapsed >= interval) p.actionTick = now;
  else delay = interval - elapsed;
  p.oldIdent = id;
  p.oldDir = p.dir;
  return delay;
}

/** Not Delphi: an interval divided by the player speed (MIR2_PLAYER_SPEED; Player.speed 1 = unchanged). */
export function byPlayerSpeed(p: Player, ms: number): number {
  return p.speed === 1 ? ms : Math.round(ms / p.speed);
}

/**
 * Not Delphi: an AI bot steps once per client step animation (6 frames x 100 ms), like a person whose client sends
 * the next step when the last one has played. WALK_INTERVAL_MS (400) is only the server's limit; a bot that used it
 * ran ahead of its picture on the clients, which then lost it (SM_DISAPPEAR) while it still ran on the screen.
 */
export const BOT_STEP_MS = 600;

/** Interval check shared by ClientWalkXY (ObjBase.pas:9599-9631) and ClientRunXY (9512-9550). 0 = go ahead. */
function moveDelay(p: Player, interval: number, now: number): number {
  const elapsed = now - p.moveTick;
  if (elapsed >= interval) return 0;
  p.moveCount++;
  let delay = interval - elapsed;
  const third = Math.floor(interval / 3);
  if (delay > third) {
    if (p.moveCount >= 4) {
      p.moveTick = now;
      p.moveCount = 0;
      delay = third;
    } else {
      p.moveCount = 0;
    }
  }
  return delay;
}

/** ObjBase.pas:1995-2072 WalkTo + Walk(RM_WALK) -> SendRefMsg (20169-20270). The direction changes even if the move fails. */
export function walkTo(ctx: GameContext, c: Creature, dir: number): boolean {
  if (c.holySeize) return false; // ObjBase.pas:2004: a held creature does not move (Trap Hexagon)
  c.dir = dir;
  const n = nextPos(c.x, c.y, dir);
  if (!c.envir.moveTo(c, n.x, n.y) && !botPassThrough(c, n.x, n.y)) return false;
  ctx.sendRef(c, actorMessage(SM_WALK, c), (c as { autoAction?: boolean }).autoAction === true);
  // ObjBase.pas:2061: a walk ends Hide one second later.
  if (c.transparent && c.hideMode) c.statusTimes[STATE_TRANSPARENT] = 1;
  return true;
}

/**
 * Not Delphi (like the GeeM2 穿人 option, for AI bots only): a bot may walk onto a cell where only other bots or
 * tame summons (`master != null`) stand, so bots and 10-summon taoists do not permanently deadlock narrow gates and
 * corridors. Human players, wild monsters and NPCs still block bots, and bots block them.
 */
function botPassThrough(c: Creature, x: number, y: number): boolean {
  const isBot = (o: Creature): boolean => (o as { bot?: boolean }).bot === true;
  const isPassableForBot = (o: Creature): boolean => isBot(o) || (o as { master?: Creature | null }).master != null;
  if (!isBot(c) || !c.envir.isWalkable(x, y)) return false;
  const live = c.envir.objectsAt(x, y).filter((o) => !o.death && !(o as { doorOpen?: boolean }).doorOpen);
  if (live.length === 0 || !live.every(isPassableForBot)) return false;
  c.envir.relocate(c, x, y);
  return true;
}

/** ObjBase.pas:9244-9340 RunTo: the middle and the landing cell must both pass CanWalk. */
function runTo(ctx: GameContext, p: Player, dir: number): boolean {
  p.dir = dir;
  const mid = nextPos(p.x, p.y, dir, 1);
  const land = nextPos(p.x, p.y, dir, 2);
  if (!p.envir.canWalk(mid.x, mid.y) || !p.envir.moveTo(p, land.x, land.y)) return false;
  ctx.sendRef(p, actorMessage(SM_RUN, p), p.autoAction);
  return true;
}

/** ObjBase.pas:20190-20245 gate trigger after stepping onto a cell: teleports to gate destination via spaceMove. */
export function checkMapGate(ctx: GameContext, p: Player, now: number): boolean {
  const mapInfo = (ctx.data as GameContext['data'] & { mapInfo?: MapInfoData }).mapInfo;
  const gate = mapInfo?.gates.get(gateKey(p.envir.name, p.x, p.y));
  if (!gate) return false;
  return ctx.spaceMove(p, gate.dstMap, gate.dx, gate.dy, now);
}

/** ObjBase.pas:9586-9693 TPlayObject.ClientWalkXY. The server computes the direction itself (9640). */
export function clientWalkXY(ctx: GameContext, p: Player, a: QueuedAction, now: number): ActionResult {
  if (p.death) return { ok: false, delay: 0 };
  if (!a.late) {
    const wait = checkActionStatus(p, CM_WALK, now);
    if (wait > 0) return { ok: false, delay: wait };
    if (p.bot && now - p.moveTick < BOT_STEP_MS) return { ok: false, delay: BOT_STEP_MS - (now - p.moveTick) };
    const delay = moveDelay(p, byPlayerSpeed(p, WALK_INTERVAL_MS), now);
    if (delay > 0) return { ok: false, delay };
  }
  p.moveTick = now;
  const moved = walkTo(ctx, p, getNextDirection(p.x, p.y, a.x, a.y));
  const arrived = moved && p.x === a.x && p.y === a.y;
  if (moved) checkMapGate(ctx, p, now);
  return { ok: arrived, delay: 0 };
}

/** ObjBase.pas:9502-9584 TPlayObject.ClientRunXY. */
export function clientRunXY(ctx: GameContext, p: Player, a: QueuedAction, now: number): ActionResult {
  if (p.death) return { ok: false, delay: 0 };
  if (!a.late) {
    const wait = checkActionStatus(p, CM_RUN, now);
    if (wait > 0) return { ok: false, delay: wait };
    if (p.bot && now - p.moveTick < BOT_STEP_MS) return { ok: false, delay: BOT_STEP_MS - (now - p.moveTick) };
    const delay = moveDelay(p, byPlayerSpeed(p, RUN_INTERVAL_MS), now);
    if (delay > 0) return { ok: false, delay };
  }
  p.moveTick = now;
  const moved = runTo(ctx, p, getNextDirection(p.x, p.y, a.x, a.y));
  const arrived = moved && p.x === a.x && p.y === a.y;
  if (moved) checkMapGate(ctx, p, now);
  return { ok: arrived, delay: 0 };
}

/** ObjBase.pas:16987-17021 TPlayObject.ClientChangeDir: only on the own cell. */
export function clientChangeDir(ctx: GameContext, p: Player, a: QueuedAction, now: number): ActionResult {
  if (p.death) return { ok: false, delay: 0 };
  const wait = checkActionStatus(p, CM_TURN, now);
  if (wait > 0) return { ok: false, delay: wait };
  const elapsed = now - p.turnTick;
  const turnInterval = byPlayerSpeed(p, TURN_INTERVAL_MS);
  if (elapsed < turnInterval) return { ok: false, delay: turnInterval - elapsed };
  if (a.x !== p.x || a.y !== p.y) return { ok: false, delay: 0 };
  p.dir = a.dir;
  ctx.sendRef(p, actorMessage(SM_TURN, p), p.autoAction);
  p.turnTick = now;
  return { ok: true, delay: 0 };
}

/**
 * ObjBase.pas:8751-8884 TPlayObject.ClientHitXY. Interval: max(0, HitIntervalTime - hitSpeed * ItemSpeed) (= 520 ms
 * without items; 8774). Too early: AttackCount + 1; a delay > DropOverSpeed resets the count, or after 4 early hits resets the tick
 * and waits DropOverSpeed. Only on the own cell; the hit idents map to hit modes (HIT_MODES). Then the Slaying counter,
 * m_nHealthTick -= 30 and m_nSpellTick -= 100 (not below 0).
 */
export function clientHitXY(ctx: ActionContext, p: Player, a: QueuedAction, now: number): ActionResult {
  if (p.death) return { ok: false, delay: 0 };
  if (!a.late) {
    const wait = checkActionStatus(p, a.ident, now);
    if (wait > 0) return { ok: false, delay: wait };
    const elapsed = now - p.attackTick;
    const interval = byPlayerSpeed(p, Math.max(0, HIT_INTERVAL_MS - p.hitSpeed * ITEM_SPEED));
    if (elapsed < interval) {
      p.attackCount++;
      let delay = interval - elapsed;
      if (delay > DROP_OVER_SPEED_MS) {
        if (p.attackCount >= 4) {
          p.attackTick = now;
          p.attackCount = 0;
          delay = DROP_OVER_SPEED_MS;
        } else {
          p.attackCount = 0;
        }
      }
      return { ok: false, delay };
    }
  }
  autoFireSwordResync(p, a.ident);
  if (a.x !== p.x || a.y !== p.y) return { ok: false, delay: 0 };
  p.attackTick = now;
  const dir = a.dir & 7;
  // ObjBase.pas:8822-8849 mining when CM_HEAVYHIT with pickaxe (Shape 19) toward a blocked wall cell.
  if (a.ident === CM_HEAVYHIT) {
    const w = p.useItems[U_WEAPON];
    const std = w ? p.stdItem(w.index) : undefined;
    if (w && w.dura > 0 && std?.shape === PICKAXE_SHAPE) {
      const front = nextPos(p.x, p.y, dir);
      if (
        front.x >= 0 && front.y >= 0 && front.x < p.envir.width && front.y < p.envir.height
        && !p.envir.canWalk(front.x, front.y, false)
      ) {
        p.dir = dir;
        pileStones(ctx, p, front.x, front.y, now);
        p.healthTick -= 30;
        p.spellTick = Math.max(0, p.spellTick - 50);
        return { ok: true, delay: 0 };
      }
    }
  }
  attackDir(ctx, p, null, HIT_MODES.get(a.ident) ?? 0, dir, now);
  slayingCounter(ctx, p);
  p.healthTick -= 30;
  p.spellTick = Math.max(0, p.spellTick - 100);
  return { ok: true, delay: 0 };
}

/**
 * ObjBase.pas:4685-5160 (TPlayObject.Operate for the action idents and CM_PICKUP): ok -> '+GOOD' and m_dwActionTick = now;
 * no delay -> '+FAIL'; delay -> '+FAIL' if the queue already holds MaxXxxMsgCount of this kind (over-speed), a turn
 * less than DropOverSpeed early -> '+GOOD' (4945-4950), else SendDelayMsg (re-queue as a late delivery).
 */
export function dispatchAction(ctx: ActionContext, p: Player, a: QueuedAction, now: number): void {
  const prevAuto = p.autoAction;
  p.autoAction = a.auto === true;
  try {
    let r: ActionResult;
    let maxCount: number;
    let kinds: readonly number[] = [a.ident];
    switch (a.ident) {
      case CM_TURN:
        r = clientChangeDir(ctx, p, a, now);
        maxCount = MAX_TURN_MSG_COUNT;
        break;
      case CM_WALK:
        r = clientWalkXY(ctx, p, a, now);
        maxCount = MAX_WALK_MSG_COUNT;
        break;
      case CM_RUN:
        r = clientRunXY(ctx, p, a, now);
        maxCount = MAX_RUN_MSG_COUNT;
        break;
      case CM_HIT:
      case CM_HEAVYHIT:
      case CM_BIGHIT:
      case CM_POWERHIT:
      case CM_LONGHIT:
      case CM_WIDEHIT:
      case CM_FIREHIT:
        r = clientHitXY(ctx, p, a, now);
        maxCount = MAX_HIT_MSG_COUNT;
        kinds = HIT_IDENTS;
        break;
      case CM_SPELL:
        // ObjBase.pas:5227-5290: the same GOOD / FAIL / re-queue rules with MaxSpellMsgCount.
        r = clientSpellXY(ctx, p, a, now);
        maxCount = MAX_SPELL_MSG_COUNT;
        break;
      case CM_PICKUP:
        // ObjBase.pas:4685-4688: only on the own cell; no '+GOOD'/'+FAIL' answer.
        if (a.x === p.x && a.y === p.y) pickUp(ctx, p, now);
        return;
      default:
        return;
    }
    if (r.ok) {
      p.actionTick = now;
      if (!a.auto) p.send(makeMessage(SM_ACTION_GOOD));
      return;
    }
    if (r.delay === 0) {
      if (!a.auto) p.send(makeMessage(SM_ACTION_FAIL));
      return;
    }
    if (p.countQueued(kinds) >= maxCount) {
      if (!a.auto) {
        p.overSpeedCount++;
        p.send(makeMessage(SM_ACTION_FAIL));
      }
      return;
    }
    if (a.ident === CM_TURN && r.delay < DROP_OVER_SPEED_MS) {
      if (!a.auto) p.send(makeMessage(SM_ACTION_GOOD));
      return;
    }
    p.queue.push({ ...a, deliverAt: now + r.delay, late: true });
  } finally {
    p.autoAction = prevAuto;
  }
}
