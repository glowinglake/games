// Full 1.76 monster, guard, trainer, summon-morph and Sabuk structure AI behaviors (M2Server ObjMon/ObjMon2/ObjAxeMon/ObjGuard).
import { backPos, nextPos } from '@mir2/shared/game/direction';
import { struckDamage } from '@mir2/shared/game/combat';
import { POISON_DECHEALTH, POISON_STONE, STATE_STONE_MODE, STATE_TRANSPARENT } from '@mir2/shared/game/magic';
import {
  CASTLE_DOOR_FOOTPRINT, castleDoorBlockedOffsets, pkLevel,
} from '@mir2/shared/game/social';
import { encodeFlyAxe } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  ET_DIGOUTZOMBI, ET_SCULPEICE, SM_716, SM_ALIVE, SM_DIGDOWN, SM_DIGUP, SM_DISAPPEAR, SM_FLYAXE, SM_HIT, SM_LIGHTING, SM_TURN,
} from '@mir2/shared/protocol/idents';
import { encodeCharDesc } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import type { Rng } from '@mir2/shared/util/rng';
import { actorMessage, walkTo } from './actions';
import { attackDir, attackDirTo, deliverStruck, isProperTarget } from './attack';
import type { GameContext } from './context';
import type { Creature } from './creature';
import type { Envir } from './envir';
import { makeEvent } from './events';
import type { Monster } from './monster';
import { Player } from './player';
import { magStruckDamage, makePoison, refreshStatus, shieldDamage } from './status';

export const DIG_EVENT_MS = 5 * 60 * 1000;
export const MAX_QUEEN_CHILDREN = 15;
export const MAX_SCULTURE_SLAVES = 30;
export const EXPLOSION_SPIDER_LIFE_MS = 60_000;
export const CENTIPEDE_HIDE_MS = 10_000;
export const CENTIPEDE_EMERGE_WAIT_MS = 3000;
export const ELF_REVERT_MS = 60_000;

export interface GuardCastleQuery {
  castleSide?(p: Player): 'owner' | 'attacker' | 'none';
}

export function monsterViewRangeFor(race: number): number {
  if (race === 115) return 16;
  if (race === 112) return 12;
  if (race === 103 || race === 116) return 9;
  if (race === 102) return 8;
  if (race === 11 || race === 12 || race === 95 || race === 101 || race === 105) return 7;
  if (race === 96 || race === 100 || race === 113 || race === 114) return 6;
  return 5;
}

export function initMonsterDefaults(m: Monster, now: number): void {
  const r = m.def.race;
  m.viewRange = monsterViewRangeFor(r);
  m.stickMode = r === 55 || r === 85 || r === 103 || r === 110 || r === 111 || r === 112 || r === 115 || r === 116;
  m.noTame = r === 11 || r === 12 || r === 55 || r === 110 || r === 111 || r === 112 || r === 115;
  m.stoneMode = r === 101 || r === 102 || r === 111;
  m.fixedHideMode = r === 85 || r === 95 || r === 107;
  if (r === 105) m.coolEye = true;
  if (r === 11 || r === 12 || r === 112) m.guardHome = { x: m.x, y: m.y, dir: m.dir };
  if (r === 107) m.digHideTick = now - CENTIPEDE_HIDE_MS - 1;
  if (m.stoneMode) m.charStatusEx |= STATE_STONE_MODE;
  if (r === 110 || r === 111) syncStructureCells(m);
}

export function applyCreateRaceRolls(m: Monster, rng: Rng): void {
  if (m.def.race === 96 && rng.random(3) === 0) m.reviveCount = 1;
  if (m.def.race === 102) m.dir = 5;
  if (m.def.race === 11 || m.def.race === 12 || m.def.race === 112) {
    m.guardHome = { x: m.x, y: m.y, dir: m.dir };
  }
}

export function rollDc(rng: Rng, m: Monster): number {
  const span = Math.max(0, m.dc.hi - m.dc.lo);
  return m.dc.lo + rng.random(span + 1);
}

/** Envir.pas:1439 CanFly: samples 10 steps along segment for open front-image cells. */
export function canFly(envir: Envir<Creature>, sx: number, sy: number, dx: number, dy: number): boolean {
  const stepX = (dx - sx) / 10;
  const stepY = (dy - sy) / 10;
  for (let i = 1; i <= 10; i++) {
    const cx = Math.round(sx + stepX * i);
    const cy = Math.round(sy + stepY * i);
    if (!envir.isValidCell(cx, cy)) return false;
  }
  return true;
}

export function directionTo(sx: number, sy: number, dx: number, dy: number): number {
  if (dx > sx) return dy > sy ? 3 : dy < sy ? 1 : 2;
  if (dx < sx) return dy > sy ? 5 : dy < sy ? 7 : 6;
  return dy > sy ? 4 : 0;
}

export function damageDirStage(hp: number, maxHp: number): number {
  const d = 3 - Math.round((Math.max(0, hp) / Math.max(1, maxHp)) * 3);
  return Math.max(0, Math.min(2, d));
}

export function syncStructureCells(m: Monster): void {
  if (m.def.race === 110) {
    for (const [dx, dy] of CASTLE_DOOR_FOOTPRINT) m.envir.setDynamicBlocked(m.x + dx, m.y + dy, false);
    if (m.death || m.ghost) {
      m.doorCellsBlocked = false;
      return;
    }
    const state = m.doorOpen ? 'open' : 'closed';
    for (const [dx, dy] of castleDoorBlockedOffsets(state)) m.envir.setDynamicBlocked(m.x + dx, m.y + dy, true);
    m.doorCellsBlocked = !m.doorOpen;
    return;
  }
  if (m.def.race === 111) {
    const block = !m.death && !m.ghost;
    m.envir.setDynamicBlocked(m.x, m.y, block);
    m.doorCellsBlocked = block;
  }
}

export function openCastleDoor(ctx: GameContext, m: Monster): void {
  if (m.def.race !== 110 || m.death) return;
  m.dir = 7;
  m.doorOpen = true;
  m.stoneMode = true;
  m.charStatusEx |= STATE_STONE_MODE;
  refreshStatus(ctx, m);
  syncStructureCells(m);
  const body = encodeCharDesc({ feature: m.feature(), status: m.charStatus });
  ctx.sendRef(m, makeMessage(SM_DIGUP, { recog: m.id, param: m.x, tag: m.y, series: makeWord(m.dir, 0) }, body));
}

export function closeCastleDoor(ctx: GameContext, m: Monster): void {
  if (m.def.race !== 110 || m.death) return;
  m.dir = damageDirStage(m.hp, m.maxHp);
  m.doorOpen = false;
  m.stoneMode = false;
  m.charStatusEx &= ~STATE_STONE_MODE;
  refreshStatus(ctx, m);
  syncStructureCells(m);
  ctx.sendRef(m, makeMessage(SM_DIGDOWN, { recog: m.id, param: m.x, tag: m.y, series: m.dir }));
}

export function refreshStructureAlive(ctx: GameContext, m: Monster): void {
  if (m.def.race === 110) {
    m.dir = damageDirStage(m.hp, m.maxHp);
    syncStructureCells(m);
  } else if (m.def.race === 111) {
    m.dir = m.hp > 0 ? Math.max(0, Math.min(3, 3 - Math.round((m.hp / Math.max(1, m.maxHp)) * 3))) : 4;
    syncStructureCells(m);
  }
  const body = encodeCharDesc({ feature: m.feature(), status: m.charStatus });
  ctx.sendRef(m, makeMessage(SM_ALIVE, { recog: m.id, param: m.x, tag: m.y, series: m.dir }, body));
}

function applyPhysicalHit(ctx: GameContext, attacker: Monster, target: Creature, power: number, delayMs: number, now: number, noExp = false): number {
  let dmg = power > 0 ? shieldDamage(target, struckDamage(ctx.rng, target.ac, power, target.undead, attacker.undeadBonus)) : 0;
  if (dmg > 0) {
    target.setLastHiter(attacker, now);
    if (noExp) target.expHitter = null;
    target.struckDamage(dmg);
    ctx.later(now + delayMs, (at) => deliverStruck(ctx, target, dmg, attacker, at));
  }
  if (!target.isPlayer) target.onStruck(ctx, attacker, now);
  return dmg;
}

function applyMagicHit(ctx: GameContext, attacker: Monster, target: Creature, power: number, delayMs: number, now: number, accCheck = false): number {
  if (accCheck && ctx.rng.random(target.speedPoint) >= attacker.hitPoint) return 0;
  const dmg = magStruckDamage(ctx.rng, target, power);
  if (dmg > 0) {
    target.setLastHiter(attacker, now);
    target.struckDamage(dmg);
    ctx.later(now + delayMs, (at) => deliverStruck(ctx, target, dmg, attacker, at));
  }
  if (!target.isPlayer) target.onStruck(ctx, attacker, now);
  return dmg;
}

function hasVisibleProperTarget(m: Monster, maxDist: number, now: number, ctx: GameContext): boolean {
  for (const o of m.visible) {
    if (o.death || !isProperTarget(m, o, now, ctx)) continue;
    const hidden = o.hideMode || o.statusTimes[STATE_TRANSPARENT] > 0;
    if (hidden && !m.coolEye) continue;
    if (Math.abs(m.x - o.x) <= maxDist && Math.abs(m.y - o.y) <= maxDist) return true;
  }
  return false;
}

export function isGuardTarget(guard: Monster, target: Creature, now: number, ctx: GameContext): boolean {
  if (target.death || target.ghost || target.isNpc || target === guard) return false;
  if (guard.def.race === 112) {
    if (guard.castleOwned) {
      if (target instanceof Player) {
        const q = ctx as GameContext & GuardCastleQuery;
        if (q.castleSide?.(target) === 'attacker') return true;
        return pkLevel(target.pkPoint) >= 2;
      }
      const mt = target as Monster;
      if (mt.castleOwned || mt.stoneMode) return false;
      return mt.def.race >= 80 || mt.def.race === 53;
    }
    // ObjMon2.pas:828-890 TGuardUnit.IsProperTarget without a castle: its last hitter, anyone whose target is an
    // archer guard, or a red name. Not every monster: the other archer guards (race 112) would be targets too.
    if (target instanceof Player === false && (target as Monster).stoneMode) return false;
    if (guard.lastHiter === target) return true;
    const tt = target.target;
    if (tt && !(tt instanceof Player) && (tt as Monster).def.race === 112) return true;
    return target instanceof Player && pkLevel(target.pkPoint) >= 2;
  }
  // TSuperGuard (11) / TPetSuperGuard (12)
  if (target instanceof Player) return pkLevel(target.pkPoint) >= 2;
  const mt = target as Monster;
  if (mt.castleOwned || mt.stoneMode || mt.def.race < 80) return false;
  return guard.def.race === 11 ? true : (!mt.master || mt.target === guard);
}

export function meltStoneSingle(ctx: GameContext, m: Monster): void {
  if (!m.stoneMode) return;
  m.stoneMode = false;
  m.charStatusEx &= ~STATE_STONE_MODE;
  refreshStatus(ctx, m);
  const body = encodeCharDesc({ feature: m.feature(), status: m.charStatus });
  ctx.sendRef(m, makeMessage(SM_DIGUP, { recog: m.id, param: m.x, tag: m.y, series: makeWord(m.dir, 0) }, body));
}

function detonateSpider(ctx: GameContext, m: Monster, now: number): void {
  m.hp = 0;
  const power = rollDc(ctx.rng, m);
  const half = Math.floor(power / 2);
  ctx.sendRef(m, actorMessage(SM_HIT, m));
  for (const o of m.visible) {
    if (o.death || !isProperTarget(m, o, now, ctx)) continue;
    if (Math.abs(m.x - o.x) <= 1 && Math.abs(m.y - o.y) <= 1) {
      const hitDmg = struckDamage(ctx.rng, o.ac, half, o.undead, m.undeadBonus);
      const magDmg = magStruckDamage(ctx.rng, o, half);
      const total = shieldDamage(o, hitDmg + magDmg);
      if (total > 0) {
        o.struckDamage(total);
        ctx.later(now + 700, (at) => deliverStruck(ctx, o, total, m, at));
      }
      if (!o.isPlayer) o.onStruck(ctx, m, now);
    }
  }
}

function morphShinsu(ctx: GameContext, m: Monster, targetName: string, isWarrior: boolean, now: number): boolean {
  const def = ctx.data.monsters.get(targetName);
  const master = m.master;
  if (!def || !master) return false;
  const prevHpRatio = m.maxHp > 0 ? m.hp / m.maxHp : 1;
  const prevDir = m.dir;
  const prevTarget = m.target;
  const prevRoyalty = m.masterRoyaltyTick;
  const makeLv = m.slaveMakeLevel;
  const expLv = m.slaveExpLevel;
  const dcMult = m.slaveDcMult;
  const env = m.envir;
  const mx = m.x;
  const my = m.y;

  if (!isWarrior) ctx.sendRef(m, makeMessage(SM_DIGDOWN, { recog: m.id, param: m.x, tag: m.y, series: m.dir }));
  ctx.sendRef(m, makeMessage(SM_DISAPPEAR, { recog: m.id }));
  const idx = master.slaves.indexOf(m);
  if (idx >= 0) master.slaves.splice(idx, 1);
  m.master = null;
  m.ghost = true;
  m.ghostTick = now;
  env.remove(m);

  const next = ctx.regenMonster(targetName, env, mx, my, now);
  if (!next) return false;
  next.master = master;
  next.masterRoyaltyTick = prevRoyalty;
  next.slaveMakeLevel = makeLv;
  next.slaveExpLevel = expLv;
  next.slaveDcMult = dcMult;
  next.recalcAbility();
  next.hp = Math.max(1, Math.min(next.maxHp, Math.round(next.maxHp * prevHpRatio)));
  next.dir = prevDir;
  next.target = prevTarget;
  next.elfIdleTick = now;
  next.applySlaveSpeeds(ctx.taoist);
  master.slaves.push(next);
  const body = encodeCharDesc({ feature: next.feature(), status: next.charStatus });
  ctx.sendRef(next, makeMessage(SM_DIGUP, { recog: next.id, param: next.x, tag: next.y, series: makeWord(next.dir, 0) }, body));
  return true;
}

/** Pre-action per-race lifecycle hook. Returns true when this race fully handled its turn (skip generic act). */
export function preRunMonsterAi(ctx: GameContext, m: Monster, now: number): boolean {
  const r = m.def.race;

  // Structures never ghost cleanly and keep Sabuk gate/wall collision cells updated.
  if (r === 110 || r === 111) {
    m.deathTick = now;
    if (m.death) {
      if (m.doorCellsBlocked) syncStructureCells(m);
      return true;
    }
    if (r === 110 && !m.doorOpen) {
      const stage = damageDirStage(m.hp, m.maxHp);
      if (stage !== m.dir) {
        m.dir = stage;
        ctx.sendRef(m, actorMessage(SM_TURN, m));
      }
    } else if (r === 111) {
      const stage = Math.max(0, Math.min(3, 3 - Math.round((m.hp / Math.max(1, m.maxHp)) * 3)));
      if (stage !== m.dir) {
        m.dir = stage;
        ctx.sendRef(m, actorMessage(SM_TURN, m));
      }
    }
    return true;
  }

  // TZilKinZombi (96): delayed single revive while corpse sits in view of players.
  if (r === 96 && m.death && !m.ghost && m.reviveCount > 0) {
    m.deathTick = now;
    if (m.statusTimes[POISON_STONE] === 0 && m.visible.length > 0 && now >= m.reviveAt) {
      m.reviveCount--;
      m.revivedOnce = true;
      m.maxHp = Math.max(1, Math.floor(m.maxHp / 2));
      m.hp = m.maxHp;
      m.death = false;
      m.walkTick = now + 1000;
      const body = encodeCharDesc({ feature: m.feature(), status: m.charStatus });
      ctx.sendRef(m, makeMessage(SM_ALIVE, { recog: m.id, param: m.x, tag: m.y, series: m.dir }, body));
      ctx.sendRef(m, makeMessage(SM_DIGUP, { recog: m.id, param: m.x, tag: m.y, series: makeWord(m.dir, 0) }, body));
    }
    return true;
  }

  if (m.death || m.ghost) return false;

  // Trainer (55): dummy heals back to full HP every cycle and never attacks.
  if (r === 55) {
    m.hp = m.maxHp;
    m.target = null;
    return true;
  }

  // Guards (11 SuperGuard, 12 PetSuperGuard) bypass generic walk/wonder loops.
  if (r === 11 || r === 12) {
    m.master = null;
    if (!m.guardHome) m.guardHome = { x: m.x, y: m.y, dir: m.dir };
    if (now - m.hitTick > m.nextHitTime) {
      let picked: Creature | null = null;
      for (const o of m.visible) {
        if (isGuardTarget(m, o, now, ctx)) { picked = o; break; }
      }
      if (picked && picked.envir === m.envir) {
        m.hitTick = now;
        m.target = picked;
        const ox = m.x;
        const oy = m.y;
        const od = m.dir;
        const back = backPos(picked.x, picked.y, picked.dir);
        m.x = back.x;
        m.y = back.y;
        const hitDir = directionTo(m.x, m.y, picked.x, picked.y);
        attackDir(ctx, m, picked, 0, hitDir, now);
        picked.expHitter = null;
        m.x = ox;
        m.y = oy;
        m.dir = od;
        m.turnTo(ctx, od);
      }
    }
    return true;
  }

  // ArcherGuard (112): immobile ranged defender firing SM_FLYAXE.
  if (r === 112) {
    if (!m.guardHome) m.guardHome = { x: m.x, y: m.y, dir: m.dir };
    if (m.statusTimes[POISON_STONE] > 0) return true;
    let best: Creature | null = null;
    let bestDist = 9999;
    for (const o of m.visible) {
      if (!isGuardTarget(m, o, now, ctx)) continue;
      const d = Math.abs(m.x - o.x) + Math.abs(m.y - o.y);
      if (d < bestDist) { bestDist = d; best = o; }
    }
    m.target = best;
    if (best) {
      if (now - m.hitTick >= m.nextHitTime) {
        m.hitTick = now;
        m.dir = directionTo(m.x, m.y, best.x, best.y);
        const power = rollDc(ctx.rng, m);
        const delay = Math.max(Math.abs(m.x - best.x), Math.abs(m.y - best.y)) * 50 + 600;
        applyPhysicalHit(ctx, m, best, power, delay, now, true);
        ctx.sendRef(m, makeMessage(SM_FLYAXE, { recog: m.id, param: m.x, tag: m.y, series: m.dir },
          encodeFlyAxe({ targetX: best.x, targetY: best.y, targetId: best.id, magicNum: 0 })));
      }
    } else if (m.dir !== m.guardHome.dir) {
      m.turnTo(ctx, m.guardHome.dir);
    }
    return true;
  }

  // Red Moon Evil (115): immobile map-wide ground spike on visible targets within 16 cells.
  if (r === 115) {
    if (m.statusTimes[POISON_STONE] > 0) return true;
    const targets = m.visible.filter((o) => !o.death && isProperTarget(m, o, now, ctx) && Math.abs(m.x - o.x) <= m.viewRange && Math.abs(m.y - o.y) <= m.viewRange);
    if (targets.length > 0 && now - m.hitTick > m.nextHitTime) {
      m.hitTick = now;
      ctx.sendRef(m, actorMessage(SM_HIT, m));
      const power = rollDc(ctx.rng, m);
      for (const t of targets) {
        applyMagicHit(ctx, m, t, power, 200, now);
        ctx.sendRef(m, makeMessage(SM_716, { recog: m.id, param: t.x, tag: t.y, series: 1 }));
      }
    }
    return true;
  }

  // BeeQueen (103) & SpiderHouse (116): stationary spawners (max 15 living children).
  if (r === 103 || r === 116) {
    m.children = m.children.filter((c) => !c.death && !c.ghost);
    if (m.statusTimes[POISON_STONE] === 0 && now - m.hitTick >= m.nextHitTime) {
      m.hitTick = now;
      m.searchTarget(now, ctx);
      if (m.target && m.children.length < MAX_QUEEN_CHILDREN) {
        const childName = r === 103 ? '蝙蝠' : '爆裂蜘蛛';
        ctx.sendRef(m, actorMessage(SM_HIT, m));
        const tgt = m.target;
        ctx.later(now + 500, (at) => {
          if (m.death || m.ghost) return;
          const offsets: readonly [number, number][] = r === 116
            ? [[0, 1], [1, 1], [-1, 1]]
            : [[0, 1], [1, 0], [-1, 0], [0, -1], [1, 1], [-1, 1]];
          const free = offsets.find(([dx, dy]) => m.envir.canWalk(m.x + dx, m.y + dy));
          const sx = free ? m.x + free[0] : m.x;
          const sy = free ? m.y + free[1] : m.y;
          const child = ctx.regenMonster(childName, m.envir, sx, sy, at);
          if (child) {
            child.target = tgt;
            m.children.push(child);
          }
        });
      }
    }
    return true;
  }

  // ExplosionSpider (117): self-destructs after 60s lifetime even before hitting.
  if (r === 117 && now - m.spawnTick > EXPLOSION_SPIDER_LIFE_MS) {
    detonateSpider(ctx, m, now);
    return true;
  }

  // CowKingMonster (92): mass-surround escape jump & rage speed phase every 30s.
  if (r === 92 && now - m.cowTeleTick > 30_000) {
    m.cowTeleTick = now;
    if (m.target && m.envir === m.target.envir) {
      const adj = m.envir.objectsInRange(m.x, m.y, 1).filter((o) => !o.death && isProperTarget(m, o, now, ctx)).length;
      if (adj >= 5) {
        const back = backPos(m.target.x, m.target.y, m.target.dir);
        if (m.envir.canWalk(back.x, back.y)) {
          ctx.sendRef(m, makeMessage(SM_DISAPPEAR, { recog: m.id }));
          m.envir.relocate(m, back.x, back.y);
          ctx.sendRef(m, actorMessage(SM_TURN, m));
        }
      }
    }
    const phase = 7 - Math.floor(m.hp / Math.max(1, Math.floor(m.maxHp / 7)));
    if (phase >= 2 && phase !== m.cowHpPhase) {
      m.cowHpPhase = phase;
      m.cowRageMode = 1;
      m.cowRageTick = now;
    }
    if (m.cowRageMode === 1) {
      if (now - m.cowRageTick < 8000) m.nextHitMs = 10_000;
      else { m.cowRageMode = 2; m.cowRageTick = now; }
    } else if (m.cowRageMode === 2) {
      if (now - m.cowRageTick < 8000) { m.nextHitMs = 500; m.walkSpeedMs = 400; }
      else { m.cowRageMode = 0; m.nextHitMs = null; m.walkSpeedMs = null; }
    }
  }

  // Shinsu morphs: race 113 -> 114 when combat starts; race 114 -> 113 after 60s idle.
  if (r === 113 && m.master) {
    const inCombat = Boolean(m.target || m.master.target || m.master.lastHiter);
    if (inCombat && morphShinsu(ctx, m, '神兽1', true, now)) return true;
  } else if (r === 114 && m.master) {
    const inCombat = Boolean(m.target || m.master.target || m.master.lastHiter);
    if (inCombat) m.elfIdleTick = now;
    else if (now - m.elfIdleTick > ELF_REVERT_MS && morphShinsu(ctx, m, '神兽', false, now)) return true;
  }

  // Burrowed / petrified monsters check proximity to emerge/melt before acting.
  if (m.statusTimes[POISON_STONE] > 0) return true;
  if (r === 85) {
    if (m.fixedHideMode) {
      if (hasVisibleProperTarget(m, 3, now, ctx)) {
        m.fixedHideMode = false;
        const body = encodeCharDesc({ feature: m.feature(), status: m.charStatus });
        ctx.sendRef(m, makeMessage(SM_DIGUP, { recog: m.id, param: m.x, tag: m.y, series: makeWord(m.dir, 0) }, body));
      }
      return true;
    }
    if (!hasVisibleProperTarget(m, 3, now, ctx) && !m.target) {
      m.fixedHideMode = true;
      ctx.sendRef(m, makeMessage(SM_DIGDOWN, { recog: m.id, param: m.x, tag: m.y, series: m.dir }));
      return true;
    }
  } else if (r === 95) {
    if (m.fixedHideMode) {
      if (hasVisibleProperTarget(m, 3, now, ctx)) {
        m.fixedHideMode = false;
        ctx.addEvent(makeEvent(ctx.nextEventId(), m.envir, m.x, m.y, ET_DIGOUTZOMBI, DIG_EVENT_MS, now));
        const body = encodeCharDesc({ feature: m.feature(), status: m.charStatus });
        ctx.sendRef(m, makeMessage(SM_DIGUP, { recog: m.id, param: m.x, tag: m.y, series: makeWord(m.dir, 0) }, body));
      }
      return true;
    }
  } else if (r === 101 || r === 102) {
    if (m.stoneMode) {
      if (hasVisibleProperTarget(m, 2, now, ctx)) {
        meltStoneSingle(ctx, m);
        if (r === 101) {
          for (const o of m.envir.objectsInRange(m.x, m.y, 7)) {
            if (!o.isPlayer && !o.isNpc && (o as Monster).def.race === 101) meltStoneSingle(ctx, o as Monster);
          }
        } else {
          ctx.addEvent(makeEvent(ctx.nextEventId(), m.envir, m.x, m.y, ET_SCULPEICE, DIG_EVENT_MS, now));
          m.scultureCallHp = m.hp;
        }
      }
      return true;
    }
    if (r === 102) {
      m.children = m.children.filter((c) => !c.death && !c.ghost);
      if (m.hp < m.scultureCallHp - Math.max(1, Math.floor(m.maxHp / 5))) {
        m.scultureCallHp = m.hp;
        const pool = ['祖玛卫士', '祖玛雕像', '祖玛弓箭手', '楔蛾'].filter((n) => ctx.data.monsters.has(n));
        if (pool.length > 0 && m.children.length < MAX_SCULTURE_SLAVES) {
          const count = ctx.rng.random(4) + 2;
          const f = nextPos(m.x, m.y, m.dir, 1);
          for (let i = 0; i < count && m.children.length < MAX_SCULTURE_SLAVES; i++) {
            const c = ctx.regenMonster(pool[ctx.rng.random(pool.length)], m.envir, f.x, f.y, now);
            if (c) m.children.push(c);
            if (c && m.isSiegeMonster && m.siegeTown) ctx.adoptSiegeMonster?.(c, m.siegeTown);
          }
        }
      }
    }
  } else if (r === 107) {
    if (m.fixedHideMode) {
      if (now - m.digHideTick > CENTIPEDE_HIDE_MS && hasVisibleProperTarget(m, 4, now, ctx)) {
        m.fixedHideMode = false;
        m.hp = m.maxHp;
        m.digHideTick = now;
        const body = encodeCharDesc({ feature: m.feature(), status: m.charStatus });
        ctx.sendRef(m, makeMessage(SM_DIGUP, { recog: m.id, param: m.x, tag: m.y, series: makeWord(m.dir, 0) }, body));
      }
      return true;
    }
    if (now - m.digHideTick > CENTIPEDE_EMERGE_WAIT_MS) {
      const hasTgt = hasVisibleProperTarget(m, m.viewRange, now, ctx);
      if (hasTgt) {
        if (now - m.hitTick > m.nextHitTime) {
          m.hitTick = now;
          ctx.sendRef(m, actorMessage(SM_HIT, m));
          const power = rollDc(ctx.rng, m);
          for (const o of m.visible) {
            if (o.death || !isProperTarget(m, o, now, ctx)) continue;
            if (Math.abs(m.x - o.x) <= m.viewRange && Math.abs(m.y - o.y) <= m.viewRange) {
              applyMagicHit(ctx, m, o, power, 600, now);
              if (ctx.rng.random(4) === 0) {
                if (ctx.rng.random(3) !== 0) makePoison(ctx, o, POISON_DECHEALTH, 60, 3, now);
                else makePoison(ctx, o, POISON_STONE, 5, 0, now);
              }
            }
          }
        }
        return true;
      }
      if (now - m.digHideTick > CENTIPEDE_HIDE_MS) {
        m.fixedHideMode = true;
        m.digHideTick = now;
        ctx.sendRef(m, makeMessage(SM_DIGDOWN, { recog: m.id, param: m.x, tag: m.y, series: m.dir }));
        return true;
      }
    }
    return true;
  }

  return false;
}

/**
 * Race-specific combat override inside Monster.act(). Returns true when the monster handled its attack/chase turn
 * and default melee attackTarget() should not run.
 */
export function handleCustomAttack(ctx: GameContext, m: Monster, t: Creature, now: number): boolean {
  const r = m.def.race;

  // SpitSpider (82) & Warrior Shinsu (114): 2-cell linear magic breath forward.
  if (r === 82 || r === 114) {
    const dx = Math.abs(t.x - m.x);
    const dy = Math.abs(t.y - m.y);
    if (dx <= 2 && dy <= 2 && (dx === 0 || dy === 0 || dx === dy)) {
      if (now - m.hitTick > m.nextHitTime) {
        m.hitTick = now;
        m.targetFocusTick = now;
        m.dir = directionTo(m.x, m.y, t.x, t.y);
        ctx.sendRef(m, actorMessage(SM_HIT, m));
        const power = rollDc(ctx.rng, m);
        for (const step of [1, 2]) {
          const c = nextPos(m.x, m.y, m.dir, step);
          for (const o of m.envir.objectsAt(c.x, c.y)) {
            if (o.death || !isProperTarget(m, o, now, ctx)) continue;
            const dmg = applyMagicHit(ctx, m, o, power, 300, now, true);
            if (r === 82 && dmg > 0 && ctx.rng.random(20) === 0) {
              makePoison(ctx, o, POISON_DECHEALTH, 30, 1, now);
            }
          }
        }
      }
      return true;
    }
    m.targetX = t.x;
    m.targetY = t.y;
    return false;
  }

  // DualAxeMonster (87), ThornDarkMonster (93), ArcherMonster (104): ranged SM_FLYAXE within 7 cells.
  if (r === 87 || r === 93 || r === 104) {
    const maxBurst = r === 104 ? 6 : 2;
    if (Math.abs(m.x - t.x) <= 7 && Math.abs(m.y - t.y) <= 7 && canFly(m.envir, m.x, m.y, t.x, t.y)) {
      if (now - m.hitTick > m.nextHitTime) {
        m.hitTick = now;
        m.targetFocusTick = now;
        if (m.axeCount < maxBurst) {
          m.axeCount++;
          m.dir = directionTo(m.x, m.y, t.x, t.y);
          const delay = Math.max(Math.abs(m.x - t.x), Math.abs(m.y - t.y)) * 50 + 600;
          applyPhysicalHit(ctx, m, t, rollDc(ctx.rng, m), delay, now);
          ctx.sendRef(m, makeMessage(SM_FLYAXE, { recog: m.id, param: m.x, tag: m.y, series: m.dir },
            encodeFlyAxe({ targetX: t.x, targetY: t.y, targetId: t.id, magicNum: 0 })));
        } else if (ctx.rng.random(5) === 0) {
          m.axeCount = 0;
        }
      }
      return true;
    }
    if (t.envir === m.envir && Math.abs(m.x - t.x) <= 11 && Math.abs(m.y - t.y) <= 11) {
      m.targetX = t.x;
      m.targetY = t.y;
    } else {
      m.target = null;
    }
    return false;
  }

  // LightingZombi (94): SM_LIGHTING beam within 5 cells along 9 cells.
  if (r === 94) {
    const adx = Math.abs(m.x - t.x);
    const ady = Math.abs(m.y - t.y);
    if (adx < 6 && ady < 6) {
      if (now - m.hitTick > m.nextHitTime) {
        m.hitTick = now;
        m.targetFocusTick = now;
        m.dir = directionTo(m.x, m.y, t.x, t.y);
        const power = rollDc(ctx.rng, m);
        ctx.sendRef(m, makeMessage(SM_LIGHTING, { recog: m.id, param: m.x, tag: m.y, series: m.dir },
          encodeFlyAxe({ targetX: t.x, targetY: t.y, targetId: t.id, magicNum: 1 })));
        for (let step = 1; step <= 9; step++) {
          const c = nextPos(m.x, m.y, m.dir, step);
          if (!m.envir.isValidCell(c.x, c.y)) break;
          for (const o of m.envir.objectsAt(c.x, c.y)) {
            if (!o.death && isProperTarget(m, o, now, ctx)) applyMagicHit(ctx, m, o, power, 300, now);
          }
        }
      }
      if (adx <= 2 && ady <= 2) {
        const back = backPos(m.x, m.y, m.dir);
        m.targetX = back.x;
        m.targetY = back.y;
        return false;
      }
      return true;
    }
    m.targetX = t.x;
    m.targetY = t.y;
    return false;
  }

  // Adjacent magic/special strikers (90 GasAttack, 91 MagCow, 92 CowKing, 102 ZumaKing, 105 GasMoth, 117 ExplosionSpider).
  const dir = attackDirTo(m, t);
  if (dir === null) {
    if (t.envir === m.envir) {
      m.targetX = t.x;
      m.targetY = t.y;
    } else {
      m.target = null;
    }
    return false;
  }

  if (r === 117) {
    if (now - m.hitTick > m.nextHitTime) {
      m.hitTick = now;
      detonateSpider(ctx, m, now);
    }
    return true;
  }

  if (r === 90 || r === 91 || r === 92 || r === 102 || r === 105) {
    if (now - m.hitTick > m.nextHitTime) {
      m.hitTick = now;
      m.targetFocusTick = now;
      m.dir = dir;
      ctx.sendRef(m, actorMessage(SM_HIT, m));
      const power = rollDc(ctx.rng, m);
      if (r === 92) {
        const half = Math.floor(power / 2);
        applyPhysicalHit(ctx, m, t, half, 200, now);
        applyMagicHit(ctx, m, t, half, 200, now);
      } else {
        const dmg = applyMagicHit(ctx, m, t, power, r === 102 ? 200 : 300, now, r === 90 || r === 105);
        if ((r === 90 || r === 105) && dmg > 0 && ctx.rng.random(20) === 0) {
          makePoison(ctx, t, POISON_STONE, 5, 0, now);
        }
        if (r === 105 && dmg > 0 && t.hideMode && ctx.rng.random(3) === 0) {
          t.statusTimes[STATE_TRANSPARENT] = 1;
          refreshStatus(ctx, t);
        }
      }
    }
    return true;
  }

  return false;
}

export { walkTo };
