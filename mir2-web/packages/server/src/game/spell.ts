// Casting on the server: TPlayObject.ClientSpellXY (ObjBase.pas:8964-9240), TPlayObject.DoSpell (21857-21876) and
// TMagicManager.DoSpell (Magic.pas:216-731). The per-skill code lives in spells/*.ts (helpers in spellCore.ts); this
// file checks the cast, takes the MP, tells the clients (SM_SPELL, SM_MAGICFIRE, SM_MAGICFIRE_FAIL) and trains.
import { getNextDirection } from '@mir2/shared/game/direction';
import {
  isPassiveMagic, isWarriorSkill, MAGIC_ATTACK_RANGE, MAGIC_HIT_INTERVAL_MS, POISON_STONE, spellPoint, trainPoints,
  type MagicDef, type UserMagic,
} from '@mir2/shared/game/magic';
import { encodeMagicFire, encodeSpell } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { CM_SPELL, SM_MAGICFIRE, SM_MAGICFIRE_FAIL, SM_SPELL } from '@mir2/shared/protocol/idents';
import { makeWord } from '@mir2/shared/util/delphi';
import { byPlayerSpeed, checkActionStatus, type ActionResult } from './actions';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { healthSpellChanged } from './life';
import type { Player, QueuedAction } from './player';
import { LVEXP_SPELL_DELAY_MS, trainMagic } from './skills';
import { cretInNearXY, findNear, type Cast, type SpellHandler } from './spellCore';
import { SUMMON_SPELLS } from './spells/summon';
import { TAOIST_SPELLS } from './spells/taoist';
import { warriorSpells } from './spells/warrior';
import { WIZARD_SPELLS } from './spells/wizard';

let spellTable: Map<number, SpellHandler> | null = null;

/**
 * The per-skill code of TMagicManager.DoSpell, by skill id. Built on first use: the skill modules import modules that
 * import this one, so a table built at load time could see them half loaded.
 */
export function spells(): Map<number, SpellHandler> {
  spellTable ??= new Map<number, SpellHandler>([...WIZARD_SPELLS, ...TAOIST_SPELLS, ...SUMMON_SPELLS]);
  return spellTable;
}

/**
 * TPlayObject.DoSpell + TMagicManager.DoSpell: the MP goes first (and stays spent when the spell fails); a target cell
 * more than MagicAttackRage away fails; SM_SPELL to the others (Recog caster, Param x, Tag y, Series Effect, body the
 * skill id); the skill code; SM_MAGICFIRE to everyone in view, the caster too (Series MakeWord(EffectType, Effect), body
 * the target id); training on boTrain. Returns false for SM_MAGICFIRE_FAIL.
 */
export function doSpell(ctx: GameContext, p: Player, m: UserMagic, def: MagicDef, x: number, y: number, target: Creature | null, now: number): boolean {
  if (isWarriorSkill(def.id) || isPassiveMagic(def.id)) return false;
  const cost = spellPoint(def, m.level);
  if (cost > 0) {
    if (p.mp < cost) return false;
    p.mp -= cost;
    healthSpellChanged(p);
  }
  if (Math.abs(p.x - x) > MAGIC_ATTACK_RANGE || Math.abs(p.y - y) > MAGIC_ATTACK_RANGE) return false;
  ctx.sendRef(p, makeMessage(SM_SPELL, { recog: p.id, param: x, tag: y, series: def.effect }, encodeSpell(def.id)), p.autoAction);
  const c: Cast = { ctx, p, m, def, x, y, target: target && !target.death ? target : null, now, train: false, fail: false, fire: true };
  spells().get(def.id)?.(c);
  if (c.fail) return false;
  if (c.fire) {
    const head = { recog: p.id, param: c.x, tag: c.y, series: makeWord(def.effectType, def.effect) };
    ctx.sendRef(p, makeMessage(SM_MAGICFIRE, head, encodeMagicFire(c.target?.id ?? 0, c.radius ?? 0)), true);
  }
  if (c.train) trainMagic(ctx, p, m, trainPoints(ctx.rng), LVEXP_SPELL_DELAY_MS, now);
  return true;
}

/**
 * ClientSpellXY. Not for the dead or paralysed, only for a learned skill. A non-warrior skill needs CheckActionStatus
 * and Delay + MagicHitIntervalTime since the last cast; too early re-queues the cast (the delay is capped at a third of
 * MagicHitIntervalTime after 4 early casts) and later delivery skips the check. Every accepted cast lowers the MP
 * regeneration tick by 450. Spells face the target, keep the target only when it is within 1 cell of the aimed cell,
 * and answer SM_MAGICFIRE_FAIL to everyone in view when DoSpell fails. The cast itself is accepted (+GOOD) either way.
 */
export function clientSpellXY(ctx: GameContext, p: Player, a: QueuedAction, now: number): ActionResult {
  if (p.death || p.statusTimes[POISON_STONE] !== 0) return { ok: false, delay: 0 };
  const m = p.getMagic(a.magicId ?? 0);
  const def = m ? p.magicDef(m.id) : undefined;
  if (!m || !def || isPassiveMagic(def.id)) return { ok: false, delay: 0 };
  const warrior = isWarriorSkill(m.id);
  if (!a.late && !warrior) {
    const wait = checkActionStatus(p, CM_SPELL, now);
    if (wait > 0) return { ok: false, delay: wait };
    const elapsed = now - p.magicAttackTick;
    if (elapsed < p.magicAttackInterval) {
      p.magicAttackCount++;
      let delay = p.magicAttackInterval - elapsed;
      const third = Math.floor(MAGIC_HIT_INTERVAL_MS / 3);
      if (delay > third) {
        if (p.magicAttackCount >= 4) {
          p.magicAttackTick = now;
          p.magicAttackCount = 0;
          delay = third;
        } else {
          p.magicAttackCount = 0;
        }
      }
      return { ok: false, delay };
    }
  }
  p.spellTick = Math.max(0, p.spellTick - 450);
  // Not Delphi: a faster player (MIR2_PLAYER_SPEED, MIR2_TAOIST_SPEED) also casts that much faster.
  if (!warrior) p.magicAttackInterval = byPlayerSpeed(p, def.delay + MAGIC_HIT_INTERVAL_MS);
  p.magicAttackTick = now;
  if (warrior) {
    warriorSpells().get(m.id)?.(ctx, p, m, a, now);
    return { ok: true, delay: 0 };
  }
  // ObjBase.pas:9223-9224 calls GetNextDirection unconditionally (which falls back to DR_DOWN = 4 when target == self,
  // M2Share.pas:3492), whereas the client faces the cursor pixel; preserve p.dir when casting on own tile.
  if (a.x !== p.x || a.y !== p.y) p.dir = getNextDirection(p.x, p.y, a.x, a.y);
  const wanted = findNear(p, a.targetId ?? 0);
  let x = a.x;
  let y = a.y;
  let target: Creature | null = null;
  if (cretInNearXY(wanted, x, y)) {
    target = wanted;
    x = wanted!.x;
    y = wanted!.y;
  }
  if (!doSpell(ctx, p, m, def, x, y, target, now)) ctx.sendRef(p, makeMessage(SM_MAGICFIRE_FAIL, { recog: p.id }), true);
  return { ok: true, delay: 0 };
}
