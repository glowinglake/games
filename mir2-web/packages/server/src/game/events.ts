// Ground events (M2Server/Event.pas): TEvent (268-330), TFireBurnEvent (226-266, Fire Wall), THolyCurtainEvent
// (213-224, Trap Hexagon), TEventManager.Run (102-148) and UserEngine.ProcessEvents for the Trap Hexagon groups
// (UsrEngn.pas:2706-2745). Clients see them through SM_SHOWEVENT / SM_HIDEEVENT (ObjBase.pas:6262-6280).
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { ET_FIRE, SM_HIDEEVENT, SM_SHOWEVENT } from '@mir2/shared/protocol/idents';
import { isProperTarget } from './attack';
import type { GameContext } from './context';
import type { Creature } from './creature';
import type { Envir } from './envir';
import { magStruck } from './status';

/** TEvent.m_dwRunTick: an event runs every 500 ms. */
export const EVENT_RUN_MS = 500;
/** TFireBurnEvent.Run: the fire hurts every 3000 ms (the first time at once: its own m_dwRunTick starts at 0). */
export const FIRE_BURN_MS = 3000;
/** ProcessEvents: a Trap Hexagon group ends after its time, when every held monster is free, or after 180 s. */
export const MAGIC_EVENT_MAX_MS = 180_000;

export interface MapEvent {
  id: number;
  envir: Envir<Creature>;
  x: number;
  y: number;
  /** ET_FIRE, ET_HOLYCURTAIN. */
  type: number;
  /** m_dwOpenStartTick and m_dwContinueTime. */
  startTick: number;
  durationMs: number;
  /** m_dwRunStart. */
  runStart: number;
  /** TFireBurnEvent: the burn tick, the damage and the caster (m_OwnBaseObject, cleared when it dies). */
  fireTick: number;
  damage: number;
  owner: Creature | null;
  closed: boolean;
}

/** TMagicEvent: the monsters a Trap Hexagon holds and its 8 curtain events. */
export interface MagicEventGroup {
  creatures: Creature[];
  startTick: number;
  durationMs: number;
  events: MapEvent[];
}

/** SM_SHOWEVENT (RM_SHOWEVENT): Recog event id, Param x, Tag y, Series type (mir2-web layout; no body). */
export function showEventMessage(e: MapEvent): GameMessage {
  return makeMessage(SM_SHOWEVENT, { recog: e.id, param: e.x, tag: e.y, series: e.type });
}

/** SM_HIDEEVENT (RM_HIDEEVENT): Recog event id, Param x, Tag y, Series type. */
export function hideEventMessage(e: MapEvent): GameMessage {
  return makeMessage(SM_HIDEEVENT, { recog: e.id, param: e.x, tag: e.y, series: e.type });
}

/** TEvent.Create for a visible event. */
export function makeEvent(id: number, envir: Envir<Creature>, x: number, y: number, type: number, durationMs: number, now: number): MapEvent {
  return { id, envir, x, y, type, startTick: now, durationMs, runStart: now, fireTick: 0, damage: 0, owner: null, closed: false };
}

/**
 * One TEventManager.Run step for an event (every 500 ms): a fire event first burns (every 3 s, RM_MAGSTRUCK_MINE with
 * its damage to every proper target of its caster on the cell), then TEvent.Run closes it when its time is over and
 * forgets a dead caster.
 */
export function runEvent(ctx: GameContext, e: MapEvent, now: number): void {
  if (e.type === ET_FIRE && now - e.fireTick > FIRE_BURN_MS) {
    e.fireTick = now;
    const owner = e.owner;
    if (owner) {
      for (const o of [...e.envir.objectsAt(e.x, e.y)]) {
        if (isProperTarget(owner, o, now, ctx)) magStruck(ctx, o, owner, e.damage, now, true);
      }
    }
  }
  if (now - e.startTick > e.durationMs) e.closed = true;
  if (e.owner && (e.owner.ghost || e.owner.death)) e.owner = null;
}

/** ProcessEvents for one Trap Hexagon group: drop freed or dead monsters; true when the group ends (close its events). */
export function magicEventDone(g: MagicEventGroup, now: number): boolean {
  g.creatures = g.creatures.filter((c) => !c.death && !c.ghost && c.holySeize);
  return g.creatures.length === 0 || now - g.startTick > g.durationMs || now - g.startTick > MAGIC_EVENT_MAX_MS;
}

/** TBaseObject.OpenHolySeizeMode (ObjBase.pas:21604-21610). The name colour change (RefNameColor) is not sent. */
export function openHolySeize(c: Creature, ms: number, now: number): void {
  c.holySeize = true;
  c.holySeizeTick = now;
  c.holySeizeMs = ms;
}

/** TBaseObject.BreakHolySeizeMode (ObjBase.pas:21612-21616). */
export function breakHolySeize(c: Creature): void {
  c.holySeize = false;
}
