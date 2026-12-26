// Eating and using items: TPlayObject.ClientUseItems (ObjBase.pas:17300-17450), EatItems (23324-23435), EatUseItems
// (23513-23600) and the heal-over-time part of TBaseObject.Run (3780-3855).
// Not ported: hunger (StdMode 1 is eaten without effect), timed buff scrolls (StdMode 3 Shape 12),
// weapon luck oil (Shape 4), guild and repair scrolls (Shape 5, 9, 10: M6).
// M4: skill books (StdMode 4) go to ReadBook (skills.ts).
// M5: NODRUG / NORANDOMMOVE map flags and StdMode 31 AniCount 0 bundle unbinding.
// M6: all-map random scroll, Bless Oil (Shape 4), Guild Home Scroll (Shape 5), Repair / War Oil (Shapes 9, 10) (GPL-3.0).
import {
  incHealthSpellInterval, itemType, MAX_BAG_ITEMS, perHealthSpell, TELEPORT_STONE_TOWNS, teleportStoneKind, U_WEAPON, type StdItem,
} from '@mir2/shared/game/items';
import type { MapFlags, MapInfoData } from '@mir2/shared/game/mapInfo';
import { SABUK_HOME } from '@mir2/shared/game/social';
import type { UserItem } from '@mir2/shared/game/spawns';
import { encodeClientItem } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_ADDITEM, SM_DURACHANGE, SM_EAT_FAIL, SM_EAT_OK, SM_MENU_OK } from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { abilityMessage, subAbilityMessage } from './death';
import { sysMessage, toClientItem } from './drops';
import { useItemsMessage, weightChanged } from './equipment';
import { healthSpellChanged } from './life';
import { isInFreePkArea, makeWeaponUnlock, type PkContext } from './pk';
import type { Player } from './player';
import { readBook } from './skills';
import { warriorAfterBook } from './spells/warrior';

type M5GameData = GameContext['data'] & {
  mapInfo?: MapInfoData;
  unbind?: ReadonlyMap<number, string>;
};

export function mapFlags(ctx: GameContext, mapName: string): MapFlags | undefined {
  return (ctx.data as M5GameData).mapInfo?.maps.get(mapName)?.flags;
}

/** ObjBase.pas:23610-23695 WeaptonMakeLuck: Bless Oil (`StdMode 3 Shape 4`) upgrades luck or lifts 1 curse (1/20 curse backfire). */
function weaponMakeLuck(ctx: GameContext, p: Player): boolean {
  const w = p.useItems[U_WEAPON];
  const std = w ? p.stdItem(w.index) : undefined;
  if (!w || !std || itemType(std.stdMode) !== 'weapon') return false;
  const nRand = Math.floor(Math.abs(std.dc2 - std.dc) / 5);
  if (ctx.rng.random(20) === 1) {
    makeWeaponUnlock(ctx, p);
    return true;
  }
  const v = w.values ? [...w.values] : new Array<number>(14).fill(0);
  let ok = false;
  if (v[4] > 0) {
    v[4]--;
    ok = true;
  } else if (v[3] < 1) {
    v[3]++;
    ok = true;
  } else if (v[3] < 3 && ctx.rng.random(nRand + 6) === 1) {
    v[3]++;
    ok = true;
  } else if (v[3] < 7 && ctx.rng.random(nRand * 10 + 30) === 1) {
    v[3]++;
    ok = true;
  }
  if (ok) {
    w.values = v;
    p.recalcAbility();
    p.send(useItemsMessage(p));
    p.send(abilityMessage(p));
    p.send(subAbilityMessage(p));
    sysMessage(p, '武器加了幸运！');
  } else {
    sysMessage(p, '没有效果。');
  }
  return true;
}

/** ObjBase.pas:23696-23715 RepairWeapon (`StdMode 3 Shape 9`). */
function repairWeapon(p: Player): boolean {
  const w = p.useItems[U_WEAPON];
  if (!w || w.dura >= w.duraMax) return false;
  w.duraMax -= Math.floor((w.duraMax - w.dura) / 30);
  const gain = Math.min(5000, w.duraMax - w.dura);
  if (gain <= 0) return false;
  w.dura += gain;
  p.send(makeMessage(SM_DURACHANGE, { recog: w.dura, param: U_WEAPON, tag: loWord(w.duraMax), series: hiWord(w.duraMax) }));
  sysMessage(p, '修复成功...');
  return true;
}

/** ObjBase.pas:23717-23726 SuperRepairWeapon (`StdMode 3 Shape 10` 战神油). */
function superRepairWeapon(p: Player): boolean {
  const w = p.useItems[U_WEAPON];
  if (!w) return false;
  w.dura = w.duraMax;
  p.send(makeMessage(SM_DURACHANGE, { recog: w.dura, param: U_WEAPON, tag: loWord(w.duraMax), series: hiWord(w.duraMax) }));
  sysMessage(p, '修复成功...');
  return true;
}

/**
 * ObjBase.pas:23513-23605 EatUseItems for scrolls and oils: 1 = random on home map, 2 = random on current map,
 * 3 = home point, 4 = Bless Oil, 5 = Guild Home Scroll (Sabuk owner), 9 = Repair Oil, 10 = Super Repair Oil.
 */
function eatUseItems(ctx: GameContext, p: Player, shape: number, now: number): boolean {
  // ObjBase.pas:23518-23540: BaseObjectMove(m_sHomeMap, ...): the player's own home (getHomePoint), else the world home.
  const home = p.home ?? ctx.home;
  switch (shape) {
    case 1:
      return ctx.spaceMove(p, home.map, null, null, now);
    case 2:
      if (mapFlags(ctx, p.envir.name)?.noRandomMove) return false;
      return ctx.spaceMove(p, p.envir.name, null, null, now);
    case 3:
      return ctx.spaceMove(p, home.map, home.x, home.y, now);
    case 4:
      return weaponMakeLuck(ctx, p);
    case 5: {
      if (isInFreePkArea(p, ctx)) {
        sysMessage(p, '此处无法使用。');
        return false;
      }
      const info = (ctx as PkContext).guildShowInfo?.(p);
      if (!info?.isCastleOwner) {
        sysMessage(p, '无效。');
        return false;
      }
      return ctx.spaceMove(p, SABUK_HOME.map, SABUK_HOME.x, SABUK_HOME.y, now);
    }
    case 9:
      return repairWeapon(p);
    case 10:
      return superRepairWeapon(p);
    default:
      return false;
  }
}

/**
 * Not Delphi (shared/game/items.ts teleportStoneKind): a 传送石 moves the player and stays in the bag. 随机传送石
 * follows 随机传送卷 (no NORANDOMMOVE map); the town stones follow 回城卷 (any map).
 */
export function useTeleportStone(ctx: GameContext, p: Player, std: StdItem, now: number): boolean {
  const town = TELEPORT_STONE_TOWNS.get(std.aniCount);
  const kind = teleportStoneKind(std);
  if (kind === 'town' && town) return ctx.spaceMove(p, town.map, town.x, town.y, now);
  // 地牢逃脱石: as 地牢逃脱卷 (EatUseItems shape 1), a random cell of the player's home map.
  if (kind === 'escape') return ctx.spaceMove(p, (p.home ?? ctx.home).map, null, null, now);
  if (mapFlags(ctx, p.envir.name)?.noRandomMove) return false;
  return ctx.spaceMove(p, p.envir.name, null, null, now);
}

/** ObjBase.pas:23324-23435 EatItems for StdMode 0-3. */
export function eatItems(ctx: GameContext, p: Player, std: StdItem, now: number): boolean {
  switch (std.stdMode) {
    case 0:
      if (mapFlags(ctx, p.envir.name)?.noDrug) {
        p.send(makeMessage(SM_MENU_OK, { recog: p.id }, encodeString('此地图禁止使用药品。')));
        return false;
      }
      if (std.shape === 1) {
        // IncHealthSpell(AC, MAC): at once, clipped to the maximum (3615-3622).
        p.incHealthSpell(std.ac, std.mac);
        healthSpellChanged(p);
      } else if (std.shape === 2) {
        p.unlockDrug = true;
      } else {
        // Shape 0 (and the quest shapes 3, 4): heal over time; no cap (the capped version is commented out).
        if (std.ac > 0) p.incHealth += std.ac;
        if (std.mac > 0) p.incSpell += std.mac;
      }
      return true;
    case 1:
    case 2:
      return true;
    case 3:
      if (std.shape === 12) return false;
      return eatUseItems(ctx, p, std.shape, now);
    default:
      return false;
  }
}

/** ObjBase.pas:17315-17336, 17394-17405 unbind one StdMode 31 (AniCount 0) bundle into 6 fresh item copies. */
export function unbindBundle(ctx: GameContext, p: Player, bagIndex: number, shape: number): boolean {
  const name = (ctx.data as M5GameData).unbind?.get(shape);
  const targetStd = name ? ctx.data.stdItems.get(name) : undefined;
  if (!targetStd || p.bag.length + 5 > MAX_BAG_ITEMS) return false;
  p.bag.splice(bagIndex, 1);
  for (let n = 0; n < 6; n++) {
    const copy: UserItem = {
      makeIndex: ctx.nextMakeIndex(),
      index: targetStd.index,
      dura: targetStd.duraMax,
      duraMax: targetStd.duraMax,
    };
    p.bag.push(copy);
    p.send(makeMessage(SM_ADDITEM, { recog: p.id, series: 1 }, encodeClientItem(toClientItem(targetStd, copy))));
  }
  return true;
}

/**
 * ObjBase.pas:17300-17450 ClientUseItems: the bag item is found by MakeIndex only (the name is not compared). Dead
 * players cannot eat. StdMode 0-3 go to EatItems; 4 (books) to ReadBook (17360-17392); 31 (AniCount 0) unbinds
 * bundles; others fail. On success the item is gone, SM_EAT_OK, then WeightChanged (SM_WEIGHTCHANGED); else
 * SM_EAT_FAIL and the client puts the item back.
 */
/** ClientUseItems after a book (ObjBase.pas:17378-17391): the new Thrusting / Half Moon go on. */
function afterBook(p: Player): true {
  warriorAfterBook(p);
  return true;
}

export function clientUseItems(ctx: GameContext, p: Player, makeIndex: number, now: number): void {
  let ok = false;
  if (!p.death) {
    const i = p.bag.findIndex((u) => u.makeIndex === makeIndex);
    const std = i >= 0 ? p.stdItem(p.bag[i].index) : undefined;
    if (std) {
      if (std.stdMode === 31 && std.aniCount === 0) {
        ok = unbindBundle(ctx, p, i, std.shape);
      } else if (teleportStoneKind(std)) {
        ok = useTeleportStone(ctx, p, std, now);
      } else {
        const used = (std.stdMode <= 3 && eatItems(ctx, p, std, now)) || (std.stdMode === 4 && readBook(ctx, p, std) && afterBook(p));
        if (used) {
          const k = p.bag.findIndex((u) => u.makeIndex === makeIndex);
          if (k >= 0) p.bag.splice(k, 1);
          ok = true;
        }
      }
    }
  }
  if (!ok) {
    p.send(makeMessage(SM_EAT_FAIL));
    return;
  }
  p.send(makeMessage(SM_EAT_OK));
  weightChanged(p);
}

/**
 * ObjBase.pas:3780-3855: while a pool is filled and the creature lives, every 600 - min(400, Level * 10) ms move up to
 * m_nPerHealth HP and m_nPerSpell MP from the potion pools plus m_nPerHealing HP from the Healing pool (the first step
 * 5 each, then Level div 10 + 5 and 5). The next step time is now + min(200, overshoot) (sic). The HP pools empty when
 * HP is full, the MP pool when MP is full. The step also runs while only m_nPerHealing > 0 (sic, 3792).
 */
export function incHealthSpellRun(c: Creature, now: number): void {
  if (c.death || (c.incHealth <= 0 && c.incSpell <= 0 && c.incHealing <= 0)) {
    c.incHealthSpellTick = now;
    return;
  }
  const interval = incHealthSpellInterval(c.level);
  if (now - c.incHealthSpellTick < interval) return;
  c.incHealthSpellTick = now + Math.min(200, now - c.incHealthSpellTick - interval);
  if (c.incSpell <= 0 && c.incHealth <= 0 && c.perHealing <= 0) return;
  if (c.perHealth <= 0) c.perHealth = 1;
  if (c.perSpell <= 0) c.perSpell = 1;
  if (c.perHealing <= 0) c.perHealing = 1;
  let hp: number;
  if (c.incHealth < c.perHealth) {
    hp = c.incHealth;
    c.incHealth = 0;
  } else {
    hp = c.perHealth;
    c.incHealth -= c.perHealth;
  }
  let mp: number;
  if (c.incSpell < c.perSpell) {
    mp = c.incSpell;
    c.incSpell = 0;
  } else {
    mp = c.perSpell;
    c.incSpell -= c.perSpell;
  }
  if (c.incHealing < c.perHealing) {
    hp += c.incHealing;
    c.incHealing = 0;
  } else {
    hp += c.perHealing;
    c.incHealing -= c.perHealing;
  }
  c.perHealth = perHealthSpell(c.level);
  c.perSpell = perHealthSpell(c.level);
  c.perHealing = 5;
  c.incHealthSpell(hp, mp);
  healthSpellChanged(c);
  if (c.hp === c.maxHp) {
    c.incHealth = 0;
    c.incHealing = 0;
  }
  if (c.mp === c.maxMp) c.incSpell = 0;
}
