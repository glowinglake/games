// The time-driven part of TBaseObject.Run (ObjBase.pas:3672-3920) for players and monsters: HP/MP regeneration,
// death at HP 0, corpse -> ghost after 3 minutes, and dropping stale targets and hitters.
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_HEALTHSPELLCHANGED } from '@mir2/shared/protocol/idents';
import { HEALTH_FILL_TIME, SPELL_FILL_TIME } from '../config';
import type { Creature } from './creature';
import { Player } from './player';

/** GeeM2 !setup.txt:954 MakeGhostTime / MakeMonGhostTime (Delphi M2Share.pas:1796): corpse time. */
export const MAKE_GHOST_MS = 180_000;
/** ObjBase.pas:3890-3896: a target is dropped after 30 s without focus or more than 15 cells away. */
export const TARGET_FOCUS_MS = 30_000;
export const TARGET_RANGE = 15;
/** ObjBase.pas:3905, 3917: m_LastHiter after 30 s, m_ExpHitter after 6 s. */
export const LAST_HITER_MS = 30_000;
export const EXP_HITTER_MS = 6_000;

/** Death and ghosting are world-level (exp, drops, messages, respawn). */
export interface LifeHost {
  die(c: Creature, now: number): void;
  makeGhost(c: Creature, now: number): void;
}

/** ObjBase.pas:2239-2247 HealthSpellChanged: SM_HEALTHSPELLCHANGED to a player itself (m_boShowHP is off). */
export function healthSpellChanged(c: Creature): void {
  if (c instanceof Player) {
    c.send(makeMessage(SM_HEALTHSPELLCHANGED, { recog: c.id, param: c.hp, tag: c.mp, series: c.maxHp }));
  }
}

export function baseRun(host: LifeHost, c: Creature, now: number): void {
  // m_nHealthTick / m_nSpellTick count 20 ms units; the remainder of each call is lost (ObjBase.pas:3724-3727).
  const units = Math.floor((now - c.hpmpTick) / 20);
  c.hpmpTick = now;
  c.healthTick += units;
  c.spellTick += units;
  if (!c.death) {
    let changed = false;
    if (c.hp < c.maxHp && c.healthTick >= HEALTH_FILL_TIME) {
      c.hp = Math.min(c.maxHp, c.hp + Math.floor(c.maxHp / 75) + 1);
      changed = true;
    }
    if (c.mp < c.maxMp && c.spellTick >= SPELL_FILL_TIME) {
      c.mp = Math.min(c.maxMp, c.mp + Math.floor(c.maxMp / 18) + 1);
      changed = true;
    }
    if (changed) healthSpellChanged(c);
    if (c.hp === 0) host.die(c, now);
    if (c.healthTick >= HEALTH_FILL_TIME) c.healthTick = 0;
    if (c.spellTick >= SPELL_FILL_TIME) c.spellTick = 0;
  } else if (!c.isPlayer && !c.ghost && now - c.deathTick > MAKE_GHOST_MS) {
    host.makeGhost(c, now);
  }
  // ObjBase.pas:3858-3864: a big negative health tick (from fighting) costs 1 HP.
  if (c.healthTick < -HEALTH_FILL_TIME && c.hp > 1) {
    c.hp--;
    c.healthTick += HEALTH_FILL_TIME;
    healthSpellChanged(c);
  }
  const t = c.target;
  if (t && (now - c.targetFocusTick > TARGET_FOCUS_MS || t.death || t.ghost || t.envir !== c.envir ||
      Math.abs(t.x - c.x) > TARGET_RANGE || Math.abs(t.y - c.y) > TARGET_RANGE)) {
    c.target = null;
  }
  if (c.lastHiter && (now - c.lastHiterTick > LAST_HITER_MS || c.lastHiter.death || c.lastHiter.ghost)) c.lastHiter = null;
  if (c.expHitter && (now - c.expHitterTick > EXP_HITTER_MS || c.expHitter.death || c.expHitter.ghost)) c.expHitter = null;
}
