// Not Delphi: auto potion for human heroes (自动喝药). The bot window's 刷怪 tab sets the two lines (CM_AUTO_POTION) and
// the server drinks from the bag when HP or MP is below its line. The healing still in the potion pool counts, so one
// wound does not take two doses.
import type { StdItem } from '@mir2/shared/game/items';
import type { UserItem } from '@mir2/shared/game/spawns';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_DELITEMS } from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { isHpBundle, isMpBundle } from '../bots/gear';
import { eatItems, mapFlags, unbindBundle } from './consume';
import type { GameContext } from './context';
import { weightChanged } from './equipment';
import type { Player } from './player';

/** The shortest time between two doses. */
export const AUTO_POTION_MS = 500;

type Kind = 'hp' | 'mp';

export function autoPotionRun(ctx: GameContext, p: Player, now: number): void {
  const { hp, mp } = p.autoPotion;
  if ((hp <= 0 && mp <= 0) || p.death || p.ghost || now - p.autoPotionAt < AUTO_POTION_MS) return;
  const needHp = p.hp + p.incHealth < (p.maxHp * hp) / 100;
  const needMp = p.mp + p.incSpell < (p.maxMp * mp) / 100;
  if (!needHp && !needMp) return;
  p.autoPotionAt = now;
  // eatItems answers a no-drug map with a message box, so ask first.
  if (mapFlags(ctx, p.envir.name)?.noDrug) return;
  // Below half the HP line a potion that works at once (太阳水) goes first. HP goes before MP.
  if (needHp && drink(ctx, p, 'hp', p.hp < (p.maxHp * hp) / 200, now)) return;
  if (needMp) drink(ctx, p, 'mp', false, now);
}

/**
 * One dose of `kind`: the biggest loose potion that fits the missing amount (else the smallest one); without a loose
 * potion, a bundle is opened (the dose follows next time); without both, a potion that works at once.
 */
function drink(ctx: GameContext, p: Player, kind: Kind, urgent: boolean, now: number): boolean {
  const amount = (s: StdItem): number => (kind === 'hp' ? s.ac : s.mac);
  const missing = kind === 'hp' ? p.maxHp - p.hp - p.incHealth : p.maxMp - p.mp - p.incSpell;
  const loose: { u: UserItem; std: StdItem }[] = [];
  for (const u of p.bag) {
    const std = p.stdItem(u.index);
    if (std && std.stdMode === 0 && (std.shape === 0 || std.shape === 1) && amount(std) > 0) loose.push({ u, std });
  }
  loose.sort((a, b) => amount(a.std) - amount(b.std));
  const best = (shape: number): { u: UserItem; std: StdItem } | undefined => {
    const list = loose.filter((x) => x.std.shape === shape);
    return list.filter((x) => amount(x.std) <= missing).at(-1) ?? list[0];
  };
  let pick = (urgent ? best(1) : undefined) ?? best(0);
  if (!pick) {
    if (openBundle(ctx, p, kind)) return true;
    pick = best(1);
  }
  if (!pick || !eatItems(ctx, p, pick.std, now)) return false;
  p.bag.splice(p.bag.indexOf(pick.u), 1);
  removed(p, pick.std, pick.u);
  return true;
}

function openBundle(ctx: GameContext, p: Player, kind: Kind): boolean {
  const unbind = (ctx.data as { unbind?: ReadonlyMap<number, string> }).unbind;
  const isBundle = kind === 'hp' ? isHpBundle : isMpBundle;
  const i = p.bag.findIndex((u) => {
    const std = p.stdItem(u.index);
    return std !== undefined && isBundle(std, unbind, ctx.data.stdItems);
  });
  if (i < 0) return false;
  const u = p.bag[i];
  const std = p.stdItem(u.index)!;
  if (!unbindBundle(ctx, p, i, std.shape)) return false;
  removed(p, std, u);
  return true;
}

/** The client did not ask to eat, so it is told to take the item out of its bag. */
function removed(p: Player, std: StdItem, u: UserItem): void {
  p.send(makeMessage(SM_DELITEMS, { series: 1 }, encodeString(`${std.name}/${u.makeIndex}/`)));
  weightChanged(p);
}
