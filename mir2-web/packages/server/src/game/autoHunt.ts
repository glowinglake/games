// Not Delphi: server-side auto-hunt (自动挂机) for human heroes, configured in the bot window's 刷怪 tab.
// - Hunts monsters across the entire current map; never steps onto a map gate.
// - Reuses the bot combat AI (selfCare / fightStep / wantRange) at the hero's full human speed and rules.
// - Picks up only gold and high-value drops (market guide price or shop price >= 1,000,000), never auto-sells.
// - Optional low-HP escape uses a random/escape/town stone or scroll and stops auto-hunt; death also stops auto-hunt.
// - Manual client move/attack/spell pauses auto-hunt briefly (Player.enqueue) without turning it off; logout stops it.
import { getNextDirection } from '@mir2/shared/game/direction';
import { MAX_BAG_ITEMS, teleportStoneKind, U_BUJUK, type StdItem } from '@mir2/shared/game/items';
import { marketGuidePrice } from '@mir2/shared/game/marketPrices';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { CM_PICKUP, CM_RUN, CM_WALK, SM_AUTO_HUNT, SM_DELITEMS } from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { isPreyMonster } from '../bots/brain';
import { fightStep, selfCare, wantRange, type FightTactics } from '../bots/combat';
import { findPath, type Cell, type Walkable } from '../bots/path';
import { isProperTarget } from './attack';
import { eatItems, mapFlags, useTeleportStone } from './consume';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { FLOOR_ITEM_OWNER_MS, HUMAN_MAX_GOLD } from './drops';
import { clientTakeOnItems, weightChanged } from './equipment';
import { groupOf } from './group';
import type { MapItem } from './mapItem';
import { Monster } from './monster';
import { Player } from './player';

/** Minimum time between auto-hunt decisions for one human player. */
export const AUTO_HUNT_THINK_MS = 100;
/** Minimum guide/shop value (gold) of a non-gold floor item that auto-hunt picks up. */
export const AUTO_HUNT_LOOT_MIN_VALUE = 1_000_000;
/** Nearby scan range for immediate combat and floor drops. */
export const AUTO_HUNT_NEAR_RANGE = 12;
/** How long an unreachable target or drop is skipped before trying again. */
const SKIP_TARGET_MS = 15_000;
/** Max A* nodes per path search (single map). */
const PATH_MAX_NODES = 12_000;

const DX = [0, 1, 1, 1, 0, -1, -1, -1];
const DY = [-1, -1, 0, 1, 1, 1, 0, -1];

const cheb = (ax: number, ay: number, bx: number, by: number): number => Math.max(Math.abs(ax - bx), Math.abs(ay - by));
const cellKey = (x: number, y: number): number => y * 65536 + x;

interface AutoHuntState {
  map: string;
  gates: ReadonlySet<number>;
  target: Monster | null;
  path: Cell[];
  goalKey: number;
  blocked: number;
  lastThinkAt: number;
  roamGoal: Cell | null;
  skip: Map<number, number>;
}

const states = new WeakMap<Player, AutoHuntState>();

export function clearAutoHuntState(p: Player): void {
  states.delete(p);
}

/** Sends SM_AUTO_HUNT so the client UI stays synced when the server toggles or stops auto-hunt. */
export function sendAutoHuntState(p: Player, reason = ''): void {
  p.send(makeMessage(SM_AUTO_HUNT, { param: p.autoHunt.enabled ? 1 : 0 }, reason ? encodeString(reason) : new Uint8Array(0)));
}

/** Stops auto-hunt on the server, clears its path state, and notifies the client. */
export function stopAutoHunt(p: Player, reason = ''): void {
  const wasOn = p.autoHunt.enabled;
  p.autoHunt.enabled = false;
  clearAutoHuntState(p);
  for (let i = p.queue.length - 1; i >= 0; i--) {
    if (p.queue[i].auto) p.queue.splice(i, 1);
  }
  if (wasOn || reason) sendAutoHuntState(p, reason);
}

/** Gold-bar items whose GEEM2.db shop Price column is low (100 / 100000) despite representing 1M-25M gold. */
const GOLD_BAR_VALUES: ReadonlyMap<string, number> = new Map([
  ['金条', 1_000_000],
  ['金条包', 5_000_000],
  ['金砖', 5_000_000],
  ['金盒', 25_000_000],
]);

/** Value used by auto-hunt loot filter: max of market guide price, gold-bar face value, and shop price. */
export function autoHuntItemValue(std: Pick<StdItem, 'name' | 'stdMode' | 'price'>): number {
  return Math.max(marketGuidePrice(std), GOLD_BAR_VALUES.get(std.name) ?? 0, std.price);
}

function canClaimDrop(p: Player, it: MapItem, now: number): boolean {
  if (it.dropper === p) return false;
  const owner = it.owner instanceof Player ? it.owner : null;
  if (!owner || owner === p || owner.ghost || now - it.dropTick >= FLOOR_ITEM_OWNER_MS) return true;
  const g = groupOf(p);
  return g !== null && g === groupOf(owner);
}

/**
 * True when `it` should be picked up during auto-hunt: gold piles (below gold cap) or items worth >= 1M gold
 * that fit in the player's bag and carry weight.
 */
export function isAutoHuntLoot(ctx: GameContext, p: Player, it: MapItem, now: number): boolean {
  if (!canClaimDrop(p, it, now)) return false;
  if (!it.item) return p.gold < HUMAN_MAX_GOLD;
  if (p.bag.length >= MAX_BAG_ITEMS) return false;
  const std = ctx.data.stdByIndex.get(it.item.index);
  if (!std || p.weight + std.weight > p.maxWeight) return false;
  return autoHuntItemValue(std) >= AUTO_HUNT_LOOT_MIN_VALUE;
}

function mapGateCells(ctx: GameContext, map: string): Set<number> {
  const out = new Set<number>();
  const mapInfo = (ctx.data as { mapInfo?: { gates?: ReadonlyMap<string, { srcMap: string; sx: number; sy: number }> } }).mapInfo;
  if (!mapInfo?.gates) return out;
  for (const g of mapInfo.gates.values()) {
    if (g.srcMap === map) out.add(cellKey(g.sx, g.sy));
  }
  return out;
}

/**
 * Low-HP escape: tries random stone -> random scroll -> escape stone -> escape scroll -> town stone -> town scroll.
 * Stones stay in the bag; scrolls are consumed with SM_DELITEMS. Stops auto-hunt on success.
 */
export function tryAutoHuntEscape(ctx: GameContext, p: Player, now: number): boolean {
  const line = p.autoHunt.escapeHp;
  if (line <= 0 || p.hp >= (p.maxHp * line) / 100) return false;
  const noRandom = mapFlags(ctx, p.envir.name)?.noRandomMove === true;

  type Candidate = { idx: number; std: StdItem; prio: number; stone: boolean };
  let best: Candidate | null = null;
  for (let i = 0; i < p.bag.length; i++) {
    const std = p.stdItem(p.bag[i].index);
    if (!std) continue;
    const stoneKind = teleportStoneKind(std);
    let prio = 99;
    let stone = false;
    if (stoneKind === 'random' && !noRandom) { prio = 1; stone = true; }
    else if (std.stdMode === 3 && std.shape === 2 && !noRandom) { prio = 2; }
    else if (stoneKind === 'escape') { prio = 3; stone = true; }
    else if (std.stdMode === 3 && std.shape === 1) { prio = 4; }
    else if (stoneKind === 'town') { prio = 5; stone = true; }
    else if (std.stdMode === 3 && std.shape === 3) { prio = 6; }
    if (prio < (best?.prio ?? 99)) best = { idx: i, std, prio, stone };
  }
  if (!best) return false;

  const ui = p.bag[best.idx];
  const ok = best.stone ? useTeleportStone(ctx, p, best.std, now) : eatItems(ctx, p, best.std, now);
  if (!ok) return false;
  if (!best.stone) {
    const k = p.bag.indexOf(ui);
    if (k >= 0) p.bag.splice(k, 1);
    p.send(makeMessage(SM_DELITEMS, { series: 1 }, encodeString(`${best.std.name}/${ui.makeIndex}/`)));
    weightChanged(p);
  }
  stopAutoHunt(p, `血量低于 ${line}%，已使用${best.std.name}逃脱并停止挂机`);
  return true;
}

/** Marks actions pushed during `fn` as `auto: true`, dropping any step that would land on a map gate. */
function runAutoActions<T>(p: Player, gates: ReadonlySet<number>, fn: () => T): { kept: boolean; value: T } {
  const before = p.queue.length;
  const value = fn();
  let kept = false;
  for (let i = p.queue.length - 1; i >= before; i--) {
    const a = p.queue[i];
    if ((a.ident === CM_WALK || a.ident === CM_RUN) && gates.has(cellKey(a.x, a.y))) {
      p.queue.splice(i, 1);
    } else {
      a.auto = true;
      kept = true;
    }
  }
  return { kept, value };
}

function isSkipped(st: AutoHuntState, id: number, now: number): boolean {
  const until = st.skip.get(id);
  if (until === undefined) return false;
  if (now >= until) {
    st.skip.delete(id);
    return false;
  }
  return true;
}

function pickLoot(ctx: GameContext, p: Player, st: AutoHuntState, now: number): MapItem | null {
  let best: MapItem | null = null;
  let bestDist = Infinity;
  for (const it of p.envir.itemsInRange(p.x, p.y, AUTO_HUNT_NEAR_RANGE)) {
    if (st.gates.has(cellKey(it.x, it.y))) continue;
    if (isSkipped(st, -it.id, now)) continue;
    if (!isAutoHuntLoot(ctx, p, it, now)) continue;
    const d = cheb(p.x, p.y, it.x, it.y);
    if (d < bestDist) {
      bestDist = d;
      best = it;
    }
  }
  return best;
}

function isValidPrey(ctx: GameContext, p: Player, o: Creature, now: number): o is Monster {
  return o instanceof Monster && !o.death && !o.ghost && !o.master && o.envir === p.envir
    && isPreyMonster(o) && isProperTarget(p, o, now, ctx);
}

function pickPrey(ctx: GameContext, p: Player, st: AutoHuntState, near: readonly Monster[], now: number): Monster | null {
  if (st.target && isValidPrey(ctx, p, st.target, now) && !isSkipped(st, st.target.id, now)) return st.target;
  // Prefer whoever is hitting us right now.
  if (p.lastHiter && isValidPrey(ctx, p, p.lastHiter, now) && !isSkipped(st, p.lastHiter.id, now)
    && cheb(p.x, p.y, p.lastHiter.x, p.lastHiter.y) <= AUTO_HUNT_NEAR_RANGE) {
    return p.lastHiter;
  }
  let best: Monster | null = null;
  let bestDist = Infinity;
  for (const m of near) {
    if (isSkipped(st, m.id, now)) continue;
    const d = cheb(p.x, p.y, m.x, m.y);
    if (d < bestDist) {
      bestDist = d;
      best = m;
    }
  }
  if (best) return best;
  // Full current map scan: pick the nearest living prey on this map.
  for (const o of p.envir.all) {
    if (!isValidPrey(ctx, p, o, now) || isSkipped(st, o.id, now)) continue;
    const d = cheb(p.x, p.y, o.x, o.y);
    if (d < bestDist) {
      bestDist = d;
      best = o;
    }
  }
  return best;
}

/** Finds the nearest sleeping stone statue on the map (to walk close and wake it when no awake prey exists). */
function pickStoneStatue(p: Player, st: AutoHuntState, now: number): Monster | null {
  let best: Monster | null = null;
  let bestDist = Infinity;
  for (const o of p.envir.all) {
    if (!(o instanceof Monster) || o.death || o.ghost || o.master || !o.stoneMode || isSkipped(st, o.id, now)) continue;
    const d = cheb(p.x, p.y, o.x, o.y);
    if (d < bestDist) {
      bestDist = d;
      best = o;
    }
  }
  return best;
}

function makeWalkable(p: Player, gates: ReadonlySet<number>, avoidActorsRange: number): Walkable {
  const env = p.envir;
  const px = p.x;
  const py = p.y;
  return {
    width: env.width,
    height: env.height,
    isWalkable(x: number, y: number): boolean {
      if (gates.has(cellKey(x, y))) return false;
      if (avoidActorsRange > 0 && Math.abs(x - px) <= avoidActorsRange && Math.abs(y - py) <= avoidActorsRange) {
        return env.canWalk(x, y);
      }
      return env.isWalkable(x, y);
    },
  };
}

/** Moves one step (CM_RUN when 2 straight cells are clear, else CM_WALK) toward (tx, ty), never stepping on a gate. */
function stepToward(p: Player, st: AutoHuntState, tx: number, ty: number, near: number, now: number): boolean {
  if (cheb(p.x, p.y, tx, ty) <= near) {
    st.path = [];
    st.blocked = 0;
    return true;
  }
  const gKey = cellKey(tx, ty) * 16 + near;
  // Drop already-reached head cell(s) from cached path.
  while (st.path.length > 0 && st.path[0].x === p.x && st.path[0].y === p.y) st.path.shift();
  const offPath = st.path.length > 0 && cheb(p.x, p.y, st.path[0].x, st.path[0].y) > 1;
  if (st.goalKey !== gKey || st.path.length === 0 || offPath) {
    const found = findPath(makeWalkable(p, st.gates, st.blocked >= 2 ? 6 : 0), p.x, p.y, tx, ty, near, PATH_MAX_NODES);
    if (!found || found.length === 0) {
      st.path = [];
      st.goalKey = -1;
      return false;
    }
    st.path = found;
    st.goalKey = gKey;
    st.blocked = 0;
  }

  const c0 = st.path[0];
  if (st.gates.has(cellKey(c0.x, c0.y))) {
    st.path = [];
    return false;
  }
  // Try a 2-cell run when two consecutive path cells are in a straight line and clear.
  const canRun = p.hp > p.maxHp * 0.1;
  if (canRun && st.path.length >= 2) {
    const c1 = st.path[1];
    const d0 = getNextDirection(p.x, p.y, c0.x, c0.y);
    const d1 = getNextDirection(c0.x, c0.y, c1.x, c1.y);
    if (d0 === d1 && !st.gates.has(cellKey(c1.x, c1.y)) && p.envir.canWalk(c0.x, c0.y) && p.envir.canWalk(c1.x, c1.y)) {
      st.blocked = 0;
      p.enqueue(CM_RUN, c1.x, c1.y, d0, now, { auto: true });
      return true;
    }
  }
  if (p.envir.canWalk(c0.x, c0.y)) {
    st.blocked = 0;
    p.enqueue(CM_WALK, c0.x, c0.y, getNextDirection(p.x, p.y, c0.x, c0.y), now, { auto: true });
    return true;
  }
  // Next cell is occupied by another actor: try a sidestep toward the goal, else replan avoiding nearby actors.
  st.blocked++;
  const dir = getNextDirection(p.x, p.y, c0.x, c0.y);
  for (const alt of [(dir + 1) & 7, (dir + 7) & 7, (dir + 2) & 7, (dir + 6) & 7]) {
    const nx = p.x + DX[alt];
    const ny = p.y + DY[alt];
    if (!st.gates.has(cellKey(nx, ny)) && p.envir.canWalk(nx, ny)) {
      st.path = [];
      p.enqueue(CM_WALK, nx, ny, alt, now, { auto: true });
      return true;
    }
  }
  if (st.blocked >= 2) {
    const found = findPath(makeWalkable(p, st.gates, 6), p.x, p.y, tx, ty, near, PATH_MAX_NODES);
    if (found && found.length > 0 && p.envir.canWalk(found[0].x, found[0].y)) {
      st.path = found;
      st.goalKey = gKey;
      p.enqueue(CM_WALK, found[0].x, found[0].y, getNextDirection(p.x, p.y, found[0].x, found[0].y), now, { auto: true });
      return true;
    }
    st.path = [];
    return false;
  }
  return true;
}

/** One auto-hunt tick for a human player (called from World.tick). */
export function autoHuntRun(ctx: GameContext, p: Player, now: number): void {
  if (!p.autoHunt.enabled || p.bot || p.ghost) return;
  if (p.death) {
    stopAutoHunt(p, '角色死亡，自动挂机已停止');
    return;
  }
  let st = states.get(p);
  if (!st) {
    st = {
      map: p.envir.name,
      gates: mapGateCells(ctx, p.envir.name),
      target: null,
      path: [],
      goalKey: -1,
      blocked: 0,
      lastThinkAt: Number.NEGATIVE_INFINITY,
      roamGoal: null,
      skip: new Map(),
    };
    states.set(p, st);
  }
  if (now < p.autoHuntPauseUntil) {
    st.path = [];
    return;
  }
  if (p.queue.length > 0) return;
  if (now - st.lastThinkAt < AUTO_HUNT_THINK_MS) return;
  st.lastThinkAt = now;

  if (st.map !== p.envir.name) {
    st.map = p.envir.name;
    st.gates = mapGateCells(ctx, p.envir.name);
    st.target = null;
    st.path = [];
    st.goalKey = -1;
    st.blocked = 0;
    st.roamGoal = null;
    st.skip.clear();
  }

  // 1. Low-HP escape takes top priority.
  if (tryAutoHuntEscape(ctx, p, now)) return;

  // 2. Pick up underfoot gold or >= 1M item right away.
  const onCell = p.envir.itemAt(p.x, p.y);
  if (onCell && isAutoHuntLoot(ctx, p, onCell, now)) {
    p.enqueue(CM_PICKUP, p.x, p.y, 0, now, { auto: true });
    return;
  }

  // 3. Collect nearby prey monsters once for self-care and combat.
  const nearPrey: Monster[] = [];
  for (const o of p.envir.objectsInRange(p.x, p.y, AUTO_HUNT_NEAR_RANGE)) {
    if (isValidPrey(ctx, p, o, now)) nearPrey.push(o);
  }

  // 4. Self-care (Magic Shield, Taoist heal / summon / shields).
  const careCount = p.bubbleLock ? Math.max(1, nearPrey.length) : nearPrey.length;
  if (runAutoActions(p, st.gates, () => selfCare(p, careCount, now)).kept) return;

  // 5. Walk to nearby gold or >= 1M drop (unless HP is below 40% while under attack).
  if (p.hp >= p.maxHp * 0.4 || nearPrey.length === 0) {
    const loot = pickLoot(ctx, p, st, now);
    if (loot) {
      if (loot.x === p.x && loot.y === p.y) {
        p.enqueue(CM_PICKUP, p.x, p.y, 0, now, { auto: true });
        return;
      }
      if (stepToward(p, st, loot.x, loot.y, 0, now)) return;
      st.skip.set(-loot.id, now + SKIP_TARGET_MS);
    }
  }

  // 6. Pick prey across the entire current map and fight or approach.
  const prey = pickPrey(ctx, p, st, nearPrey, now);
  st.target = prey;
  if (prey) {
    st.roamGoal = null;
    const tactics: FightTactics = {
      pick: (n) => ctx.rng.random(n),
      wearCharm: (u) => {
        const std = p.stdItem(u.index);
        if (!std) return false;
        clientTakeOnItems(ctx, p, U_BUJUK, u.makeIndex, std.name);
        return p.useItems[U_BUJUK]?.makeIndex === u.makeIndex;
      },
    };
    const { kept, value } = runAutoActions(p, st.gates, () => fightStep(p, prey, nearPrey, now, tactics));
    if (kept || value === 'acted') return;
    if (stepToward(p, st, prey.x, prey.y, wantRange(p), now)) return;
    st.skip.set(prey.id, now + SKIP_TARGET_MS);
    st.target = null;
    return;
  }

  // 7. No awake prey on the map: wake a sleeping statue if present, else roam gently for respawns.
  const statue = pickStoneStatue(p, st, now);
  if (statue) {
    if (stepToward(p, st, statue.x, statue.y, 2, now)) return;
    st.skip.set(statue.id, now + SKIP_TARGET_MS);
    return;
  }
  if (!st.roamGoal || cheb(p.x, p.y, st.roamGoal.x, st.roamGoal.y) <= 2) {
    st.roamGoal = null;
    for (let tries = 0; tries < 10; tries++) {
      const rx = Math.max(2, Math.min(p.envir.width - 3, p.x + ctx.rng.random(31) - 15));
      const ry = Math.max(2, Math.min(p.envir.height - 3, p.y + ctx.rng.random(31) - 15));
      if (!st.gates.has(cellKey(rx, ry)) && p.envir.isWalkable(rx, ry)) {
        st.roamGoal = { x: rx, y: ry };
        break;
      }
    }
  }
  if (st.roamGoal && !stepToward(p, st, st.roamGoal.x, st.roamGoal.y, 1, now)) {
    st.roamGoal = null;
  }
}
