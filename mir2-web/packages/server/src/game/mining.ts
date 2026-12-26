// Mining & ore generation: TPlayObject.PileStones / MakeMine (ObjBase.pas:8820-8850, 21881-21925, 24351-24420, GPL-3.0).
import { MAX_BAG_ITEMS, U_WEAPON } from '@mir2/shared/game/items';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  ET_PILESTONES, SM_ABILITY, SM_DELITEM, SM_DURACHANGE, SM_HEAVYHIT, SM_SUBABILITY,
} from '@mir2/shared/protocol/idents';
import { actorHeader, encodeString } from '@mir2/shared/protocol/messages';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import type { GameContext } from './context';
import { abilityMessage, subAbilityMessage } from './death';
import { addItemMessage, featureChangedMessage, weightChanged } from './equipment';
import { sysMessage } from './drops';
import { makeEvent } from './events';
import { getMapFlags } from './pk';
import type { Player } from './player';

export const PICKAXE_SHAPE = 19;
export const MINE_VEIN_REGEN_MS = 10 * 60 * 1000;
export const PILESTONES_DURATION_MS = 5 * 60 * 1000;
export const MSG_BAG_FULL_MINE = '包裹满了，无法携带更多东西。';

interface MineVein {
  count: number;
  depletedAt: number;
}

const veinsByContext = new WeakMap<object, Map<string, MineVein>>();

function getVeinMap(ctx: GameContext): Map<string, MineVein> {
  let m = veinsByContext.get(ctx);
  if (!m) {
    m = new Map();
    veinsByContext.set(ctx, m);
  }
  return m;
}

/** ObjBase.pas:24351-24420 MakeMine: rolls ore kind & purity and adds it to the player's bag. */
export function makeMine(ctx: GameContext, p: Player): boolean {
  if (p.bag.length >= MAX_BAG_ITEMS) return false;
  const roll = ctx.rng.random(120);
  let oreName = '铜矿';
  if (roll >= 1 && roll <= 2) oreName = '金矿';
  else if (roll >= 3 && roll <= 20) oreName = '银矿';
  else if (roll >= 21 && roll <= 45) oreName = '铁矿';
  else if (roll >= 46 && roll <= 56) oreName = '黑铁矿石';

  const std = ctx.data.stdItems.get(oreName);
  if (!std) return false;

  let dura = ctx.rng.random(13000) + 3000;
  if (ctx.rng.random(20) === 0) dura += ctx.rng.random(10000);

  const ore = { makeIndex: ctx.nextMakeIndex(), index: std.index, dura, duraMax: std.duraMax };
  p.bag.push(ore);
  const msg = addItemMessage(p, ore);
  if (msg) p.send(msg);
  weightChanged(p);
  return true;
}

/** Wears equipped pickaxe (`DoDamageWeapon`, ObjBase.pas:18967-19012, 21915). */
function wearPickaxe(ctx: GameContext, p: Player): void {
  const w = p.useItems[U_WEAPON];
  const std = w ? p.stdItem(w.index) : undefined;
  if (!w || !std) return;
  const loss = ctx.rng.random(15) + 5;
  w.dura = Math.max(0, w.dura - loss);
  if (w.dura <= 0) {
    p.useItems[U_WEAPON] = null;
    p.send(makeMessage(SM_DELITEM, { recog: w.makeIndex, param: U_WEAPON }));
    p.recalcAbility();
    p.send(abilityMessage(p));
    p.send(subAbilityMessage(p));
    ctx.sendRef(p, featureChangedMessage(p), true);
  } else {
    p.send(makeMessage(SM_DURACHANGE, { recog: w.dura, param: U_WEAPON, tag: loWord(w.duraMax), series: hiWord(w.duraMax) }));
  }
}

/**
 * ObjBase.pas:21881-21925 TPlayObject.PileStones: strikes blocked wall cell `(nx, ny)` in front of `p`.
 * On `MINE` maps, spawns `ET_PILESTONES`, rolls `1/12` ore drop, wears pickaxe, and broadcasts `SM_HEAVYHIT`.
 */
export function pileStones(ctx: GameContext, p: Player, nx: number, ny: number, now: number): boolean {
  let dugChip = false;
  if (getMapFlags(ctx, p.envir.name)?.mine && !p.envir.isWalkable(nx, ny)) {
    const veins = getVeinMap(ctx);
    const key = `${p.envir.name}:${nx},${ny}`;
    let vein = veins.get(key);
    if (!vein) {
      vein = { count: ctx.rng.random(200) + 1, depletedAt: 0 };
      veins.set(key, vein);
    }
    if (vein.count <= 0 && vein.depletedAt > 0 && now - vein.depletedAt > MINE_VEIN_REGEN_MS) {
      vein.count = ctx.rng.random(200) + 1;
      vein.depletedAt = 0;
    }
    if (vein.count > 0) {
      vein.count--;
      if (vein.count === 0) vein.depletedAt = now;
      // The e2e test sets testLuckyMiner so it does not wait for a 1/48 chance; real players always roll.
      const chance = (n: number): boolean => p.testLuckyMiner || ctx.rng.random(n) === 0;
      if (chance(4)) {
        if (!ctx.eventAt(p.envir, p.x, p.y)) {
          ctx.addEvent(makeEvent(ctx.nextEventId(), p.envir, p.x, p.y, ET_PILESTONES, PILESTONES_DURATION_MS, now));
        }
        if (chance(12)) makeMine(ctx, p);
        wearPickaxe(ctx, p);
        dugChip = true;
        if (p.bag.length >= MAX_BAG_ITEMS) sysMessage(p, MSG_BAG_FULL_MINE);
      }
    }
  }
  ctx.sendRef(
    p,
    makeMessage(SM_HEAVYHIT, actorHeader(p.id, p.x, p.y, p.dir), dugChip ? encodeString('1') : new Uint8Array(0)),
    false,
  );
  return dugChip;
}
