// Death, exp and levels: TBaseObject.Die (ObjBase.pas:20765-21071), CalcGetExp (2250-2261), TPlayObject.WinExp/GetExp
// (1828-1872), HasLevelUp (1943-1980) and the client messages SM_WINEXP / SM_LEVELUP / SM_ABILITY / SM_SUBABILITY.
import { calcGetExp, levelExp, MAX_UP_LEVEL } from '@mir2/shared/game/levels';
import { GROUP_EXP_RANGE, splitGroupExp } from '@mir2/shared/game/shop';
import { encodeAbility } from '@mir2/shared/protocol/bodies';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { SM_ABILITY, SM_GOLDCHANGED, SM_LEVELUP, SM_NOWDEATH, SM_SUBABILITY, SM_WINEXP } from '@mir2/shared/protocol/idents';
import { encodeCharDesc } from '@mir2/shared/protocol/messages';
import { bankersRound, hiWord, loWord, makeWord } from '@mir2/shared/util/delphi';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { groupOf, leaveGroup } from './group';
import { healthSpellChanged } from './life';
import { Monster } from './monster';
import { pkDie } from './pk';
import { Player } from './player';

/** GeeM2 Exps.ini KillMonExpMultiple and m_nKillMonExpRate (100 %) (ObjBase.pas:1828-1842). */
export const KILL_MON_EXP_MULTIPLE = 1;

/** SM_ABILITY (ObjBase.pas:5687-5700): Recog gold, Param MakeWord(job, 99), body TAbility (m_WAbil). */
export function abilityMessage(p: Player): GameMessage {
  const body = encodeAbility({
    level: p.level, ac: p.ac, mac: p.mac, dc: p.dc, mc: p.mc, sc: p.sc, hp: p.hp, mp: p.mp, maxHp: p.maxHp, maxMp: p.maxMp,
    exp: p.exp, maxExp: p.maxExp, weight: p.weight, maxWeight: p.maxWeight, wearWeight: p.wearWeight,
    maxWearWeight: p.maxWearWeight, handWeight: p.handWeight, maxHandWeight: p.maxHandWeight,
  });
  return makeMessage(SM_ABILITY, { recog: p.gold, param: makeWord(p.job, 99) }, body);
}

/**
 * SM_SUBABILITY (ObjBase.pas:6147-6155): Recog MakeLong(MakeWord(antiMagic, 0), 0), Param MakeWord(accuracy, agility),
 * Tag MakeWord(antiPoison, poisonRecover), Series MakeWord(healthRecover, spellRecover).
 */
export function subAbilityMessage(p: Player): GameMessage {
  return makeMessage(SM_SUBABILITY, {
    recog: makeWord(p.antiMagic, 0), param: makeWord(p.hitPoint, p.speedPoint), tag: makeWord(p.antiPoison, p.poisonRecover),
    series: makeWord(p.healthRecover, p.spellRecover),
  });
}

/**
 * WinExp + GetExp: add exp, SM_WINEXP (Recog = exp after a level-up, Param/Tag = gained lo/hi). At most one level per
 * call; the overflow stays. A level-up recalculates the stats, fills HP/MP (IncHealthSpell(2000, 2000)) and sends
 * SM_LEVELUP, SM_ABILITY, SM_SUBABILITY, SM_HEALTHSPELLCHANGED.
 */
export function gainExp(ctx: GameContext, p: Player, amount: number): number {
  const exp = bankersRound((100 / 100) * (amount * KILL_MON_EXP_MULTIPLE));
  p.exp += exp;
  let leveled = false;
  if (p.exp >= p.maxExp) {
    p.exp -= p.maxExp;
    if (p.level < MAX_UP_LEVEL) p.level++;
    leveled = true;
    p.maxExp = levelExp(ctx.data.exp, p.level);
    p.recalcAbility();
    p.incHealthSpell(2000, 2000);
  }
  p.send(makeMessage(SM_WINEXP, { recog: p.exp, param: loWord(exp), tag: hiWord(exp) }));
  if (!leveled) return exp;
  p.send(makeMessage(SM_LEVELUP, { recog: p.exp, param: p.level }));
  p.send(abilityMessage(p));
  p.send(subAbilityMessage(p));
  healthSpellChanged(p);
  return exp;
}

/** Not Delphi: gold per exp of the level a bot buys with gold (buyLevel). Live 2026-12-05 a level-50 bot netted about
 * 15 000 gold and 21 000 exp per hour and held about 2.2 M gold; at 3 a level 50 costs 525 000 (user decision). */
export const GOLD_PER_LEVEL_EXP = 3;

/** Not Delphi: the gold price of p's next level (GOLD_PER_LEVEL_EXP x the exp the level needs). */
export function goldLevelPrice(p: Player): number {
  return p.maxExp * GOLD_PER_LEVEL_EXP;
}

/**
 * Not Delphi: p pays goldLevelPrice and gets one level's worth of exp (gainExp), so the exp already earned on the level
 * stays. Returns the price paid, or 0 when p has too little gold or is at MAX_UP_LEVEL.
 */
export function buyLevel(ctx: GameContext, p: Player): number {
  const price = goldLevelPrice(p);
  if (price <= 0 || price > p.gold || p.level >= MAX_UP_LEVEL) return 0;
  p.gold -= price;
  p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
  gainExp(ctx, p, p.maxExp);
  return price;
}

/** SM_NOWDEATH / SM_DEATH about c: Recog id, Param x, Tag y, Series dir, body TCharDesc (ObjBase.pas:5523-5550). */
export function deathMessage(ident: number, c: Creature): GameMessage {
  return makeMessage(ident, { recog: c.id, param: c.x, tag: c.y, series: c.dir }, encodeCharDesc({ feature: c.feature(), status: c.charStatus }));
}

/** Drops a dead monster's bag and gold, owned by `owner` (drops.ts). */
export type LootFn = (m: Monster, owner: Player | null, now: number) => void;
/** Drops a dead player's bag (ScatterBagItems, drops.ts). */
export type ScatterFn = (p: Player, now: number) => void;

/** Drops worn equipment on player death (`DropUseItems`). */
export type DropWornFn = (p: Player, now: number) => boolean;

/**
 * TBaseObject.Die. Monster killed with a last hitter: exp to the exp hitter (first hitter, 6 s window) or else the last
 * hitter, if it is a player. Non-animals then drop their items and gold, owned by the exp hitter. A dead player keeps
 * worn equipment on player kills (GeeM2 KillByHumanDropUseItem=0) and drops 1/30 (1/15 at PKLevel > 2) on monster kills,
 * and scatters 1/3 of bag (all when PKLevel >= 2) through `scatter` when DieScatterBag is on (ObjBase.pas:20940-21045).
 */
export function die(
  ctx: GameContext,
  c: Creature,
  now: number,
  loot: LootFn,
  scatter: ScatterFn | null = null,
  dropWorn: DropWornFn | null = null,
): void {
  c.death = true;
  c.deathTick = now;
  if (c instanceof Monster) c.onDeath(ctx, now);
  // ObjBase.pas:20788-20795: a dying slave gives no exp; potion and Healing pools empty on every dying creature.
  if (c.master) {
    c.expHitter = null;
    c.lastHiter = null;
  }
  c.incSpell = 0;
  c.incHealth = 0;
  c.incHealing = 0;
  if (c instanceof Monster && c.lastHiter) {
    // ObjBase.pas:20797-20868: the exp hitter, or the master of a slave exp hitter (GainSlaveExp is not ported), else
    // the last hitter when it is a player.
    const hitter = c.expHitter ?? c.lastHiter;
    const receiver = c.expHitter && !c.expHitter.isPlayer ? c.expHitter.master : hitter;
    if (receiver instanceof Player && !receiver.ghost) {
      // Not Delphi: MapDef.expRate (幻境 double exp) on the map where the monster dies.
      const expRate = ctx.data.mapInfo.maps.get(c.envir.name)?.expRate ?? 1;
      const baseExp = calcGetExp(receiver.level, c.level, c.exp, ctx.data.exp.highLevelKillMonFixExp) * expRate;
      const group = groupOf(receiver);
      const qualified = group
        ? group.members.filter(
          (m) => !m.death && !m.ghost && m.envir === receiver.envir
            && Math.abs(receiver.x - m.x) <= GROUP_EXP_RANGE && Math.abs(receiver.y - m.y) <= GROUP_EXP_RANGE,
        )
        : [];
      // Not Delphi: the panel's EXP per floor (WorldStats.killExp), by the map where the monster dies.
      let all = 0;
      let bots = 0;
      const give = (m: Player, amount: number): void => {
        const got = gainExp(ctx, m, amount);
        all += got;
        if (m.bot) bots += got;
      };
      if (qualified.length > 1) {
        // ObjBase.pas:15557-15597 TPlayObject.GainExp: split with group bonus among nearby living members.
        const shares = splitGroupExp(baseExp, qualified.map((m) => m.level), ctx.data.exp.highLevelKillMonFixExp);
        qualified.forEach((m, i) => give(m, shares[i]));
      } else {
        give(receiver, baseExp);
      }
      ctx.recordKillExp?.(c.envir.name, all, bots);
    }
  }
  if (c instanceof Monster && !c.animal) {
    const owner = c.expHitter instanceof Player ? c.expHitter : c.expHitter?.master instanceof Player ? c.expHitter.master : null;
    loot(c, owner, now);
  }
  if (c instanceof Player) {
    pkDie(ctx, c, now);
    c.queue.length = 0;
    leaveGroup(c); // ObjBase.pas:21042-21044
    if (dropWorn?.(c, now)) {
      c.send(abilityMessage(c));
      c.send(subAbilityMessage(c));
    }
    scatter?.(c, now);
  }
  ctx.sendRef(c, deathMessage(SM_NOWDEATH, c), true);
}
