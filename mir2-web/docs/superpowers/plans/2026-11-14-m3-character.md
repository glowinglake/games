# M3 Character Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A player has a bag, a belt and equipment; wearing items changes the stats and the look that others see; potions and scrolls work; a dead player stays dead until Restart and comes back at home; everything is saved in SQLite (spec section 10, M3 "Character": "Inventory, equipment, stats, potions, death and revival; data saved in SQLite").

**Architecture:** `packages/shared` gets the item rules (`game/items.ts`: slots, `CheckUserItems`, `RecalcAbilitys`, `CheckTakeOnItems`, wire stats, potion timing, teleport cells) and the M3 message bodies. The server keeps `TUserItem`s: a flat bag list (max 46) and 13 worn slots (0-9 used) on `Player`; `Player.recalcAbility()` ports `RecalcAbilitys` and combat uses its values. New handlers port `ClientTakeOnItems`/`ClientTakeOffItems` (with `SM_FEATURECHANGED` to everyone in view), `ClientUseItems`/`EatItems` (potions, heal-over-time in the player's `Run`, town and random scrolls on map 0), `ClientDropItem`/`ClientDropGold`, the Delphi death (corpse stays, bag scatters if `MIR2_DIE_DROP_BAG` is on) and the revival through `CM_SOFTCLOSE` → character select → re-entry at home ±2 with HP 14. SQLite gets an `items` table (bag and worn, one transaction per save) and a `meta` table with the persisted MakeIndex sequence; the M2 `bag_items` rows migrate. The client gets a small `DWinCtl`-like widget layer (window, button, grid, item on the cursor), the bag window with the belt, the equipment/state window with the paper doll, item hints, the bottom-bar buttons, the grey death screen and the Restart flow.

**Tech Stack:** Node 24, TypeScript 5.8.3 (strict), `tsx` 4, `ws` 8, `node:sqlite` (`DatabaseSync`), Vitest 3, Vite 6, PixiJS 8, Playwright 1.64 (system Chrome).

**Read first:** `docs/HANDOVER.md` (sections 2-5), `docs/superpowers/specs/2026-11-13-mir2-web-design.md` (sections 3, 6, 7, 10), `docs/research/m3-delphi-facts.md` (all), `docs/notes/m2-check.md`. Delphi source root: `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/` (GBK/CP949 text; read with `LC_ALL=C` and `iconv -f GBK -t UTF-8 -c`; use `/usr/bin/grep`). Delphi paths below are relative to that root; `ObjBase.pas`, `UsrEngn.pas`, `M2Share.pas`, `ItmUnit.pas`, `LocalDB.pas` are in `M2Server/`; `ClMain.pas`, `FState.pas`, `ClFunc.pas`, `DWinCtl.pas`, `PlayScn.pas` are in `MirClient/`; `Grobal2.pas` is in `Common/`. GeeM2 files: `https://raw.githubusercontent.com/cjlaaa/Mir2-GeeM2/HEAD/<path>` and `packages/assets/source/geem2/`.

**Start state:** branch `m3-character` at or after commit `6900706` ("Research: M6 Delphi facts"). `npx vitest run` gives `Test Files  52 passed (52)` and `Tests  272 passed (272)`. The M0-M2 assets are converted (`npm run assets:check` gives 17 `OK` lines).

**Order and parallel work:** Tasks 1-3 are shared and run first, in order. Then the **server track** (Tasks 4-10) and the **client track** (Tasks 11-17) touch disjoint files and may run in parallel (each track in order). Task 18 (e2e) needs both tracks; Task 19 closes the milestone.

**Commit rule:** Do NOT add `Co-Authored-By` lines to commit messages.

**How to write files in this plan:** "Write `<path>` (full content)" means: create the file, or replace the whole file, with exactly the block that follows. "Apply this patch" means: run the `git apply` block as it is from the repo root; it must print nothing. Patches assume that the earlier tasks of the same track are done in order (and Tasks 1-3 before both tracks).

---


## Deviations from the Delphi tree

| # | Delphi | M3 | Why |
|---|---|---|---|
| 1 | Wear an item: click it, then click the slot in the state window | A double-click on a bag item wears it in its default slot (`GetTakeOnPosition`); the Delphi click-and-place also works | Decision 2/8 |
| 2 | `GetItemAddValue` sends zeros for potions | Potions (StdMode 0) keep `(Ac, Ac2)`/`(Mac, Mac2)` on the wire so the hint shows the heal | The 1.76 client hint code reads them |
| 3 | `ApplyItemParameters` (`ItmUnit.pas:641-662`) adds nothing for helmets, rings, bracelets (the generic `else` is commented out) | They add AC/MAC | Decision 3 (the real game) |
| 4 | Every hit rolls item wear (`DoDamageWeapon`, `DamageDura`) | No durability wear | The RNG roll would break the scripted M2 tests; no repair NPCs until M5 |
| 5 | Death may drop worn items (`DropUseItems`, `ObjBase.pas:20689-20762`) when `KillByMonstDropUseItem`/`KillByHumanDropUseItem` is on | Not ported: worn items and gold stay; only the bag scatters (`MIR2_DIE_DROP_BAG`, default on = GeeM2 `DieScatterBag`) | GeeM2 has both switches off; decision 6 |
| 6 | Hunger (StdMode 1), timed buff scrolls (StdMode 3 Shape 12), skill books | Eaten without effect / `SM_EAT_FAIL` | M4 statuses and skills |
| 7 | The bag layout lives in the client `.itm` file | `localStorage` key `mir2.bag.<character>` | Decision 1 |
| 8 | `SM_SENDUSEITEMS` only when the character has worn items | Always sent at logon (an empty list clears the doll) | Simpler client state |
| 9 | Map change sends `SM_CLEAROBJECTS` + `SM_CHANGEMAP` | `World.spaceMove` sends `SM_NEWMAP` + `SM_LOGON` + `SM_USERNAME` on map 0 | The M1 client already rebuilds the scene on these |
| 10 | `ItemNumber` wraps at `High(Integer)` | No wrap; blocks of 1000 from `meta('item_seq')` | Decision 1; 2^31 items are out of reach |
| 11 | The save record keeps the potion pools as Bytes (`ObjBase.pas:24916-24918`) | INTEGER columns, no wrap above 255 | A wrap would lose potion effect after a relog |
| 12 | Logout is refused during combat (`m_dwCombatTime` check) | Not ported | The guard is effectively disabled in this tree; `CM_SOFTCLOSE` always leaves |
| 13 | Doll hair from `440 + hair` | Prguse 442 (male) / 441 (female) | The mir2-web characters have no hair style yet |
| 14 | `SM_CHARSTATUSCHANGED` after poison and status changes too | Only at logon and after equipment changes | M4 statuses |
| 15 | Map flags (`NOTHROWITEM`, safe zone drop rules, `NORANDOMMOVE`) | Not checked | Only map 0 exists; GeeM2 `InSafeDisableDrop=0` |
| 16 | `SM_MENU_OK` text after some refusals | Not used | No NPC menus until M5 |

## Decisions (from the M3 brief)

1. `TUserItem` = MakeIndex + StdItems index + Dura/DuraMax + 14 zero `btValue` bytes. MakeIndex comes from a persisted
   counter. The server keeps the bag as a flat list (max 46); the client places it in slots (0-5 = belt) and keeps
   the layout in `localStorage`. New characters get the Delphi starter items.
2. Equipment slots 0-9 with all Delphi checks; `SM_TAKEON_OK/FAIL`, `SM_TAKEOFF_OK/FAIL`; `SM_FEATURECHANGED` to
   everyone in view; look = `Shape * 2 + gender`.
3. `RecalcAbilitys` port; helmets, rings and bracelets give AC/MAC; combat uses the recalculated stats.
4. `CM_EAT`: potion Shape 0 heals over time, Shape 1 at once. Scrolls (StdMode 3, Shape 1/2/3) work on map 0; a
   teleport that would leave map 0 goes to the home point. Skill books fail as in Delphi.
5. `CM_DROPITEM` and `CM_DROPGOLD`.
6. Delphi death: the corpse stays, the screen goes grey; Restart = `CM_SOFTCLOSE` → character select; re-entry at
   home ±2 with HP 14; no exp loss; the bag drops when `MIR2_DIE_DROP_BAG` is on (default); worn items and gold stay.
7. SQLite: `characters`, `items (make_index PK, owner, place, slot, std_index, dura, dura_max, bt_value)`, `meta`
   (item sequence). The M2 database migrates. One transaction per save.
8. Client canvas UI on a `DWinCtl`-like widget layer: bag (F9), state window (F10), belt with keys 1-6, icons, hints,
   HP/MP orbs and bars; a double-click wears or eats; drag out of the bag to drop; the M2 status readout goes.
9. Assets: `items` and `stateitem`; `assets:check` shows 0 errors.
10. Tests: unit, server simulation, Playwright. Screenshots in `/tmp/mir2-m3-shots/`. Test hooks are TEST ONLY
    (`MIR2_TEST_HOOKS=1`, loopback only).
11. GPL-3.0; ported code cites the Delphi file:line.

## Facts (Delphi file:line and probes)

| Subject | Where |
|---|---|
| Bag size 46, worn slots 0-12 (1.76 uses 0-9), `U_*` slot numbers | `Common/Grobal2.pas:70`, `797-798`, `43-55` |
| StdItems columns, `DuraMax` cut to a Word | `LocalDB.pas:271-311`, `283` |
| `CheckUserItems`, `GetTakeOnPosition` | `M2Share.pas:3513-3529`, `ClFunc.pas:620-637` |
| `RecalcAbilitys`, `ApplyItemParameters`, `GetItemAddValue` | `ObjBase.pas:2818-3530`, `ItmUnit.pas:556-662`, `117-190` |
| `CheckTakeOnItems` and its texts, `GetUserItemWeitht` | `ObjBase.pas:22970-23250`, `M2Share.pas:2977-2991`, `ObjBase.pas:23306-23323` |
| `ClientTakeOnItems` / `ClientTakeOffItems` | `ObjBase.pas:17072-17219`, `17221-17298` |
| `ClientUseItems`, `EatItems`, `EatUseItems` | `ObjBase.pas:17300-17450`, `23324-23435`, `23513-23600` |
| Heal-over-time step (interval `600 - min(400, Level*10)`, `Level div 10 + 5` per step) | `ObjBase.pas:3780-3855` |
| `SpaceMove`, `GetRandXY`, `MapRandomMove` | `ObjBase.pas:4359-4460`, `4360-4390`, `9810-9830` |
| `ClientDropItem`, `ClientDropGold`, `AddItemToBag` → `WeightChanged` | `ObjBase.pas:16213-16270`, `16187-16211`, `9859-9867` |
| `ScatterBagItems` (range 3, no owner) | `ObjBase.pas:20598-20648` |
| Re-entry of a dead character: home ±2, HP 14 | `UsrEngn.pas:576-607` |
| Starter items, names | `ObjBase.pas:16400-16427`, `M2Share.pas:1615-1619` (GeeM2 `!setup.txt:3462-3466`) |
| `ItemNumber` persisted | `M2Share.pas:3610-3618` |
| Save record pools `m_nIncHealth`/`m_nIncSpell` | `ObjBase.pas:24916-24918` |
| `ItemSpeed` 25 (hit interval `520 - hitSpeed*25`) | `M2Share.pas:2170` |
| Item hints `GetMouseItemInfo`, `GetGoldStr` | `FState.pas:4106-4620`, `ClFunc.pas:99-115` |
| Bag window, belt, state window geometry and paint | `FState.pas:1015-1160`, `1368-1400`, `2896-3640`, `4790-4829` |
| Widget behaviour (`TDButton`, `TDGrid`) | `DWinCtl.pas:680-700`, `731-778` |
| Probe 2026-11-14: `Items.wil`/`StateItem.wil` of the default folder and of `Legend of mirt` decode the same for every GeeM2 `Looks` (686 item looks, 423 state looks) | Task 3 |
| Probe: Prguse digit frames 30-39 are empty (the belt numbers are text); hair frames `440 + h` do not fit our styles | Tasks 14, 15 |

## File structure

| Path | Task | Role |
|---|---|---|
| `packages/shared/src/game/items.ts` | 1 | Item rules, slots, `recalcAbility`, `checkTakeOn`, wire stats, potion timing, teleport cells |
| `packages/shared/src/protocol/idents.ts`, `bodies.ts` | 2 | M3 idents, `ClientItem` with stats, `SM_SENDUSEITEMS` body |
| `packages/shared/src/assets/clientLibraries.ts` | 3 | `items`, `stateitem` |
| `packages/server/src/data/gameData.ts`, `testing/monsterDefs.ts` | 2 | Whole StdItems row, test item rows |
| `packages/server/src/db/database.ts` | 4 | `items` and `meta` tables, migration, one-transaction saves |
| `packages/server/src/game/equipment.ts` | 5, 6 | Equipment messages, take on / take off |
| `packages/server/src/game/consume.ts` | 7 | Eat, scrolls, heal over time |
| `packages/server/src/game/drops.ts` | 2, 8, 9 | Item codec, drop item/gold, bag scatter |
| `packages/server/src/game/player.ts`, `creature.ts`, `attack.ts`, `actions.ts`, `death.ts`, `context.ts`, `world.ts` | 5-9 | Worn items and stats on the player, death and revival, `spaceMove`, starter items, MakeIndex blocks |
| `packages/server/src/net/session.ts`, `server.ts`, `main.ts` | 5, 7, 9 | Message routing, `CM_SOFTCLOSE`, TEST-ONLY `POST /test/player`, `MIR2_DIE_DROP_BAG` |
| `packages/server/src/net/server.m3.test.ts` | 10 | Simulation with two WebSocket clients |
| `packages/client/src/ui/widgets.ts` | 11 | `Control`, `Button`, `Grid`, `UiManager` |
| `packages/client/src/game/inventory.ts` | 12 | Bag slots, belt, worn items, item on the cursor, pending requests |
| `packages/client/src/ui/itemHint.ts` | 13 | Hint texts |
| `packages/client/src/ui/uiLayout.ts`, `iconSprite.ts`, `bagWindow.ts`, `beltBar.ts` | 14 | Geometry, icons, bag window, belt |
| `packages/client/src/ui/stateWindow.ts` | 15 | Equipment and status window |
| `packages/client/src/ui/hud.ts`, `overlay.ts`, `statusBar.ts` | 16 | HUD, dialogs, bottom bar |
| `packages/client/src/scenes/playScene.ts`, `game/gameApp.ts` | 16, 17 | Message handling, input, death screen, Restart, debug readers |
| `e2e/m3.spec.ts`, `e2e/mir2Debug.ts` | 18 | Browser test |
| `docs/notes/m3-check.md`, `docs/HANDOVER.md` | 19 | Results and status |

## Shared tasks (Tasks 1-3)

Run these first, in order.

---


### Task 1: Item rules, slots, RecalcAbilitys and take-on checks (`shared`)

**Files:**
- Create: `packages/shared/src/game/items.ts`
- Test: `packages/shared/src/game/items.test.ts`

Pure rules that the server and the client share: the `StdItem` row type, item type by StdMode, the 13 equipment
slots (`U_*`), `CheckUserItems`, `GetTakeOnPosition`, `RecalcAbilitys` (level stats + worn items, weights, accuracy,
agility, luck, hit speed, light), `CheckTakeOnItems` with its texts, the wire stats (`GetItemAddValue` with zero
`btValue`), potion timing and the teleport cell search (`GetRandXY`, `MapRandomMove`). Expected values are derived
by hand from the Delphi code (comments in the test).

- [ ] **Step 1: Write the failing tests**

Write `packages/shared/src/game/items.test.ts` (full content):

```ts
import { describe, expect, it } from 'vitest';
import { scriptedRng } from '../util/scriptedRng';
import {
  checkTakeOn, checkUserItems, clientTakeOnSlot, getRandXY, incHealthSpellInterval, itemStats, itemType, mapRandomXY,
  MSG_DC, MSG_HAND_WEIGHT, MSG_JOB_OR_LEVEL, MSG_LEVEL, MSG_NOT_FOR_MEN, MSG_NOT_FOR_WOMEN, MSG_WEAR_WEIGHT,
  perHealthSpell, recalcAbility, takeOnPosition, U_ARMRINGL, U_ARMRINGR, U_DRESS, U_HELMET, U_NECKLACE, U_RIGHTHAND,
  U_RINGL, U_WEAPON, userItemWeight, type StdItem, type Wearer, type WornItem,
} from './items';
import { JOB_TAOIST, JOB_WARRIOR } from './rules';

/** A StdItems row with zeros, then the given fields. */
function std(f: Partial<StdItem>): StdItem {
  return {
    index: 0, name: 'x', stdMode: 0, shape: 0, weight: 0, aniCount: 0, source: 0, reserved: 0, looks: 0, duraMax: 1000,
    ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 0, dc2: 0, mc: 0, mc2: 0, sc: 0, sc2: 0, need: 0, needLevel: 0, price: 0, ...f,
  };
}

// GeeM2 StdItems rows (Idx 4, 5, 6, 17, 47).
const CLOTH_M = std({ index: 4, name: '布衣(男)', stdMode: 10, shape: 1, weight: 5, ac: 2, ac2: 2, mac2: 1, needLevel: 1, duraMax: 5000 });
const CLOTH_F = std({ index: 5, name: '布衣(女)', stdMode: 11, shape: 1, weight: 5, ac: 2, ac2: 2, mac2: 1, needLevel: 1, duraMax: 5000 });
const SWORD = std({ index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, dc: 2, dc2: 5, needLevel: 1, duraMax: 4000 });
const CANDLE = std({ index: 17, name: '蜡烛', stdMode: 30, weight: 1, duraMax: 8000 });
const HELMET = std({ index: 47, name: '青铜头盔', stdMode: 15, weight: 4, ac2: 1, needLevel: 10, duraMax: 8000 });

function worn(slots: Record<number, StdItem>, dura = 1000): (WornItem | null)[] {
  const out: (WornItem | null)[] = new Array(13).fill(null);
  for (const [k, s] of Object.entries(slots)) out[Number(k)] = { std: s, dura };
  return out;
}

describe('item kinds and slots (LocalDB.pas:305-311, M2Share.pas:3513-3529, ClFunc.pas:620-637)', () => {
  it('derives the item type from StdMode', () => {
    expect([itemType(5), itemType(11), itemType(15), itemType(26), itemType(25), itemType(0), itemType(30)])
      .toEqual(['weapon', 'armor', 'accessory', 'accessory', 'etc', 'etc', 'etc']);
  });

  it('accepts StdModes per slot; slots 10-12 accept nothing', () => {
    expect([checkUserItems(U_DRESS, 10), checkUserItems(U_DRESS, 5), checkUserItems(U_WEAPON, 6), checkUserItems(U_RIGHTHAND, 30)])
      .toEqual([true, false, true, true]);
    expect([checkUserItems(U_ARMRINGL, 25), checkUserItems(U_ARMRINGR, 25), checkUserItems(U_RINGL, 23), checkUserItems(U_HELMET, 16)])
      .toEqual([true, false, true, false]);
    expect([checkUserItems(10, 54), checkUserItems(11, 62), checkUserItems(12, 63)]).toEqual([false, false, false]);
  });

  it('gives the default take-on slot; an amulet goes to the left bracelet slot from the client', () => {
    expect([takeOnPosition(5), takeOnPosition(11), takeOnPosition(16), takeOnPosition(21), takeOnPosition(23)])
      .toEqual([U_WEAPON, U_DRESS, U_HELMET, U_NECKLACE, U_RINGL]);
    expect([takeOnPosition(26), takeOnPosition(29), takeOnPosition(0), clientTakeOnSlot(25), clientTakeOnSlot(24)])
      .toEqual([U_ARMRINGR, U_RIGHTHAND, -1, U_ARMRINGL, U_ARMRINGR]);
  });
});

describe('recalcAbility (ObjBase.pas:2818-3530, ItmUnit.pas:556-650)', () => {
  it('a naked level-1 warrior: level stats, antiMagic 1, no weight', () => {
    const a = recalcAbility(JOB_WARRIOR, 1, worn({}), 0);
    expect([a.maxHp, a.maxMp, a.dc, a.ac, a.mac, a.hitPoint, a.speedPoint, a.antiMagic, a.light])
      .toEqual([19, 15, { lo: 1, hi: 1 }, { lo: 0, hi: 0 }, { lo: 0, hi: 0 }, 5, 15, 1, 0]);
    expect([a.weight, a.maxWeight, a.wearWeight, a.maxWearWeight, a.handWeight, a.maxHandWeight]).toEqual([0, 50, 0, 15, 0, 12]);
  });

  it('wooden sword + cloth: DC 3-6, AC 2-2, MAC 0-1, hand 4, wear 5 (research 3.1 worked example)', () => {
    const a = recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: SWORD, [U_DRESS]: CLOTH_M }), 6);
    expect([a.dc, a.ac, a.mac]).toEqual([{ lo: 3, hi: 6 }, { lo: 2, hi: 2 }, { lo: 0, hi: 1 }]);
    expect([a.weight, a.wearWeight, a.handWeight, a.hitPoint, a.speedPoint, a.hitSpeed, a.luck]).toEqual([6, 5, 4, 5, 15, 0, 0]);
  });

  it('a candle counts as hand weight and gives light 3; a helmet adds AC (decision 3) and wear weight', () => {
    const a = recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: SWORD, [U_RIGHTHAND]: CANDLE, [U_HELMET]: HELMET }), 0);
    expect([a.handWeight, a.wearWeight, a.light, a.ac]).toEqual([5, 4, 3, { lo: 0, hi: 1 }]);
  });

  it('skips items with durability 0', () => {
    const a = recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: SWORD }, 0), 0);
    expect([a.dc, a.handWeight]).toEqual([{ lo: 1, hi: 1 }, 0]);
  });

  it('weapon: AC2 accuracy, MAC2 attack speed (> 10 adds, else subtracts), AC luck, MAC curse, holy Source', () => {
    const fast = std({ stdMode: 5, ac: 2, ac2: 3, mac: 1, mac2: 12, source: -2 });
    const a = recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: fast }), 0);
    expect([a.hitPoint, a.hitSpeed, a.luck, a.undeadBonus]).toEqual([8, 2, 1, 2]);
    const slow = std({ stdMode: 6, mac2: 3 });
    expect(recalcAbility(JOB_WARRIOR, 1, worn({ [U_WEAPON]: slow }), 0).hitSpeed).toBe(-3);
  });

  it('necklaces and bracelets by StdMode: 20/24 accuracy and agility, 19 anti-magic and luck, 21 recovery', () => {
    const n20 = std({ stdMode: 20, ac2: 2, mac2: 1, weight: 1 });
    const b24 = std({ stdMode: 24, ac2: 1, weight: 1 });
    const a = recalcAbility(JOB_TAOIST, 1, worn({ [U_NECKLACE]: n20, [U_ARMRINGR]: b24 }), 0);
    expect([a.hitPoint, a.speedPoint, a.wearWeight]).toEqual([8, 19, 2]);
    const n19 = std({ stdMode: 19, ac2: 3, mac: 1, mac2: 2 });
    const b = recalcAbility(JOB_WARRIOR, 1, worn({ [U_NECKLACE]: n19 }), 0);
    expect([b.antiMagic, b.luck]).toEqual([4, 1]);
    const n21 = std({ stdMode: 21, ac: 1, ac2: 2, mac: 0, mac2: 3 });
    const c = recalcAbility(JOB_WARRIOR, 1, worn({ [U_NECKLACE]: n21 }), 0);
    expect([c.healthRecover, c.spellRecover, c.hitSpeed]).toEqual([2, 3, 1]);
  });

  it('a ring adds AC/MAC (decision 3) and DC/MC/SC like every item', () => {
    const ring = std({ stdMode: 22, ac: 1, ac2: 2, mac2: 1, dc2: 1, sc: 1, sc2: 2 });
    const a = recalcAbility(JOB_TAOIST, 10, worn({ [U_RINGL]: ring }), 0);
    // Taoist L10 base: DC 0-1, SC 0-1, AC 0-0, MAC 1-3.
    expect([a.ac, a.mac, a.dc, a.sc]).toEqual([{ lo: 1, hi: 2 }, { lo: 1, hi: 4 }, { lo: 0, hi: 2 }, { lo: 1, hi: 3 }]);
  });
});

const wearer = (o: Partial<Wearer> = {}): Wearer => ({
  sex: 0, job: JOB_WARRIOR, level: 1, dc: { lo: 1, hi: 1 }, mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 }, maxHandWeight: 12,
  maxWearWeight: 15, wornWeights: new Array(13).fill(0), ...o,
});

describe('checkTakeOn (ObjBase.pas:22970-23250)', () => {
  it('lets a level-1 man wear the starter sword and cloth', () => {
    expect(checkTakeOn(U_WEAPON, SWORD, wearer())).toBeNull();
    expect(checkTakeOn(U_DRESS, CLOTH_M, wearer())).toBeNull();
  });

  it('checks the gender of clothes first', () => {
    expect(checkTakeOn(U_DRESS, CLOTH_F, wearer())).toBe(MSG_NOT_FOR_MEN);
    expect(checkTakeOn(U_DRESS, CLOTH_M, wearer({ sex: 1 }))).toBe(MSG_NOT_FOR_WOMEN);
  });

  it('weapon and right hand: weight <= MaxHandWeight; others: weight + other worn weight <= MaxWearWeight', () => {
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, weight: 13 }), wearer())).toBe(MSG_HAND_WEIGHT);
    const weights = [5, 4, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    expect(userItemWeight(weights, U_HELMET)).toBe(5);
    expect(userItemWeight(weights, -1)).toBe(10);
    expect(checkTakeOn(U_HELMET, std({ stdMode: 15, weight: 10 }), wearer({ wornWeights: weights }))).toBeNull();
    expect(checkTakeOn(U_HELMET, std({ stdMode: 15, weight: 11 }), wearer({ wornWeights: weights }))).toBe(MSG_WEAR_WEIGHT);
  });

  it('Need 0 level, 1 max DC; 10 class and level; other codes refuse without a text', () => {
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, needLevel: 5 }), wearer())).toBe(MSG_LEVEL);
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, need: 1, needLevel: 2 }), wearer())).toBe(MSG_DC);
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, need: 1, needLevel: 2 }), wearer({ dc: { lo: 1, hi: 2 } }))).toBeNull();
    const need10 = std({ stdMode: 5, need: 10, needLevel: (5 << 16) | JOB_TAOIST });
    expect(checkTakeOn(U_WEAPON, need10, wearer({ level: 5 }))).toBe(MSG_JOB_OR_LEVEL);
    expect(checkTakeOn(U_WEAPON, need10, wearer({ level: 5, job: JOB_TAOIST }))).toBeNull();
    expect(checkTakeOn(U_WEAPON, std({ stdMode: 5, need: 200 }), wearer())).toBe('');
  });
});

describe('itemStats (ItmUnit.pas:117-190 GetItemAddValue)', () => {
  it('shows the stat pairs of equipment, zeros for other items, and the HP/MP of potions (deviation)', () => {
    expect(itemStats(SWORD)).toEqual({ ac: { lo: 0, hi: 0 }, mac: { lo: 0, hi: 0 }, dc: { lo: 2, hi: 5 }, mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 } });
    expect(itemStats(CLOTH_M).mac).toEqual({ lo: 0, hi: 1 });
    expect(itemStats(std({ stdMode: 0, ac: 30 })).ac).toEqual({ lo: 30, hi: 0 });
    expect(itemStats(std({ stdMode: 3, ac: 30, dc: 4 }))).toEqual({
      ac: { lo: 0, hi: 0 }, mac: { lo: 0, hi: 0 }, dc: { lo: 0, hi: 0 }, mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 },
    });
  });
});

describe('potion timing (ObjBase.pas:3780-3840)', () => {
  it('steps every 600 - min(400, Level * 10) ms with Level div 10 + 5 points', () => {
    expect([incHealthSpellInterval(1), incHealthSpellInterval(20), incHealthSpellInterval(45)]).toEqual([590, 400, 200]);
    expect([perHealthSpell(1), perHealthSpell(30)]).toEqual([5, 8]);
  });
});

describe('teleport cells (ObjBase.pas:4360-4390 GetRandXY, 9810-9830 MapRandomMove)', () => {
  it('returns the cell itself when it is walkable, else steps right by 10 on a wide map', () => {
    const rng = scriptedRng([]);
    expect(getRandXY(rng.random, 700, 700, 100, 100, () => true)).toEqual({ x: 100, y: 100 });
    expect(getRandXY(rng.random, 700, 700, 100, 100, (x) => x >= 125)).toEqual({ x: 130, y: 100 });
  });

  it('at the right edge jumps to a random x and steps down; gives up after 201 tries', () => {
    const rng = scriptedRng([7]);
    expect(getRandXY(rng.random, 700, 700, 645, 100, (x, y) => y === 110)).toEqual({ x: 7, y: 110 });
    expect(getRandXY(() => 0, 40, 40, 0, 0, () => false)).toBeNull();
  });

  it('MapRandomMove picks x = Random(w - edge - 1) + edge with edge 50 on a 700-row map', () => {
    const rng = scriptedRng([10, 20]);
    expect(mapRandomXY(rng.random, 700, 700, () => true)).toEqual({ x: 60, y: 70 });
  });
});
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/shared/src/game/items.test.ts`
Expected: FAIL, `Failed to resolve import "./items"`; `Test Files  1 failed (1)`.

- [ ] **Step 3: Write the rules**

Write `packages/shared/src/game/items.ts` (full content):

```ts
// Items, equipment slots and the character stat formula (M2Server/ObjBase.pas TBaseObject.RecalcAbilitys 2818-3530,
// M2Server/ItmUnit.pas TItem.ApplyItemParameters 556-650 and GetItemAddValue 117-190, M2Share.pas CheckUserItems
// 3513-3529, MirClient/ClFunc.pas GetTakeOnPosition 620-637). Pure functions shared by the server and the client.
import type { Range } from './combat';
import { hitSpeedPoints, levelAbility } from './levels';

/** Common/Grobal2.pas:70 MAXBAGITEM: bag slots including the 6 belt slots. */
export const MAX_BAG_ITEMS = 46;
/** The client shows bag slots 0-5 as the belt (keys 1-6, FState.pas:1368-1400). */
export const BELT_SLOTS = 6;
/** THumItems = array[0..12] (Common/Grobal2.pas:797-798). Only 0-9 are used in 1.76 (CheckUserItems). */
export const USE_ITEM_SLOTS = 13;

// Common/Grobal2.pas:43-55.
export const U_DRESS = 0;
export const U_WEAPON = 1;
export const U_RIGHTHAND = 2;
export const U_NECKLACE = 3;
export const U_HELMET = 4;
export const U_ARMRINGL = 5;
export const U_ARMRINGR = 6;
export const U_RINGL = 7;
export const U_RINGR = 8;
export const U_BUJUK = 9;

/** One StdItems row (LocalDB.pas:271-300 reads these columns). index = StdItems.Idx (Delphi wIndex = Idx + 1). */
export interface StdItem {
  index: number;
  name: string;
  stdMode: number;
  shape: number;
  weight: number;
  aniCount: number;
  /** ShortInt: weapons -1..-50 holy, armour lo/hi byte luck/curse. */
  source: number;
  reserved: number;
  looks: number;
  duraMax: number;
  ac: number;
  ac2: number;
  mac: number;
  mac2: number;
  dc: number;
  dc2: number;
  mc: number;
  mc2: number;
  sc: number;
  sc2: number;
  need: number;
  needLevel: number;
  price: number;
}

export type ItemType = 'weapon' | 'armor' | 'accessory' | 'etc';

/** LocalDB.pas:305-311. */
export function itemType(stdMode: number): ItemType {
  if (stdMode === 5 || stdMode === 6) return 'weapon';
  if (stdMode === 10 || stdMode === 11) return 'armor';
  if ([15, 19, 20, 21, 22, 23, 24, 26, 51, 52, 53, 54, 62, 63, 64].includes(stdMode)) return 'accessory';
  return 'etc';
}

/** M2Share.pas:3513-3529 CheckUserItems: may an item with this StdMode go into slot `where`? Slots 10-12 never. */
export function checkUserItems(where: number, stdMode: number): boolean {
  switch (where) {
    case U_DRESS:
      return stdMode === 10 || stdMode === 11;
    case U_WEAPON:
      return stdMode === 5 || stdMode === 6;
    case U_RIGHTHAND:
      return stdMode === 28 || stdMode === 29 || stdMode === 30;
    case U_NECKLACE:
      return stdMode === 19 || stdMode === 20 || stdMode === 21;
    case U_HELMET:
      return stdMode === 15;
    case U_ARMRINGL:
      return stdMode === 24 || stdMode === 25 || stdMode === 26;
    case U_ARMRINGR:
      return stdMode === 24 || stdMode === 26;
    case U_RINGL:
    case U_RINGR:
      return stdMode === 22 || stdMode === 23;
    case U_BUJUK:
      return stdMode === 25 || stdMode === 51;
    default:
      return false;
  }
}

/**
 * ClFunc.pas:620-637 GetTakeOnPosition: the default slot for a StdMode (-1 = not wearable). The state window decides
 * left/right rings and bracelets (FState.pas:3380-3420); an amulet (25) goes into the left bracelet slot there.
 */
export function takeOnPosition(stdMode: number): number {
  switch (stdMode) {
    case 5:
    case 6:
      return U_WEAPON;
    case 10:
    case 11:
      return U_DRESS;
    case 15:
    case 16:
      return U_HELMET;
    case 19:
    case 20:
    case 21:
      return U_NECKLACE;
    case 22:
    case 23:
      return U_RINGL;
    case 24:
    case 26:
      return U_ARMRINGR;
    case 28:
    case 29:
    case 30:
      return U_RIGHTHAND;
    case 25:
    case 51:
      return U_BUJUK;
    default:
      return -1;
  }
}

/** The client slot for a double-click take-on (FState.pas:3410-3420: an amulet goes into the left bracelet slot). */
export function clientTakeOnSlot(stdMode: number): number {
  const where = takeOnPosition(stdMode);
  return where === U_BUJUK ? U_ARMRINGL : where;
}

/** A worn item for RecalcAbilitys: the StdItems row and the instance durability. */
export interface WornItem {
  std: StdItem;
  dura: number;
}

/** TAddAbility (Common/Grobal2.pas): the sum of the worn items. */
interface AddAbility {
  ac: Range;
  mac: Range;
  dc: Range;
  mc: Range;
  sc: Range;
  hp: number;
  mp: number;
  hitPoint: number;
  speedPoint: number;
  hitSpeed: number;
  luck: number;
  unLuck: number;
  antiMagic: number;
  antiPoison: number;
  poisonRecover: number;
  healthRecover: number;
  spellRecover: number;
  weight: number;
  wearWeight: number;
  handWeight: number;
  undead: number;
}

const addRange = (r: Range, lo: number, hi: number): void => {
  r.lo += lo;
  r.hi += hi;
};

/**
 * ItmUnit.pas:556-650 TItem.ApplyItemParameters (with btValue = 0: this tree never adds upgrades to the wearer).
 * DEVIATION (M3 decision 3): helmets (15), rings (22) and bracelets (26) fall into no case in this tree (the generic
 * `else` is commented out, ItmUnit.pas:641-662), so they would give no AC/MAC. The real game adds their AC/MAC; we
 * follow the real game.
 */
function applyItemParameters(a: AddAbility, s: StdItem): void {
  switch (itemType(s.stdMode)) {
    case 'weapon':
      a.hitPoint += s.ac2;
      if (s.mac2 > 10) a.hitSpeed += s.mac2 - 10;
      else a.hitSpeed -= s.mac2;
      a.luck += s.ac;
      a.unLuck += s.mac;
      break;
    case 'armor':
      addRange(a.ac, s.ac, s.ac2);
      addRange(a.mac, s.mac, s.mac2);
      a.luck += s.source & 0xff;
      a.unLuck += (s.source >> 8) & 0xff;
      break;
    case 'accessory':
      switch (s.stdMode) {
        case 19:
          a.antiMagic += s.ac2;
          a.unLuck += s.mac;
          a.luck += s.mac2;
          break;
        case 63:
          a.hp += s.ac;
          a.mp += s.ac2;
          a.unLuck += s.mac;
          a.luck += s.mac2;
          break;
        case 20:
        case 24:
          a.hitPoint += s.ac2;
          a.speedPoint += s.mac2;
          break;
        case 62:
          a.handWeight += s.ac2;
          a.weight += s.mac;
          a.wearWeight += s.mac2;
          break;
        case 21:
        case 64:
          a.healthRecover += s.ac2;
          a.spellRecover += s.mac2;
          a.hitSpeed += s.ac - s.mac;
          break;
        case 23:
          a.antiPoison += s.ac2;
          a.poisonRecover += s.mac2;
          a.hitSpeed += s.ac - s.mac;
          break;
        case 15:
        case 22:
        case 26:
          // DEVIATION (decision 3): the real game's AC/MAC for helmets, rings and bracelets.
          addRange(a.ac, s.ac, s.ac2);
          addRange(a.mac, s.mac, s.mac2);
          break;
        default:
          // 52, 53, 54: only with boAddUserItemNewValue (off), else AC/MAC; 51: nothing. Not wearable in 1.76.
          break;
      }
      break;
    default:
      break;
  }
  addRange(a.dc, s.dc, s.dc2);
  addRange(a.mc, s.mc, s.mc2);
  addRange(a.sc, s.sc, s.sc2);
}

/** m_WAbil and the other values that RecalcAbilitys sets. */
export interface Abilities {
  maxHp: number;
  maxMp: number;
  ac: Range;
  mac: Range;
  dc: Range;
  mc: Range;
  sc: Range;
  /** Bag weight (RecalcBagWeight). */
  weight: number;
  maxWeight: number;
  wearWeight: number;
  maxWearWeight: number;
  handWeight: number;
  maxHandWeight: number;
  /** m_btHitPoint (accuracy) and m_btSpeedPoint (agility). */
  hitPoint: number;
  speedPoint: number;
  luck: number;
  /** m_nHitSpeed: attack speed from items (ClientHitXY: interval - hitSpeed * ItemSpeed). */
  hitSpeed: number;
  antiMagic: number;
  antiPoison: number;
  poisonRecover: number;
  healthRecover: number;
  spellRecover: number;
  /** m_AddAbil.btUndead from a holy weapon (GetHitStruckDamage on undead targets). */
  undeadBonus: number;
  /** m_nLight: 3 while a right-hand item with durability is worn. */
  light: number;
}

/**
 * ObjBase.pas:2818-3530 RecalcAbilitys for a player (suites, special rings and status buffs are not ported):
 * level stats (RecalcLevelAbilitys) plus every worn slot with Dura > 0. Weights: dress -> wear, weapon and right
 * hand -> hand, the others -> wear (2949-2961, 3093-3095). Bag weight = the sum of the bag (3360). Accuracy and agility
 * from RecalcHitSpeed (18556-18568) plus the items. antiMagic starts at 1 (2840).
 */
export function recalcAbility(job: number, level: number, worn: readonly (WornItem | null)[], bagWeight: number): Abilities {
  const base = levelAbility(job, level);
  const a: AddAbility = {
    ac: { lo: 0, hi: 0 }, mac: { lo: 0, hi: 0 }, dc: { lo: 0, hi: 0 }, mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 },
    hp: 0, mp: 0, hitPoint: 0, speedPoint: 0, hitSpeed: 0, luck: 0, unLuck: 0, antiMagic: 0, antiPoison: 0,
    poisonRecover: 0, healthRecover: 0, spellRecover: 0, weight: 0, wearWeight: 0, handWeight: 0, undead: 0,
  };
  let wearWeight = 0;
  let handWeight = 0;
  let light = 0;
  worn.forEach((w, i) => {
    if (!w || w.dura <= 0) return;
    applyItemParameters(a, w.std);
    if (i === U_WEAPON || i === U_RIGHTHAND) handWeight += w.std.weight;
    else wearWeight += w.std.weight;
    if (i === U_WEAPON) {
      const src = w.std.source;
      if (src <= -1 && src >= -50) a.undead += -src;
      if (src <= -51 && src >= -100) a.undead += src + 50;
    }
    if (i === U_RIGHTHAND) light = 3;
  });
  const hs = hitSpeedPoints(job);
  const sum = (x: Range, y: Range): Range => ({ lo: x.lo + y.lo, hi: x.hi + y.hi });
  return {
    maxHp: Math.min(65535, base.maxHp + a.hp),
    maxMp: Math.min(65535, base.maxMp + a.mp),
    ac: sum(base.ac, a.ac),
    mac: sum(base.mac, a.mac),
    dc: sum(base.dc, a.dc),
    mc: sum(base.mc, a.mc),
    sc: sum(base.sc, a.sc),
    weight: bagWeight,
    maxWeight: base.maxWeight + a.weight,
    wearWeight,
    maxWearWeight: base.maxWearWeight + a.wearWeight,
    handWeight,
    maxHandWeight: base.maxHandWeight + a.handWeight,
    hitPoint: hs.hit + a.hitPoint,
    speedPoint: hs.speed + a.speedPoint,
    luck: a.luck - a.unLuck,
    hitSpeed: a.hitSpeed,
    antiMagic: 1 + a.antiMagic,
    antiPoison: a.antiPoison,
    poisonRecover: a.poisonRecover,
    healthRecover: a.healthRecover,
    spellRecover: a.spellRecover,
    undeadBonus: a.undead,
    light,
  };
}

/** M2Share.pas:2977-2991: the red hint texts of CheckTakeOnItems. */
export const MSG_NOT_FOR_WOMEN = '非女性用品.';
export const MSG_NOT_FOR_MEN = '非男性用品.';
export const MSG_HAND_WEIGHT = '腕力不够.';
export const MSG_WEAR_WEIGHT = '负重力不够.';
export const MSG_LEVEL = '等级不够.';
export const MSG_DC = '攻击力不够.';
export const MSG_MC = '魔法力不够.';
export const MSG_SC = '道术不够.';
export const MSG_JOB_OR_LEVEL = '职业不对或等级不够.';
export const MSG_JOB_OR_DC = '职业不对或攻击力不够.';
export const MSG_JOB_OR_MC = '职业不对或魔法力不够.';
export const MSG_JOB_OR_SC = '职业不对或道术不够.';

/** What CheckTakeOnItems reads from the wearer. */
export interface Wearer {
  /** 0 male, 1 female. */
  sex: number;
  job: number;
  level: number;
  /** m_WAbil (with the items worn now). */
  dc: Range;
  mc: Range;
  sc: Range;
  maxHandWeight: number;
  maxWearWeight: number;
  /** The StdItems weight of each worn slot (0 = empty), 13 entries. */
  wornWeights: readonly number[];
}

/** ObjBase.pas:23306-23323 GetUserItemWeitht: worn weight without the target slot, the weapon and the right hand. */
export function userItemWeight(wornWeights: readonly number[], where: number): number {
  let n = 0;
  wornWeights.forEach((w, i) => {
    if (where === -1 || (i !== where && i !== U_WEAPON && i !== U_RIGHTHAND)) n += w;
  });
  return n;
}

const hi = (r: Range): number => r.hi;
const lo16 = (n: number): number => n & 0xffff;
const hi16 = (n: number): number => (n >>> 16) & 0xffff;

/**
 * ObjBase.pas:22970-23250 CheckTakeOnItems. Returns null when the item may be worn, else the hint text (the client
 * gets it as a red system message); '' = refused without a text. Order: gender, weight, Need. Need 0-3 (level, DC,
 * MC, SC) and 10-13 (class + level/DC/MC/SC) are ported; the other codes (rebirth, credit, guild, castle, member)
 * need M5/M6 systems and refuse the item. GeeM2 equipment uses Need 0-3 only.
 */
export function checkTakeOn(where: number, s: StdItem, w: Wearer): string | null {
  if (s.stdMode === 10 && w.sex !== 0) return MSG_NOT_FOR_WOMEN;
  if (s.stdMode === 11 && w.sex !== 1) return MSG_NOT_FOR_MEN;
  if (where === U_WEAPON || where === U_RIGHTHAND) {
    if (s.weight > w.maxHandWeight) return MSG_HAND_WEIGHT;
  } else if (s.weight + userItemWeight(w.wornWeights, where) > w.maxWearWeight) {
    return MSG_WEAR_WEIGHT;
  }
  switch (s.need) {
    case 0:
      return w.level >= s.needLevel ? null : MSG_LEVEL;
    case 1:
      return hi(w.dc) >= s.needLevel ? null : MSG_DC;
    case 2:
      return hi(w.mc) >= s.needLevel ? null : MSG_MC;
    case 3:
      return hi(w.sc) >= s.needLevel ? null : MSG_SC;
    case 10:
      return w.job === lo16(s.needLevel) && w.level >= hi16(s.needLevel) ? null : MSG_JOB_OR_LEVEL;
    case 11:
      return w.job === lo16(s.needLevel) && hi(w.dc) >= hi16(s.needLevel) ? null : MSG_JOB_OR_DC;
    case 12:
      return w.job === lo16(s.needLevel) && hi(w.mc) >= hi16(s.needLevel) ? null : MSG_JOB_OR_MC;
    case 13:
      return w.job === lo16(s.needLevel) && hi(w.sc) >= hi16(s.needLevel) ? null : MSG_JOB_OR_SC;
    default:
      return '';
  }
}

/** The stat ranges an item shows on the wire (TStdItem after GetItemAddValue). */
export interface ItemStats {
  ac: Range;
  mac: Range;
  dc: Range;
  mc: Range;
  sc: Range;
}

const r16 = (lo: number, hiv: number): Range => ({ lo: lo & 0xffff, hi: hiv & 0xffff });

/**
 * ItmUnit.pas:117-190 GetItemAddValue with btValue = 0: weapons, armour and accessories show (Ac, Ac2), (Mac, Mac2),
 * (Dc, Dc2), (Mc, Mc2), (Sc, Sc2); every other item shows zeros.
 * DEVIATION: potions (StdMode 0) keep (Ac, Ac2) and (Mac, Mac2), so the client hint can print "恢复 30生命值"
 * (the 1.76 client has that hint code, FState.pas:4150-4180, but the server zeroes the values).
 */
export function itemStats(s: StdItem): ItemStats {
  const zero = { lo: 0, hi: 0 };
  const type = itemType(s.stdMode);
  if (type === 'etc') {
    if (s.stdMode === 0) return { ac: r16(s.ac, s.ac2), mac: r16(s.mac, s.mac2), dc: zero, mc: zero, sc: zero };
    return { ac: zero, mac: zero, dc: zero, mc: zero, sc: zero };
  }
  return { ac: r16(s.ac, s.ac2), mac: r16(s.mac, s.mac2), dc: r16(s.dc, s.dc2), mc: r16(s.mc, s.mc2), sc: r16(s.sc, s.sc2) };
}

/** ObjBase.pas:3780-3790: heal-over-time step interval: 600 - min(400, Level * 10) ms. */
export function incHealthSpellInterval(level: number): number {
  return 600 - Math.min(400, level * 10);
}

/** ObjBase.pas:3838-3839: HP and MP per heal-over-time step after the first: Level div 10 + 5 (the first step: 5). */
export function perHealthSpell(level: number): number {
  return Math.floor(level / 10) + 5;
}

/**
 * ObjBase.pas:9810-9830 MapRandomMove: a random cell inside the map edge (edge 2 below height 30, 20 below 150, else 50),
 * then SpaceMove's GetRandXY. Returns null when no walkable cell is found.
 */
export function mapRandomXY(
  random: (n: number) => number, width: number, height: number, canWalk: (x: number, y: number) => boolean,
): { x: number; y: number } | null {
  const edge = height < 150 ? (height < 30 ? 2 : 20) : 50;
  const x = random(width - edge - 1) + edge;
  const y = random(height - edge - 1) + edge;
  return getRandXY(random, width, height, x, y, canWalk);
}

/**
 * ObjBase.pas:4360-4390 SpaceMove.GetRandXY: walk right in steps (3 below width 80, else 10) until a walkable cell; at
 * the right edge jump to a random x and step down (or a random y). At most 201 tries.
 */
export function getRandXY(
  random: (n: number) => number, width: number, height: number, x: number, y: number,
  canWalk: (x: number, y: number) => boolean,
): { x: number; y: number } | null {
  const step = width < 80 ? 3 : 10;
  const edge = height < 150 ? (height < 50 ? 2 : 15) : 50;
  for (let n = 0; n < 201; n++) {
    if (canWalk(x, y)) return { x, y };
    if (x < width - edge - 1) {
      x += step;
    } else {
      x = random(width);
      if (y < height - edge - 1) y += step;
      else y = random(height);
    }
  }
  return null;
}
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/shared/src/game/items.test.ts && npm run typecheck`
Expected: `Tests  19 passed (19)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/shared/src/game/items.ts packages/shared/src/game/items.test.ts
git commit -m "shared: item rules, slots, RecalcAbilitys, take-on checks, potion timing, teleport cells"
```

---

### Task 2: M3 idents, the item codec with stats, and the whole StdItems row on the server (`shared`, `server`)

**Files:**
- Modify: `packages/shared/src/protocol/idents.ts`, `packages/shared/src/protocol/bodies.ts`
- Modify: `packages/server/src/data/gameData.ts`, `packages/server/src/game/drops.ts`, `packages/server/src/testing/monsterDefs.ts`
- Test: `packages/shared/src/protocol/bodies.test.ts`, `packages/server/src/data/gameData.test.ts`, `packages/server/src/game/drops.test.ts`

Adds the M3 idents (numbers from `Common/Grobal2.pas`), extends `ClientItem` with the fields the hints and the
take-on checks need (`aniCount`, `source`, `reserved`, the five stat ranges, `need`, `needLevel`, `price`), and adds
the `SM_SENDUSEITEMS` body (`u8 count`, then `u8 slot` + item). The server keeps the whole StdItems row
(`StdItemDef = StdItem`), cuts `DuraMax` to a Word like `LocalDB.pas:283` (GeeM2 has `DuraMax` 100000 rows, which
the `u16` codec would refuse), and builds `ClientItem` with `itemStats`. The test rows in `monsterDefs.ts` become full
GeeM2 rows (and the rows that the M3 server tests need are added once here, so the server and client tracks never
edit this file in parallel). This task touches server files because the codec change would otherwise break the
server typecheck; it must finish before the parallel tracks start.

- [ ] **Step 1: Update the tests**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/data/gameData.test.ts b/packages/server/src/data/gameData.test.ts
index ea61b802052dea4aaae063126cd0ddd5f7b97df7..75ad1c2b988a8667cf2aab42776121df01211dfa 100644
--- a/packages/server/src/data/gameData.test.ts
+++ b/packages/server/src/data/gameData.test.ts
@@ -14,9 +14,11 @@ beforeAll(() => {
     CoolEye INTEGER, Exp INTEGER, HP INTEGER, MP INTEGER, AC INTEGER, MAC INTEGER, DC INTEGER, DCMAX INTEGER, MC INTEGER,
     SC INTEGER, SPEED INTEGER, HIT INTEGER, WALK_SPD INTEGER, WalkStep INTEGER, WalkWait INTEGER, ATTACK_SPD INTEGER);
     CREATE TABLE StdItems (Idx INTEGER, Name TEXT, Stdmode INTEGER, Shape INTEGER, Weight INTEGER, Anicount INTEGER,
-    Looks INTEGER, DuraMax INTEGER, NeedLevel INTEGER, Price INTEGER);
+    Source INTEGER, Reserved INTEGER, Looks INTEGER, DuraMax INTEGER, Ac INTEGER, Ac2 INTEGER, Mac INTEGER, Mac2 INTEGER,
+    Dc INTEGER, Dc2 INTEGER, Mc INTEGER, Mc2 INTEGER, Sc INTEGER, Sc2 INTEGER, Need INTEGER, NeedLevel INTEGER, Price INTEGER);
     INSERT INTO Monster VALUES ('稻草人',83,18,27,10,1,0,15,20,0,0,0,1,2,0,0,10,5,1500,0,0,100);
-    INSERT INTO StdItems VALUES (6,'木剑',5,1,4,0,30,4000,1,50);`);
+    INSERT INTO StdItems VALUES (6,'木剑',5,1,4,0,0,0,30,4000,0,0,0,0,2,5,0,0,0,0,0,1,50);
+    INSERT INTO StdItems VALUES (9,'长剑',5,9,9,0,-2,0,40,100000,1,2,3,4,5,6,7,8,9,10,1,11,99);`);
   db.close();
   mkdirSync(path.join(dir, 'Envir', 'MonItems'), { recursive: true });
   writeFileSync(path.join(dir, 'Envir', 'mongen.txt'), ';x\r\n0 270 625 稻草人 60 60 5\r\n0 1 1 鸡 5 1 5\r\n');
@@ -32,7 +34,12 @@ describe('loadGameData', () => {
     const m = d.monsters.get('稻草人')!;
     expect([m.race, m.raceImg, m.appr, m.level, m.undead, m.exp, m.hp, m.dc, m.dcMax, m.speed, m.hit]).toEqual([83, 18, 27, 10, true, 15, 20, 1, 2, 10, 5]);
     expect([m.walkSpeed, m.walkStep, m.attackSpeed]).toEqual([1500, 1, 200]);
-    expect(d.stdItems.get('木剑')).toEqual({ index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, aniCount: 0, looks: 30, duraMax: 4000, needLevel: 1, price: 50 });
+    expect(d.stdItems.get('木剑')).toEqual({
+      index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, aniCount: 0, source: 0, reserved: 0, looks: 30, duraMax: 4000,
+      ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 2, dc2: 5, mc: 0, mc2: 0, sc: 0, sc2: 0, need: 0, needLevel: 1, price: 50,
+    });
+    // DuraMax 100000 is cut to a Word (LocalDB.pas:283): 100000 & 0xffff = 34464.
+    expect(d.stdItems.get('长剑')).toMatchObject({ source: -2, duraMax: 34464, ac: 1, sc2: 10, need: 1, needLevel: 11 });
     expect(d.stdByIndex.get(6)?.name).toBe('木剑');
     expect(d.monGen.map((e) => e.monName)).toEqual(['稻草人', '鸡']);
     expect(d.monItems.get('稻草人')).toHaveLength(2);
diff --git a/packages/server/src/game/drops.test.ts b/packages/server/src/game/drops.test.ts
index a2d21858057d6749b4e773bb3ec1725e08c883d0..feef6f0a61debba7dc2c0cee8b30096cf022d75f 100644
--- a/packages/server/src/game/drops.test.ts
+++ b/packages/server/src/game/drops.test.ts
@@ -77,8 +77,9 @@ describe('pickUp (ObjBase.pas:1664-1810)', () => {
     pickUp(ctx, p, 10);
     expect([p.bag.length, p.weight]).toEqual([1, 4]);
     expect(sent.map((s) => s.ident)).toEqual([SM_ITEMHIDE, SM_ADDITEM]);
-    expect(decodeClientItem(sent[1].body)).toEqual({
+    expect(decodeClientItem(sent[1].body)).toMatchObject({
       makeIndex: 5, index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, looks: 30, dura: 100, duraMax: 4000,
+      dc: { lo: 2, hi: 5 }, needLevel: 1, price: 50,
     });
   });
 
diff --git a/packages/shared/src/protocol/bodies.test.ts b/packages/shared/src/protocol/bodies.test.ts
index 06155b2c4d173526431d3696b6f7d36e9e4cee32..717e61aa6b8120ff5df2daefdeecd0fe62accc93 100644
--- a/packages/shared/src/protocol/bodies.test.ts
+++ b/packages/shared/src/protocol/bodies.test.ts
@@ -1,8 +1,8 @@
 import { describe, expect, it } from 'vitest';
 import { ProtocolError } from './codec';
 import {
-  decodeAbility, decodeClientItem, decodeItemList, decodeStruck, encodeAbility, encodeClientItem, encodeItemList,
-  encodeStruck, type Ability, type ClientItem,
+  decodeAbility, decodeClientItem, decodeItemList, decodeStruck, decodeUseItems, encodeAbility, encodeClientItem,
+  encodeItemList, encodeStruck, encodeUseItems, type Ability, type ClientItem,
 } from './bodies';
 
 const ability: Ability = {
@@ -27,7 +27,9 @@ const ability: Ability = {
 };
 
 const sword: ClientItem = {
-  makeIndex: 4_000_000_000, index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, looks: 30, dura: 3100, duraMax: 4000,
+  makeIndex: 4_000_000_000, index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, aniCount: 0, source: -3, reserved: 1,
+  looks: 30, dura: 3100, duraMax: 4000, ac: { lo: 0, hi: 2 }, mac: { lo: 1, hi: 12 }, dc: { lo: 2, hi: 5 },
+  mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 }, need: 1, needLevel: (5 << 16) | 2, price: 50,
 };
 
 describe('M2 bodies round-trip', () => {
@@ -46,6 +48,12 @@ describe('M2 bodies round-trip', () => {
     expect(decodeItemList(encodeItemList([]))).toEqual([]);
   });
 
+  it('use items (SM_SENDUSEITEMS) keep the slot and a negative Source', () => {
+    const list = [{ slot: 1, item: sword }, { slot: 0, item: { ...sword, makeIndex: 9, name: '布衣(男)', source: 0 } }];
+    expect(decodeUseItems(encodeUseItems(list))).toEqual(list);
+    expect(decodeUseItems(encodeUseItems([]))).toEqual([]);
+  });
+
   it('rejects extra bytes', () => {
     expect(() => decodeStruck(new Uint8Array([...encodeStruck({ feature: 1, status: 0, attackerId: 1, magic: true }), 0]))).toThrow(ProtocolError);
   });
PATCH
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/shared/src/protocol/bodies.test.ts packages/server/src/data/gameData.test.ts`
Expected: FAIL (`decodeUseItems is not a function`, and the `木剑` row lacks `source`); `Test Files  2 failed (2)`.

- [ ] **Step 3: Change the codec, the idents and the server row**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/shared/src/protocol/bodies.ts b/packages/shared/src/protocol/bodies.ts
index e20034053a9d2213ea65c247c3c05707969598d0..fd778a20edb56e93e0b16413ecd5612458f8c1a9 100644
--- a/packages/shared/src/protocol/bodies.ts
+++ b/packages/shared/src/protocol/bodies.ts
@@ -93,9 +93,9 @@ export function decodeStruck(b: Uint8Array): StruckBody {
 }
 
 /**
- * The client's view of one bag item (mir2-web layout; replaces TClientItem = TStdItem + MakeIndex + Dura + DuraMax,
+ * The client's view of one item (mir2-web layout; replaces TClientItem = TStdItem + MakeIndex + Dura + DuraMax,
  * Common/Grobal2.pas:541-575, so the 74/76-byte alignment question does not apply). index = StdItems.Idx.
- * M3 adds the stat fields that the inventory and equipment screens need.
+ * The stat ranges are TStdItem after GetItemAddValue (shared/game/items.ts itemStats).
  */
 export interface ClientItem {
   makeIndex: number;
@@ -104,27 +104,49 @@ export interface ClientItem {
   stdMode: number;
   shape: number;
   weight: number;
+  aniCount: number;
+  /** ShortInt -128..127. */
+  source: number;
+  reserved: number;
   looks: number;
   dura: number;
   duraMax: number;
+  ac: Range;
+  mac: Range;
+  dc: Range;
+  mc: Range;
+  sc: Range;
+  need: number;
+  needLevel: number;
+  price: number;
 }
 
 function writeItem(w: BodyWriter, i: ClientItem): void {
-  w.u32(i.makeIndex).u16(i.index).str(i.name).u8(i.stdMode).u8(i.shape).u8(i.weight).u16(i.looks).u16(i.dura).u16(i.duraMax);
+  w.u32(i.makeIndex).u16(i.index).str(i.name).u8(i.stdMode).u8(i.shape).u8(i.weight).u8(i.aniCount).u8(i.source & 0xff)
+    .u8(i.reserved).u16(i.looks).u16(i.dura).u16(i.duraMax);
+  for (const r of [i.ac, i.mac, i.dc, i.mc, i.sc]) writeRange(w, r);
+  w.u8(i.need).u32(i.needLevel).u32(i.price);
 }
 
 function readItem(r: BodyReader): ClientItem {
-  return {
+  const head = {
     makeIndex: r.u32(),
     index: r.u16(),
     name: r.str(),
     stdMode: r.u8(),
     shape: r.u8(),
     weight: r.u8(),
+    aniCount: r.u8(),
+    source: (r.u8() << 24) >> 24,
+    reserved: r.u8(),
     looks: r.u16(),
     dura: r.u16(),
     duraMax: r.u16(),
   };
+  return {
+    ...head, ac: readRange(r), mac: readRange(r), dc: readRange(r), mc: readRange(r), sc: readRange(r), need: r.u8(),
+    needLevel: r.u32(), price: r.u32(),
+  };
 }
 
 export function encodeClientItem(i: ClientItem): Uint8Array {
@@ -155,3 +177,28 @@ export function decodeItemList(b: Uint8Array): ClientItem[] {
   r.end();
   return items;
 }
+
+/** One worn item: the slot (U_DRESS .. U_CHARM) and the item. */
+export interface UseItem {
+  slot: number;
+  item: ClientItem;
+}
+
+/** SM_SENDUSEITEMS body (ObjBase.pas:16915-16965 sends "<slot>/<item>/" pairs): u8 count, then u8 slot + item. */
+export function encodeUseItems(list: readonly UseItem[]): Uint8Array {
+  const w = new BodyWriter().u8(list.length);
+  for (const u of list) {
+    w.u8(u.slot);
+    writeItem(w, u.item);
+  }
+  return w.finish();
+}
+
+export function decodeUseItems(b: Uint8Array): UseItem[] {
+  const r = new BodyReader(b);
+  const n = r.u8();
+  const list: UseItem[] = [];
+  for (let k = 0; k < n; k++) list.push({ slot: r.u8(), item: readItem(r) });
+  r.end();
+  return list;
+}
diff --git a/packages/shared/src/protocol/idents.ts b/packages/shared/src/protocol/idents.ts
index 403d3ba3cdce145adaf00f920846961ca8ac33ad..ad1b913e2b98fd2a9ca276370437b6f91ce7ee8b 100644
--- a/packages/shared/src/protocol/idents.ts
+++ b/packages/shared/src/protocol/idents.ts
@@ -61,3 +61,23 @@ export const SM_ITEMSHOW = 610; // :281
 export const SM_ITEMHIDE = 611; // :282
 export const SM_GOLDCHANGED = 653; // :313
 export const SM_SUBABILITY = 752; // :368
+
+// M3 (character). Line numbers: Common/Grobal2.pas.
+export const CM_DROPITEM = 1000; // :123
+export const CM_TAKEONITEM = 1003; // :125
+export const CM_TAKEOFFITEM = 1004; // :126
+export const CM_EAT = 1006; // :128
+export const CM_SOFTCLOSE = 1009; // :121
+export const CM_DROPGOLD = 1016; // :138
+export const SM_FEATURECHANGED = 41; // :227
+export const SM_DROPITEM_SUCCESS = 600; // :278
+export const SM_DROPITEM_FAIL = 601; // :279
+export const SM_TAKEON_OK = 615; // :288
+export const SM_TAKEON_FAIL = 616; // :289
+export const SM_TAKEOFF_OK = 619; // :290
+export const SM_TAKEOFF_FAIL = 620; // :291
+export const SM_SENDUSEITEMS = 621; // :292
+export const SM_WEIGHTCHANGED = 622; // :293
+export const SM_EAT_OK = 635; // :296
+export const SM_EAT_FAIL = 636; // :297
+export const SM_CHARSTATUSCHANGED = 657; // :317
PATCH
```

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/data/gameData.ts b/packages/server/src/data/gameData.ts
index 45d7f69351ec341fe74c0d5bd90997becce401c6..77dd4068afa7e5680581e586646013a12dbd9e16 100644
--- a/packages/server/src/data/gameData.ts
+++ b/packages/server/src/data/gameData.ts
@@ -5,6 +5,7 @@ import { existsSync, readFileSync } from 'node:fs';
 import path from 'node:path';
 import { DatabaseSync } from 'node:sqlite';
 import { parseExpsIni, type ExpConfig } from '@mir2/shared/game/levels';
+import type { StdItem } from '@mir2/shared/game/items';
 import { parseMonGen, parseMonItems, type MonGenEntry, type MonItem } from '@mir2/shared/game/spawns';
 
 export interface MonsterDef {
@@ -35,19 +36,8 @@ export interface MonsterDef {
   attackSpeed: number;
 }
 
-export interface StdItemDef {
-  /** StdItems.Idx (the client item index). */
-  index: number;
-  name: string;
-  stdMode: number;
-  shape: number;
-  weight: number;
-  aniCount: number;
-  looks: number;
-  duraMax: number;
-  needLevel: number;
-  price: number;
-}
+/** A StdItems row (shared/game/items.ts StdItem). */
+export type StdItemDef = StdItem;
 
 export interface GameData {
   monsters: Map<string, MonsterDef>;
@@ -86,6 +76,7 @@ export function monsterFromRow(r: Row): MonsterDef {
   };
 }
 
+/** LocalDB.pas:271-300 LoadItemsDB: DuraMax is cut to a Word (:283); ItemsACPowerRate/ItemsPowerRate are 10 (x1) in GeeM2. */
 export function stdItemFromRow(r: Row): StdItemDef {
   return {
     index: num(r, 'Idx'),
@@ -94,8 +85,21 @@ export function stdItemFromRow(r: Row): StdItemDef {
     shape: num(r, 'Shape'),
     weight: num(r, 'Weight'),
     aniCount: num(r, 'Anicount'),
+    source: num(r, 'Source'),
+    reserved: num(r, 'Reserved'),
     looks: num(r, 'Looks'),
-    duraMax: num(r, 'DuraMax'),
+    duraMax: num(r, 'DuraMax') & 0xffff,
+    ac: num(r, 'Ac'),
+    ac2: num(r, 'Ac2'),
+    mac: num(r, 'Mac'),
+    mac2: num(r, 'Mac2'),
+    dc: num(r, 'Dc'),
+    dc2: num(r, 'Dc2'),
+    mc: num(r, 'Mc'),
+    mc2: num(r, 'Mc2'),
+    sc: num(r, 'Sc'),
+    sc2: num(r, 'Sc2'),
+    need: num(r, 'Need'),
     needLevel: num(r, 'NeedLevel'),
     price: num(r, 'Price'),
   };
diff --git a/packages/server/src/game/drops.ts b/packages/server/src/game/drops.ts
index f0fcbb8f6fa334e07d0f617535d58866e97e27f6..e2b7326a1c015868be4e0b43d487138eff5a92fa 100644
--- a/packages/server/src/game/drops.ts
+++ b/packages/server/src/game/drops.ts
@@ -1,5 +1,6 @@
 // Drops and pickup: ScatterBagItems / ScatterGolds (ObjBase.pas:20599-20687), DropItemDown (1586-1646),
 // DropGoldDown (2301-2344), TPlayObject.ClientPickUpItem (1664-1810).
+import { itemStats, itemType } from '@mir2/shared/game/items';
 import { dropPosition, goldPiles, goldShape, GOLD_NAME, type UserItem } from '@mir2/shared/game/spawns';
 import { encodeClientItem, type ClientItem } from '@mir2/shared/protocol/bodies';
 import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
@@ -44,10 +45,14 @@ export function sysMessage(p: Player, text: string): void {
   p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id }, encodeString(text)));
 }
 
+/** TClientItem for one bag or worn item: the StdItems row after GetItemAddValue (ItmUnit.pas:117-190) + the instance. */
 export function toClientItem(std: StdItemDef, it: UserItem): ClientItem {
+  const stats = itemStats(std);
+  const etc = itemType(std.stdMode) === 'etc';
   return {
     makeIndex: it.makeIndex, index: std.index, name: std.name, stdMode: std.stdMode, shape: std.shape, weight: std.weight,
-    looks: std.looks, dura: it.dura, duraMax: it.duraMax,
+    aniCount: std.aniCount, source: etc ? 0 : std.source, reserved: etc ? 0 : std.reserved, looks: std.looks, dura: it.dura,
+    duraMax: it.duraMax, ...stats, need: std.need, needLevel: std.needLevel, price: std.price,
   };
 }
 
diff --git a/packages/server/src/testing/monsterDefs.ts b/packages/server/src/testing/monsterDefs.ts
index d672ee8b93f5779cf655e13cfb41c2c7a9fba652..a09253167f09a7fefaa6c47477f44c1b6c4f57c3 100644
--- a/packages/server/src/testing/monsterDefs.ts
+++ b/packages/server/src/testing/monsterDefs.ts
@@ -1,5 +1,5 @@
 // GeeM2 Monster rows used by tests (values from GEEM2.db, LoadMonsterDB minimums applied).
-import type { MonsterDef } from '../data/gameData';
+import type { MonsterDef, StdItemDef } from '../data/gameData';
 
 const base = { mp: 0, mac: 0, coolEye: 0, walkStep: 1, walkWait: 0 };
 
@@ -18,13 +18,44 @@ export const HALF_ORC: MonsterDef = {
   speed: 15, hit: 6, walkSpeed: 1500, attackSpeed: 2500,
 };
 
-/** GeeM2 StdItems rows used by tests. */
-export const STD_SWORD = {
-  index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, aniCount: 0, looks: 30, duraMax: 4000, needLevel: 1, price: 50,
-};
-export const STD_MEAT = {
-  index: 3, name: '肉', stdMode: 40, shape: 0, weight: 3, aniCount: 0, looks: 1, duraMax: 10000, needLevel: 0, price: 200,
-};
-export const STD_ROCK = {
-  index: 900, name: '石头', stdMode: 44, shape: 0, weight: 60, aniCount: 0, looks: 0, duraMax: 1, needLevel: 0, price: 1,
-};
+/** A StdItems row with zeros, then the given fields. */
+export function stdRow(f: Partial<StdItemDef> & Pick<StdItemDef, 'index' | 'name' | 'stdMode'>): StdItemDef {
+  return {
+    shape: 0, weight: 0, aniCount: 0, source: 0, reserved: 0, looks: 0, duraMax: 1, ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 0,
+    dc2: 0, mc: 0, mc2: 0, sc: 0, sc2: 0, need: 0, needLevel: 0, price: 0, ...f,
+  };
+}
+
+/** GeeM2 StdItems rows used by tests (Idx, Name, Stdmode, Shape, Weight, Anicount, Looks, DuraMax, stats, Need). */
+export const STD_POTION_HP = stdRow({ index: 1, name: '金创药(小量)', stdMode: 0, weight: 1, aniCount: 102, looks: 398, ac: 30, price: 40 });
+export const STD_POTION_MP = stdRow({ index: 2, name: '魔法药(小量)', stdMode: 0, weight: 1, aniCount: 103, looks: 394, mac: 40, price: 40 });
+export const STD_MEAT = stdRow({ index: 3, name: '肉', stdMode: 40, weight: 3, looks: 1, duraMax: 10000, price: 200 });
+export const STD_CLOTH_M = stdRow({
+  index: 4, name: '布衣(男)', stdMode: 10, shape: 1, weight: 5, looks: 60, duraMax: 5000, ac: 2, ac2: 2, mac2: 1, needLevel: 1, price: 120,
+});
+export const STD_CLOTH_F = stdRow({
+  index: 5, name: '布衣(女)', stdMode: 11, shape: 1, weight: 5, looks: 80, duraMax: 5000, ac: 2, ac2: 2, mac2: 1, needLevel: 1, price: 120,
+});
+export const STD_SWORD = stdRow({ index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, looks: 30, duraMax: 4000, dc: 2, dc2: 5, needLevel: 1, price: 50 });
+export const STD_BRONZE_SWORD = stdRow({
+  index: 8, name: '青铜剑', stdMode: 5, shape: 2, weight: 7, looks: 31, duraMax: 6000, dc: 3, dc2: 7, needLevel: 5, price: 900,
+});
+export const STD_BOOK = stdRow({ index: 16, name: '基本剑术', stdMode: 4, weight: 1, duraMax: 7, price: 500 });
+export const STD_CANDLE = stdRow({ index: 17, name: '蜡烛', stdMode: 30, weight: 1, looks: 130, duraMax: 8000, price: 10 });
+export const STD_HEAVY_ARMOR_M = stdRow({
+  index: 24, name: '重盔甲(男)', stdMode: 10, shape: 3, weight: 23, looks: 62, duraMax: 25000, ac: 4, ac2: 7, mac: 2, mac2: 3,
+  needLevel: 22, price: 12000,
+});
+export const STD_HELMET = stdRow({ index: 47, name: '青铜头盔', stdMode: 15, weight: 4, looks: 100, duraMax: 8000, ac2: 1, needLevel: 10, price: 1000 });
+export const STD_ESCAPE_SCROLL = stdRow({ index: 80, name: '地牢逃脱卷', stdMode: 3, shape: 1, weight: 1, aniCount: 106, looks: 408, needLevel: 1, price: 100 });
+export const STD_HOME_SCROLL = stdRow({ index: 134, name: '回城卷', stdMode: 3, shape: 3, weight: 1, aniCount: 108, looks: 402, price: 500 });
+export const STD_SUN_POTION = stdRow({ index: 159, name: '太阳水', stdMode: 0, shape: 1, weight: 2, looks: 16, ac: 70, mac: 110, needLevel: 1, price: 1000 });
+export const STD_RANDOM_SCROLL = stdRow({ index: 163, name: '随机传送卷', stdMode: 3, shape: 2, weight: 1, aniCount: 107, looks: 404, needLevel: 1, price: 100 });
+/** Not a GeeM2 row: a heavy test item. */
+export const STD_ROCK = stdRow({ index: 900, name: '石头', stdMode: 44, weight: 60, price: 1 });
+
+/** Every test row above. */
+export const ALL_TEST_ITEMS: readonly StdItemDef[] = [
+  STD_POTION_HP, STD_POTION_MP, STD_MEAT, STD_CLOTH_M, STD_CLOTH_F, STD_SWORD, STD_BRONZE_SWORD, STD_BOOK, STD_CANDLE,
+  STD_HEAVY_ARMOR_M, STD_HELMET, STD_ESCAPE_SCROLL, STD_HOME_SCROLL, STD_SUN_POTION, STD_RANDOM_SCROLL, STD_ROCK,
+];
PATCH
```

- [ ] **Step 4: Run all tests and the typecheck**

Run: `npx vitest run && npm run typecheck`
Expected: `Test Files  53 passed (53)`, `Tests  292 passed (292)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/shared/src/protocol packages/server/src/data packages/server/src/game/drops.ts packages/server/src/game/drops.test.ts packages/server/src/testing/monsterDefs.ts
git commit -m "shared: M3 idents and the item codec with stats; server reads the whole StdItems row"
```

---

### Task 3: Items and StateItem libraries (`assets`, real data)

**Files:**
- Modify: `packages/shared/src/assets/clientLibraries.ts`
- Test: `packages/assets/src/archive.test.ts`

The bag and belt draw `Items.wil` icons, the equipment window draws `StateItem.wil` (`MirClient/Share.pas:66`,
`ClMain.pas:6800-6860`). Probe (2026-11-14, see Facts): the default folder pair decodes every GeeM2 `Looks` with 0
errors and the `Legend of mirt` copies give the same pixels, so no `LIBRARY_PREFIX_OVERRIDES` entry is needed.

- [ ] **Step 1: Add the test**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/assets/src/archive.test.ts b/packages/assets/src/archive.test.ts
index fab486cfbc2ee9f969dc4b14143bc6c6790721fa..df9398d94014eacc3574c21ac1dd4c8903d058da 100644
--- a/packages/assets/src/archive.test.ts
+++ b/packages/assets/src/archive.test.ts
@@ -49,6 +49,11 @@ describe('libraryPrefix', () => {
     expect(libraryPrefix('prguse')).toBe(SHANDA_DATA_PREFIX);
   });
 
+  it('uses the default folder for the M3 libraries items and stateitem (same pixels as Legend of mirt)', () => {
+    expect(libraryPrefix('items')).toBe(SHANDA_DATA_PREFIX);
+    expect(libraryPrefix('StateItem')).toBe(SHANDA_DATA_PREFIX);
+  });
+
   it('matchArchiveEntries picks the mirt pair for objects', () => {
     const both = [
       `${SHANDA_DATA_PREFIX}objects.wzl`,
PATCH
```

- [ ] **Step 2: Add the libraries**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/shared/src/assets/clientLibraries.ts b/packages/shared/src/assets/clientLibraries.ts
index a35101365600aae61582cc4a928c147a61ca0e5e..4241464d876c9e3383aa92ba3910e28840c8cec0 100644
--- a/packages/shared/src/assets/clientLibraries.ts
+++ b/packages/shared/src/assets/clientLibraries.ts
@@ -4,9 +4,12 @@
 // M2: monster libraries for the map-0 spawns in scope (Mon<Appr div 10 + 1>, MShare.pas:824-840) and DnItems for
 // items on the ground: mon1 (森林雪人 Appr 1), mon3 (cats 25/26, 稻草人 27), mon11 (半兽人 100), mon17 (鸡 160,
 // 鹿 161, 蛤蟆 162), dnitems.
+// M3: items (bag and belt icons, Data\Items.wil, Share.pas:66) and stateitem (equipment doll and jewel icons,
+// Data\StateItem.wil). Both come from the default folder: the Legend of mirt copies decode the same pixels for
+// every GeeM2 Looks (probe 2026-11-14: 686 items and 423 state looks, all equal; 0 errors).
 export const CLIENT_LIBRARIES = [
   'tiles', 'smtiles', 'objects', 'objects4', 'objects6', 'hum', 'hair2', 'weapon', 'mon1', 'mon3', 'mon11', 'mon17',
-  'dnitems', 'prguse', 'prguse2', 'prguse3', 'chrsel',
+  'dnitems', 'items', 'stateitem', 'prguse', 'prguse2', 'prguse3', 'chrsel',
 ] as const;
 
 export const CLIENT_MAPS = ['0'] as const;
PATCH
```

- [ ] **Step 3: Run the tests**

Run: `npx vitest run packages/assets && npm run typecheck`
Expected: `Tests  42 passed (42)`; `tsc` prints nothing.

- [ ] **Step 4: Fetch, convert and check the real data**

```bash
npm run assets:fetch -- --libs items,stateitem
npm run assets:convert -- --libs items,stateitem
npm run assets:check
```

Expected: fetch prints `Libraries: extracting 4 files ...` (or `already extracted`) and `fetch: done`; convert prints
`items        7964 frames  2884 decoded  5080 empty  0 errors` and `stateitem    7964 frames  2070 decoded  5894 empty  0 errors`;
check prints 19 `OK` lines (the 17 M2 libraries plus `items` and `stateitem`) and exits 0.

- [ ] **Step 5: Commit**

```bash
git add packages/shared/src/assets/clientLibraries.ts packages/assets/src/archive.test.ts
git commit -m "assets: items and stateitem libraries for M3"
```

---

## Server track (Tasks 4-10)

Run these in order after Task 3. They touch only `packages/server/`. Test counts below are for
`npx vitest run packages/server` (the client track adds its own files elsewhere).

### Task 4: Items and meta tables, M2 bag migration, worn items, starter items at creation, MakeIndex blocks (`server`)

**Files:**
- Modify: `packages/server/src/db/database.ts`, `packages/server/src/game/world.ts`
- Test: `packages/server/src/db/database.test.ts`

Research 6.3 schema: `items(make_index PK, owner, place 0 = bag / 1 = worn, slot, std_index, dura, dura_max, bt_value)`
with `bt_value` = 14 zero bytes (no upgrades in M3) and `meta('item_seq')` = the highest MakeIndex handed out
(Delphi keeps `ItemNumber` in `!setup.txt`, `M2Share.pas:3610-3618`). `reserveMakeIndexes(n)` moves the sequence in one
statement, so a restart never reuses a number. Opening an M2 database copies the `bag_items` rows into `items`
(same slot order), drops `bag_items` and starts `item_seq` at the highest MakeIndex; characters keep their rows.
`createCharacter` takes the starter bag and writes it in the same transaction. New columns `inc_health`/`inc_spell`
keep the potion pools (`MakeSaveRcd`, `ObjBase.pas:24916-24918`). `saveCharacter` writes the character, the bag and
the worn items in one transaction (decision 7). `World.snapshot` fills the new fields with empty values until Task 5.

- [ ] **Step 1: Update the tests**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/db/database.test.ts b/packages/server/src/db/database.test.ts
index 4fbc1fe179b79c4a29e18414baedf0835a9a8ae3..fa293b01a2dab5a893834a164f0d141bdae4b2ce 100644
--- a/packages/server/src/db/database.test.ts
+++ b/packages/server/src/db/database.test.ts
@@ -3,7 +3,7 @@ import os from 'node:os';
 import path from 'node:path';
 import { DatabaseSync } from 'node:sqlite';
 import { describe, expect, it } from 'vitest';
-import { Database } from './database';
+import { Database, type CharacterSave } from './database';
 
 const salt = new Uint8Array([1, 2, 3]);
 const hash = new Uint8Array([4, 5, 6]);
@@ -37,6 +37,7 @@ describe('Database characters', () => {
 
     const ann = db.getCharacter('acc', 'Ann')!;
     expect(ann).toEqual({ name: 'Ann', account: 'acc', job: 1, sex: 1, hair: 3, level: 1, map: '', x: 0, y: 0, dir: 0, lastSelected: 0, exp: 0, gold: 0, hp: -1, mp: -1,
+      incHealth: 0, incSpell: 0,
     });
     expect(db.getCharacter('other', 'Ann')).toBeUndefined();
 
@@ -52,26 +53,61 @@ describe('Database characters', () => {
   });
 });
 
-describe('Database M2 stats and bag', () => {
-  it('saves level, exp, gold, HP/MP and the bag in one call; delete removes the bag', () => {
+const save = (o: Partial<CharacterSave> = {}): CharacterSave => ({
+  map: '0', x: 290, y: 618, dir: 2, level: 2, exp: 15, gold: 44, hp: 20, mp: 18, incHealth: 0, incSpell: 0, bag: [],
+  useItems: [], ...o,
+});
+
+describe('Database stats, bag and worn items', () => {
+  it('saves level, exp, gold, HP/MP, potion pools, the bag and the worn items in one call; delete removes them', () => {
     const db = new Database(':memory:');
     db.createAccount('a1', salt, hash, 1);
     db.createCharacter({ name: 'Ann', account: 'a1', job: 0, sex: 1, hair: 3 }, 1);
     const fresh = db.getCharacter('a1', 'Ann')!;
-    expect([fresh.level, fresh.exp, fresh.gold, fresh.hp, fresh.mp]).toEqual([1, 0, 0, -1, -1]);
-    expect(db.maxMakeIndex()).toBe(0);
+    expect([fresh.level, fresh.exp, fresh.gold, fresh.hp, fresh.mp, fresh.incHealth]).toEqual([1, 0, 0, -1, -1, 0]);
     const bag = [{ makeIndex: 7, index: 6, dura: 1240, duraMax: 4000 }, { makeIndex: 9, index: 1, dura: 1, duraMax: 1 }];
-    db.saveCharacter('Ann', { map: '0', x: 290, y: 618, dir: 2, level: 2, exp: 15, gold: 44, hp: 20, mp: 18, bag });
+    const worn = [{ makeIndex: 11, index: 5, dura: 5000, duraMax: 5000 }, null, { makeIndex: 12, index: 17, dura: 8000, duraMax: 8000 }];
+    db.saveCharacter('Ann', save({ bag, useItems: worn, incHealth: 25, incSpell: 3 }));
     const c = db.getCharacter('a1', 'Ann')!;
-    expect([c.map, c.x, c.y, c.dir, c.level, c.exp, c.gold, c.hp, c.mp]).toEqual(['0', 290, 618, 2, 2, 15, 44, 20, 18]);
+    expect([c.map, c.x, c.y, c.dir, c.level, c.exp, c.gold, c.hp, c.mp, c.incHealth, c.incSpell]).toEqual(['0', 290, 618, 2, 2, 15, 44, 20, 18, 25, 3]);
     expect(db.listBag('ann')).toEqual(bag);
-    expect(db.maxMakeIndex()).toBe(9);
-    db.saveCharacter('Ann', { map: '0', x: 290, y: 618, dir: 2, level: 2, exp: 15, gold: 44, hp: 20, mp: 18, bag: bag.slice(1) });
+    const use = db.listUseItems('Ann');
+    expect(use).toHaveLength(13);
+    expect([use[0], use[1], use[2], use[3]]).toEqual([worn[0], null, worn[2], null]);
+    db.saveCharacter('Ann', save({ bag: bag.slice(1) }));
     expect(db.listBag('Ann')).toEqual(bag.slice(1));
+    expect(db.listUseItems('Ann').every((u) => u === null)).toBe(true);
     expect(db.deleteCharacter('a1', 'Ann')).toBe(true);
     expect(db.listBag('Ann')).toEqual([]);
   });
 
+  it('creates a character with its starter items in one transaction', () => {
+    const db = new Database(':memory:');
+    db.createAccount('a1', salt, hash, 1);
+    const starter = [{ makeIndex: 1, index: 17, dura: 8000, duraMax: 8000 }, { makeIndex: 2, index: 1, dura: 1, duraMax: 1 }];
+    db.createCharacter({ name: 'Bob', account: 'a1', job: 0, sex: 0, hair: 3 }, 1, starter);
+    expect(db.listBag('Bob')).toEqual(starter);
+    expect(() => db.createCharacter({ name: 'Cat', account: 'a1', job: 0, sex: 0, hair: 3 }, 1, starter)).toThrow();
+    expect(db.characterExists('Cat')).toBe(false);
+  });
+
+  it('hands out MakeIndexes in persisted blocks (meta item_seq)', () => {
+    const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-db-'));
+    const file = path.join(dir, 'seq.sqlite');
+    const db = new Database(file);
+    expect(db.maxMakeIndex()).toBe(0);
+    expect(db.reserveMakeIndexes(100)).toBe(1);
+    expect(db.reserveMakeIndexes(100)).toBe(101);
+    expect(db.maxMakeIndex()).toBe(200);
+    db.close();
+    const again = new Database(file);
+    expect(again.reserveMakeIndexes(10)).toBe(201);
+    again.close();
+    rmSync(dir, { recursive: true, force: true });
+  });
+});
+
+describe('Database migrations', () => {
   it('adds the M2 columns to an M1 database file', () => {
     const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-db-'));
     const file = path.join(dir, 'm1.sqlite');
@@ -88,3 +124,39 @@ describe('Database M2 stats and bag', () => {
     rmSync(dir, { recursive: true, force: true });
   });
 });
+
+describe('Database M2 -> M3 migration', () => {
+  it('moves the M2 bag_items rows into items, keeps the characters and starts item_seq after the highest MakeIndex', () => {
+    const dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-db-'));
+    const file = path.join(dir, 'm2.sqlite');
+    const old = new DatabaseSync(file);
+    old.exec(`CREATE TABLE accounts (account TEXT PRIMARY KEY COLLATE NOCASE, salt BLOB NOT NULL, hash BLOB NOT NULL,
+      error_count INTEGER NOT NULL DEFAULT 0, error_tick INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL);
+      CREATE TABLE characters (name TEXT PRIMARY KEY COLLATE NOCASE, account TEXT NOT NULL COLLATE NOCASE,
+      job INTEGER NOT NULL, sex INTEGER NOT NULL, hair INTEGER NOT NULL, level INTEGER NOT NULL DEFAULT 1,
+      map TEXT NOT NULL DEFAULT '', x INTEGER NOT NULL DEFAULT 0, y INTEGER NOT NULL DEFAULT 0, dir INTEGER NOT NULL DEFAULT 0,
+      last_selected INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL, exp INTEGER NOT NULL DEFAULT 0,
+      gold INTEGER NOT NULL DEFAULT 0, hp INTEGER NOT NULL DEFAULT -1, mp INTEGER NOT NULL DEFAULT -1);
+      CREATE TABLE bag_items (make_index INTEGER PRIMARY KEY, character TEXT NOT NULL COLLATE NOCASE, slot INTEGER NOT NULL,
+      std_index INTEGER NOT NULL, dura INTEGER NOT NULL, dura_max INTEGER NOT NULL);
+      INSERT INTO characters (name, account, job, sex, hair, level, map, x, y, created_at, exp, gold, hp, mp)
+        VALUES ('Old', 'a', 0, 0, 3, 7, '0', 300, 600, 1, 55, 1234, 40, 12);
+      INSERT INTO bag_items VALUES (42, 'Old', 1, 6, 3000, 4000), (40, 'Old', 0, 1, 1, 1);`);
+    old.close();
+    const db = new Database(file);
+    const c = db.getCharacter('a', 'Old')!;
+    expect([c.level, c.map, c.x, c.y, c.exp, c.gold, c.hp, c.mp, c.incHealth]).toEqual([7, '0', 300, 600, 55, 1234, 40, 12, 0]);
+    expect(db.listBag('Old').map((b) => b.makeIndex)).toEqual([40, 42]);
+    expect(db.maxMakeIndex()).toBe(42);
+    expect(db.reserveMakeIndexes(5)).toBe(43);
+    db.close();
+    const check = new DatabaseSync(file);
+    expect(check.prepare("SELECT name FROM sqlite_master WHERE name = 'bag_items'").get()).toBeUndefined();
+    check.close();
+    const again = new Database(file);
+    expect(again.listBag('Old')).toHaveLength(2);
+    expect(again.maxMakeIndex()).toBe(47);
+    again.close();
+    rmSync(dir, { recursive: true, force: true });
+  });
+});
PATCH
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/server/src/db/database.test.ts`
Expected: FAIL (`db.listUseItems is not a function`, `db.reserveMakeIndexes is not a function`, the migration test finds no items).

- [ ] **Step 3: Change the database and the snapshot**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/db/database.ts b/packages/server/src/db/database.ts
index 3c57c4d56927f8d0a57b13a2f3e4f09c87a658e9..0382359e858de672f42d2e7c363c9c34181fdd26 100644
--- a/packages/server/src/db/database.ts
+++ b/packages/server/src/db/database.ts
@@ -1,5 +1,7 @@
-// Accounts and characters in SQLite through node:sqlite (no native npm package).
+// Accounts, characters and items in SQLite through node:sqlite (no native npm package).
 // Account and character names compare without case (COLLATE NOCASE).
+// M3 schema (research 6.3): items(make_index PK, owner, place 0 bag / 1 worn, slot, std_index, dura, dura_max, bt_value)
+// and meta('item_seq' = the highest MakeIndex handed out; M2Share.pas:3610-3618 GetItemNumber keeps it in !setup.txt).
 import { DatabaseSync } from 'node:sqlite';
 
 const SCHEMA = `
@@ -26,17 +28,31 @@ CREATE TABLE IF NOT EXISTS characters (
   created_at INTEGER NOT NULL
 );
 CREATE INDEX IF NOT EXISTS characters_account ON characters(account);
-CREATE TABLE IF NOT EXISTS bag_items (
+CREATE TABLE IF NOT EXISTS items (
   make_index INTEGER PRIMARY KEY,
-  character TEXT NOT NULL COLLATE NOCASE,
+  owner TEXT NOT NULL COLLATE NOCASE,
+  place INTEGER NOT NULL,
   slot INTEGER NOT NULL,
   std_index INTEGER NOT NULL,
   dura INTEGER NOT NULL,
-  dura_max INTEGER NOT NULL
+  dura_max INTEGER NOT NULL,
+  bt_value BLOB NOT NULL
+);
+CREATE INDEX IF NOT EXISTS items_owner ON items(owner);
+CREATE TABLE IF NOT EXISTS meta (
+  key TEXT PRIMARY KEY,
+  value INTEGER NOT NULL
 );
-CREATE INDEX IF NOT EXISTS bag_items_character ON bag_items(character);
 `;
 
+/** items.place */
+export const PLACE_BAG = 0;
+export const PLACE_WORN = 1;
+/** TUserItem.btValue: 14 bytes, all zero in M3 (no upgrades yet). */
+const ZERO_VALUES = new Uint8Array(14);
+/** THumItems has 13 slots (Common/Grobal2.pas:797-798). */
+const WORN_SLOTS = 13;
+
 /** M2 columns, added to an M1 database on open. hp/mp -1 = full. */
 const CHARACTER_COLUMNS_M2: readonly [string, string][] = [
   ['exp', 'INTEGER NOT NULL DEFAULT 0'],
@@ -45,6 +61,12 @@ const CHARACTER_COLUMNS_M2: readonly [string, string][] = [
   ['mp', 'INTEGER NOT NULL DEFAULT -1'],
 ];
 
+/** M3 columns: the potion pools m_nIncHealth / m_nIncSpell (MakeSaveRcd btIncHealth/btIncSpell, ObjBase.pas:24916-24918). */
+const CHARACTER_COLUMNS_M3: readonly [string, string][] = [
+  ['inc_health', 'INTEGER NOT NULL DEFAULT 0'],
+  ['inc_spell', 'INTEGER NOT NULL DEFAULT 0'],
+];
+
 export interface AccountRow {
   account: string;
   salt: Uint8Array;
@@ -70,6 +92,8 @@ export interface CharacterRow {
   gold: number;
   hp: number;
   mp: number;
+  incHealth: number;
+  incSpell: number;
 }
 
 /** One bag item row (TUserItem subset). */
@@ -80,14 +104,19 @@ export interface BagItemRow {
   duraMax: number;
 }
 
-/** Everything saved for a character on logout (M2: position, level, exp, gold, HP/MP, bag). */
+/** Everything saved for a character (position, level, exp, gold, HP/MP, potion pools, bag, worn items). */
 export interface CharacterSave extends Position {
   level: number;
   exp: number;
   gold: number;
+  /** 0 = dead (the next login goes home with HP 14); -1 = full. */
   hp: number;
   mp: number;
+  incHealth: number;
+  incSpell: number;
   bag: BagItemRow[];
+  /** Index = slot (U_DRESS ..); null = empty. */
+  useItems: readonly (BagItemRow | null)[];
 }
 
 export interface NewCharacter {
@@ -134,9 +163,15 @@ function toCharacter(r: Row): CharacterRow {
     gold: Number(r.gold),
     hp: Number(r.hp),
     mp: Number(r.mp),
+    incHealth: Number(r.inc_health),
+    incSpell: Number(r.inc_spell),
   };
 }
 
+function toItem(r: Row): BagItemRow {
+  return { makeIndex: Number(r.make_index), index: Number(r.std_index), dura: Number(r.dura), duraMax: Number(r.dura_max) };
+}
+
 export class Database {
   private readonly db: DatabaseSync;
 
@@ -144,9 +179,37 @@ export class Database {
     this.db = new DatabaseSync(file);
     this.db.exec(SCHEMA);
     const have = new Set((this.db.prepare('PRAGMA table_info(characters)').all() as Row[]).map((r) => String(r.name)));
-    for (const [col, type] of CHARACTER_COLUMNS_M2) {
+    for (const [col, type] of [...CHARACTER_COLUMNS_M2, ...CHARACTER_COLUMNS_M3]) {
       if (!have.has(col)) this.db.exec(`ALTER TABLE characters ADD COLUMN ${col} ${type}`);
     }
+    this.transaction(() => {
+      // M2 -> M3: the bag rows move into items (place 0, same slot order); the old table goes.
+      if (this.db.prepare("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'bag_items'").get()) {
+        this.db.prepare(`INSERT OR IGNORE INTO items (make_index, owner, place, slot, std_index, dura, dura_max, bt_value)
+          SELECT make_index, character, ${PLACE_BAG}, slot, std_index, dura, dura_max, ? FROM bag_items`).run(ZERO_VALUES);
+        this.db.exec('DROP TABLE bag_items');
+      }
+      const top = this.db.prepare('SELECT MAX(make_index) AS m FROM items').get() as Row;
+      this.db.prepare("INSERT OR IGNORE INTO meta (key, value) VALUES ('item_seq', ?)").run(top.m === null ? 0 : Number(top.m));
+    });
+  }
+
+  /** Runs fn in one transaction. */
+  private transaction(fn: () => void): void {
+    this.db.exec('BEGIN');
+    try {
+      fn();
+      this.db.exec('COMMIT');
+    } catch (e) {
+      this.db.exec('ROLLBACK');
+      throw e;
+    }
+  }
+
+  private insertItem(owner: string, place: number, slot: number, it: BagItemRow): void {
+    this.db
+      .prepare('INSERT INTO items (make_index, owner, place, slot, std_index, dura, dura_max, bt_value) VALUES (?, ?, ?, ?, ?, ?, ?, ?)')
+      .run(it.makeIndex, owner, place, slot, it.index, it.dura, it.duraMax, ZERO_VALUES);
   }
 
   getAccount(account: string): AccountRow | undefined {
@@ -183,15 +246,19 @@ export class Database {
     return r ? toCharacter(r) : undefined;
   }
 
-  createCharacter(c: NewCharacter, now: number): void {
-    this.db
-      .prepare('INSERT INTO characters (name, account, job, sex, hair, created_at) VALUES (?, ?, ?, ?, ?, ?)')
-      .run(c.name, c.account, c.job, c.sex, c.hair, now);
+  /** Creates the character and its first bag items (the starter items) in one transaction. */
+  createCharacter(c: NewCharacter, now: number, bag: readonly BagItemRow[] = []): void {
+    this.transaction(() => {
+      this.db
+        .prepare('INSERT INTO characters (name, account, job, sex, hair, created_at) VALUES (?, ?, ?, ?, ?, ?)')
+        .run(c.name, c.account, c.job, c.sex, c.hair, now);
+      bag.forEach((it, slot) => this.insertItem(c.name, PLACE_BAG, slot, it));
+    });
   }
 
   deleteCharacter(account: string, name: string): boolean {
     const r = this.db.prepare('DELETE FROM characters WHERE account = ? AND name = ?').run(account, name);
-    if (Number(r.changes) > 0) this.db.prepare('DELETE FROM bag_items WHERE character = ?').run(name);
+    if (Number(r.changes) > 0) this.db.prepare('DELETE FROM items WHERE owner = ?').run(name);
     return Number(r.changes) > 0;
   }
 
@@ -203,34 +270,48 @@ export class Database {
     this.db.prepare('UPDATE characters SET map = ?, x = ?, y = ?, dir = ? WHERE name = ?').run(p.map, p.x, p.y, p.dir, name);
   }
 
+  /** The bag in list order (the server bag has no slot positions; the client arranges them). */
   listBag(name: string): BagItemRow[] {
-    const rows = this.db.prepare('SELECT * FROM bag_items WHERE character = ? ORDER BY slot').all(name) as Row[];
-    return rows.map((r) => ({
-      makeIndex: Number(r.make_index), index: Number(r.std_index), dura: Number(r.dura), duraMax: Number(r.dura_max),
-    }));
+    const rows = this.db.prepare('SELECT * FROM items WHERE owner = ? AND place = ? ORDER BY slot').all(name, PLACE_BAG) as Row[];
+    return rows.map(toItem);
   }
 
-  /** The highest MakeIndex in use (new items continue after it). */
+  /** The worn items: 13 entries, index = slot, null = empty. */
+  listUseItems(name: string): (BagItemRow | null)[] {
+    const out: (BagItemRow | null)[] = new Array(WORN_SLOTS).fill(null);
+    const rows = this.db.prepare('SELECT * FROM items WHERE owner = ? AND place = ?').all(name, PLACE_WORN) as Row[];
+    for (const r of rows) {
+      const slot = Number(r.slot);
+      if (slot >= 0 && slot < WORN_SLOTS) out[slot] = toItem(r);
+    }
+    return out;
+  }
+
+  /** The highest MakeIndex handed out so far (meta item_seq). */
   maxMakeIndex(): number {
-    const r = this.db.prepare('SELECT MAX(make_index) AS m FROM bag_items').get() as Row;
-    return r.m === null ? 0 : Number(r.m);
+    const r = this.db.prepare("SELECT value FROM meta WHERE key = 'item_seq'").get() as Row;
+    return Number(r.value);
+  }
+
+  /** Reserves `count` MakeIndexes; returns the first. The next start is saved at once, so a restart never reuses one. */
+  reserveMakeIndexes(count: number): number {
+    const r = this.db.prepare("UPDATE meta SET value = value + ? WHERE key = 'item_seq' RETURNING value").get(count) as Row;
+    return Number(r.value) - count + 1;
   }
 
-  /** Saves position, stats and the whole bag in one transaction (spec section 6). */
+  /** Saves position, stats, the bag and the worn items in one transaction (spec section 6). */
   saveCharacter(name: string, s: CharacterSave): void {
-    this.db.exec('BEGIN');
-    try {
+    this.transaction(() => {
       this.db
-        .prepare('UPDATE characters SET map = ?, x = ?, y = ?, dir = ?, level = ?, exp = ?, gold = ?, hp = ?, mp = ? WHERE name = ?')
-        .run(s.map, s.x, s.y, s.dir, s.level, s.exp, s.gold, s.hp, s.mp, name);
-      this.db.prepare('DELETE FROM bag_items WHERE character = ?').run(name);
-      const ins = this.db.prepare('INSERT INTO bag_items (make_index, character, slot, std_index, dura, dura_max) VALUES (?, ?, ?, ?, ?, ?)');
-      s.bag.forEach((it, slot) => ins.run(it.makeIndex, name, slot, it.index, it.dura, it.duraMax));
-      this.db.exec('COMMIT');
-    } catch (e) {
-      this.db.exec('ROLLBACK');
-      throw e;
-    }
+        .prepare(`UPDATE characters SET map = ?, x = ?, y = ?, dir = ?, level = ?, exp = ?, gold = ?, hp = ?, mp = ?,
+          inc_health = ?, inc_spell = ? WHERE name = ?`)
+        .run(s.map, s.x, s.y, s.dir, s.level, s.exp, s.gold, s.hp, s.mp, s.incHealth, s.incSpell, name);
+      this.db.prepare('DELETE FROM items WHERE owner = ?').run(name);
+      s.bag.forEach((it, slot) => this.insertItem(name, PLACE_BAG, slot, it));
+      s.useItems.forEach((it, slot) => {
+        if (it) this.insertItem(name, PLACE_WORN, slot, it);
+      });
+    });
   }
 
   close(): void {
diff --git a/packages/server/src/game/world.ts b/packages/server/src/game/world.ts
index d90c5d1a74e0f43ac3d124d71a2452b39e79a95b..d2d8350ae73f7eee50c1aedaa55f33dd9256b6df 100644
--- a/packages/server/src/game/world.ts
+++ b/packages/server/src/game/world.ts
@@ -215,7 +215,7 @@ export class World implements GameContext, LifeHost {
     const bag: BagItemRow[] = p.bag.map((it) => ({ makeIndex: it.makeIndex, index: it.index, dura: it.dura, duraMax: it.duraMax }));
     return {
       map: p.envir.name, x: p.x, y: p.y, dir: p.dir, level: p.level, exp: p.exp, gold: p.gold,
-      hp: p.death ? 0 : p.hp, mp: p.mp, bag,
+      hp: p.death ? 0 : p.hp, mp: p.mp, incHealth: 0, incSpell: 0, bag, useItems: [],
     };
   }
 
PATCH
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/server && npm run typecheck`
Expected: `Test Files  17 passed (17)`, `Tests  90 passed (90)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/server/src/db packages/server/src/game/world.ts
git commit -m "server: items and meta tables, M2 bag migration, worn items, starter items at creation, MakeIndex blocks"
```

---

### Task 5: Worn items, RecalcAbilitys and GetFeature on the player, equipment messages at logon, item hit speed (`server`)

**Files:**
- Create: `packages/server/src/game/equipment.ts`
- Modify: `packages/server/src/config.ts`, `packages/server/src/game/player.ts`, `packages/server/src/game/creature.ts`,
  `packages/server/src/game/attack.ts`, `packages/server/src/game/actions.ts`, `packages/server/src/game/death.ts`,
  `packages/server/src/game/world.ts`, `packages/server/src/net/session.ts`
- Test: `packages/server/src/game/equipment.test.ts`, `packages/server/src/game/actions.test.ts`,
  `packages/server/src/game/world.test.ts`, `packages/server/src/net/session.test.ts`

`Player` gets 13 worn slots (`m_UseItems`), a StdItems lookup (last constructor argument, so the M2 tests that build a
`Player` without items keep working) and `recalcAbility()` = shared `recalcAbility` (decision 3: combat now uses these
values: DC, AC, accuracy, agility, luck and the holy-weapon `undeadBonus`). `feature()` ports `GetFeature`
(`Shape * 2 + gender` for dress and weapon). `ClientHitXY` uses `max(0, 520 - hitSpeed * 25)` (`ItemSpeed` 25,
`M2Share.pas:2170`). `SM_ABILITY` carries MC, SC and the wear/hand weights; `SM_SUBABILITY` the anti-magic (starts at 1),
poison and recovery values. The logon sends `SM_CHARSTATUSCHANGED` (Series = hit speed, for the client's `CanNextHit`)
and `SM_SENDUSEITEMS` after `SM_SUBABILITY`.

- [ ] **Step 1: Write the failing tests**

Write `packages/server/src/game/equipment.test.ts` (full content):

```ts
import { describe, expect, it } from 'vitest';
import { dressOf, hairOf, weaponOf } from '@mir2/shared/game/feature';
import { U_DRESS, U_RIGHTHAND, U_WEAPON } from '@mir2/shared/game/items';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeAbility, decodeUseItems } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_CHARSTATUSCHANGED, SM_FEATURECHANGED, SM_SENDUSEITEMS, SM_WEIGHTCHANGED } from '@mir2/shared/protocol/idents';
import { hiWord, makeLong } from '@mir2/shared/util/delphi';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, STD_CANDLE, STD_CLOTH_M, STD_POTION_HP, STD_SWORD } from '../testing/monsterDefs';
import type { Creature } from './creature';
import { abilityMessage, subAbilityMessage } from './death';
import { Envir } from './envir';
import { charStatusMessage, featureChangedMessage, useItemsMessage, weightChanged } from './equipment';
import { Player, type CharacterState } from './player';

const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
const item = (makeIndex: number, std: { index: number; duraMax: number }) => ({ makeIndex, index: std.index, dura: std.duraMax, duraMax: std.duraMax });

function player(ch: Partial<CharacterState> = {}): { p: Player; sent: GameMessage[] } {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(20, 20))));
  const sent: GameMessage[] = [];
  const p = new Player(3, { name: 'Ann', account: 'a', job: 0, sex: 0, hair: 4, level: 1, ...ch }, envir, 5, 5, 0, (m) => sent.push(m), 0,
    (i) => data.stdByIndex.get(i));
  return { p, sent };
}

describe('Player with worn items (RecalcAbilitys, GetFeature)', () => {
  it('a level-1 man with the wooden sword and cloth: DC 3-6, AC 2-2, MAC 0-1, hand 4, wear 5; feature dress 2, weapon 2', () => {
    const use = [item(1, STD_CLOTH_M), item(2, STD_SWORD)];
    const { p } = player({ useItems: use, bag: [item(3, STD_POTION_HP), item(4, STD_CANDLE)] });
    expect([p.dc, p.ac, p.mac]).toEqual([{ lo: 3, hi: 6 }, { lo: 2, hi: 2 }, { lo: 0, hi: 1 }]);
    expect([p.weight, p.wearWeight, p.handWeight, p.maxHandWeight, p.antiMagic]).toEqual([2, 5, 4, 12, 1]);
    const f = p.feature();
    expect([dressOf(f), weaponOf(f), hairOf(f)]).toEqual([2, 2, 4]);
  });

  it('a naked woman has dress 1 and weapon 1 (Shape 0 * 2 + gender)', () => {
    const { p } = player({ sex: 1 });
    expect([dressOf(p.feature()), weaponOf(p.feature())]).toEqual([1, 1]);
  });

  it('a candle in the right hand gives light 3 and hand weight', () => {
    const use = [null, null, item(5, STD_CANDLE)];
    const { p } = player({ useItems: use });
    expect([p.light, p.handWeight, p.useItems[U_RIGHTHAND]?.makeIndex]).toEqual([3, 1, 5]);
  });
});

describe('equipment messages', () => {
  it('SM_SENDUSEITEMS lists the worn items with their slots; SM_ABILITY carries the item stats and weights', () => {
    const { p } = player({ useItems: [item(1, STD_CLOTH_M), item(2, STD_SWORD)] });
    const m = useItemsMessage(p);
    expect(m.ident).toBe(SM_SENDUSEITEMS);
    expect(decodeUseItems(m.body).map((u) => [u.slot, u.item.name, u.item.dc])).toEqual([
      [U_DRESS, '布衣(男)', { lo: 0, hi: 0 }], [U_WEAPON, '木剑', { lo: 2, hi: 5 }],
    ]);
    const a = decodeAbility(abilityMessage(p).body);
    expect([a.dc, a.ac, a.wearWeight, a.handWeight]).toEqual([{ lo: 3, hi: 6 }, { lo: 2, hi: 2 }, 5, 4]);
    expect(subAbilityMessage(p).recog).toBe(1);
  });

  it('SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED (hit speed in Series) and SM_FEATURECHANGED', () => {
    const { p, sent } = player({ bag: [item(3, STD_POTION_HP)] });
    p.weight = 0;
    weightChanged(p);
    expect(sent.map((m) => [m.ident, m.recog, m.param, m.tag])).toEqual([[SM_WEIGHTCHANGED, 1, 0, 0]]);
    p.hitSpeed = -3;
    const cs = charStatusMessage(p);
    expect([cs.ident, cs.recog, cs.series]).toEqual([SM_CHARSTATUSCHANGED, 3, 0xfffd]);
    const fc = featureChangedMessage(p);
    expect([fc.ident, fc.recog, makeLong(fc.param, fc.tag) >>> 0, hiWord(p.feature())]).toEqual([SM_FEATURECHANGED, 3, p.feature(), fc.tag]);
  });
});
```

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/game/actions.test.ts b/packages/server/src/game/actions.test.ts
index 793fab500ab61efd91ac78639d2fbd7aa9d46649..7658d9e6be4991cdc35b5c8ee4a0c0dc2336b207 100644
--- a/packages/server/src/game/actions.test.ts
+++ b/packages/server/src/game/actions.test.ts
@@ -215,6 +215,16 @@ describe('clientHitXY (ObjBase.pas:8751-8884)', () => {
     expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 3000)).toEqual({ ok: false, delay: 0 });
   });
 
+  it('item hit speed shortens or stretches the interval by 25 ms a point (ObjBase.pas:8774)', () => {
+    const { ctx, p } = setup(scriptedRng([0, 0, 0, 0, 0, 0]));
+    p.hitSpeed = 2;
+    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1000).ok).toBe(true);
+    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1300)).toEqual({ ok: false, delay: 170 });
+    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 1470).ok).toBe(true);
+    p.hitSpeed = -3;
+    expect(clientHitXY(ctx, p, act(CM_HIT, 5, 5, 2), 2000)).toEqual({ ok: false, delay: 65 });
+  });
+
   it('dispatchAction answers GOOD for a hit and re-queues an early one', () => {
     const { ctx, sent, p } = setup(scriptedRng([0, 0, 0]));
     dispatchAction(ctx, p, act(CM_HIT, 5, 5, 2), 1000);
diff --git a/packages/server/src/game/world.test.ts b/packages/server/src/game/world.test.ts
index 91e4ddd6de93cd330d521febae07a1eb90ac9d7b..139d75c47de9ef1d8bb20b634ad82bc69c608f22 100644
--- a/packages/server/src/game/world.test.ts
+++ b/packages/server/src/game/world.test.ts
@@ -3,7 +3,7 @@ import { buildMapBytes } from '@mir2/shared/map/buildMap';
 import { parseMap, type MapCell } from '@mir2/shared/map/mapFile';
 import type { GameMessage } from '@mir2/shared/protocol/codec';
 import {
-  CM_WALK, SM_ABILITY, SM_ACTION_GOOD, SM_BAGITEMS, SM_DISAPPEAR, SM_LOGON, SM_NEWMAP, SM_SUBABILITY, SM_TURN, SM_USERNAME, SM_WALK,
+  CM_WALK, SM_ABILITY, SM_ACTION_GOOD, SM_BAGITEMS, SM_CHARSTATUSCHANGED, SM_SENDUSEITEMS, SM_DISAPPEAR, SM_LOGON, SM_NEWMAP, SM_SUBABILITY, SM_TURN, SM_USERNAME, SM_WALK,
 } from '@mir2/shared/protocol/idents';
 import { decodeString, decodeTurn } from '@mir2/shared/protocol/messages';
 import { createRng } from '@mir2/shared/util/rng';
@@ -32,7 +32,7 @@ describe('World.enter', () => {
     expect(p.x).toBeLessThanOrEqual(20);
     expect(p.y).toBeGreaterThanOrEqual(18);
     expect(p.y).toBeLessThanOrEqual(20);
-    expect(a.list.map((m) => m.ident)).toEqual([SM_NEWMAP, SM_LOGON, SM_USERNAME, SM_ABILITY, SM_SUBABILITY, SM_BAGITEMS]);
+    expect(a.list.map((m) => m.ident)).toEqual([SM_NEWMAP, SM_LOGON, SM_USERNAME, SM_ABILITY, SM_SUBABILITY, SM_CHARSTATUSCHANGED, SM_SENDUSEITEMS, SM_BAGITEMS]);
     expect(decodeString(a.list[0].body)).toBe('0');
     expect([a.list[1].recog, a.list[1].param, a.list[1].tag]).toEqual([p.id, p.x, p.y]);
     expect([a.list[2].param, decodeString(a.list[2].body)]).toEqual([255, 'Ann']);
diff --git a/packages/server/src/net/session.test.ts b/packages/server/src/net/session.test.ts
index 0454244c25a5e42a396f99f76ca5763f4056db38..fa32a0d5c0a29f78cc7204a3cca558aeef2f068a 100644
--- a/packages/server/src/net/session.test.ts
+++ b/packages/server/src/net/session.test.ts
@@ -137,7 +137,7 @@ describe('Session select and game stages', () => {
     const c = await loggedIn(env, 'walker');
     await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
     const start = await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
-    expect(idents(start)).toEqual([I.SM_STARTPLAY, I.SM_NEWMAP, I.SM_LOGON, I.SM_USERNAME, I.SM_ABILITY, I.SM_SUBABILITY, I.SM_BAGITEMS]);
+    expect(idents(start)).toEqual([I.SM_STARTPLAY, I.SM_NEWMAP, I.SM_LOGON, I.SM_USERNAME, I.SM_ABILITY, I.SM_SUBABILITY, I.SM_CHARSTATUSCHANGED, I.SM_SENDUSEITEMS, I.SM_BAGITEMS]);
     expect(c.s.stage).toBe('game');
     const logon = start[2];
     expect(await exchange(c, actionMessage(I.CM_WALK, logon.param, logon.tag + 1, 4))).toEqual([]);
PATCH
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/server/src/game/equipment.test.ts packages/server/src/game/world.test.ts`
Expected: FAIL (`Failed to resolve import "./equipment"`; the logon list lacks `SM_CHARSTATUSCHANGED`).

- [ ] **Step 3: Write the equipment messages**

Write `packages/server/src/game/equipment.ts` (full content):

```ts
// Worn items on the server: the messages about them (SM_SENDUSEITEMS, SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED,
// SM_FEATURECHANGED). Take-on and take-off (TPlayObject.ClientTakeOnItems / ClientTakeOffItems) come in Task 6.
import { encodeUseItems, type UseItem } from '@mir2/shared/protocol/bodies';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_CHARSTATUSCHANGED, SM_FEATURECHANGED, SM_SENDUSEITEMS, SM_WEIGHTCHANGED,
} from '@mir2/shared/protocol/idents';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import { toClientItem } from './drops';
import type { Player } from './player';

/** SM_SENDUSEITEMS (ObjBase.pas:16915-16965): every worn item with its slot. */
export function useItemsMessage(p: Player): GameMessage {
  const list: UseItem[] = [];
  p.useItems.forEach((u, slot) => {
    const std = u ? p.stdItem(u.index) : undefined;
    if (u && std) list.push({ slot, item: toClientItem(std, u) });
  });
  return makeMessage(SM_SENDUSEITEMS, {}, encodeUseItems(list));
}

/** RM_WEIGHTCHANGED -> SM_WEIGHTCHANGED (ObjBase.pas:5765-5773): Recog bag weight, Param wear weight, Tag hand weight. */
export function weightChangedMessage(p: Player): GameMessage {
  return makeMessage(SM_WEIGHTCHANGED, { recog: p.weight, param: p.wearWeight, tag: p.handWeight });
}

/** TBaseObject.WeightChanged (ObjBase.pas:21521-21525): recompute the bag weight and tell the client. */
export function weightChanged(p: Player): void {
  p.weight = p.bagWeight();
  p.send(weightChangedMessage(p));
}

/**
 * RM_CHARSTATUSCHANGED -> SM_CHARSTATUSCHANGED to the player itself (RecalcAbilitys SendUpdateMsg, ObjBase.pas:3496-3499;
 * 5966-5973): Recog id, Param/Tag lo/hi of the status (0: no poison yet), Series = m_nHitSpeed (the client uses it in
 * CanNextHit, ClMain.pas:3986-3991). A negative hit speed travels as its 16-bit two's complement.
 */
export function charStatusMessage(p: Player): GameMessage {
  return makeMessage(SM_CHARSTATUSCHANGED, { recog: p.id, param: 0, tag: 0, series: p.hitSpeed & 0xffff });
}

/**
 * RM_FEATURECHANGED -> SM_FEATURECHANGED (ObjBase.pas:20134-20137, 5775-5782): Recog id, Param/Tag lo/hi of the feature,
 * Series = FeatureEx (0: no horse, no dress effect).
 */
export function featureChangedMessage(p: Player): GameMessage {
  const f = p.feature();
  return makeMessage(SM_FEATURECHANGED, { recog: p.id, param: loWord(f), tag: hiWord(f), series: 0 });
}
```

- [ ] **Step 4: Change the player, combat, messages and logon**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/config.ts b/packages/server/src/config.ts
index 9127a2f2c805225ae250dbda3f64a97bb7c9c264..bcabbbfa84e7a2ac23051a8c1b5792c94e5ccdf2 100644
--- a/packages/server/src/config.ts
+++ b/packages/server/src/config.ts
@@ -28,6 +28,8 @@ export const DROP_OVER_SPEED_MS = 10;
 
 /** GeeM2 !setup.txt:996 HitIntervalTime (Delphi default 900, M2Share.pas:2117). Without items m_nHitSpeed = 0. */
 export const HIT_INTERVAL_MS = 520;
+/** M2Share.pas:2170 ClientConf.btItemSpeed (ItemSpeedTime; GeeM2 has no key): ms per point of item hit speed. */
+export const ITEM_SPEED = 25;
 /** GeeM2 !setup.txt:983 MaxHitMsgCount. */
 export const MAX_HIT_MSG_COUNT = 1;
 /** GeeM2 !setup.txt:1007-1010 ActionIntervalTime, WalkHitIntervalTime, RunHitIntervalTime: all 200 ms. */
diff --git a/packages/server/src/game/actions.ts b/packages/server/src/game/actions.ts
index 6529bb0338df38b3c02edfd1b5271b2a7c0845c4..193e2b74dc03d8d222d36795020e11fe3693e964 100644
--- a/packages/server/src/game/actions.ts
+++ b/packages/server/src/game/actions.ts
@@ -8,7 +8,7 @@ import {
 } from '@mir2/shared/protocol/idents';
 import { actorHeader, encodeCharDesc, encodeTurn } from '@mir2/shared/protocol/messages';
 import {
-  ACTION_INTERVAL_MS, DROP_OVER_SPEED_MS, HIT_INTERVAL_MS, MAX_HIT_MSG_COUNT, MAX_RUN_MSG_COUNT, MAX_TURN_MSG_COUNT,
+  ACTION_INTERVAL_MS, DROP_OVER_SPEED_MS, HIT_INTERVAL_MS, ITEM_SPEED, MAX_HIT_MSG_COUNT, MAX_RUN_MSG_COUNT, MAX_TURN_MSG_COUNT,
   MAX_WALK_MSG_COUNT, RUN_INTERVAL_MS, STRUCK_TIME_MS, TURN_INTERVAL_MS, WALK_INTERVAL_MS,
 } from '../config';
 import { attackDir } from './attack';
@@ -141,8 +141,8 @@ export function clientChangeDir(ctx: GameContext, p: Player, a: QueuedAction, no
 }
 
 /**
- * ObjBase.pas:8751-8884 TPlayObject.ClientHitXY. Interval: HitIntervalTime - hitSpeed * itemSpeed (= 520 ms without
- * items). Too early: AttackCount + 1; a delay > DropOverSpeed resets the count, or after 4 early hits resets the tick
+ * ObjBase.pas:8751-8884 TPlayObject.ClientHitXY. Interval: max(0, HitIntervalTime - hitSpeed * ItemSpeed) (= 520 ms
+ * without items; 8774). Too early: AttackCount + 1; a delay > DropOverSpeed resets the count, or after 4 early hits resets the tick
  * and waits DropOverSpeed. Only on the own cell; CM_HIT/HEAVYHIT/BIGHIT = hit modes 0/1/2. Afterwards
  * m_nHealthTick -= 30 and m_nSpellTick -= 100 (not below 0).
  */
@@ -152,9 +152,10 @@ export function clientHitXY(ctx: ActionContext, p: Player, a: QueuedAction, now:
     const wait = checkActionStatus(p, a.ident, now);
     if (wait > 0) return { ok: false, delay: wait };
     const elapsed = now - p.attackTick;
-    if (elapsed < HIT_INTERVAL_MS) {
+    const interval = Math.max(0, HIT_INTERVAL_MS - p.hitSpeed * ITEM_SPEED);
+    if (elapsed < interval) {
       p.attackCount++;
-      let delay = HIT_INTERVAL_MS - elapsed;
+      let delay = interval - elapsed;
       if (delay > DROP_OVER_SPEED_MS) {
         if (p.attackCount >= 4) {
           p.attackTick = now;
diff --git a/packages/server/src/game/attack.ts b/packages/server/src/game/attack.ts
index 792d3fe1c7dacc63b94b9d8233196842c66c849f..78ba2b1e770b39306ae3a58f5a9a1d6ba929f995 100644
--- a/packages/server/src/game/attack.ts
+++ b/packages/server/src/game/attack.ts
@@ -1,5 +1,6 @@
 // Melee attack for players and monsters: TBaseObject.AttackDir (ObjBase.pas:18697-18866) and _Attack (21967-22405).
-// Durability wear (weapon Random(5)+2, armour Random(10)+5) is not rolled: no equipment until M3.
+// Durability wear (DoDamageWeapon Random(5)+2, StruckDamage Random(10)+5, ObjBase.pas:18966-19012, 22461-22562) is not
+// rolled yet: it comes with the repair NPCs (M5); without repair it would only destroy the starter items.
 import { attackDir as neighbourDir, attackPower, frontPosition, hitLands, playerPower, struckDamage } from '@mir2/shared/game/combat';
 import { makeMessage } from '@mir2/shared/protocol/codec';
 import { SM_BIGHIT, SM_HEAVYHIT, SM_HIT, SM_STRUCK } from '@mir2/shared/protocol/idents';
@@ -36,7 +37,7 @@ function hit(ctx: GameContext, attacker: Creature, target: Creature | null, now:
   } else {
     power = 0;
   }
-  if (power > 0) power = struckDamage(ctx.rng, target.ac, power, target.undead, 0);
+  if (power > 0) power = struckDamage(ctx.rng, target.ac, power, target.undead, attacker.undeadBonus);
   let ok = false;
   if (power > 0) {
     target.damageHealth(power);
diff --git a/packages/server/src/game/creature.ts b/packages/server/src/game/creature.ts
index 15c9b0134bfe1ac0dc71b101a44c73c7354d3ec4..3a2f9e1bb02276041d379ec878a4fef592f7d3a1 100644
--- a/packages/server/src/game/creature.ts
+++ b/packages/server/src/game/creature.ts
@@ -21,6 +21,8 @@ export abstract class Creature {
   hitPoint = 5;
   speedPoint = 15;
   luck = 0;
+  /** m_AddAbil.btUndead: extra damage on undead targets (holy weapon, GetHitStruckDamage ObjBase.pas:22414-22439). */
+  undeadBonus = 0;
   /** m_LastHiter (30 s), m_ExpHitter (first hitter, 6 s window), m_TargetCret (ObjBase.pas:3886-3920, 21205-21217). */
   lastHiter: Creature | null = null;
   lastHiterTick = 0;
diff --git a/packages/server/src/game/death.ts b/packages/server/src/game/death.ts
index 728b4de6a4ebd60174dd35c9c9be4fd8f3ce5799..c187f1e158a9a44334a87cc000814b3fed70d710 100644
--- a/packages/server/src/game/death.ts
+++ b/packages/server/src/game/death.ts
@@ -1,6 +1,6 @@
 // Death, exp and levels: TBaseObject.Die (ObjBase.pas:20765-21071), CalcGetExp (2250-2261), TPlayObject.WinExp/GetExp
 // (1828-1872), HasLevelUp (1943-1980) and the client messages SM_WINEXP / SM_LEVELUP / SM_ABILITY / SM_SUBABILITY.
-import { calcGetExp, levelAbility, levelExp, MAX_UP_LEVEL } from '@mir2/shared/game/levels';
+import { calcGetExp, levelExp, MAX_UP_LEVEL } from '@mir2/shared/game/levels';
 import { encodeAbility } from '@mir2/shared/protocol/bodies';
 import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
 import { SM_ABILITY, SM_LEVELUP, SM_NOWDEATH, SM_SUBABILITY, SM_WINEXP } from '@mir2/shared/protocol/idents';
@@ -20,20 +20,25 @@ export const PLAYER_RESPAWN_MS = 3000;
 /** GeeM2 Exps.ini KillMonExpMultiple and m_nKillMonExpRate (100 %) (ObjBase.pas:1828-1842). */
 export const KILL_MON_EXP_MULTIPLE = 1;
 
-/** SM_ABILITY (ObjBase.pas:5687-5700): Recog gold, Param MakeWord(job, 99), body TAbility. */
+/** SM_ABILITY (ObjBase.pas:5687-5700): Recog gold, Param MakeWord(job, 99), body TAbility (m_WAbil). */
 export function abilityMessage(p: Player): GameMessage {
-  const a = levelAbility(p.job, p.level);
   const body = encodeAbility({
-    level: p.level, ac: p.ac, mac: p.mac, dc: p.dc, mc: a.mc, sc: a.sc, hp: p.hp, mp: p.mp, maxHp: p.maxHp, maxMp: p.maxMp,
-    exp: p.exp, maxExp: p.maxExp, weight: p.weight, maxWeight: p.maxWeight, wearWeight: 0, maxWearWeight: p.maxWearWeight,
-    handWeight: 0, maxHandWeight: p.maxHandWeight,
+    level: p.level, ac: p.ac, mac: p.mac, dc: p.dc, mc: p.mc, sc: p.sc, hp: p.hp, mp: p.mp, maxHp: p.maxHp, maxMp: p.maxMp,
+    exp: p.exp, maxExp: p.maxExp, weight: p.weight, maxWeight: p.maxWeight, wearWeight: p.wearWeight,
+    maxWearWeight: p.maxWearWeight, handWeight: p.handWeight, maxHandWeight: p.maxHandWeight,
   });
   return makeMessage(SM_ABILITY, { recog: p.gold, param: makeWord(p.job, 99) }, body);
 }
 
-/** SM_SUBABILITY (ObjBase.pas:5702-5712): Param MakeWord(accuracy, agility); the other values are 0 without items. */
+/**
+ * SM_SUBABILITY (ObjBase.pas:6147-6155): Recog MakeLong(MakeWord(antiMagic, 0), 0), Param MakeWord(accuracy, agility),
+ * Tag MakeWord(antiPoison, poisonRecover), Series MakeWord(healthRecover, spellRecover).
+ */
 export function subAbilityMessage(p: Player): GameMessage {
-  return makeMessage(SM_SUBABILITY, { recog: 0, param: makeWord(p.hitPoint, p.speedPoint), tag: 0, series: 0 });
+  return makeMessage(SM_SUBABILITY, {
+    recog: makeWord(p.antiMagic, 0), param: makeWord(p.hitPoint, p.speedPoint), tag: makeWord(p.antiPoison, p.poisonRecover),
+    series: makeWord(p.healthRecover, p.spellRecover),
+  });
 }
 
 /**
diff --git a/packages/server/src/game/player.ts b/packages/server/src/game/player.ts
index c006414899c19485ee6d76e5bd3d6a2db7e48ad6..f4da928624d736387956d5e8cffe47834b187d1f 100644
--- a/packages/server/src/game/player.ts
+++ b/packages/server/src/game/player.ts
@@ -1,6 +1,10 @@
-// Server-side human (TPlayObject subset): position, move/hit timers, inbound queue, visible lists, stats and bag.
-import { levelAbility, hitSpeedPoints } from '@mir2/shared/game/levels';
-import { nakedHumanFeature } from '@mir2/shared/game/feature';
+// Server-side human (TPlayObject subset): position, move/hit timers, inbound queue, visible lists, stats, bag and
+// worn items.
+import type { Range } from '@mir2/shared/game/combat';
+import { makeHumanFeature } from '@mir2/shared/game/feature';
+import {
+  recalcAbility, U_DRESS, U_WEAPON, USE_ITEM_SLOTS, type StdItem, type WornItem,
+} from '@mir2/shared/game/items';
 import type { UserItem } from '@mir2/shared/game/spawns';
 import type { GameMessage } from '@mir2/shared/protocol/codec';
 import { MAX_QUEUED_ACTIONS } from '../config';
@@ -23,8 +27,13 @@ export interface CharacterState {
   hp?: number;
   mp?: number;
   bag?: UserItem[];
+  /** m_UseItems: index = slot (U_DRESS ..), null = empty. Absent = nothing worn. */
+  useItems?: readonly (UserItem | null)[];
 }
 
+/** Finds a StdItems row by StdItems.Idx (GameData.stdByIndex). */
+export type StdLookup = (index: number) => StdItem | undefined;
+
 /** A CM_* action waiting in the object queue (ObjBase.pas:19331-19590 SendMsg/SendDelayMsg/GetMessage). */
 export interface QueuedAction {
   ident: number;
@@ -63,11 +72,25 @@ export class Player extends Creature {
   maxExp = 0;
   gold: number;
   readonly bag: UserItem[];
-  /** m_WAbil.Weight: the sum of the bag item weights (set by the world, which knows StdItems). */
+  /** m_UseItems (THumItems, 13 slots; 1.76 uses 0-9). */
+  readonly useItems: (UserItem | null)[];
+  mc: Range = { lo: 0, hi: 0 };
+  sc: Range = { lo: 0, hi: 0 };
+  /** m_WAbil.Weight: the sum of the bag item weights (RecalcBagWeight). */
   weight = 0;
   maxWeight = 0;
+  wearWeight = 0;
   maxWearWeight = 0;
+  handWeight = 0;
   maxHandWeight = 0;
+  /** RecalcAbilitys results (ObjBase.pas:3394-3416). */
+  hitSpeed = 0;
+  antiMagic = 1;
+  antiPoison = 0;
+  poisonRecover = 0;
+  healthRecover = 0;
+  spellRecover = 0;
+  light = 0;
   /** M2 temporary death rule: the game time of the respawn (0 = none pending). */
   respawnAt = 0;
 
@@ -80,12 +103,18 @@ export class Player extends Creature {
     dir: number,
     private readonly sendFn: (m: GameMessage) => void,
     now = 0,
+    /** StdItems lookup for worn items and the bag weight (tests without items may leave it out). */
+    readonly stdItem: StdLookup = () => undefined,
   ) {
     super(id, envir, x, y, dir, now);
     this.level = character.level;
     this.exp = character.exp ?? 0;
     this.gold = character.gold ?? 0;
     this.bag = [...(character.bag ?? [])];
+    this.useItems = new Array<UserItem | null>(USE_ITEM_SLOTS).fill(null);
+    (character.useItems ?? []).forEach((u, i) => {
+      if (i < USE_ITEM_SLOTS) this.useItems[i] = u;
+    });
     this.recalcAbility();
     const hp = character.hp ?? -1;
     const mp = character.mp ?? -1;
@@ -109,25 +138,64 @@ export class Player extends Creature {
     return this.character.job;
   }
 
-  /** ObjBase.pas:19992-20012 GetFeature (no items until M3). */
+  get sex(): number {
+    return this.character.sex;
+  }
+
+  /**
+   * ObjBase.pas:19992-20023 GetFeature: dress = dress Shape * 2 + gender, weapon = weapon Shape * 2 + gender (durability
+   * is not checked), hair = the style (mir2-web hair encoding, shared/game/feature.ts).
+   */
   feature(): number {
-    return nakedHumanFeature(this.character.sex, this.character.hair);
+    const shape = (slot: number): number => {
+      const u = this.useItems[slot];
+      return u ? (this.stdItem(u.index)?.shape ?? 0) : 0;
+    };
+    return makeHumanFeature(0, shape(U_DRESS) * 2 + this.sex, shape(U_WEAPON) * 2 + this.sex, this.character.hair);
   }
 
-  /** RecalcLevelAbilitys + RecalcAbilitys without items (ObjBase.pas:1874-1936, 3385-3420). HP/MP are clamped. */
+  /** The worn items with their StdItems rows (null = empty or unknown index). */
+  worn(): (WornItem | null)[] {
+    return this.useItems.map((u) => {
+      const std = u ? this.stdItem(u.index) : undefined;
+      return u && std ? { std, dura: u.dura } : null;
+    });
+  }
+
+  /** RecalcBagWeight (ObjBase.pas:18533-18549). */
+  bagWeight(): number {
+    let w = 0;
+    for (const it of this.bag) w += this.stdItem(it.index)?.weight ?? 0;
+    return w;
+  }
+
+  /** RecalcLevelAbilitys + RecalcAbilitys (ObjBase.pas:1874-1936, 2818-3530, shared/game/items.ts). HP/MP are clamped. */
   recalcAbility(): void {
-    const a = levelAbility(this.job, this.level);
+    const a = recalcAbility(this.job, this.level, this.worn(), this.bagWeight());
     this.maxHp = a.maxHp;
     this.maxMp = a.maxMp;
-    this.dc = a.dc;
     this.ac = a.ac;
     this.mac = a.mac;
+    this.dc = a.dc;
+    this.mc = a.mc;
+    this.sc = a.sc;
+    this.weight = a.weight;
     this.maxWeight = a.maxWeight;
+    this.wearWeight = a.wearWeight;
     this.maxWearWeight = a.maxWearWeight;
+    this.handWeight = a.handWeight;
     this.maxHandWeight = a.maxHandWeight;
-    const hs = hitSpeedPoints(this.job);
-    this.hitPoint = hs.hit;
-    this.speedPoint = hs.speed;
+    this.hitPoint = a.hitPoint;
+    this.speedPoint = a.speedPoint;
+    this.luck = a.luck;
+    this.hitSpeed = a.hitSpeed;
+    this.antiMagic = a.antiMagic;
+    this.antiPoison = a.antiPoison;
+    this.poisonRecover = a.poisonRecover;
+    this.healthRecover = a.healthRecover;
+    this.spellRecover = a.spellRecover;
+    this.undeadBonus = a.undeadBonus;
+    this.light = a.light;
     this.hp = Math.min(this.hp, this.maxHp);
     this.mp = Math.min(this.mp, this.maxMp);
   }
diff --git a/packages/server/src/game/world.ts b/packages/server/src/game/world.ts
index d2d8350ae73f7eee50c1aedaa55f33dd9256b6df..9a9e10d2001167abcb6669b88afb93671d686ebb 100644
--- a/packages/server/src/game/world.ts
+++ b/packages/server/src/game/world.ts
@@ -21,9 +21,10 @@ import type { GameContext } from './context';
 import type { Creature } from './creature';
 import { abilityMessage, deathMessage, die, subAbilityMessage } from './death';
 import {
-  bagWeight, CLEAR_FLOOR_ITEM_MS, FLOOR_ITEM_OWNER_MS, itemHideMessage, itemShowMessage, scatterLoot, toClientItem,
+  CLEAR_FLOOR_ITEM_MS, FLOOR_ITEM_OWNER_MS, itemHideMessage, itemShowMessage, scatterLoot, toClientItem,
 } from './drops';
 import { Envir } from './envir';
+import { charStatusMessage, useItemsMessage } from './equipment';
 import { baseRun, healthSpellChanged, type LifeHost } from './life';
 import type { MapItem } from './mapItem';
 import { Monster, processMonster } from './monster';
@@ -173,9 +174,8 @@ export class World implements GameContext, LifeHost {
       x = home.x;
       y = home.y;
     }
-    const p = new Player(this.newId(), character, env, x, y, saved.dir & 7, send, now);
+    const p = new Player(this.newId(), character, env, x, y, saved.dir & 7, send, now, (i) => this.data.stdByIndex.get(i));
     p.maxExp = levelExp(this.data.exp, p.level);
-    p.weight = bagWeight(this.data, p.bag);
     env.add(p);
     this.players.add(p);
     this.nextSaveAt.set(p, now + SAVE_INTERVAL_MS);
@@ -184,8 +184,9 @@ export class World implements GameContext, LifeHost {
   }
 
   /**
-   * RM_LOGON (ObjBase.pas:5616-5627): SM_NEWMAP, SM_LOGON, SM_USERNAME (2638-2652); M2 adds SM_ABILITY,
-   * SM_SUBABILITY and SM_BAGITEMS (Delphi sends the bag on CM_QUERYBAGITEMS). Then SendRefMsg(RM_TURN) without name.
+   * RM_LOGON (ObjBase.pas:5616-5627): SM_NEWMAP, SM_LOGON, SM_USERNAME (2638-2652); then the UserLogon messages
+   * (16584-16591) SM_ABILITY, SM_SUBABILITY, SM_CHARSTATUSCHANGED (RecalcAbilitys), SM_SENDUSEITEMS, and SM_BAGITEMS
+   * (Delphi sends the bag on CM_QUERYBAGITEMS). Then SendRefMsg(RM_TURN) without name.
    */
   private sendLogon(p: Player): void {
     p.send(makeMessage(SM_NEWMAP, { recog: p.id, param: p.x, tag: p.y, series: 0 }, encodeString(p.envir.name)));
@@ -193,6 +194,8 @@ export class World implements GameContext, LifeHost {
     p.send(makeMessage(SM_USERNAME, { recog: p.id, param: DEFAULT_NAME_COLOR }, encodeString(p.name)));
     p.send(abilityMessage(p));
     p.send(subAbilityMessage(p));
+    p.send(charStatusMessage(p));
+    p.send(useItemsMessage(p));
     const items = p.bag.flatMap((it) => {
       const std = this.data.stdByIndex.get(it.index);
       return std ? [toClientItem(std, it)] : [];
@@ -212,10 +215,12 @@ export class World implements GameContext, LifeHost {
 
   /** What the database keeps of a player (logout, periodic save, level-up). */
   snapshot(p: Player): CharacterSave {
-    const bag: BagItemRow[] = p.bag.map((it) => ({ makeIndex: it.makeIndex, index: it.index, dura: it.dura, duraMax: it.duraMax }));
+    const row = (it: BagItemRow): BagItemRow => ({ makeIndex: it.makeIndex, index: it.index, dura: it.dura, duraMax: it.duraMax });
+    const bag = p.bag.map(row);
+    const useItems = p.useItems.map((u) => (u ? row(u) : null));
     return {
       map: p.envir.name, x: p.x, y: p.y, dir: p.dir, level: p.level, exp: p.exp, gold: p.gold,
-      hp: p.death ? 0 : p.hp, mp: p.mp, incHealth: 0, incSpell: 0, bag, useItems: [],
+      hp: p.death ? 0 : p.hp, mp: p.mp, incHealth: 0, incSpell: 0, bag, useItems,
     };
   }
 
diff --git a/packages/server/src/net/session.ts b/packages/server/src/net/session.ts
index 7730b06d3a14f95e01e4c31eea60808e72219212..215d4f7034a6096ccc6ca1d48f3d150f36458aef 100644
--- a/packages/server/src/net/session.ts
+++ b/packages/server/src/net/session.ts
@@ -255,7 +255,7 @@ export class Session {
     this.player = this.d.world.enter(
       {
         name: ch.name, account: ch.account, job: ch.job, sex: ch.sex, hair: ch.hair, level: ch.level, exp: ch.exp,
-        gold: ch.gold, hp: ch.hp, mp: ch.mp, bag: this.d.db.listBag(ch.name),
+        gold: ch.gold, hp: ch.hp, mp: ch.mp, bag: this.d.db.listBag(ch.name), useItems: this.d.db.listUseItems(ch.name),
       },
       { map: ch.map, x: ch.x, y: ch.y, dir: ch.dir },
       (msg) => this.queue(msg),
PATCH
```

- [ ] **Step 5: Run the tests**

Run: `npx vitest run packages/server && npm run typecheck`
Expected: `Test Files  18 passed (18)`, `Tests  96 passed (96)`; `tsc` prints nothing.

- [ ] **Step 6: Commit**

```bash
git add packages/server/src
git commit -m "server: worn items, RecalcAbilitys and GetFeature on the player, equipment messages at logon, item hit speed"
```

---

### Task 6: Take items on and off with SM_FEATURECHANGED (`server`)

**Files:**
- Modify: `packages/server/src/game/equipment.ts`, `packages/server/src/game/player.ts`
- Test: `packages/server/src/game/equipment.test.ts`

Ports `ClientTakeOnItems` (`ObjBase.pas:17072-17219`) and `ClientTakeOffItems` (`17221-17298`) with every Delphi
check: the bag item must match MakeIndex and name; `CheckUserItems`; `CheckTakeOnItems` (gender, hand/wear weight,
Need) with its red text; the old-item lock (`Reserved` bits 2/4, the unlock potion flag `m_boUserUnLockDurg`); bag full
on take-off. Fail codes as in Delphi (`SM_TAKEON_FAIL` 0/-1/-4, `SM_TAKEOFF_FAIL` 0/-1/-2/-3/-4). Message order follows
the Delphi split between direct sends and queued `RM_*`: `SM_ADDITEM`, `SM_TAKEON_OK`/`SM_TAKEOFF_OK` (Recog =
feature), then `SM_WEIGHTCHANGED` (when the bag changed), `SM_CHARSTATUSCHANGED`, `SM_ABILITY`, `SM_SUBABILITY` and
`SM_FEATURECHANGED` to everyone in view, the wearer too (decision 2).

- [ ] **Step 1: Add the tests**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/game/equipment.test.ts b/packages/server/src/game/equipment.test.ts
index 5dc8ee51474774abda919b9e0f567d2df2027e76..23d5cb0554d87008270a5b0a4aaf9675fc502a72 100644
--- a/packages/server/src/game/equipment.test.ts
+++ b/packages/server/src/game/equipment.test.ts
@@ -6,15 +6,25 @@ import { buildMapBytes } from '@mir2/shared/map/buildMap';
 import { parseMap } from '@mir2/shared/map/mapFile';
 import { decodeAbility, decodeUseItems } from '@mir2/shared/protocol/bodies';
 import type { GameMessage } from '@mir2/shared/protocol/codec';
-import { SM_CHARSTATUSCHANGED, SM_FEATURECHANGED, SM_SENDUSEITEMS, SM_WEIGHTCHANGED } from '@mir2/shared/protocol/idents';
+import {
+  SM_ABILITY, SM_ADDITEM, SM_CHARSTATUSCHANGED, SM_FEATURECHANGED, SM_SENDUSEITEMS, SM_SUBABILITY, SM_SYSMESSAGE,
+  SM_TAKEOFF_FAIL, SM_TAKEOFF_OK, SM_TAKEON_FAIL, SM_TAKEON_OK, SM_WEIGHTCHANGED,
+} from '@mir2/shared/protocol/idents';
+import { decodeClientItem } from '@mir2/shared/protocol/bodies';
+import { decodeString } from '@mir2/shared/protocol/messages';
+import { createRng } from '@mir2/shared/util/rng';
+import { MSG_LEVEL, MSG_NOT_FOR_MEN, U_HELMET } from '@mir2/shared/game/items';
 import { hiWord, makeLong } from '@mir2/shared/util/delphi';
 import { makeGameData } from '../data/gameData';
-import { TEST_EXP } from '../testing/fakeContext';
-import { ALL_TEST_ITEMS, STD_CANDLE, STD_CLOTH_M, STD_POTION_HP, STD_SWORD } from '../testing/monsterDefs';
+import { fakeContext, TEST_EXP } from '../testing/fakeContext';
+import { ALL_TEST_ITEMS, STD_BRONZE_SWORD, STD_CANDLE, STD_CLOTH_F, STD_CLOTH_M, STD_POTION_HP, STD_SWORD, stdRow } from '../testing/monsterDefs';
 import type { Creature } from './creature';
 import { abilityMessage, subAbilityMessage } from './death';
 import { Envir } from './envir';
-import { charStatusMessage, featureChangedMessage, useItemsMessage, weightChanged } from './equipment';
+import {
+  charStatusMessage, clientTakeOffItems, clientTakeOnItems, featureChangedMessage, MSG_CANNOT_TAKE_OFF, useItemsMessage,
+  weightChanged,
+} from './equipment';
 import { Player, type CharacterState } from './player';
 
 const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
@@ -75,3 +85,91 @@ describe('equipment messages', () => {
     expect([fc.ident, fc.recog, makeLong(fc.param, fc.tag) >>> 0, hiWord(p.feature())]).toEqual([SM_FEATURECHANGED, 3, p.feature(), fc.tag]);
   });
 });
+
+describe('clientTakeOnItems (ObjBase.pas:17072-17219)', () => {
+  it('wears the sword from the bag: SM_TAKEON_OK with the feature, new stats, SM_FEATURECHANGED to everyone in view', () => {
+    const ctx = fakeContext(createRng(1), data);
+    const { p, sent } = player({ bag: [item(1, STD_POTION_HP), item(2, STD_SWORD)] });
+    clientTakeOnItems(ctx, p, U_WEAPON, 2, '木剑');
+    expect(p.useItems[U_WEAPON]?.makeIndex).toBe(2);
+    expect(p.bag.map((u) => u.makeIndex)).toEqual([1]);
+    expect(sent.map((m) => m.ident)).toEqual([SM_TAKEON_OK, SM_CHARSTATUSCHANGED, SM_ABILITY, SM_SUBABILITY]);
+    expect(sent[0].recog >>> 0).toBe(p.feature());
+    expect(weaponOf(p.feature())).toBe(2);
+    expect(decodeAbility(sent[2].body).dc).toEqual({ lo: 3, hi: 6 });
+    expect(ctx.refs.map((r) => [r.m.ident, r.from, r.includeSelf])).toEqual([[SM_FEATURECHANGED, p, true]]);
+  });
+
+  it('swaps: the old item goes back to the bag with SM_ADDITEM (sent before SM_TAKEON_OK) and SM_WEIGHTCHANGED', () => {
+    const ctx = fakeContext(createRng(1), data);
+    const { p, sent } = player({ level: 5, bag: [item(3, STD_BRONZE_SWORD)], useItems: [null, item(2, STD_SWORD)] });
+    clientTakeOnItems(ctx, p, U_WEAPON, 3, '青铜剑');
+    expect([p.useItems[U_WEAPON]?.makeIndex, p.bag.map((u) => u.makeIndex)]).toEqual([3, [2]]);
+    expect(sent.map((m) => m.ident)).toEqual([SM_ADDITEM, SM_TAKEON_OK, SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED, SM_ABILITY, SM_SUBABILITY]);
+    expect(decodeClientItem(sent[0].body).name).toBe('木剑');
+    expect(sent[2].recog).toBe(4);
+  });
+
+  it('fails with 0 for an unknown item or name, -1 for a wrong slot and for a requirement (with its text)', () => {
+    const ctx = fakeContext(createRng(1), data);
+    const { p, sent } = player({ bag: [item(2, STD_SWORD), item(3, STD_BRONZE_SWORD), item(4, STD_CLOTH_F)] });
+    clientTakeOnItems(ctx, p, U_WEAPON, 99, '木剑');
+    clientTakeOnItems(ctx, p, U_WEAPON, 2, '长剑');
+    clientTakeOnItems(ctx, p, U_DRESS, 2, '木剑');
+    clientTakeOnItems(ctx, p, U_WEAPON, 3, '青铜剑');
+    clientTakeOnItems(ctx, p, U_DRESS, 4, '布衣(女)');
+    expect(sent.map((m) => [m.ident, m.recog])).toEqual([
+      [SM_TAKEON_FAIL, 0], [SM_TAKEON_FAIL, 0], [SM_TAKEON_FAIL, -1], [SM_SYSMESSAGE, 3], [SM_TAKEON_FAIL, -1],
+      [SM_SYSMESSAGE, 3], [SM_TAKEON_FAIL, -1],
+    ]);
+    expect([decodeString(sent[3].body), decodeString(sent[5].body)]).toEqual([MSG_LEVEL, MSG_NOT_FOR_MEN]);
+    expect(p.bag).toHaveLength(3);
+    expect(ctx.refs).toEqual([]);
+  });
+
+  it('refuses -4 when the worn item is locked (Reserved bit 4)', () => {
+    const ctx = fakeContext(createRng(1), data);
+    const cursed = stdRow({ index: 901, name: '诅咒头盔', stdMode: 15, reserved: 4 });
+    const helmet2 = stdRow({ index: 902, name: '头盔2', stdMode: 15 });
+    const all = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS, cursed, helmet2], exp: TEST_EXP });
+    const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(20, 20))));
+    const sent: GameMessage[] = [];
+    const ch: CharacterState = {
+      name: 'Lok', account: 'a', job: 0, sex: 0, hair: 3, level: 1, useItems: [null, null, null, null, item(7, cursed)],
+      bag: [item(8, helmet2)],
+    };
+    const p = new Player(4, ch, envir, 5, 5, 0, (m) => sent.push(m), 0, (i) => all.stdByIndex.get(i));
+    clientTakeOnItems(ctx, p, U_HELMET, 8, '头盔2');
+    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_SYSMESSAGE, 4], [SM_TAKEON_FAIL, -4]]);
+    expect(decodeString(sent[0].body)).toBe(MSG_CANNOT_TAKE_OFF);
+    expect(p.useItems[U_HELMET]?.makeIndex).toBe(7);
+  });
+});
+
+describe('clientTakeOffItems (ObjBase.pas:17221-17298)', () => {
+  it('puts the worn item into the bag: SM_ADDITEM, SM_TAKEOFF_OK, weight, stats, SM_FEATURECHANGED', () => {
+    const ctx = fakeContext(createRng(1), data);
+    const { p, sent } = player({ useItems: [item(1, STD_CLOTH_M), item(2, STD_SWORD)] });
+    clientTakeOffItems(ctx, p, U_DRESS, 1, '布衣(男)');
+    expect([p.useItems[U_DRESS], p.bag.map((u) => u.makeIndex), dressOf(p.feature())]).toEqual([null, [1], 0]);
+    expect(sent.map((m) => m.ident)).toEqual([SM_ADDITEM, SM_TAKEOFF_OK, SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED, SM_ABILITY, SM_SUBABILITY]);
+    expect(sent[1].recog >>> 0).toBe(p.feature());
+    expect(decodeAbility(sent[4].body).ac).toEqual({ lo: 0, hi: 0 });
+    expect(ctx.refs.map((r) => r.m.ident)).toEqual([SM_FEATURECHANGED]);
+  });
+
+  it('fails -1 for slot 13, -2 for an empty slot, 0 for a wrong MakeIndex or name, -3 when the bag is full', () => {
+    const ctx = fakeContext(createRng(1), data);
+    const full = Array.from({ length: 46 }, (_, k) => item(100 + k, STD_POTION_HP));
+    const { p, sent } = player({ useItems: [item(1, STD_CLOTH_M)], bag: full });
+    clientTakeOffItems(ctx, p, 13, 1, '布衣(男)');
+    clientTakeOffItems(ctx, p, U_WEAPON, 1, '布衣(男)');
+    clientTakeOffItems(ctx, p, U_DRESS, 2, '布衣(男)');
+    clientTakeOffItems(ctx, p, U_DRESS, 1, '木剑');
+    clientTakeOffItems(ctx, p, U_DRESS, 1, '布衣(男)');
+    expect(sent.map((m) => [m.ident, m.recog])).toEqual([
+      [SM_TAKEOFF_FAIL, -1], [SM_TAKEOFF_FAIL, -2], [SM_TAKEOFF_FAIL, 0], [SM_TAKEOFF_FAIL, 0], [SM_TAKEOFF_FAIL, -3],
+    ]);
+    expect(p.useItems[U_DRESS]?.makeIndex).toBe(1);
+  });
+});
PATCH
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/server/src/game/equipment.test.ts`
Expected: FAIL (`clientTakeOnItems is not a function`).

- [ ] **Step 3: Write take-on and take-off**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/game/equipment.ts b/packages/server/src/game/equipment.ts
index ec14265bc8a4bfccaefc95ce3d86a25a49ec61d1..15902c7ce985bdca9a0b5a8184f3ee341c4a8f58 100644
--- a/packages/server/src/game/equipment.ts
+++ b/packages/server/src/game/equipment.ts
@@ -1,14 +1,24 @@
-// Worn items on the server: the messages about them (SM_SENDUSEITEMS, SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED,
-// SM_FEATURECHANGED). Take-on and take-off (TPlayObject.ClientTakeOnItems / ClientTakeOffItems) come in Task 6.
-import { encodeUseItems, type UseItem } from '@mir2/shared/protocol/bodies';
+// Worn items on the server: TPlayObject.ClientTakeOnItems / ClientTakeOffItems (ObjBase.pas:17072-17298) and the
+// messages about worn items (SM_SENDUSEITEMS, SM_WEIGHTCHANGED, SM_CHARSTATUSCHANGED, SM_FEATURECHANGED).
+// Message order: the Delphi server sends SM_ADDITEM and SM_TAKEON_OK/SM_TAKEOFF_OK at once (SendSocket) and the
+// queued RM_* (weight, status, ability, feature) on its next Operate pass; we keep that order.
+import { checkTakeOn, checkUserItems, MAX_BAG_ITEMS, USE_ITEM_SLOTS } from '@mir2/shared/game/items';
+import { encodeClientItem, encodeUseItems, type UseItem } from '@mir2/shared/protocol/bodies';
 import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
 import {
-  SM_CHARSTATUSCHANGED, SM_FEATURECHANGED, SM_SENDUSEITEMS, SM_WEIGHTCHANGED,
+  SM_ADDITEM, SM_CHARSTATUSCHANGED, SM_FEATURECHANGED, SM_SENDUSEITEMS, SM_TAKEOFF_FAIL, SM_TAKEOFF_OK, SM_TAKEON_FAIL,
+  SM_TAKEON_OK, SM_WEIGHTCHANGED,
 } from '@mir2/shared/protocol/idents';
+import type { UserItem } from '@mir2/shared/game/spawns';
 import { hiWord, loWord } from '@mir2/shared/util/delphi';
-import { toClientItem } from './drops';
+import type { GameContext } from './context';
+import { abilityMessage, subAbilityMessage } from './death';
+import { sysMessage, toClientItem } from './drops';
 import type { Player } from './player';
 
+/** M2Share.pas g_sCanotTakeOffItem: a locked item cannot be taken off. */
+export const MSG_CANNOT_TAKE_OFF = '无法取下物品！！！';
+
 /** SM_SENDUSEITEMS (ObjBase.pas:16915-16965): every worn item with its slot. */
 export function useItemsMessage(p: Player): GameMessage {
   const list: UseItem[] = [];
@@ -47,3 +57,99 @@ export function featureChangedMessage(p: Player): GameMessage {
   const f = p.feature();
   return makeMessage(SM_FEATURECHANGED, { recog: p.id, param: loWord(f), tag: hiWord(f), series: 0 });
 }
+
+/** SendAddItem (ObjBase.pas:2094-2147): SM_ADDITEM with one item. */
+export function addItemMessage(p: Player, u: UserItem): GameMessage | null {
+  const std = p.stdItem(u.index);
+  return std ? makeMessage(SM_ADDITEM, { recog: p.id, series: 1 }, encodeClientItem(toClientItem(std, u))) : null;
+}
+
+/** The queued part after an equipment change: RecalcAbilitys, RM_ABILITY, RM_SUBABILITY, FeatureChanged. */
+function afterEquipmentChange(ctx: GameContext, p: Player, weight: boolean): void {
+  p.recalcAbility();
+  if (weight) p.send(weightChangedMessage(p));
+  p.send(charStatusMessage(p));
+  p.send(abilityMessage(p));
+  p.send(subAbilityMessage(p));
+  ctx.sendRef(p, featureChangedMessage(p), true);
+}
+
+/**
+ * ObjBase.pas:17086-17160 old-item lock: a worn item with Reserved bit 2 (unless the unlock potion was drunk) or bit 4
+ * cannot come off (btValue[7] locks need upgrades, InDisableTakeOffList is empty in GeeM2).
+ */
+function locked(p: Player, u: UserItem): boolean {
+  const std = p.stdItem(u.index);
+  if (!std) return false;
+  return (!p.unlockDrug && (std.reserved & 2) !== 0) || (std.reserved & 4) !== 0;
+}
+
+/**
+ * ObjBase.pas:17072-17219 ClientTakeOnItems. The bag item must match MakeIndex and the name (without case). Codes:
+ * 0 = no such item, -1 = wrong slot (CheckUserItems) or a requirement fails (CheckTakeOnItems sends the red text),
+ * -4 = the worn item is locked. On success the old item goes back to the bag (SM_ADDITEM), then SM_TAKEON_OK
+ * (Recog = feature), then the new stats and SM_FEATURECHANGED to everyone in view.
+ */
+export function clientTakeOnItems(ctx: GameContext, p: Player, where: number, makeIndex: number, name: string): void {
+  let code = 0;
+  const i = p.bag.findIndex((u) => u.makeIndex === makeIndex && p.stdItem(u.index)?.name.toLowerCase() === name.toLowerCase());
+  const item = i >= 0 ? p.bag[i] : null;
+  const std = item ? p.stdItem(item.index) : undefined;
+  if (item && std) {
+    if (where < USE_ITEM_SLOTS && checkUserItems(where, std.stdMode)) {
+      const refusal = checkTakeOn(where, std, {
+        sex: p.sex, job: p.job, level: p.level, dc: p.dc, mc: p.mc, sc: p.sc, maxHandWeight: p.maxHandWeight,
+        maxWearWeight: p.maxWearWeight, wornWeights: p.useItems.map((u) => (u ? (p.stdItem(u.index)?.weight ?? 0) : 0)),
+      });
+      if (refusal !== null) {
+        if (refusal !== '') sysMessage(p, refusal);
+        code = -1;
+      } else {
+        const old = p.useItems[where];
+        if (old && locked(p, old)) {
+          sysMessage(p, MSG_CANNOT_TAKE_OFF);
+          p.send(makeMessage(SM_TAKEON_FAIL, { recog: -4 }));
+          return;
+        }
+        p.useItems[where] = item;
+        p.bag.splice(i, 1);
+        if (old) {
+          p.bag.push(old);
+          const add = addItemMessage(p, old);
+          if (add) p.send(add);
+        }
+        p.send(makeMessage(SM_TAKEON_OK, { recog: p.feature() | 0, param: 0 }));
+        afterEquipmentChange(ctx, p, old !== null);
+        return;
+      }
+    } else {
+      code = -1;
+    }
+  }
+  p.send(makeMessage(SM_TAKEON_FAIL, { recog: code }));
+}
+
+/**
+ * ObjBase.pas:17221-17298 ClientTakeOffItems. Codes: -1 = slot >= 13, -2 = empty slot, 0 = MakeIndex or name do not
+ * match, -4 = locked, -3 = bag full. On success: SM_ADDITEM, SM_TAKEOFF_OK (Recog = feature), then the weight, the new
+ * stats and SM_FEATURECHANGED.
+ */
+export function clientTakeOffItems(ctx: GameContext, p: Player, where: number, makeIndex: number, name: string): void {
+  const fail = (code: number): void => p.send(makeMessage(SM_TAKEOFF_FAIL, { recog: code }));
+  if (where >= USE_ITEM_SLOTS) return fail(-1);
+  const u = p.useItems[where];
+  if (!u) return fail(-2);
+  if (u.makeIndex !== makeIndex) return fail(0);
+  if (locked(p, u)) {
+    sysMessage(p, MSG_CANNOT_TAKE_OFF);
+    return fail(-4);
+  }
+  if (p.stdItem(u.index)?.name.toLowerCase() !== name.toLowerCase()) return fail(0);
+  if (p.bag.length >= MAX_BAG_ITEMS) return fail(-3);
+  p.bag.push(u);
+  p.useItems[where] = null;
+  const add = addItemMessage(p, u);
+  if (add) p.send(add);
+  p.send(makeMessage(SM_TAKEOFF_OK, { recog: p.feature() | 0, param: 0 }));
+  afterEquipmentChange(ctx, p, true);
+}
diff --git a/packages/server/src/game/player.ts b/packages/server/src/game/player.ts
index f4da928624d736387956d5e8cffe47834b187d1f..199dc895fc168efff31ca2f2c1009b50e4e698c3 100644
--- a/packages/server/src/game/player.ts
+++ b/packages/server/src/game/player.ts
@@ -91,6 +91,8 @@ export class Player extends Creature {
   healthRecover = 0;
   spellRecover = 0;
   light = 0;
+  /** m_boUserUnLockDurg: set by the unlock potion (StdMode 0 Shape 2); locked items may come off. */
+  unlockDrug = false;
   /** M2 temporary death rule: the game time of the respawn (0 = none pending). */
   respawnAt = 0;
 
PATCH
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/server && npm run typecheck`
Expected: `Test Files  18 passed (18)`, `Tests  102 passed (102)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/server/src/game/equipment.ts packages/server/src/game/equipment.test.ts packages/server/src/game/player.ts
git commit -m "server: take items on and off (ClientTakeOnItems, ClientTakeOffItems) with SM_FEATURECHANGED"
```

---

### Task 7: Eat potions and scrolls, heal over time, SpaceMove on map 0 (`server`)

**Files:**
- Create: `packages/server/src/game/consume.ts`
- Modify: `packages/server/src/game/context.ts`, `packages/server/src/game/player.ts`, `packages/server/src/game/world.ts`,
  `packages/server/src/net/session.ts`, `packages/server/src/testing/fakeContext.ts`
- Test: `packages/server/src/game/consume.test.ts`

Ports `ClientUseItems` (`ObjBase.pas:17300-17450`, MakeIndex only, dead players fail), `EatItems` (`23324-23435`:
StdMode 0 Shape 0 fills the pools, Shape 1 heals at once, Shape 2 sets the unlock flag; StdMode 1/2 are eaten without
effect; StdMode 3 Shape 1/2/3 teleport via `EatUseItems`, Shape 12 buffs and the other shapes fail) and the
heal-over-time step of `TBaseObject.Run` (`3780-3855`, run after `baseRun` in the player's 250 ms Run). Skill books
(StdMode 4) answer `SM_EAT_FAIL` (decision 4). `GameContext` gets `home` and `spaceMove`; `World.spaceMove` ports
`SpaceMove`/`GetRandXY`/`MapRandomMove` inside one server and sends `SM_NEWMAP` + `SM_LOGON` + `SM_USERNAME` (the
client clears its scene, as for `SM_CLEAROBJECTS` + `SM_CHANGEMAP`); viewers get `SM_DISAPPEAR`. Decision 4: only map 0
exists; a random teleport off the home map goes to the home point. The pools are saved and loaded.

- [ ] **Step 1: Write the failing tests**

Write `packages/server/src/game/consume.test.ts` (full content):

```ts
import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_DISAPPEAR, SM_EAT_FAIL, SM_EAT_OK, SM_HEALTHSPELLCHANGED, SM_LOGON, SM_NEWMAP, SM_USERNAME, SM_WEIGHTCHANGED,
} from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import {
  ALL_TEST_ITEMS, STD_BOOK, STD_CANDLE, STD_ESCAPE_SCROLL, STD_HOME_SCROLL, STD_POTION_HP, STD_POTION_MP, STD_RANDOM_SCROLL,
  STD_SUN_POTION,
} from '../testing/monsterDefs';
import { clientUseItems, incHealthSpellRun } from './consume';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Player, type CharacterState } from './player';
import { World } from './world';

const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
const item = (makeIndex: number, std: { index: number; duraMax: number }) => ({ makeIndex, index: std.index, dura: std.duraMax, duraMax: std.duraMax });

function setup(ch: Partial<CharacterState> = {}, mapName = '0') {
  const envir = new Envir<Creature>(mapName, walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1, ...ch }, envir, 5, 5, 0, (m) => sent.push(m), 0,
    (i) => data.stdByIndex.get(i));
  envir.add(p);
  const ctx = fakeContext(createRng(1), data);
  return { p, sent, ctx };
}

const idents = (sent: GameMessage[]): number[] => sent.map((m) => m.ident);

describe('clientUseItems (ObjBase.pas:17300-17450)', () => {
  it('eats an HP potion: the pool fills, SM_EAT_OK, SM_WEIGHTCHANGED with the lighter bag', () => {
    const { p, sent, ctx } = setup({ hp: 10, bag: [item(1, STD_POTION_HP), item(2, STD_CANDLE)] });
    clientUseItems(ctx, p, 1, 100);
    expect([p.incHealth, p.incSpell, p.bag.map((u) => u.makeIndex), p.hp]).toEqual([30, 0, [2], 10]);
    expect(idents(sent)).toEqual([SM_EAT_OK, SM_WEIGHTCHANGED]);
    expect(sent[1].recog).toBe(1);
  });

  it('a sun potion (Shape 1) heals at once, clipped to the maximum', () => {
    const { p, sent, ctx } = setup({ hp: 3, mp: 2, bag: [item(1, STD_SUN_POTION)] });
    clientUseItems(ctx, p, 1, 0);
    expect([p.hp, p.mp, p.incHealth]).toEqual([19, 15, 0]);
    expect(idents(sent)).toEqual([SM_HEALTHSPELLCHANGED, SM_EAT_OK, SM_WEIGHTCHANGED]);
  });

  it('fails for an unknown MakeIndex, a dead player, a skill book (M4) and a candle; the item stays', () => {
    const { p, sent, ctx } = setup({ bag: [item(1, STD_BOOK), item(2, STD_CANDLE), item(3, STD_POTION_MP)] });
    clientUseItems(ctx, p, 99, 0);
    clientUseItems(ctx, p, 1, 0);
    clientUseItems(ctx, p, 2, 0);
    p.death = true;
    clientUseItems(ctx, p, 3, 0);
    expect(idents(sent)).toEqual([SM_EAT_FAIL, SM_EAT_FAIL, SM_EAT_FAIL, SM_EAT_FAIL]);
    expect(p.bag).toHaveLength(3);
  });

  it('scrolls: home point (Shape 3), random cell on this map (2), random cell on the home map (1)', () => {
    const { p, ctx } = setup({ bag: [item(1, STD_HOME_SCROLL), item(2, STD_RANDOM_SCROLL), item(3, STD_ESCAPE_SCROLL)] });
    clientUseItems(ctx, p, 1, 0);
    clientUseItems(ctx, p, 2, 0);
    clientUseItems(ctx, p, 3, 0);
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([['0', 20, 20], ['0', null, null], ['0', null, null]]);
    expect(p.bag).toEqual([]);
  });

  it('a random scroll off the home map goes to the home point (M3 rule: map 0 only)', () => {
    const { p, ctx } = setup({ bag: [item(1, STD_RANDOM_SCROLL)] }, 'D001');
    clientUseItems(ctx, p, 1, 0);
    expect(ctx.moves.map((m) => [m.map, m.x, m.y])).toEqual([['0', 20, 20]]);
  });
});

describe('incHealthSpellRun (ObjBase.pas:3780-3855)', () => {
  it('moves 5 HP every 590 ms at level 1 until HP is full, then empties the pool', () => {
    const { p, sent, ctx } = setup({ hp: 10, bag: [item(1, STD_POTION_HP)] });
    clientUseItems(ctx, p, 1, 0);
    sent.length = 0;
    incHealthSpellRun(p, 500);
    expect(p.hp).toBe(10);
    incHealthSpellRun(p, 590);
    expect([p.hp, p.incHealth, p.incHealthSpellTick]).toEqual([15, 25, 590]);
    incHealthSpellRun(p, 1180);
    expect([p.hp, p.incHealth]).toEqual([19, 0]);
    expect(sent.map((m) => [m.ident, m.param])).toEqual([[SM_HEALTHSPELLCHANGED, 15], [SM_HEALTHSPELLCHANGED, 19]]);
  });

  it('a late step sets the next step time to now + min(200, overshoot); level 30 moves 8 points', () => {
    const { p } = setup({ level: 30, hp: 100 });
    p.incHealth = 50;
    p.incHealthSpellTick = 0;
    incHealthSpellRun(p, 1000);
    expect([p.hp, p.incHealthSpellTick, p.perHealth]).toEqual([105, 1200, 8]);
    incHealthSpellRun(p, 1500);
    expect(p.hp).toBe(113);
  });

  it('does nothing for the dead and keeps the clock while the pools are empty', () => {
    const { p } = setup({ hp: 5 });
    incHealthSpellRun(p, 777);
    expect(p.incHealthSpellTick).toBe(777);
    p.incHealth = 10;
    p.death = true;
    incHealthSpellRun(p, 5000);
    expect([p.hp, p.incHealthSpellTick]).toEqual([5, 5000]);
  });
});

describe('World.spaceMove (ObjBase.pas:4359-4460)', () => {
  it('a home scroll moves the player to the home point; viewers get SM_DISAPPEAR, the player SM_NEWMAP + SM_LOGON', () => {
    const w = new World({ loadMap: () => parseMap(buildMapBytes(80, 80)), home: { map: '0', x: 30, y: 30 }, rng: createRng(2), data });
    const a: GameMessage[] = [];
    const b: GameMessage[] = [];
    const p = w.enter({ name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1, bag: [item(1, STD_HOME_SCROLL)] },
      { map: '0', x: 60, y: 60, dir: 0 }, (m) => a.push(m), 0);
    w.enter({ name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 }, { map: '0', x: 62, y: 60, dir: 0 }, (m) => b.push(m), 0);
    for (let t = 0; t <= 1100; t += 10) w.tick(t);
    a.length = 0;
    b.length = 0;
    clientUseItems(w, p, 1, 1200);
    expect([p.x, p.y]).toEqual([30, 30]);
    expect(idents(a)).toEqual([SM_NEWMAP, SM_LOGON, SM_USERNAME, SM_EAT_OK, SM_WEIGHTCHANGED]);
    expect(b.filter((m) => m.ident === SM_DISAPPEAR).map((m) => m.recog)).toEqual([p.id]);
  });
});
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/server/src/game/consume.test.ts`
Expected: FAIL (`Failed to resolve import "./consume"`).

- [ ] **Step 3: Write the consume module**

Write `packages/server/src/game/consume.ts` (full content):

```ts
// Eating and using items: TPlayObject.ClientUseItems (ObjBase.pas:17300-17450), EatItems (23324-23435), EatUseItems
// (23513-23600) and the heal-over-time part of TBaseObject.Run (3780-3855).
// Not ported: hunger (StdMode 1 is eaten without effect), timed buff scrolls (StdMode 3 Shape 12, M4 statuses),
// weapon luck oil (Shape 4), guild and repair scrolls (Shape 5, 9, 10: M5/M6), bundles (StdMode 31), skill books
// (StdMode 4: M4; the Delphi fail path answers SM_EAT_FAIL), the NODRUG / NORANDOMMOVE map flags (map 0 has none).
import { incHealthSpellInterval, perHealthSpell, type StdItem } from '@mir2/shared/game/items';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_EAT_FAIL, SM_EAT_OK } from '@mir2/shared/protocol/idents';
import type { GameContext } from './context';
import { weightChanged } from './equipment';
import { healthSpellChanged } from './life';
import type { Player } from './player';

/**
 * ObjBase.pas:23513-23600 EatUseItems for the scrolls: 1 = random cell on the home map (BaseObjectMove(m_sHomeMap, '',
 * '') -> MapRandomMove), 2 = random cell on the current map, 3 = the home point (SpaceMove + GetRandXY). M3 rule
 * (decision 4): only map 0 exists, so a random teleport off the home map goes to the home point instead.
 */
function eatUseItems(ctx: GameContext, p: Player, shape: number, now: number): boolean {
  const home = ctx.home;
  switch (shape) {
    case 1:
      return ctx.spaceMove(p, home.map, null, null, now);
    case 2:
      if (p.envir.name !== home.map) return ctx.spaceMove(p, home.map, home.x, home.y, now);
      return ctx.spaceMove(p, p.envir.name, null, null, now);
    case 3:
      return ctx.spaceMove(p, home.map, home.x, home.y, now);
    default:
      return false;
  }
}

/** ObjBase.pas:23324-23435 EatItems for StdMode 0-3. */
export function eatItems(ctx: GameContext, p: Player, std: StdItem, now: number): boolean {
  switch (std.stdMode) {
    case 0:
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

/**
 * ObjBase.pas:17300-17450 ClientUseItems: the bag item is found by MakeIndex only (the name is not compared). Dead
 * players cannot eat. StdMode 0-3 go to EatItems; 4 (books) is M4 and fails; others fail. On success the item is gone,
 * SM_EAT_OK, then WeightChanged (SM_WEIGHTCHANGED); else SM_EAT_FAIL and the client puts the item back.
 */
export function clientUseItems(ctx: GameContext, p: Player, makeIndex: number, now: number): void {
  let ok = false;
  if (!p.death) {
    const i = p.bag.findIndex((u) => u.makeIndex === makeIndex);
    const std = i >= 0 ? p.stdItem(p.bag[i].index) : undefined;
    if (std && std.stdMode <= 3 && eatItems(ctx, p, std, now)) {
      const k = p.bag.findIndex((u) => u.makeIndex === makeIndex);
      if (k >= 0) p.bag.splice(k, 1);
      ok = true;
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
 * ObjBase.pas:3780-3855: while a pool is filled and the player lives, every 600 - min(400, Level * 10) ms move up to
 * m_nPerHealth HP and m_nPerSpell MP from the pools (the first step 5 each, then Level div 10 + 5). The next step time
 * is now + min(200, overshoot) (sic). A pool empties when HP (MP) is full. Without pools the timer follows the clock.
 */
export function incHealthSpellRun(p: Player, now: number): void {
  if (p.death || (p.incHealth <= 0 && p.incSpell <= 0)) {
    p.incHealthSpellTick = now;
    return;
  }
  const interval = incHealthSpellInterval(p.level);
  if (now - p.incHealthSpellTick < interval) return;
  p.incHealthSpellTick = now + Math.min(200, now - p.incHealthSpellTick - interval);
  if (p.perHealth <= 0) p.perHealth = 1;
  if (p.perSpell <= 0) p.perSpell = 1;
  let hp: number;
  if (p.incHealth < p.perHealth) {
    hp = p.incHealth;
    p.incHealth = 0;
  } else {
    hp = p.perHealth;
    p.incHealth -= p.perHealth;
  }
  let mp: number;
  if (p.incSpell < p.perSpell) {
    mp = p.incSpell;
    p.incSpell = 0;
  } else {
    mp = p.perSpell;
    p.incSpell -= p.perSpell;
  }
  p.perHealth = perHealthSpell(p.level);
  p.perSpell = perHealthSpell(p.level);
  p.incHealthSpell(hp, mp);
  healthSpellChanged(p);
  if (p.hp === p.maxHp) p.incHealth = 0;
  if (p.mp === p.maxMp) p.incSpell = 0;
}
```

- [ ] **Step 4: Add spaceMove, the pools and the heal step**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/game/context.ts b/packages/server/src/game/context.ts
index e0d0408656ad23374c6e0b92a5d49f4456ee298a..18ffc90a4e45071e6169703d6b4fdb01d0768182 100644
--- a/packages/server/src/game/context.ts
+++ b/packages/server/src/game/context.ts
@@ -4,6 +4,7 @@ import type { Rng } from '@mir2/shared/util/rng';
 import type { GameData } from '../data/gameData';
 import type { Creature } from './creature';
 import type { MapItem } from './mapItem';
+import type { Player } from './player';
 
 export interface GameContext {
   readonly rng: Rng;
@@ -21,4 +22,11 @@ export interface GameContext {
   nextItemId(): number;
   /** TUserItem.MakeIndex for new items. */
   nextMakeIndex(): number;
+  /** The home point (GeeM2 !setup.txt:81-83). */
+  readonly home: { map: string; x: number; y: number };
+  /**
+   * SpaceMove (ObjBase.pas:4359-4460): move p to (x, y) on the map, or to a random cell (MapRandomMove, 9810-9830) when
+   * x and y are null; the cell comes from GetRandXY. Returns false when no cell is found.
+   */
+  spaceMove(p: Player, map: string, x: number | null, y: number | null, now: number): boolean;
 }
diff --git a/packages/server/src/game/player.ts b/packages/server/src/game/player.ts
index 199dc895fc168efff31ca2f2c1009b50e4e698c3..eb7b43798be2ccdd3f56cdd54aa2cc76692a123c 100644
--- a/packages/server/src/game/player.ts
+++ b/packages/server/src/game/player.ts
@@ -26,6 +26,9 @@ export interface CharacterState {
   /** -1 or absent = full. */
   hp?: number;
   mp?: number;
+  /** Saved potion pools (absent = 0). */
+  incHealth?: number;
+  incSpell?: number;
   bag?: UserItem[];
   /** m_UseItems: index = slot (U_DRESS ..), null = empty. Absent = nothing worn. */
   useItems?: readonly (UserItem | null)[];
@@ -93,6 +96,13 @@ export class Player extends Creature {
   light = 0;
   /** m_boUserUnLockDurg: set by the unlock potion (StdMode 0 Shape 2); locked items may come off. */
   unlockDrug = false;
+  /** Potion pools m_nIncHealth / m_nIncSpell, step sizes m_nPerHealth / m_nPerSpell (5 at start, ObjBase.pas:1250-1256). */
+  incHealth: number;
+  incSpell: number;
+  perHealth = 5;
+  perSpell = 5;
+  /** m_dwIncHealthSpellTick. */
+  incHealthSpellTick: number;
   /** M2 temporary death rule: the game time of the respawn (0 = none pending). */
   respawnAt = 0;
 
@@ -113,6 +123,9 @@ export class Player extends Creature {
     this.exp = character.exp ?? 0;
     this.gold = character.gold ?? 0;
     this.bag = [...(character.bag ?? [])];
+    this.incHealth = character.incHealth ?? 0;
+    this.incSpell = character.incSpell ?? 0;
+    this.incHealthSpellTick = now;
     this.useItems = new Array<UserItem | null>(USE_ITEM_SLOTS).fill(null);
     (character.useItems ?? []).forEach((u, i) => {
       if (i < USE_ITEM_SLOTS) this.useItems[i] = u;
diff --git a/packages/server/src/game/world.ts b/packages/server/src/game/world.ts
index 9a9e10d2001167abcb6669b88afb93671d686ebb..31d33ee2280fb0dee772d197dced40a002aa911e 100644
--- a/packages/server/src/game/world.ts
+++ b/packages/server/src/game/world.ts
@@ -3,6 +3,7 @@
 // view scans), then monsters every ProcessMonstersTime (spawns, then each monster's Run).
 import { walkGridFromMap } from '@mir2/shared/game/movement';
 import { levelExp, parseExpsIni } from '@mir2/shared/game/levels';
+import { getRandXY, mapRandomXY } from '@mir2/shared/game/items';
 import { placeMonster } from '@mir2/shared/game/spawns';
 import type { MirMap } from '@mir2/shared/map/mapFile';
 import { encodeItemList } from '@mir2/shared/protocol/bodies';
@@ -23,6 +24,7 @@ import { abilityMessage, deathMessage, die, subAbilityMessage } from './death';
 import {
   CLEAR_FLOOR_ITEM_MS, FLOOR_ITEM_OWNER_MS, itemHideMessage, itemShowMessage, scatterLoot, toClientItem,
 } from './drops';
+import { incHealthSpellRun } from './consume';
 import { Envir } from './envir';
 import { charStatusMessage, useItemsMessage } from './equipment';
 import { baseRun, healthSpellChanged, type LifeHost } from './life';
@@ -110,6 +112,10 @@ export class World implements GameContext, LifeHost {
     }
   }
 
+  get home(): HomePoint {
+    return this.opts.home;
+  }
+
   /** Loads a map on first use. Throws if the map file cannot be read. */
   envir(name: string): Envir<Creature> {
     let e = this.envirs.get(name);
@@ -220,7 +226,7 @@ export class World implements GameContext, LifeHost {
     const useItems = p.useItems.map((u) => (u ? row(u) : null));
     return {
       map: p.envir.name, x: p.x, y: p.y, dir: p.dir, level: p.level, exp: p.exp, gold: p.gold,
-      hp: p.death ? 0 : p.hp, mp: p.mp, incHealth: 0, incSpell: 0, bag, useItems,
+      hp: p.death ? 0 : p.hp, mp: p.mp, incHealth: p.incHealth, incSpell: p.incSpell, bag, useItems,
     };
   }
 
@@ -309,6 +315,7 @@ export class World implements GameContext, LifeHost {
   private runPlayer(p: Player, now: number): void {
     if (p.death && p.respawnAt > 0 && now >= p.respawnAt) this.respawn(p, now);
     baseRun(this, p, now);
+    incHealthSpellRun(p, now);
   }
 
   /** LifeHost: TBaseObject.Die with the drops of this world. */
@@ -367,6 +374,42 @@ export class World implements GameContext, LifeHost {
     healthSpellChanged(p);
   }
 
+  /**
+   * SpaceMove (ObjBase.pas:4359-4460) inside one server: GetRandXY from (x, y) (MapRandomMove when x and y are null),
+   * off the old cell, viewers forget the player, then the client gets SM_NEWMAP + SM_LOGON + SM_USERNAME (it clears its
+   * scene, like SM_CLEAROBJECTS + SM_CHANGEMAP) and the next view scan shows everything again. The teleport effect
+   * (RM_SPACEMOVE_FIRE / SM_SPACEMOVE_SHOW) comes with the M4 effects.
+   */
+  spaceMove(p: Player, mapName: string, x: number | null, y: number | null, _now: number): boolean {
+    let env: Envir<Creature>;
+    try {
+      env = this.envir(mapName);
+    } catch {
+      return false;
+    }
+    const walk = (cx: number, cy: number): boolean => env.canWalk(cx, cy, true);
+    const pos = x === null || y === null
+      ? mapRandomXY(this.rng.random, env.width, env.height, walk)
+      : getRandXY(this.rng.random, env.width, env.height, x, y, walk);
+    if (!pos) return false;
+    this.forget(p);
+    if (env !== p.envir) {
+      p.envir.remove(p);
+      p.envir = env;
+      env.add(p);
+    }
+    env.relocate(p, pos.x, pos.y);
+    p.visible.clear();
+    p.known.clear();
+    p.knownItems.clear();
+    p.searchTick = Number.NEGATIVE_INFINITY;
+    p.send(makeMessage(SM_NEWMAP, { recog: p.id, param: p.x, tag: p.y, series: 0 }, encodeString(p.envir.name)));
+    p.send(makeMessage(SM_LOGON, actorHeader(p.id, p.x, p.y, p.dir), encodeLogon({ feature: p.feature(), status: 0, featureEx: 0 })));
+    p.send(makeMessage(SM_USERNAME, { recog: p.id, param: DEFAULT_NAME_COLOR }, encodeString(p.name)));
+    this.sendRef(p, actorMessage(SM_TURN, p));
+    return true;
+  }
+
   /** One object's failure must not stop the others: log the first and every 1000th occurrence of each error and go on. */
   private guarded(what: string, fn: () => void): void {
     try {
diff --git a/packages/server/src/net/session.ts b/packages/server/src/net/session.ts
index 215d4f7034a6096ccc6ca1d48f3d150f36458aef..1f8bfa3a5e0016bb599ca5dc12c1f462451a6ea2 100644
--- a/packages/server/src/net/session.ts
+++ b/packages/server/src/net/session.ts
@@ -255,7 +255,7 @@ export class Session {
     this.player = this.d.world.enter(
       {
         name: ch.name, account: ch.account, job: ch.job, sex: ch.sex, hair: ch.hair, level: ch.level, exp: ch.exp,
-        gold: ch.gold, hp: ch.hp, mp: ch.mp, bag: this.d.db.listBag(ch.name), useItems: this.d.db.listUseItems(ch.name),
+        gold: ch.gold, hp: ch.hp, mp: ch.mp, incHealth: ch.incHealth, incSpell: ch.incSpell, bag: this.d.db.listBag(ch.name), useItems: this.d.db.listUseItems(ch.name),
       },
       { map: ch.map, x: ch.x, y: ch.y, dir: ch.dir },
       (msg) => this.queue(msg),
diff --git a/packages/server/src/testing/fakeContext.ts b/packages/server/src/testing/fakeContext.ts
index 2b051f14b461761a84c217e6ba7387c40fe0e5ce..1c049d0419a97492bccbad61d16174027d639f1e 100644
--- a/packages/server/src/testing/fakeContext.ts
+++ b/packages/server/src/testing/fakeContext.ts
@@ -5,6 +5,7 @@ import type { Rng } from '@mir2/shared/util/rng';
 import { makeGameData, type GameData } from '../data/gameData';
 import type { GameContext } from '../game/context';
 import type { Creature } from '../game/creature';
+import type { Player } from '../game/player';
 import { itemHideMessage, itemShowMessage } from '../game/drops';
 
 export interface SentRef {
@@ -15,6 +16,8 @@ export interface SentRef {
 
 export interface FakeContext extends GameContext {
   refs: SentRef[];
+  /** spaceMove calls (the fake always succeeds and puts the player on the cell, or (0, 0) for a random move). */
+  moves: { p: Player; map: string; x: number | null; y: number | null }[];
   pending: { at: number; fn: (now: number) => void }[];
   /** Runs every pending callback due at or before `now`, in time order. */
   runDue(now: number): void;
@@ -29,7 +32,14 @@ export function fakeContext(rng: Rng, data: GameData = makeGameData({ monsters:
     rng,
     data,
     refs: [],
+    moves: [],
     pending: [],
+    home: { map: '0', x: 20, y: 20 },
+    spaceMove(p, map, x, y) {
+      ctx.moves.push({ p, map, x, y });
+      p.envir.relocate(p, x ?? 0, y ?? 0);
+      return true;
+    },
     sendRef(from, m, includeSelf = false) {
       ctx.refs.push({ from, m, includeSelf });
     },
PATCH
```

- [ ] **Step 5: Run the tests**

Run: `npx vitest run packages/server && npm run typecheck`
Expected: `Test Files  19 passed (19)`, `Tests  111 passed (111)`; `tsc` prints nothing.

- [ ] **Step 6: Commit**

```bash
git add packages/server/src
git commit -m "server: eat potions and scrolls (ClientUseItems, EatItems), heal over time, SpaceMove on map 0"
```

---

### Task 8: Drop items and gold; pickup sends SM_WEIGHTCHANGED (`server`)

**Files:**
- Modify: `packages/server/src/game/drops.ts`
- Test: `packages/server/src/game/drops.test.ts`

Ports `ClientDropItem` (`ObjBase.pas:16213-16270`: MakeIndex + name without case, a name with a space counts up to
the space, `DropItemDown` with range 1 and no owner) with the answer `SM_DROPITEM_SUCCESS`/`SM_DROPITEM_FAIL` (Recog
MakeIndex, body the name, `4679-4684`) and `SM_WEIGHTCHANGED`; `ClientDropGold` (`16187-16211`: an amount >= the
player's gold is ignored, sic; the pile uses `DropGoldDown`, `SM_GOLDCHANGED`). Pickup now ends with
`SM_WEIGHTCHANGED` (`AddItemToBag` -> `WeightChanged`, `9859-9867`). Decision 5 uses the M2 floor-item code.

- [ ] **Step 1: Update the tests**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/game/drops.test.ts b/packages/server/src/game/drops.test.ts
index feef6f0a61debba7dc2c0cee8b30096cf022d75f..508f544bb9a9e1290e52f99d175e4c4abd0e5b92 100644
--- a/packages/server/src/game/drops.test.ts
+++ b/packages/server/src/game/drops.test.ts
@@ -4,14 +4,19 @@ import { buildMapBytes } from '@mir2/shared/map/buildMap';
 import { parseMap } from '@mir2/shared/map/mapFile';
 import { decodeClientItem } from '@mir2/shared/protocol/bodies';
 import type { GameMessage } from '@mir2/shared/protocol/codec';
-import { SM_ADDITEM, SM_GOLDCHANGED, SM_ITEMHIDE, SM_ITEMSHOW, SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
+import {
+  SM_ADDITEM, SM_DROPITEM_FAIL, SM_DROPITEM_SUCCESS, SM_GOLDCHANGED, SM_ITEMHIDE, SM_ITEMSHOW, SM_SYSMESSAGE, SM_WEIGHTCHANGED,
+} from '@mir2/shared/protocol/idents';
 import { decodeString } from '@mir2/shared/protocol/messages';
 import { createRng } from '@mir2/shared/util/rng';
 import { makeGameData } from '../data/gameData';
 import { fakeContext, TEST_EXP } from '../testing/fakeContext';
 import { SCARECROW, STD_MEAT, STD_ROCK, STD_SWORD } from '../testing/monsterDefs';
 import type { Creature } from './creature';
-import { FLOOR_ITEM_OWNER_MS, HUMAN_MAX_GOLD, MSG_GOLD_FULL, MSG_NOT_YOURS, MSG_TOO_HEAVY, pickUp, scatterLoot } from './drops';
+import {
+  clientDropGold, clientDropItem, FLOOR_ITEM_OWNER_MS, HUMAN_MAX_GOLD, MSG_GOLD_FULL, MSG_NOT_YOURS, MSG_TOO_HEAVY, pickUp,
+  scatterLoot,
+} from './drops';
 import { Envir } from './envir';
 import { Monster } from './monster';
 import { Player } from './player';
@@ -27,7 +32,8 @@ function setup() {
   const data = makeGameData({ monsters: [SCARECROW], stdItems: [STD_SWORD, STD_MEAT, STD_ROCK], exp: TEST_EXP });
   const ctx = fakeContext(createRng(1), data);
   const sent: GameMessage[] = [];
-  const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 10, 10, 0, (m) => sent.push(m));
+  const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 10, 10, 0, (m) => sent.push(m), 0,
+    (i) => data.stdByIndex.get(i));
   envir.add(p);
   const m = new Monster(7, SCARECROW, envir, 20, 20, 0, 0);
   envir.add(m);
@@ -76,7 +82,8 @@ describe('pickUp (ObjBase.pas:1664-1810)', () => {
     standOnLastShow(ctx, envir, p);
     pickUp(ctx, p, 10);
     expect([p.bag.length, p.weight]).toEqual([1, 4]);
-    expect(sent.map((s) => s.ident)).toEqual([SM_ITEMHIDE, SM_ADDITEM]);
+    expect(sent.map((s) => s.ident)).toEqual([SM_ITEMHIDE, SM_ADDITEM, SM_WEIGHTCHANGED]);
+    expect(sent[2].recog).toBe(4);
     expect(decodeClientItem(sent[1].body)).toMatchObject({
       makeIndex: 5, index: 6, name: '木剑', stdMode: 5, shape: 1, weight: 4, looks: 30, dura: 100, duraMax: 4000,
       dc: { lo: 2, hi: 5 }, needLevel: 1, price: 50,
@@ -132,3 +139,41 @@ describe('pickUp edge cases (review fixes)', () => {
     expect(sent.some((x) => x.ident === SM_GOLDCHANGED || x.ident === SM_ITEMHIDE)).toBe(false);
   });
 });
+
+describe('clientDropItem (ObjBase.pas:16213-16270)', () => {
+  it('puts the item next to the player (GetDropPosition range 1, no owner): SM_ITEMSHOW to viewers, SM_DROPITEM_SUCCESS, SM_WEIGHTCHANGED', () => {
+    const { envir, ctx, sent, p } = setup();
+    p.bag.push({ makeIndex: 5, index: 6, dura: 100, duraMax: 4000 }, { makeIndex: 6, index: 3, dura: 9000, duraMax: 10000 });
+    clientDropItem(ctx, p, 5, '木剑', 0);
+    expect(p.bag.map((u) => u.makeIndex)).toEqual([6]);
+    const it = envir.itemsInRange(10, 10, 1)[0];
+    expect([it.name, it.owner, it.dropper, it.item?.makeIndex]).toEqual(['木剑', null, p, 5]);
+    expect(ctx.refs.map((r) => r.m.ident)).toEqual([SM_ITEMSHOW]);
+    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_DROPITEM_SUCCESS, 5], [SM_WEIGHTCHANGED, 3]]);
+    expect(decodeString(sent[0].body)).toBe('木剑');
+  });
+
+  it('fails for a wrong name or MakeIndex; a name with a space counts up to the space', () => {
+    const { ctx, sent, p } = setup();
+    p.bag.push({ makeIndex: 5, index: 6, dura: 100, duraMax: 4000 });
+    clientDropItem(ctx, p, 5, '肉', 0);
+    clientDropItem(ctx, p, 7, '木剑', 0);
+    clientDropItem(ctx, p, 5, '木剑 3', 0);
+    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_DROPITEM_FAIL, 5], [SM_DROPITEM_FAIL, 7], [SM_DROPITEM_SUCCESS, 5], [SM_WEIGHTCHANGED, 0]]);
+    expect(decodeString(sent[2].body)).toBe('木剑 3');
+  });
+});
+
+describe('clientDropGold (ObjBase.pas:16187-16211)', () => {
+  it('drops part of the gold as a pile with SM_GOLDCHANGED; all of it or more is ignored', () => {
+    const { envir, ctx, sent, p } = setup();
+    p.gold = 100;
+    clientDropGold(ctx, p, 100, 0);
+    clientDropGold(ctx, p, 0, 0);
+    expect([p.gold, sent]).toEqual([100, []]);
+    clientDropGold(ctx, p, 60, 0);
+    expect(p.gold).toBe(40);
+    expect(sent.map((m) => [m.ident, m.recog])).toEqual([[SM_GOLDCHANGED, 40]]);
+    expect(envir.itemsInRange(10, 10, 3).map((i) => [i.name, i.count, i.owner])).toEqual([['金币', 60, null]]);
+  });
+});
PATCH
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/server/src/game/drops.test.ts`
Expected: FAIL (`clientDropItem is not a function`; the pickup list lacks `SM_WEIGHTCHANGED`).

- [ ] **Step 3: Write the drops**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/game/drops.ts b/packages/server/src/game/drops.ts
index e2b7326a1c015868be4e0b43d487138eff5a92fa..fd1f6f40200574fe08319d8503895db7e8dfe605 100644
--- a/packages/server/src/game/drops.ts
+++ b/packages/server/src/game/drops.ts
@@ -1,14 +1,19 @@
 // Drops and pickup: ScatterBagItems / ScatterGolds (ObjBase.pas:20599-20687), DropItemDown (1586-1646),
-// DropGoldDown (2301-2344), TPlayObject.ClientPickUpItem (1664-1810).
+// DropGoldDown (2301-2344), TPlayObject.ClientPickUpItem (1664-1810), ClientDropItem (16213-16270) and
+// ClientDropGold (16187-16211). Not ported: the safe-zone and NOTHROWITEM checks (GeeM2 InSafeDisableDrop=0, map 0 has
+// no flag), ControlDropItem (GeeM2 0) and the 3 s trade lock (no trade yet).
 import { itemStats, itemType } from '@mir2/shared/game/items';
 import { dropPosition, goldPiles, goldShape, GOLD_NAME, type UserItem } from '@mir2/shared/game/spawns';
 import { encodeClientItem, type ClientItem } from '@mir2/shared/protocol/bodies';
 import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
-import { SM_ADDITEM, SM_GOLDCHANGED, SM_ITEMHIDE, SM_ITEMSHOW, SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
+import {
+  SM_ADDITEM, SM_DROPITEM_FAIL, SM_DROPITEM_SUCCESS, SM_GOLDCHANGED, SM_ITEMHIDE, SM_ITEMSHOW, SM_SYSMESSAGE,
+} from '@mir2/shared/protocol/idents';
 import { encodeString } from '@mir2/shared/protocol/messages';
 import type { GameData, StdItemDef } from '../data/gameData';
 import type { GameContext } from './context';
 import type { Creature } from './creature';
+import { weightChanged } from './equipment';
 import type { MapItem } from './mapItem';
 import type { Monster } from './monster';
 import type { Player } from './player';
@@ -63,13 +68,18 @@ export function bagWeight(data: GameData, bag: readonly UserItem[]): number {
   return w;
 }
 
-function placeOnFloor(ctx: GameContext, from: Creature, item: MapItem, now: number): MapItem | null {
-  const pos = dropPosition(from.x, from.y, DROP_WIDE, (x, y) => from.envir.dropCell(x, y));
+function placeOnFloor(from: Creature, item: MapItem, now: number, range = DROP_WIDE): MapItem | null {
+  const pos = dropPosition(from.x, from.y, range, (x, y) => from.envir.dropCell(x, y));
   return from.envir.addItem(item, pos.x, pos.y, now);
 }
 
-/** DropItemDown: meat (StdMode 40) loses 2000 durability; an item that does not fit on the cell is not dropped. */
-export function dropItemDown(ctx: GameContext, from: Creature, ui: UserItem, owner: Player | null, now: number): boolean {
+/**
+ * DropItemDown: meat (StdMode 40) loses 2000 durability; an item that does not fit on the cell is not dropped. range =
+ * nScatterRange (3 for monster loot and the death scatter, 1 for a player's own drop).
+ */
+export function dropItemDown(
+  ctx: GameContext, from: Creature, ui: UserItem, owner: Player | null, now: number, range = DROP_WIDE,
+): boolean {
   const std = ctx.data.stdByIndex.get(ui.index);
   if (!std) return false;
   if (std.stdMode === 40) ui.dura = Math.max(0, ui.dura - 2000);
@@ -77,7 +87,7 @@ export function dropItemDown(ctx: GameContext, from: Creature, ui: UserItem, own
     id: ctx.nextItemId(), name: std.name, looks: std.looks, count: 1, item: ui, x: from.x, y: from.y, owner, dropper: from,
     dropTick: now, addTime: now,
   };
-  if (placeOnFloor(ctx, from, item, now) !== item) return false;
+  if (placeOnFloor(from, item, now, range) !== item) return false;
   ctx.sendItemRef(from, item, true);
   return true;
 }
@@ -88,7 +98,7 @@ export function dropGoldDown(ctx: GameContext, from: Creature, gold: number, own
     id: ctx.nextItemId(), name: GOLD_NAME, looks: goldShape(gold), count: gold, item: null, x: from.x, y: from.y, owner,
     dropper: from, dropTick: now, addTime: now,
   };
-  const placed = placeOnFloor(ctx, from, item, now);
+  const placed = placeOnFloor(from, item, now);
   if (!placed) return false;
   ctx.sendItemRef(from, placed, true);
   return true;
@@ -146,8 +156,44 @@ export function pickUp(ctx: GameContext, p: Player, now: number): void {
     return;
   }
   p.bag.push(ui);
-  p.weight += std.weight;
   p.knownItems.delete(it);
   p.send(itemHideMessage(it));
   p.send(makeMessage(SM_ADDITEM, { recog: p.id, series: 1 }, encodeClientItem(toClientItem(std, ui))));
+  // AddItemToBag -> WeightChanged (ObjBase.pas:9859-9867, 21521-21525).
+  weightChanged(p);
+}
+
+/**
+ * ClientDropItem (ObjBase.pas:16213-16270) and its answer (4679-4684): the bag item with this MakeIndex and name
+ * (without case; a name with a space counts up to the space) is put down with DropItemDown(range 1, no owner). Then
+ * SM_DROPITEM_SUCCESS or SM_DROPITEM_FAIL (Recog MakeIndex, body the name), and SM_WEIGHTCHANGED after a drop.
+ */
+export function clientDropItem(ctx: GameContext, p: Player, makeIndex: number, name: string, now: number): void {
+  const wanted = (name.includes(' ') ? name.slice(0, name.indexOf(' ')) : name).toLowerCase();
+  let ok = false;
+  for (let i = 0; i < p.bag.length; i++) {
+    const ui = p.bag[i];
+    if (ui.makeIndex !== makeIndex) continue;
+    const std = ctx.data.stdByIndex.get(ui.index);
+    if (!std || std.name.toLowerCase() !== wanted) continue;
+    if (dropItemDown(ctx, p, ui, null, now, 1)) {
+      p.bag.splice(i, 1);
+      ok = true;
+      break;
+    }
+  }
+  p.send(makeMessage(ok ? SM_DROPITEM_SUCCESS : SM_DROPITEM_FAIL, { recog: makeIndex }, encodeString(name)));
+  if (ok) weightChanged(p);
+}
+
+/**
+ * CM_DROPGOLD (ObjBase.pas:4771-4772: only amounts > 0) -> ClientDropGold (16187-16211): an amount >= the gold the
+ * player has is ignored (sic: all gold cannot be dropped); the pile goes down with DropGoldDown (range 3, no owner);
+ * if no cell takes it the gold comes back. SM_GOLDCHANGED in both cases.
+ */
+export function clientDropGold(ctx: GameContext, p: Player, gold: number, now: number): void {
+  if (gold <= 0 || gold >= p.gold) return;
+  p.gold -= gold;
+  if (!dropGoldDown(ctx, p, gold, null, now)) p.gold += gold;
+  p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
 }
PATCH
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/server && npm run typecheck`
Expected: `Test Files  19 passed (19)`, `Tests  114 passed (114)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/server/src/game/drops.ts packages/server/src/game/drops.test.ts
git commit -m "server: drop items and gold (ClientDropItem, ClientDropGold); pickup sends SM_WEIGHTCHANGED"
```

---

### Task 9: Delphi death and revival, CM_SOFTCLOSE, item messages in the session, starter items, test-only player hook (`server`)

**Files:**
- Create: `packages/server/src/game/world.m3.test.ts`
- Modify: `packages/server/src/game/death.ts`, `packages/server/src/game/drops.ts`, `packages/server/src/game/player.ts`,
  `packages/server/src/game/world.ts`, `packages/server/src/net/session.ts`, `packages/server/src/net/server.ts`,
  `packages/server/src/main.ts`
- Test: `packages/server/src/game/death.test.ts`, `packages/server/src/game/world.m2.test.ts`, `packages/server/src/net/session.test.ts`

Decision 6 replaces the M2 respawn rule: a dead player stays a corpse; with `DieScatterBag` (env `MIR2_DIE_DROP_BAG`,
default on = GeeM2) the whole bag (belt included) scatters before `SM_NOWDEATH` (`ScatterBagItems`,
`ObjBase.pas:20598-20648`, range 3, no owner); worn items and gold stay; the potion pools empty. `CM_SOFTCLOSE`
(`4751-4755`) saves and leaves the world, and the session goes back to the select stage. A character saved with HP 0
enters at `HomeX-2+Random(5)`, `HomeY-2+Random(5)` with HP 14, MP unchanged (`UsrEngn.pas:576-607`). New characters get
the starter items (`ObjBase.pas:16400-16427`, names from `M2Share.pas:1615-1619`) in the creation transaction.
MakeIndexes come from blocks of 1000 reserved in `meta` (decision 1). The session routes `CM_TAKEONITEM`,
`CM_TAKEOFFITEM`, `CM_EAT`, `CM_DROPITEM`, `CM_DROPGOLD` and `CM_SOFTCLOSE`. TEST ONLY: `POST /test/player`
(`{ player, hp?, give? }`, only with `MIR2_TEST_HOOKS=1`, loopback only) sets HP and gives items by name.

- [ ] **Step 1: Write the failing tests**

Write `packages/server/src/game/world.m3.test.ts` (full content):

```ts
import { describe, expect, it } from 'vitest';
import { U_DRESS, U_WEAPON } from '@mir2/shared/game/items';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_ITEMSHOW, SM_NOWDEATH } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, HALF_ORC, STD_CANDLE, STD_CLOTH_M, STD_POTION_HP, STD_SWORD } from '../testing/monsterDefs';
import type { CharacterState } from './player';
import { MAKE_INDEX_BLOCK, REVIVE_HP, World, type WorldOptions } from './world';

const data = makeGameData({ monsters: [HALF_ORC], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP });
const item = (makeIndex: number, std: { index: number; duraMax: number }) => ({ makeIndex, index: std.index, dura: std.duraMax, duraMax: std.duraMax });
const bob: CharacterState = { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 };

function makeWorld(o: Partial<WorldOptions> = {}): World {
  return new World({ loadMap: () => parseMap(buildMapBytes(80, 80)), home: { map: '0', x: 20, y: 20 }, rng: createRng(7), data, ...o });
}

function run(w: World, from: number, to: number): number {
  for (let t = from; t <= to; t += 10) w.tick(t);
  return to;
}

describe('starter items and MakeIndex blocks', () => {
  it('a new man gets candle, small HP potion, wooden sword and the male cloth (ObjBase.pas:16400-16427)', () => {
    const w = makeWorld();
    expect(w.starterItems(0).map((u) => [data.stdByIndex.get(u.index)?.name, u.dura, u.duraMax])).toEqual([
      ['蜡烛', 8000, 8000], ['金创药(小量)', 1, 1], ['木剑', 4000, 4000], ['布衣(男)', 5000, 5000],
    ]);
    expect(data.stdByIndex.get(w.starterItems(1)[3].index)?.name).toBe('布衣(女)');
  });

  it('takes MakeIndexes from reserved blocks of 1000', () => {
    const blocks: number[] = [];
    let seq = 500;
    const w = makeWorld({
      reserveMakeIndexes: (n) => {
        blocks.push(n);
        seq += n;
        return seq - n + 1;
      },
    });
    expect([w.nextMakeIndex(), w.nextMakeIndex()]).toEqual([501, 502]);
    for (let i = 0; i < MAKE_INDEX_BLOCK - 2; i++) w.nextMakeIndex();
    expect([w.nextMakeIndex(), blocks]).toEqual([1501, [1000, 1000]]);
  });
});

describe('death and revival (ObjBase.pas:20765-21071, UsrEngn.pas:576-607)', () => {
  it('a dead player drops the whole bag (belt too) but keeps worn items and gold; the save says HP 0', () => {
    const w = makeWorld();
    const viewer: GameMessage[] = [];
    const p = w.enter({ ...bob, gold: 77, bag: [item(1, STD_POTION_HP), item(2, STD_CANDLE)], useItems: [item(3, STD_CLOTH_M), item(4, STD_SWORD)] },
      { map: '0', x: 40, y: 40, dir: 0 }, () => {}, 0);
    w.enter({ ...bob, name: 'Eve' }, { map: '0', x: 43, y: 40, dir: 0 }, (m) => viewer.push(m), 0);
    run(w, 0, 1100);
    viewer.length = 0;
    p.hp = 0;
    run(w, 1110, 1400);
    expect(p.death).toBe(true);
    const shows = viewer.filter((m) => m.ident === SM_ITEMSHOW).map((m) => decodeString(m.body));
    expect(shows).toEqual(['蜡烛', '金创药(小量)']);
    expect(viewer.findIndex((m) => m.ident === SM_ITEMSHOW)).toBeLessThan(viewer.findIndex((m) => m.ident === SM_NOWDEATH));
    const s = w.snapshot(p);
    expect([s.hp, s.gold, s.bag, s.useItems[U_DRESS]?.makeIndex, s.useItems[U_WEAPON]?.makeIndex]).toEqual([0, 77, [], 3, 4]);
  });

  it('with MIR2_DIE_DROP_BAG off the bag stays', () => {
    const w = makeWorld({ dieDropBag: false });
    const p = w.enter({ ...bob, bag: [item(1, STD_POTION_HP)] }, { map: '0', x: 40, y: 40, dir: 0 }, () => {}, 0);
    p.hp = 0;
    run(w, 0, 300);
    expect([p.death, p.bag.length]).toEqual([true, 1]);
  });

  it('a character saved dead enters at the home point +-2 with HP 14; MP, exp and level stay', () => {
    const w = makeWorld();
    for (let i = 0; i < 20; i++) {
      const p = w.enter({ ...bob, name: `Dead${i}`, hp: 0, mp: 3, exp: 9, level: 1 }, { map: '0', x: 60, y: 60, dir: 0 }, () => {}, 0);
      expect(Math.abs(p.x - 20) <= 2 && Math.abs(p.y - 20) <= 2).toBe(true);
      expect([p.death, p.hp, p.mp, p.exp]).toEqual([false, REVIVE_HP, 3, 9]);
      w.leave(p);
    }
  });
});
```

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/game/death.test.ts b/packages/server/src/game/death.test.ts
index 868cccbf92a911591eb06956fcb4f9324ad91e4c..995c73230698608c51e47c8eb96f4c3213af28f9 100644
--- a/packages/server/src/game/death.test.ts
+++ b/packages/server/src/game/death.test.ts
@@ -12,7 +12,7 @@ import { createRng } from '@mir2/shared/util/rng';
 import { fakeContext } from '../testing/fakeContext';
 import { HEN, SCARECROW } from '../testing/monsterDefs';
 import type { Creature } from './creature';
-import { die, gainExp, PLAYER_RESPAWN_MS } from './death';
+import { die, gainExp } from './death';
 import { Envir } from './envir';
 import { Monster } from './monster';
 import { Player } from './player';
@@ -78,11 +78,17 @@ describe('die (ObjBase.pas:20765-21071)', () => {
     expect([p.exp, looted]).toEqual([9, [other]]);
   });
 
-  it('a dying player gets SM_NOWDEATH too, loses queued actions and gets a respawn time', () => {
+  it('a dying player gets SM_NOWDEATH too, loses queued actions and the potion pools, and scatters the bag first', () => {
     const { p, ctx } = setup();
     p.enqueue(3011, 11, 10, 2, 0);
-    die(ctx, p, 1000, () => {});
-    expect([p.death, p.queue.length, p.respawnAt]).toEqual([true, 0, 1000 + PLAYER_RESPAWN_MS]);
+    p.incHealth = 20;
+    p.incSpell = 5;
+    const scattered: Player[] = [];
+    die(ctx, p, 1000, () => {}, (q) => {
+      scattered.push(q);
+      expect(ctx.refs).toEqual([]);
+    });
+    expect([p.death, p.queue.length, p.incHealth, p.incSpell, scattered]).toEqual([true, 0, 0, 0, [p]]);
     expect(ctx.refs.map((r) => [r.m.ident, r.includeSelf])).toEqual([[SM_NOWDEATH, true]]);
   });
 });
diff --git a/packages/server/src/game/world.m2.test.ts b/packages/server/src/game/world.m2.test.ts
index 02753d14c811d45bcc0da66fed93534446150540..06cf053e3fa3243c1018989d198c0b3a49b5ab39 100644
--- a/packages/server/src/game/world.m2.test.ts
+++ b/packages/server/src/game/world.m2.test.ts
@@ -12,7 +12,6 @@ import { createRng } from '@mir2/shared/util/rng';
 import { makeGameData } from '../data/gameData';
 import { TEST_EXP } from '../testing/fakeContext';
 import { HALF_ORC, HEN, SCARECROW, STD_SWORD } from '../testing/monsterDefs';
-import { PLAYER_RESPAWN_MS } from './death';
 import { SAVE_INTERVAL_MS, SWEEP_INTERVAL_MS } from '../config';
 import { Database } from '../db/database';
 import { CLEAR_FLOOR_ITEM_MS } from './drops';
@@ -107,7 +106,7 @@ describe('World fight (end to end without sockets)', () => {
     expect(b.list.filter((x) => x.ident === SM_DISAPPEAR).map((x) => x.recog)).toEqual([m.id]);
   });
 
-  it('a half-orc kills a weak player; the player respawns at home after 3 s with full HP (M2 rule)', () => {
+  it('a half-orc kills a weak player; the corpse stays (no respawn) and the save says HP 0', () => {
     const w = makeWorld('', 11);
     const a = inbox();
     const p = w.enter({ ...ann, hp: 1 }, { map: '0', x: 50, y: 50, dir: 0 }, a.send, 0);
@@ -117,10 +116,9 @@ describe('World fight (end to end without sockets)', () => {
     expect(p.death).toBe(true);
     expect(a.list.some((x) => x.ident === SM_NOWDEATH && x.recog === p.id)).toBe(true);
     a.list.length = 0;
-    now = run(w, now + 10, now + PLAYER_RESPAWN_MS + 300);
-    expect(p.death).toBe(false);
-    expect([p.hp, Math.abs(p.x - 20) <= 2, Math.abs(p.y - 20) <= 2]).toEqual([19, true, true]);
-    expect(a.list.map((x) => x.ident).slice(0, 2)).toEqual([SM_NEWMAP, SM_LOGON]);
+    now = run(w, now + 10, now + 10_000);
+    expect([p.death, p.hp, a.list.some((x) => x.ident === SM_LOGON)]).toEqual([true, 0, false]);
+    expect(w.snapshot(p).hp).toBe(0);
   });
 
   it('items vanish after ClearDropOnFloorItemTime at the next scan', () => {
diff --git a/packages/server/src/net/session.test.ts b/packages/server/src/net/session.test.ts
index fa32a0d5c0a29f78cc7204a3cca558aeef2f068a..ea85d55b3ccee1327811872927405907a8c8ba0d 100644
--- a/packages/server/src/net/session.test.ts
+++ b/packages/server/src/net/session.test.ts
@@ -159,3 +159,41 @@ describe('Session select and game stages', () => {
     expect([c.s.stage, c.closed]).toEqual(['closed', true]);
   }, 20_000);
 });
+
+describe('Session M3: item messages and Restart', () => {
+  it('CM_SOFTCLOSE saves the character and goes back to character select; the dead come back at home with HP 14', async () => {
+    const env = setup();
+    const c = await loggedIn(env, 'restart');
+    await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
+    const start = await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
+    const id = start[2].recog;
+    env.world.findPlayer('Ann')!.hp = 0;
+    env.tick(300);
+    c.s.flush();
+    expect(env.world.findPlayer('Ann')!.death).toBe(true);
+    expect(await exchange(c, makeMessage(I.CM_SOFTCLOSE))).toEqual([]);
+    expect([c.s.stage, c.closed, env.world.findPlayer('Ann')]).toEqual(['select', false, null]);
+    expect(env.db.getCharacter('restart', 'Ann')!.hp).toBe(0);
+    const q = await exchange(c, makeMessage(I.CM_QUERYCHR));
+    expect(q[0].ident).toBe(I.SM_QUERYCHR);
+    const again = await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
+    expect(again[2].ident).toBe(I.SM_LOGON);
+    expect(again[2].recog).not.toBe(id);
+    const p = env.world.findPlayer('Ann')!;
+    expect([p.hp, Math.abs(p.x - 20) <= 2, Math.abs(p.y - 20) <= 2]).toEqual([14, true, true]);
+  }, 20_000);
+
+  it('routes CM_EAT, CM_DROPITEM, CM_DROPGOLD, CM_TAKEONITEM, CM_TAKEOFFITEM in the game stage', async () => {
+    const env = setup();
+    const c = await loggedIn(env, 'items');
+    await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
+    await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
+    const name = encodeString('x');
+    expect(idents(await exchange(c, makeMessage(I.CM_EAT, { recog: 5 }, name)))).toEqual([I.SM_EAT_FAIL]);
+    expect(idents(await exchange(c, makeMessage(I.CM_DROPITEM, { recog: 5 }, name)))).toEqual([I.SM_DROPITEM_FAIL]);
+    expect(idents(await exchange(c, makeMessage(I.CM_TAKEONITEM, { recog: 5, param: 1 }, name)))).toEqual([I.SM_TAKEON_FAIL]);
+    expect(idents(await exchange(c, makeMessage(I.CM_TAKEOFFITEM, { recog: 5, param: 1 }, name)))).toEqual([I.SM_TAKEOFF_FAIL]);
+    expect(await exchange(c, makeMessage(I.CM_DROPGOLD, { recog: 5 }))).toEqual([]);
+    expect(c.s.stage).toBe('game');
+  }, 20_000);
+});
PATCH
```

- [ ] **Step 2: Run the tests to see them fail**

Run: `npx vitest run packages/server/src/game/world.m3.test.ts packages/server/src/net/session.test.ts`
Expected: FAIL (`w.starterItems is not a function`; the dead player does not come back with HP 14).

- [ ] **Step 3: Write death, revival, session and server changes**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/server/src/game/death.ts b/packages/server/src/game/death.ts
index c187f1e158a9a44334a87cc000814b3fed70d710..b2f28698b841de32746bd4d642c833e793025991 100644
--- a/packages/server/src/game/death.ts
+++ b/packages/server/src/game/death.ts
@@ -12,11 +12,6 @@ import { healthSpellChanged } from './life';
 import { Monster } from './monster';
 import { Player } from './player';
 
-/**
- * M2 temporary rule (until M3 ports revival): a dead player respawns at the home point with full HP/MP after this
- * delay. Delphi has no revive message; the player relogs and lands at the home point (UsrEngn.pas:576-607).
- */
-export const PLAYER_RESPAWN_MS = 3000;
 /** GeeM2 Exps.ini KillMonExpMultiple and m_nKillMonExpRate (100 %) (ObjBase.pas:1828-1842). */
 export const KILL_MON_EXP_MULTIPLE = 1;
 
@@ -73,14 +68,18 @@ export function deathMessage(ident: number, c: Creature): GameMessage {
 
 /** Drops a dead monster's bag and gold, owned by `owner` (drops.ts). */
 export type LootFn = (m: Monster, owner: Player | null, now: number) => void;
+/** Drops a dead player's bag (ScatterBagItems, drops.ts). */
+export type ScatterFn = (p: Player, now: number) => void;
 
 /**
  * TBaseObject.Die. Monster killed with a last hitter: exp to the exp hitter (first hitter, 6 s window) or else the last
- * hitter, if it is a player. Non-animals then drop their items and gold, owned by the exp hitter. Everyone in range
- * (the dying player too) gets SM_NOWDEATH. A player schedules the M2 respawn. No exp loss, no item drops for players
- * (their bag scatter, DieScatterBag, is M3).
+ * hitter, if it is a player. Non-animals then drop their items and gold, owned by the exp hitter. A dead player keeps
+ * its worn items and gold (GeeM2 KillByMonstDropUseItem=0, KillByHumanDropUseItem=0, DieDropGold=0) and loses the whole
+ * bag through `scatter` when DieScatterBag is on (ObjBase.pas:20990-21025; the caller passes null when it is off).
+ * The potion pools empty (20790-20792). Everyone in range (the dying player too) gets SM_NOWDEATH. No exp loss from
+ * monsters. The player stays dead until it leaves the game (Restart); the next login puts it at home (world.ts enter).
  */
-export function die(ctx: GameContext, c: Creature, now: number, loot: LootFn): void {
+export function die(ctx: GameContext, c: Creature, now: number, loot: LootFn, scatter: ScatterFn | null = null): void {
   c.death = true;
   c.deathTick = now;
   if (c instanceof Monster && c.lastHiter) {
@@ -92,9 +91,11 @@ export function die(ctx: GameContext, c: Creature, now: number, loot: LootFn): v
   if (c instanceof Monster && !c.animal) {
     loot(c, c.expHitter instanceof Player ? c.expHitter : null, now);
   }
-  ctx.sendRef(c, deathMessage(SM_NOWDEATH, c), true);
   if (c instanceof Player) {
     c.queue.length = 0;
-    c.respawnAt = now + PLAYER_RESPAWN_MS;
+    c.incHealth = 0;
+    c.incSpell = 0;
+    scatter?.(c, now);
   }
+  ctx.sendRef(c, deathMessage(SM_NOWDEATH, c), true);
 }
diff --git a/packages/server/src/game/drops.ts b/packages/server/src/game/drops.ts
index fd1f6f40200574fe08319d8503895db7e8dfe605..1296796a989f9e70eb7978a55756e2e7b7436065 100644
--- a/packages/server/src/game/drops.ts
+++ b/packages/server/src/game/drops.ts
@@ -118,6 +118,18 @@ export function scatterLoot(ctx: GameContext, m: Monster, owner: Player | null,
   }
 }
 
+/**
+ * ScatterBagItems (ObjBase.pas:20598-20648) for a dead player: every bag item from the last one, DropItemDown(range 3,
+ * no owner). Items that find no cell stay in the bag. No message to the player (its client list is stale until the
+ * next login).
+ */
+export function scatterBagItems(ctx: GameContext, p: Player, now: number): void {
+  for (let i = p.bag.length - 1; i >= 0; i--) {
+    if (dropItemDown(ctx, p, p.bag[i], null, now)) p.bag.splice(i, 1);
+  }
+  p.weight = p.bagWeight();
+}
+
 /**
  * ClientPickUpItem: only the first item on the player's own cell. The owner lock ends after FloorItemCanPickUpTime
  * (groups come with M5). Gold: IncGold up to HumanMaxGold, SM_ITEMHIDE to everyone in range, SM_GOLDCHANGED.
diff --git a/packages/server/src/game/player.ts b/packages/server/src/game/player.ts
index eb7b43798be2ccdd3f56cdd54aa2cc76692a123c..56317aa5984a794fb97ee45a418b7423b9b628a0 100644
--- a/packages/server/src/game/player.ts
+++ b/packages/server/src/game/player.ts
@@ -103,8 +103,6 @@ export class Player extends Creature {
   perSpell = 5;
   /** m_dwIncHealthSpellTick. */
   incHealthSpellTick: number;
-  /** M2 temporary death rule: the game time of the respawn (0 = none pending). */
-  respawnAt = 0;
 
   constructor(
     id: number,
diff --git a/packages/server/src/game/world.ts b/packages/server/src/game/world.ts
index 31d33ee2280fb0dee772d197dced40a002aa911e..e5369962bc954f409396d13be10a99b17af5a255 100644
--- a/packages/server/src/game/world.ts
+++ b/packages/server/src/game/world.ts
@@ -3,8 +3,8 @@
 // view scans), then monsters every ProcessMonstersTime (spawns, then each monster's Run).
 import { walkGridFromMap } from '@mir2/shared/game/movement';
 import { levelExp, parseExpsIni } from '@mir2/shared/game/levels';
-import { getRandXY, mapRandomXY } from '@mir2/shared/game/items';
-import { placeMonster } from '@mir2/shared/game/spawns';
+import { getRandXY, MAX_BAG_ITEMS, mapRandomXY } from '@mir2/shared/game/items';
+import { placeMonster, type UserItem } from '@mir2/shared/game/spawns';
 import type { MirMap } from '@mir2/shared/map/mapFile';
 import { encodeItemList } from '@mir2/shared/protocol/bodies';
 import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
@@ -22,11 +22,11 @@ import type { GameContext } from './context';
 import type { Creature } from './creature';
 import { abilityMessage, deathMessage, die, subAbilityMessage } from './death';
 import {
-  CLEAR_FLOOR_ITEM_MS, FLOOR_ITEM_OWNER_MS, itemHideMessage, itemShowMessage, scatterLoot, toClientItem,
+  CLEAR_FLOOR_ITEM_MS, FLOOR_ITEM_OWNER_MS, itemHideMessage, itemShowMessage, scatterBagItems, scatterLoot, toClientItem,
 } from './drops';
 import { incHealthSpellRun } from './consume';
 import { Envir } from './envir';
-import { charStatusMessage, useItemsMessage } from './equipment';
+import { addItemMessage, charStatusMessage, useItemsMessage, weightChanged } from './equipment';
 import { baseRun, healthSpellChanged, type LifeHost } from './life';
 import type { MapItem } from './mapItem';
 import { Monster, processMonster } from './monster';
@@ -55,8 +55,12 @@ export interface WorldOptions {
   data?: GameData;
   /** Maps whose mongen lines spawn (decision: map 0 only). Empty or absent = no spawns. */
   spawnMaps?: readonly string[];
-  /** The highest MakeIndex already used (Database.maxMakeIndex). */
+  /** The highest MakeIndex already used (tests; the server uses reserveMakeIndexes). */
   makeIndexStart?: number;
+  /** Reserves a block of MakeIndexes in the database and returns the first (Database.reserveMakeIndexes). */
+  reserveMakeIndexes?(count: number): number;
+  /** DieScatterBag (GeeM2 !setup.txt:813 = 1): a dead player drops the whole bag. Default true; env MIR2_DIE_DROP_BAG. */
+  dieDropBag?: boolean;
   /** Writes one character (one transaction). Called every SAVE_INTERVAL_MS per player and after a level-up. */
   save?(name: string, s: CharacterSave): void;
   log?(line: string): void;
@@ -68,6 +72,13 @@ export interface SpawnOverrides {
   gold?: number;
 }
 
+/** MakeIndexes reserved per database write. */
+export const MAKE_INDEX_BLOCK = 1000;
+/** UsrEngn.pas:600: a player who logs in dead comes back with this HP. */
+export const REVIVE_HP = 14;
+/** M2Share.pas:1615-1619 sCandle, sBasicDrug, sWoodenSword, sClothsMan, sClothsWoman (GeeM2 !setup.txt:3462-3466). */
+export const STARTER_ITEMS = { candle: '蜡烛', drug: '金创药(小量)', sword: '木剑', clothMan: '布衣(男)', clothWoman: '布衣(女)' } as const;
+
 const NO_DATA = (): GameData =>
   makeGameData({ monsters: [], stdItems: [], exp: parseExpsIni('Level1=100\nLevel2=200\nLevel3=300\nLevel4=400\n') });
 
@@ -92,6 +103,7 @@ export class World implements GameContext, LifeHost {
   private nextId = 1;
   private itemId = 1;
   private makeIndex: number;
+  private makeIndexLimit = 0;
   private delayed: Delayed[] = [];
   private delayedSeq = 0;
   private processMonstersTick = Number.NEGATIVE_INFINITY;
@@ -135,10 +147,33 @@ export class World implements GameContext, LifeHost {
     return this.itemId++;
   }
 
+  /** GetItemNumber (M2Share.pas:3610-3618) from blocks reserved in the database (meta item_seq), so a restart never reuses one. */
   nextMakeIndex(): number {
+    const reserve = this.opts.reserveMakeIndexes;
+    if (!reserve) return ++this.makeIndex;
+    if (this.makeIndex >= this.makeIndexLimit) {
+      const first = reserve(MAKE_INDEX_BLOCK);
+      this.makeIndex = first - 1;
+      this.makeIndexLimit = first + MAKE_INDEX_BLOCK - 1;
+    }
     return ++this.makeIndex;
   }
 
+  /** A new item by name (CopyToUserItemFromName, UsrEngn.pas:1609-1632): Dura = DuraMax, a new MakeIndex. */
+  makeItem(name: string): UserItem | null {
+    const std = this.data.stdItems.get(name);
+    return std ? { makeIndex: this.nextMakeIndex(), index: std.index, dura: std.duraMax, duraMax: std.duraMax } : null;
+  }
+
+  /** TPlayObject.UserLogon m_boNewHuman (ObjBase.pas:16400-16427): candle, small HP potion, wooden sword, cloth. */
+  starterItems(sex: number): UserItem[] {
+    const s = STARTER_ITEMS;
+    return [s.candle, s.drug, s.sword, sex === 0 ? s.clothMan : s.clothWoman].flatMap((n) => {
+      const it = this.makeItem(n);
+      return it ? [it] : [];
+    });
+  }
+
   later(at: number, fn: (now: number) => void): void {
     this.delayed.push({ at, seq: this.delayedSeq++, fn });
   }
@@ -155,12 +190,17 @@ export class World implements GameContext, LifeHost {
     let x = saved.x;
     let y = saved.y;
     let character = ch;
-    if (mapName === '' || ch.hp === 0) {
-      // GetRandHomeX/Y (UsrEngn.pas:2484-2492). A character saved dead goes home with full HP (M2 rule).
+    if (ch.hp === 0) {
+      // UsrEngn.pas:576-607: saved dead -> the home map at HomeX-2+Random(5), HomeY-2+Random(5) with HP 14; MP stays.
+      mapName = home.map;
+      x = home.x - 2 + rng.random(5);
+      y = home.y - 2 + rng.random(5);
+      character = { ...ch, hp: REVIVE_HP };
+    } else if (mapName === '') {
+      // A new character: GetRandHomeX/Y (UsrEngn.pas:2484-2492).
       mapName = home.map;
       x = home.x - 2 + rng.random(3);
       y = home.y - 2 + rng.random(3);
-      if (ch.hp === 0) character = { ...ch, hp: -1, mp: -1 };
     }
     let env: Envir<Creature>;
     try {
@@ -280,6 +320,25 @@ export class World implements GameContext, LifeHost {
     return m;
   }
 
+  /** Test hook only (MIR2_TEST_HOOKS): set HP (alive players) and tell the client. */
+  testSetHp(p: Player, hp: number): void {
+    if (p.death) return;
+    p.hp = Math.min(hp, p.maxHp);
+    healthSpellChanged(p);
+  }
+
+  /** Test hook only (MIR2_TEST_HOOKS): a new item in the bag with SM_ADDITEM and SM_WEIGHTCHANGED. */
+  testGiveItem(p: Player, name: string): boolean {
+    if (p.bag.length >= MAX_BAG_ITEMS) return false;
+    const it = this.makeItem(name);
+    if (!it) return false;
+    p.bag.push(it);
+    const add = addItemMessage(p, it);
+    if (add) p.send(add);
+    weightChanged(p);
+    return true;
+  }
+
   findPlayer(name: string): Player | null {
     for (const p of this.players) if (p.name.toLowerCase() === name.toLowerCase()) return p;
     return null;
@@ -313,7 +372,6 @@ export class World implements GameContext, LifeHost {
   }
 
   private runPlayer(p: Player, now: number): void {
-    if (p.death && p.respawnAt > 0 && now >= p.respawnAt) this.respawn(p, now);
     baseRun(this, p, now);
     incHealthSpellRun(p, now);
   }
@@ -322,7 +380,8 @@ export class World implements GameContext, LifeHost {
   die(c: Creature, now: number): void {
     const receiver = c instanceof Monster ? (c.expHitter ?? c.lastHiter) : null;
     const levelBefore = receiver instanceof Player ? receiver.level : 0;
-    die(this, c, now, (m, owner, t) => scatterLoot(this, m, owner, t));
+    const scatter = this.opts.dieDropBag === false ? null : (p: Player, t: number) => scatterBagItems(this, p, t);
+    die(this, c, now, (m, owner, t) => scatterLoot(this, m, owner, t), scatter);
     // A level-up is saved at once, so a crash cannot lose it.
     if (receiver instanceof Player && receiver.level !== levelBefore && this.players.has(receiver)) {
       this.guarded('save', () => this.savePlayer(receiver, now));
@@ -337,43 +396,6 @@ export class World implements GameContext, LifeHost {
     this.forget(c);
   }
 
-  /**
-   * M2 temporary death rule (until M3 ports revival): back to the home point (HomeX-2+Random(5), UsrEngn.pas:576-607)
-   * with full HP/MP. Viewers see the corpse vanish; the player gets the logon sequence again (its client clears the scene).
-   */
-  respawn(p: Player, now: number): void {
-    const { home, rng } = this.opts;
-    p.respawnAt = 0;
-    this.forget(p);
-    let env = this.envir(home.map);
-    let x = home.x - 2 + rng.random(5);
-    let y = home.y - 2 + rng.random(5);
-    if (!env.canWalk(x, y)) {
-      x = home.x;
-      y = home.y;
-    }
-    if (env !== p.envir) {
-      p.envir.remove(p);
-      p.envir = env;
-      env.add(p);
-    }
-    env = p.envir;
-    env.relocate(p, x, y);
-    p.death = false;
-    p.hp = p.maxHp;
-    p.mp = p.maxMp;
-    p.target = null;
-    p.lastHiter = null;
-    p.expHitter = null;
-    p.hpmpTick = now;
-    p.visible.clear();
-    p.known.clear();
-    p.knownItems.clear();
-    p.searchTick = Number.NEGATIVE_INFINITY;
-    this.sendLogon(p);
-    healthSpellChanged(p);
-  }
-
   /**
    * SpaceMove (ObjBase.pas:4359-4460) inside one server: GetRandXY from (x, y) (MapRandomMove when x and y are null),
    * off the old cell, viewers forget the player, then the client gets SM_NEWMAP + SM_LOGON + SM_USERNAME (it clears its
diff --git a/packages/server/src/main.ts b/packages/server/src/main.ts
index f223ff05bb433d7ca5bbc82869edef07ce823d95..b227d12a0715ad01c17879737c4ed88a744303b8 100644
--- a/packages/server/src/main.ts
+++ b/packages/server/src/main.ts
@@ -1,6 +1,7 @@
 // Game server entry. Env: MIR2_PORT (7000), MIR2_DB (data/mir2.sqlite; ':memory:' for tests),
 // MIR2_MAP_DIR (GeeM2 maps), MIR2_DATA_DIR (GeeM2 game data), MIR2_SEED (RNG seed),
-// MIR2_MONGEN=off (no spawns from mongen.txt), MIR2_TEST_HOOKS=1 (TEST ONLY: POST /test/spawn).
+// MIR2_MONGEN=off (no spawns from mongen.txt), MIR2_TEST_HOOKS=1 (TEST ONLY: POST /test/spawn, /test/player),
+// MIR2_DIE_DROP_BAG=0 (a dead player keeps the bag; default 1 = GeeM2 DieScatterBag).
 import { mkdirSync } from 'node:fs';
 import path from 'node:path';
 import { DEFAULT_DATA_DIR, DEFAULT_DB_PATH, DEFAULT_MAP_DIR, DEFAULT_PORT } from './config';
@@ -14,7 +15,8 @@ const dataDir = process.env.MIR2_DATA_DIR ?? DEFAULT_DATA_DIR;
 const data = loadGameData(dataDir);
 const spawnMaps = process.env.MIR2_MONGEN === 'off' ? [] : ['0'];
 const testHooks = process.env.MIR2_TEST_HOOKS === '1';
-if (testHooks) console.log('WARNING: MIR2_TEST_HOOKS=1: the test-only spawn endpoint is on');
+if (testHooks) console.log('WARNING: MIR2_TEST_HOOKS=1: the test-only endpoints /test/spawn and /test/player are on');
+const dieDropBag = process.env.MIR2_DIE_DROP_BAG !== '0';
 
 const server = await createGameServer({
   port: Number(process.env.MIR2_PORT ?? DEFAULT_PORT),
@@ -24,8 +26,10 @@ const server = await createGameServer({
   data,
   spawnMaps,
   testHooks,
+  dieDropBag,
 });
 console.log(`game data ${dataDir}: ${data.monsters.size} monsters, ${data.stdItems.size} items; spawn maps: ${spawnMaps.join(',') || 'none'}`);
+console.log(`a dead player ${dieDropBag ? 'drops' : 'keeps'} the bag (MIR2_DIE_DROP_BAG)`);
 console.log(`mir2 server: ws://localhost:${server.port}/ws  (db ${dbPath})`);
 
 for (const signal of ['SIGINT', 'SIGTERM'] as const) {
diff --git a/packages/server/src/net/server.ts b/packages/server/src/net/server.ts
index a290435861d895975e8c2d0a3b35000abf8251b5..a34f8468fe42c16726888e8d455cdc36d1a7ec62 100644
--- a/packages/server/src/net/server.ts
+++ b/packages/server/src/net/server.ts
@@ -25,8 +25,10 @@ export interface GameServerOptions {
   data?: GameData;
   /** Maps whose mongen lines spawn ([] = no spawns). */
   spawnMaps?: readonly string[];
-  /** TEST ONLY (MIR2_TEST_HOOKS=1): enables POST /test/spawn. Off by default. */
+  /** TEST ONLY (MIR2_TEST_HOOKS=1): enables POST /test/spawn and POST /test/player. Off by default. */
   testHooks?: boolean;
+  /** DieScatterBag (default true = GeeM2): a dead player drops the bag. Env MIR2_DIE_DROP_BAG=0 turns it off. */
+  dieDropBag?: boolean;
   log?: (line: string) => void;
 }
 
@@ -40,6 +42,13 @@ export interface TestSpawnRequest {
   gold?: number;
 }
 
+/** TEST ONLY: body of POST /test/player. Sets the player's HP and/or gives items by StdItems name. */
+export interface TestPlayerRequest {
+  player: string;
+  hp?: number;
+  give?: string[];
+}
+
 async function readJson(req: IncomingMessage): Promise<unknown> {
   const chunks: Buffer[] = [];
   let size = 0;
@@ -76,7 +85,8 @@ export async function createGameServer(o: GameServerOptions): Promise<GameServer
     rng: createRng(o.seed ?? Date.now()),
     data: o.data,
     spawnMaps: o.spawnMaps,
-    makeIndexStart: db.maxMakeIndex(),
+    reserveMakeIndexes: (n) => db.reserveMakeIndexes(n),
+    dieDropBag: o.dieDropBag,
     save: (name, snapshot) => db.saveCharacter(name, snapshot),
     log,
   });
@@ -105,11 +115,32 @@ export async function createGameServer(o: GameServerOptions): Promise<GameServer
     log(`TEST HOOK: spawned ${m.name} ${m.id} at ${m.x},${m.y} for ${p.name}`);
     reply(res, 200, { id: m.id, x: m.x, y: m.y });
   };
+  /** TEST ONLY: POST /test/player (enabled by testHooks / MIR2_TEST_HOOKS=1). */
+  const testPlayer = async (req: IncomingMessage, res: ServerResponse): Promise<void> => {
+    const from = req.socket.remoteAddress ?? '';
+    if (!LOOPBACK.has(from)) return reply(res, 403, { error: 'test hooks accept local requests only' });
+    const r = (await readJson(req)) as TestPlayerRequest;
+    const p = world.findPlayer(String(r.player));
+    if (!p) return reply(res, 404, { error: 'no such player' });
+    if (r.hp !== undefined) {
+      if (!Number.isInteger(r.hp) || r.hp < 1) return reply(res, 400, { error: 'hp must be an integer >= 1' });
+      world.testSetHp(p, r.hp);
+    }
+    for (const name of r.give ?? []) {
+      if (!world.testGiveItem(p, String(name))) return reply(res, 400, { error: `cannot give ${name}` });
+    }
+    log(`TEST HOOK: player ${p.name} hp ${p.hp}, bag ${p.bag.length}`);
+    reply(res, 200, { hp: p.hp, bag: p.bag.length });
+  };
   const http = createServer((req, res) => {
     if (o.testHooks && req.method === 'POST' && req.url === '/test/spawn') {
       testSpawn(req, res).catch((e: unknown) => reply(res, 400, { error: String(e) }));
       return;
     }
+    if (o.testHooks && req.method === 'POST' && req.url === '/test/player') {
+      testPlayer(req, res).catch((e: unknown) => reply(res, 400, { error: String(e) }));
+      return;
+    }
     res.writeHead(404);
     res.end();
   });
diff --git a/packages/server/src/net/session.ts b/packages/server/src/net/session.ts
index 1f8bfa3a5e0016bb599ca5dc12c1f462451a6ea2..4e8c56e9d8655c80af93453a2f23d2c1c55b1d5e 100644
--- a/packages/server/src/net/session.ts
+++ b/packages/server/src/net/session.ts
@@ -5,8 +5,8 @@ import { CREATE_HAIR_STYLES } from '@mir2/shared/game/feature';
 import { isValidAccountName, isValidCharName, isValidPassword, MAX_CHARACTERS_PER_ACCOUNT } from '@mir2/shared/game/rules';
 import { decodeBatch, encodeBatch, makeMessage, ProtocolError, type GameMessage } from '@mir2/shared/protocol/codec';
 import {
-  CM_ADDNEWUSER, CM_BIGHIT, CM_DELCHR, CM_HEAVYHIT, CM_HIT, CM_IDPASSWORD, CM_NEWCHR, CM_PICKUP, CM_QUERYCHR, CM_RUN,
-  CM_SELCHR, CM_TURN, CM_WALK,
+  CM_ADDNEWUSER, CM_BIGHIT, CM_DELCHR, CM_DROPGOLD, CM_DROPITEM, CM_EAT, CM_HEAVYHIT, CM_HIT, CM_IDPASSWORD, CM_NEWCHR,
+  CM_PICKUP, CM_QUERYCHR, CM_RUN, CM_SELCHR, CM_SOFTCLOSE, CM_TAKEOFFITEM, CM_TAKEONITEM, CM_TURN, CM_WALK,
   SM_DELCHR_FAIL, SM_DELCHR_SUCCESS, SM_NEWCHR_FAIL, SM_NEWCHR_SUCCESS, SM_NEWID_FAIL, SM_NEWID_SUCCESS,
   SM_PASSOK_SELECTSERVER, SM_PASSWD_FAIL, SM_QUERYCHR, SM_STARTFAIL, SM_STARTPLAY,
 } from '@mir2/shared/protocol/idents';
@@ -16,6 +16,9 @@ import {
 import { hashPassword, verifyPassword } from '../auth/password';
 import { LOGIN_LOCK_ERRORS, LOGIN_LOCK_MS } from '../config';
 import type { Database } from '../db/database';
+import { clientUseItems } from '../game/consume';
+import { clientDropGold, clientDropItem } from '../game/drops';
+import { clientTakeOffItems, clientTakeOnItems } from '../game/equipment';
 import type { Player } from '../game/player';
 import type { World } from '../game/world';
 
@@ -92,21 +95,25 @@ export class Session {
   close(reason: string): void {
     if (this.stage === 'closed') return;
     this.stage = 'closed';
-    if (this.player) {
-      const player = this.player;
-      this.player = null;
-      try {
-        this.d.db.saveCharacter(player.name, this.d.world.leave(player));
-      } catch (e) {
-        this.d.log(`save position of ${player.name}: ${e instanceof Error ? (e.stack ?? e.message) : String(e)}`);
-      }
-    }
+    this.leaveGame();
     if (this.account && this.d.registry.get(this.account) === this) this.d.registry.delete(this.account);
     this.outbox = [];
     this.d.log(`session ${this.account || '-'} closed: ${reason}`);
     this.d.transport.close();
   }
 
+  /** The player leaves the world and is saved (UsrEngn.pas:978-991). */
+  private leaveGame(): void {
+    if (!this.player) return;
+    const player = this.player;
+    this.player = null;
+    try {
+      this.d.db.saveCharacter(player.name, this.d.world.leave(player));
+    } catch (e) {
+      this.d.log(`save of ${player.name}: ${e instanceof Error ? (e.stack ?? e.message) : String(e)}`);
+    }
+  }
+
   private fail(e: unknown): void {
     const malformed = e instanceof ProtocolError;
     const text = e instanceof Error ? (malformed ? e.message : (e.stack ?? e.message)) : String(e);
@@ -130,6 +137,37 @@ export class Session {
         if (m.ident === CM_SELCHR) return this.selChr(m);
         return;
       case 'game': {
+        const p = this.player;
+        const now = this.d.now();
+        switch (m.ident) {
+          // ClMain.pas:3605-3643: Recog = MakeIndex, Param = slot, body = the item name.
+          case CM_TAKEONITEM:
+            if (p) clientTakeOnItems(this.d.world, p, m.param, m.recog, decodeString(m.body));
+            return;
+          case CM_TAKEOFFITEM:
+            if (p) clientTakeOffItems(this.d.world, p, m.param, m.recog, decodeString(m.body));
+            return;
+          case CM_EAT:
+            decodeString(m.body);
+            if (p) clientUseItems(this.d.world, p, m.recog, now);
+            return;
+          case CM_DROPITEM:
+            if (p) clientDropItem(this.d.world, p, m.recog, decodeString(m.body), now);
+            return;
+          case CM_DROPGOLD:
+            // ClMain.pas SendDropGold: Recog = amount.
+            decodeEmpty(m.body);
+            if (p) clientDropGold(this.d.world, p, m.recog, now);
+            return;
+          case CM_SOFTCLOSE:
+            // ObjBase.pas:4751-4755 + UsrEngn.pas:978-991: save, leave the world; the client goes back to character select.
+            decodeEmpty(m.body);
+            this.leaveGame();
+            this.stage = 'select';
+            return;
+          default:
+            break;
+        }
         if (m.ident === CM_PICKUP) {
           // ClMain.pas:3613-3619 SendPickup: Param = x, Tag = y.
           decodeEmpty(m.body);
@@ -227,7 +265,10 @@ export class Session {
     if (this.d.db.characterExists(name)) return fail(2);
     if (this.d.db.countCharacters(this.account) >= MAX_CHARACTERS_PER_ACCOUNT) return fail(3);
     try {
-      this.d.db.createCharacter({ name, account: this.account, job: req.job, sex: req.sex, hair: req.hair }, this.d.wallClock());
+      // The starter items (ObjBase.pas:16400-16427) are made with the character, in the same transaction.
+      this.d.db.createCharacter(
+        { name, account: this.account, job: req.job, sex: req.sex, hair: req.hair }, this.d.wallClock(), this.d.world.starterItems(req.sex),
+      );
     } catch (e) {
       this.d.log(`create character ${name}: ${(e as Error).message}`);
       return fail(4);
PATCH
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/server && npm run typecheck`
Expected: `Test Files  20 passed (20)`, `Tests  121 passed (121)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/server/src
git commit -m "server: Delphi death and revival (no respawn, bag scatter, home with HP 14), CM_SOFTCLOSE, item messages in the session, starter items, test-only player hook"
```

---

### Task 10: M3 simulation with fake clients (`server`)

**Files:**
- Test: `packages/server/src/net/server.m3.test.ts`

Two WebSocket clients against the real server loop: a new warrior has the four starter items, wears the sword and
the cloth (the other client gets two `SM_FEATURECHANGED` with dress 2 and weapon 2), drinks the small HP potion at
5 HP (10, 15, 19), dies next to a test-spawned half-orc with 1 HP (the candle drops, the viewer gets `SM_ITEMSHOW`),
sends `CM_SOFTCLOSE`, selects the character again and comes back at home ±2 with HP 14, the worn items and an empty bag.

- [ ] **Step 1: Write the test**

Write `packages/server/src/net/server.m3.test.ts` (full content):

```ts
// M3 simulation: fake WebSocket clients against the real server loop (10 ms ticks, real time).
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { dressOf, weaponOf } from '@mir2/shared/game/feature';
import { U_DRESS, U_WEAPON } from '@mir2/shared/game/items';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { decodeAbility, decodeItemList, decodeUseItems, type ClientItem } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import { decodeString, encodeCredentials, encodeNewChar, encodeString } from '@mir2/shared/protocol/messages';
import { makeLong } from '@mir2/shared/util/delphi';
import { makeGameData } from '../data/gameData';
import { FakeClient } from '../testing/fakeClient';
import { ALL_TEST_ITEMS, HALF_ORC } from '../testing/monsterDefs';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;
let url: string;
let base: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-sim3-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(60, 60));
  const data = makeGameData({ monsters: [HALF_ORC], stdItems: [...ALL_TEST_ITEMS], exp: parseExpsIni('Level1=100\nLevel2=200\n') });
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 30, y: 30 }, seed: 33, log: () => {},
    data, spawnMaps: [], testHooks: true,
  });
  url = `ws://127.0.0.1:${server.port}/ws`;
  base = `http://127.0.0.1:${server.port}`;
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

interface Entered {
  id: number;
  bag: ClientItem[];
}

/** Selects the character and reads the logon messages up to SM_BAGITEMS. */
async function select(c: FakeClient, name: string): Promise<Entered> {
  c.send(makeMessage(I.CM_SELCHR, {}, encodeString(name)));
  const logon = await c.take((m) => m.ident === I.SM_LOGON);
  const bag = await c.take((m) => m.ident === I.SM_BAGITEMS);
  return { id: logon.recog, bag: decodeItemList(bag.body) };
}

async function enter(c: FakeClient, account: string, name: string): Promise<Entered> {
  c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
  c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
  c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair: 3, job: 0, sex: 0 })));
  await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
  return select(c, name);
}

async function hook(pathName: string, body: object): Promise<void> {
  const r = await fetch(base + pathName, { method: 'POST', body: JSON.stringify(body) });
  expect(r.status).toBe(200);
}

const byName = (bag: ClientItem[], name: string): ClientItem => bag.find((i) => i.name === name)!;

describe('M3 simulation (fake clients)', () => {
  it('equip, eat, die, Restart: others see the new look; the bag drops; the player comes back at home with HP 14', async () => {
    const a = await FakeClient.connect(url);
    const b = await FakeClient.connect(url);
    const me = await enter(a, 'simchar1', 'Hugo');
    expect(me.bag.map((i) => i.name)).toEqual(['蜡烛', '金创药(小量)', '木剑', '布衣(男)']);
    await enter(b, 'simchar2', 'Ivan');
    await b.take((m) => m.ident === I.SM_TURN && m.recog === me.id, 3000).catch(() => null);

    // Wear the sword and the cloth: SM_TAKEON_OK to the wearer, SM_FEATURECHANGED to the viewer.
    for (const [slot, name] of [[U_WEAPON, '木剑'], [U_DRESS, '布衣(男)']] as const) {
      a.send(makeMessage(I.CM_TAKEONITEM, { recog: byName(me.bag, name).makeIndex, param: slot }, encodeString(name)));
      await a.take((m) => m.ident === I.SM_TAKEON_OK);
    }
    const ability = await a.take((m) => m.ident === I.SM_ABILITY && decodeAbility(m.body).ac.hi === 2);
    expect(decodeAbility(ability.body).dc).toEqual({ lo: 3, hi: 6 });
    let feature = 0;
    for (let i = 0; i < 2; i++) {
      const f = await b.take((m) => m.ident === I.SM_FEATURECHANGED && m.recog === me.id);
      feature = makeLong(f.param, f.tag) >>> 0;
    }
    expect([dressOf(feature), weaponOf(feature)]).toEqual([2, 2]);

    // Drink the small HP potion at 5 HP: the pool heals 5 HP per step.
    await hook('/test/player', { player: 'Hugo', hp: 5 });
    await a.take((m) => m.ident === I.SM_HEALTHSPELLCHANGED && m.param === 5);
    a.send(makeMessage(I.CM_EAT, { recog: byName(me.bag, '金创药(小量)').makeIndex }, encodeString('金创药(小量)')));
    await a.take((m) => m.ident === I.SM_EAT_OK);
    await a.take((m) => m.ident === I.SM_HEALTHSPELLCHANGED && m.param === 10, 3000);
    // 10, 15, then 19 = full: the pool empties (ObjBase.pas:3845-3853).
    await a.take((m) => m.ident === I.SM_HEALTHSPELLCHANGED && m.param === 19, 3000);

    // Die next to a half-orc with 1 HP: the candle (the rest of the bag) drops; the corpse stays.
    await hook('/test/player', { player: 'Hugo', hp: 1 });
    const r = await fetch(`${base}/test/spawn`, { method: 'POST', body: JSON.stringify({ player: 'Hugo', monster: '半兽人', dx: 1, dy: 0 }) });
    expect(r.status).toBe(200);
    await a.take((m) => m.ident === I.SM_NOWDEATH && m.recog === me.id, 30_000);
    const show = await b.take((m) => m.ident === I.SM_ITEMSHOW, 3000);
    expect(decodeString(show.body)).toBe('蜡烛');

    // Restart: CM_SOFTCLOSE, the character list, select again.
    a.send(makeMessage(I.CM_SOFTCLOSE), makeMessage(I.CM_QUERYCHR));
    await a.take((m) => m.ident === I.SM_QUERYCHR);
    a.received.length = 0;
    a.send(makeMessage(I.CM_SELCHR, {}, encodeString('Hugo')));
    const logon = await a.take((m) => m.ident === I.SM_LOGON);
    expect([Math.abs(logon.param - 30) <= 2, Math.abs(logon.tag - 30) <= 2]).toEqual([true, true]);
    const ab = decodeAbility((await a.take((m) => m.ident === I.SM_ABILITY)).body);
    expect(ab.hp).toBe(14);
    const worn = decodeUseItems((await a.take((m) => m.ident === I.SM_SENDUSEITEMS)).body);
    expect(worn.map((u) => [u.slot, u.item.name])).toEqual([[U_DRESS, '布衣(男)'], [U_WEAPON, '木剑']]);
    expect(decodeItemList((await a.take((m) => m.ident === I.SM_BAGITEMS)).body)).toEqual([]);
    await a.close();
    await b.close();
  }, 60_000);

  it('the player test hook gives items and refuses an unknown player', async () => {
    const c = await FakeClient.connect(url);
    await enter(c, 'simchar3', 'Jack');
    await hook('/test/player', { player: 'Jack', give: ['太阳水'] });
    const add = await c.take((m) => m.ident === I.SM_ADDITEM);
    expect(decodeItemList(new Uint8Array([1, ...add.body]))[0].name).toBe('太阳水');
    const r = await fetch(`${base}/test/player`, { method: 'POST', body: JSON.stringify({ player: 'nobody', hp: 3 }) });
    expect(r.status).toBe(404);
    await c.close();
  });
});
```

- [ ] **Step 2: Run it**

Run: `npx vitest run packages/server/src/net/server.m3.test.ts`
Expected: `Tests  2 passed (2)` in about 13 s (the half-orc needs a few swings).

- [ ] **Step 3: Run the server suite and the typecheck**

Run: `npx vitest run packages/server && npm run typecheck`
Expected: `Test Files  21 passed (21)`, `Tests  123 passed (123)`; `tsc` prints nothing.

- [ ] **Step 4: Commit**

```bash
git add packages/server/src/net/server.m3.test.ts
git commit -m "server: M3 simulation with fake clients (equip, feature change, potion, death, Restart)"
```

---

## Client track (Tasks 11-17)

Run these in order after Task 3. They touch only `packages/client/`. Test counts below are for
`npx vitest run packages/client` (start: `Test Files  11 passed (11)`, `Tests  54 passed (54)`). If you run the
two tracks at the same time, use one git worktree per track: `npm run typecheck` checks the whole repo.

### Task 11: DWinCtl-like widget layer (`client`)

**Files:**
- Create: `packages/client/src/ui/widgets.ts`
- Test: `packages/client/src/ui/widgets.test.ts`

Decision 8 asks for a small port of `MirClient/DWinCtl.pas`. A `Control` has a rectangle relative to its parent and
mouse handlers; `Button` is `TDButton` (`Downed` while the mouse is held on it, `OnClick` on mouse-up inside,
`DWinCtl.pas:680-700`); `Grid` is `TDGrid` (cells of `colW` x `rowH`, select on mouse-up in the cell of the
mouse-down, `731-778`); `UiManager` is `g_DWinMan` (top-level windows in z-order, mouse capture on mouse-down,
a click brings the window to the front). The module is pure logic: the windows in Tasks 14-16 draw themselves with Pixi
and read these rectangles, so the hit tests run in Vitest without a canvas.

- [ ] **Step 1: Write the failing test**

Write `packages/client/src/ui/widgets.test.ts` (full content):

```ts
import { describe, expect, it } from 'vitest';
import { Button, Control, Grid, UiManager } from './widgets';

function setup() {
  const ui = new UiManager();
  const bag = ui.add(new Control('bag', 0, 0, 336, 270));
  const grid = bag.add(new Grid('grid', 20, 13, 8, 5, 36, 32));
  const close = bag.add(new Button('close', 309, 202, 16, 23));
  const state = ui.add(new Control('state', 568, 52, 232, 325));
  return { ui, bag, grid, close, state };
}

describe('Control (DWinCtl.pas TDControl)', () => {
  it('computes screen positions through the parents and hits the deepest shown control', () => {
    const { ui, bag, grid, close } = setup();
    expect(grid.screenRect()).toEqual({ x: 20, y: 13, w: 288, h: 160 });
    expect(ui.hit(25, 20)).toBe(grid);
    expect(ui.hit(310, 205)).toBe(close);
    expect(ui.hit(5, 5)).toBe(bag);
    expect(ui.hit(400, 300)).toBeNull();
    bag.visible = false;
    expect([ui.hit(25, 20), close.shown(), ui.covers(25, 20)]).toEqual([null, false, false]);
    expect(bag.find('close')).toBe(close);
  });
});

describe('UiManager (g_DWinMan, TDButton, TDGrid)', () => {
  it('a button clicks on mouse-up inside after a mouse-down on it; Downed follows the mouse while captured', () => {
    const { ui, close } = setup();
    let clicks = 0;
    close.onClick = () => clicks++;
    expect(ui.mouseDown(310, 205, 0)).toBe(true);
    expect(close.downed).toBe(true);
    ui.mouseMove(100, 100, 1);
    expect(close.downed).toBe(false);
    ui.mouseUp(100, 100, 0);
    expect(clicks).toBe(0);
    ui.mouseDown(310, 205, 0);
    ui.mouseUp(311, 206, 0);
    expect([clicks, close.downed]).toEqual([1, false]);
  });

  it('a grid selects the cell on mouse-up in the cell of the mouse-down', () => {
    const { ui, grid } = setup();
    const sel: [number, number][] = [];
    grid.onSelect = (c, r) => sel.push([c, r]);
    ui.mouseDown(20 + 36 * 2 + 5, 13 + 32 + 5, 0);
    ui.mouseUp(20 + 36 * 2 + 30, 13 + 32 + 20, 0);
    ui.mouseDown(25, 20, 0);
    ui.mouseUp(25 + 36, 20, 0);
    expect(sel).toEqual([[2, 1]]);
    expect(grid.cellAt(287, 159)).toEqual({ col: 7, row: 4 });
    expect(grid.cellRect(7, 4)).toEqual({ x: 272, y: 141, w: 36, h: 32 });
  });

  it('brings the clicked window to the front and reports cell moves and double clicks', () => {
    const { ui, bag, grid, state } = setup();
    ui.mouseDown(600, 100, 0);
    expect(ui.windows.at(-1)).toBe(state);
    ui.mouseUp(600, 100, 0);
    ui.mouseDown(5, 5, 0);
    expect(ui.windows.at(-1)).toBe(bag);
    ui.mouseUp(5, 5, 0);
    const moves: number[][] = [];
    const dbl: number[][] = [];
    grid.onCellMove = (c, r) => moves.push([c, r]);
    grid.onCellDblClick = (c, r, m) => dbl.push([c, r, m.ctrl ? 1 : 0]);
    ui.mouseMove(25 + 36 * 3, 20 + 32 * 4, 0);
    ui.dblClick(25, 20, true);
    expect([moves, dbl]).toEqual([[[3, 4]], [[0, 0, 1]]]);
  });
});
```

- [ ] **Step 2: Run it to see it fail**

Run: `npx vitest run packages/client/src/ui/widgets.test.ts`
Expected: FAIL (`Failed to resolve import "./widgets"`).

- [ ] **Step 3: Write the widget layer**

Write `packages/client/src/ui/widgets.ts` (full content):

```ts
// A small port of the DWinCtl control set (MirClient/DWinCtl.pas): controls with a rectangle relative to the parent,
// mouse capture on mouse-down, click on mouse-up inside the same control (TDButton.MouseUp 680-700), grid cells with
// select on mouse-up in the same cell (TDGrid.MouseDown/MouseUp 731-778), and top-level windows in z-order
// (g_DWinMan). Pure logic: the windows draw themselves with Pixi and read these rectangles.

export interface UiRect {
  x: number;
  y: number;
  w: number;
  h: number;
}

/** Mouse event data passed to the handlers: position local to the control, the buttons and the modifier keys. */
export interface UiMouse {
  /** Local x, y (relative to the control's top-left). */
  x: number;
  y: number;
  /** 0 left, 2 right (DOM MouseEvent.button). */
  button: number;
  ctrl: boolean;
  shift: boolean;
}

export class Control {
  readonly children: Control[] = [];
  parent: Control | null = null;
  visible = true;
  onMouseDown?: (m: UiMouse) => void;
  onMouseUp?: (m: UiMouse) => void;
  onMouseMove?: (m: UiMouse) => void;
  onClick?: (m: UiMouse) => void;
  onDblClick?: (m: UiMouse) => void;

  constructor(public name: string, public x: number, public y: number, public w: number, public h: number) {}

  add<T extends Control>(c: T): T {
    c.parent = this;
    this.children.push(c);
    return c;
  }

  /** SurfaceX/SurfaceY: the top-left in screen pixels. */
  screenX(): number {
    return this.x + (this.parent ? this.parent.screenX() : 0);
  }

  screenY(): number {
    return this.y + (this.parent ? this.parent.screenY() : 0);
  }

  screenRect(): UiRect {
    return { x: this.screenX(), y: this.screenY(), w: this.w, h: this.h };
  }

  /** Shown when this control and all parents are visible. */
  shown(): boolean {
    return this.visible && (this.parent ? this.parent.shown() : true);
  }

  /** InRange: the point (screen pixels) is inside the rectangle. */
  inRange(px: number, py: number): boolean {
    const x = this.screenX();
    const y = this.screenY();
    return px >= x && px < x + this.w && py >= y && py < y + this.h;
  }

  /** The deepest shown control under the point (children first, the last child on top), or null. */
  hit(px: number, py: number): Control | null {
    if (!this.visible) return null;
    for (let i = this.children.length - 1; i >= 0; i--) {
      const h = this.children[i].hit(px, py);
      if (h) return h;
    }
    return this.inRange(px, py) ? this : null;
  }

  /** Finds a descendant (or this) by name. */
  find(name: string): Control | null {
    if (this.name === name) return this;
    for (const c of this.children) {
      const f = c.find(name);
      if (f) return f;
    }
    return null;
  }
}

/** TDButton: Downed while the mouse is held on it; OnClick on mouse-up inside. */
export class Button extends Control {
  downed = false;
}

/** TDGrid: cols x rows cells of colW x rowH; OnGridSelect on mouse-up in the cell of the mouse-down. */
export class Grid extends Control {
  onSelect?: (col: number, row: number, m: UiMouse) => void;
  onCellMove?: (col: number, row: number, m: UiMouse) => void;
  onCellDblClick?: (col: number, row: number, m: UiMouse) => void;
  private downCell: { col: number; row: number } | null = null;

  constructor(name: string, x: number, y: number, readonly cols: number, readonly rows: number, readonly colW: number, readonly rowH: number) {
    super(name, x, y, cols * colW, rows * rowH);
  }

  /** TDGrid.GetColRow: the cell under a local point, or null. */
  cellAt(lx: number, ly: number): { col: number; row: number } | null {
    if (lx < 0 || ly < 0 || lx >= this.w || ly >= this.h) return null;
    return { col: Math.floor(lx / this.colW), row: Math.floor(ly / this.rowH) };
  }

  /** The screen rectangle of a cell. */
  cellRect(col: number, row: number): UiRect {
    return { x: this.screenX() + col * this.colW, y: this.screenY() + row * this.rowH, w: this.colW, h: this.rowH };
  }

  gridDown(m: UiMouse): void {
    if (m.button !== 0) return;
    this.downCell = this.cellAt(m.x, m.y);
  }

  gridUp(m: UiMouse): void {
    const c = this.cellAt(m.x, m.y);
    const d = this.downCell;
    this.downCell = null;
    if (m.button !== 0 || !c || !d || c.col !== d.col || c.row !== d.row) return;
    this.onSelect?.(c.col, c.row, m);
  }
}

/**
 * g_DWinMan: the top-level windows in z-order (the last is on top). A mouse-down on a control captures the mouse
 * (SetDCapture); the mouse-up goes to the captured control; a click fires when the mouse-up is inside it.
 */
export class UiManager {
  readonly windows: Control[] = [];
  private capture: Control | null = null;

  add<T extends Control>(w: T): T {
    this.windows.push(w);
    return w;
  }

  /** Puts a window on top (TDWindow.SetVisible with Floating / ChangeChildOrder). */
  toFront(w: Control): void {
    const i = this.windows.indexOf(w);
    if (i >= 0) {
      this.windows.splice(i, 1);
      this.windows.push(w);
    }
  }

  /** The top-most shown control under the point. */
  hit(px: number, py: number): Control | null {
    for (let i = this.windows.length - 1; i >= 0; i--) {
      const h = this.windows[i].hit(px, py);
      if (h) return h;
    }
    return null;
  }

  private local(c: Control, px: number, py: number, button: number, ctrl: boolean, shift: boolean): UiMouse {
    return { x: px - c.screenX(), y: py - c.screenY(), button, ctrl, shift };
  }

  /** Returns true when a control took the event (the world below does not get it). */
  mouseDown(px: number, py: number, button: number, ctrl = false, shift = false): boolean {
    const c = this.hit(px, py);
    if (!c) return false;
    let top: Control = c;
    while (top.parent) top = top.parent;
    if (top.visible) this.toFront(top);
    this.capture = c;
    const m = this.local(c, px, py, button, ctrl, shift);
    if (c instanceof Button && button === 0) c.downed = true;
    if (c instanceof Grid) c.gridDown(m);
    c.onMouseDown?.(m);
    return true;
  }

  mouseUp(px: number, py: number, button: number, ctrl = false, shift = false): boolean {
    const c = this.capture;
    this.capture = null;
    if (!c) return false;
    const m = this.local(c, px, py, button, ctrl, shift);
    if (c instanceof Button) c.downed = false;
    if (c instanceof Grid) c.gridUp(m);
    c.onMouseUp?.(m);
    if (c.shown() && c.inRange(px, py) && button === 0) c.onClick?.(m);
    return true;
  }

  /** Mouse move: the captured control, else the control under the mouse. A held button stays down only inside. */
  mouseMove(px: number, py: number, buttons: number, ctrl = false, shift = false): boolean {
    const c = this.capture ?? this.hit(px, py);
    if (!c) return false;
    const m = this.local(c, px, py, buttons & 2 ? 2 : 0, ctrl, shift);
    if (c instanceof Button && this.capture === c) c.downed = c.inRange(px, py);
    if (c instanceof Grid) {
      const cell = c.cellAt(m.x, m.y);
      if (cell) c.onCellMove?.(cell.col, cell.row, m);
    }
    c.onMouseMove?.(m);
    return true;
  }

  dblClick(px: number, py: number, ctrl = false, shift = false): boolean {
    const c = this.hit(px, py);
    if (!c) return false;
    const m = this.local(c, px, py, 0, ctrl, shift);
    if (c instanceof Grid) {
      const cell = c.cellAt(m.x, m.y);
      if (cell) c.onCellDblClick?.(cell.col, cell.row, m);
    }
    c.onDblClick?.(m);
    return true;
  }

  /** True when the point is over a shown window (the map below should not react). */
  covers(px: number, py: number): boolean {
    return this.hit(px, py) !== null;
  }
}
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/client && npm run typecheck`
Expected: `Test Files  12 passed (12)`, `Tests  58 passed (58)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/client/src/ui/widgets.ts packages/client/src/ui/widgets.test.ts
git commit -m "client: DWinCtl-like widget layer (controls, buttons, grids, capture, z-order)"
```

---

### Task 12: Client inventory model: bag, belt, worn items, item on the cursor, pending requests (`client`)

**Files:**
- Create: `packages/client/src/game/inventory.ts`
- Test: `packages/client/src/game/inventory.test.ts`

The client side of decisions 1 and 2, as pure logic. The server keeps the bag as a flat list; the client places the
items in 46 slots (`g_ItemArr`: slots 0-5 are the belt, 6-45 the bag grid) and keeps the layout per character
(`setBag(items, savedLayout)` puts the saved MakeIndexes back in their slots, `AddItemBag` fills the first free slot,
`ArrangeItemBag` drops duplicates; `ClMain.pas`/`ClFunc.pas`). `g_MovingItem` is the item on the cursor (`HeldItem`,
gold is index `-98`). The client asks first and moves the item when the answer comes: `g_WaitingUseItem` keeps the
request; `SM_TAKEON_OK` puts the item in the worn slot (and the old item back in the bag), `SM_TAKEON_FAIL` puts it
back; the same for take-off, eat (`EAT_TIMEOUT_MS`) and drop. A double-click on a bag item equips it (decision 2) or
eats it (`StdMode` 0-3); this is our deviation, see Deviations.

- [ ] **Step 1: Write the failing test**

Write `packages/client/src/game/inventory.test.ts` (full content):

```ts
import { describe, expect, it } from 'vitest';
import { U_ARMRINGL, U_ARMRINGR, U_DRESS, U_RINGL, U_RINGR, U_WEAPON } from '@mir2/shared/game/items';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import { Inventory, MOVING_GOLD, slotFits } from './inventory';

const zero = { lo: 0, hi: 0 };
function item(makeIndex: number, name: string, stdMode: number, looks = 1): ClientItem {
  return {
    makeIndex, index: 1, name, stdMode, shape: 1, weight: 1, aniCount: 0, source: 0, reserved: 0, looks, dura: 1000,
    duraMax: 1000, ac: zero, mac: zero, dc: zero, mc: zero, sc: zero, need: 0, needLevel: 0, price: 0,
  };
}

const CANDLE = item(1, '蜡烛', 30, 130);
const POTION = item(2, '金创药(小量)', 0, 398);
const SWORD = item(3, '木剑', 5, 30);
const CLOTH = item(4, '布衣(男)', 10, 60);
const names = (inv: Inventory): (string | null)[] => inv.bag.map((b) => b?.name ?? null);

describe('AddItemBag / ArrangeItemBag (ClFunc.pas:152-245)', () => {
  it('puts StdMode <= 3 on the first free belt slot, others from slot 6; duplicates are ignored', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, POTION, SWORD, CLOTH], null);
    expect(names(inv).slice(0, 9)).toEqual(['金创药(小量)', null, null, null, null, null, '蜡烛', '木剑', '布衣(男)']);
    expect(inv.addItemBag(POTION)).toBe(false);
    expect(inv.items()).toHaveLength(4);
  });

  it('restores a saved layout only when it holds exactly the same items', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, POTION], null);
    const layout = inv.layout();
    layout[6] = 0;
    layout[20] = CANDLE.makeIndex;
    const again = new Inventory();
    again.setBag([CANDLE, POTION], layout);
    expect([again.bag[20]?.name, again.bag[0]?.name, again.bag[6]]).toEqual(['蜡烛', '金创药(小量)', null]);
    const other = new Inventory();
    other.setBag([CANDLE, POTION, SWORD], layout);
    expect(other.bag[20]).toBeNull();
  });
});

describe('bag and belt clicks (FState.pas:4042-4074, 4745-4788)', () => {
  it('picks an item up and puts it down on an empty cell or swaps it', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, SWORD], null);
    inv.clickBag(6);
    expect([inv.moving?.item.name, inv.bag[6]]).toEqual(['蜡烛', null]);
    inv.clickBag(7);
    expect([inv.bag[7]?.name, inv.moving?.item.name]).toEqual(['蜡烛', '木剑']);
    inv.clickBag(10);
    expect([inv.bag[10]?.name, inv.moving]).toEqual(['木剑', null]);
  });

  it('the belt takes only StdMode <= 3', () => {
    const inv = new Inventory();
    inv.setBag([CANDLE, POTION], null);
    inv.clickBag(6);
    inv.clickBag(3);
    expect([inv.bag[3], inv.moving?.item.name]).toEqual([null, '蜡烛']);
    inv.cancelMoving();
    inv.clickBag(0);
    inv.clickBag(4);
    expect([inv.bag[4]?.name, inv.bag[0], inv.bag[6]?.name]).toEqual(['金创药(小量)', null, '蜡烛']);
  });

  it('right click cancels: a bag item goes back to its slot', () => {
    const inv = new Inventory();
    inv.setBag([SWORD], null);
    inv.clickBag(6);
    inv.cancelMoving();
    expect([inv.bag[6]?.name, inv.moving]).toEqual(['木剑', null]);
  });
});

describe('worn slots (FState.pas:3332-3490) and the answers (ClMain.pas:5038-5067)', () => {
  it('a bag item clicked onto its slot waits for SM_TAKEON_OK; SM_TAKEON_FAIL puts it back', () => {
    const inv = new Inventory();
    inv.setBag([SWORD, CLOTH], null);
    inv.clickBag(6);
    expect(inv.clickUse(U_DRESS)).toBeNull();
    expect(inv.clickUse(U_WEAPON)).toEqual({ where: U_WEAPON, makeIndex: 3, name: '木剑' });
    expect([inv.moving, inv.waiting?.index]).toEqual([null, U_WEAPON]);
    inv.takeOnOk();
    expect([inv.use[U_WEAPON]?.name, inv.waiting]).toEqual(['木剑', null]);
    inv.clickBag(7);
    inv.clickUse(U_DRESS);
    inv.takeOnFail();
    expect([inv.use[U_DRESS], inv.bag[6]?.name]).toEqual([null, '布衣(男)']);
  });

  it('a worn item picked up and clicked on a bag cell asks for take-off; SM_ADDITEM brings it back', () => {
    const inv = new Inventory();
    inv.setUse([{ slot: U_WEAPON, item: SWORD }]);
    inv.clickUse(U_WEAPON);
    expect([inv.moving?.index, inv.use[U_WEAPON]]).toEqual([-(U_WEAPON + 1), null]);
    expect(inv.clickBag(2)).toBeNull();
    expect(inv.clickBag(12)).toEqual({ where: U_WEAPON, makeIndex: 3, name: '木剑' });
    inv.addItemBag(SWORD);
    inv.takeOffOk();
    expect([inv.bag[6]?.name, inv.waiting]).toEqual(['木剑', null]);
    inv.clickBag(6);
    inv.clickUse(U_WEAPON);
    inv.takeOnOk();
    inv.clickUse(U_WEAPON);
    inv.clickBag(20);
    inv.takeOffFail();
    expect(inv.use[U_WEAPON]?.name).toBe('木剑');
  });

  it('rings and bracelets fit left or right; an amulet only left; the dress must fit the sex', () => {
    expect([slotFits(22, U_RINGL, 0), slotFits(22, U_RINGR, 0), slotFits(26, U_ARMRINGL, 0), slotFits(26, U_ARMRINGR, 0)])
      .toEqual([true, true, true, true]);
    expect([slotFits(25, U_ARMRINGL, 0), slotFits(25, U_ARMRINGR, 0), slotFits(11, U_DRESS, 0), slotFits(11, U_DRESS, 1)])
      .toEqual([true, false, false, true]);
  });

  it('a double click wears equipment in its default slot (deviation) and eats potions', () => {
    const inv = new Inventory();
    inv.setBag([POTION, SWORD], null);
    expect(inv.dblClickBag(6, 0)).toEqual({ takeOn: { where: U_WEAPON, makeIndex: 3, name: '木剑' } });
    expect(inv.dblClickBag(0, 0)).toEqual({ eat: { where: 0, makeIndex: 2, name: '金创药(小量)' } });
    expect([inv.bag[0], inv.eating?.name]).toEqual([null, '金创药(小量)']);
  });
});

describe('eat and drop (ClMain.pas:2507-2560, FState.pas:1931-1942)', () => {
  it('one eat at a time; SM_EAT_FAIL returns the item; a stale eat clears after 5 s', () => {
    const inv = new Inventory();
    inv.setBag([POTION, item(5, '魔法药(小量)', 0)], null);
    expect(inv.eat(0, 1000)?.makeIndex).toBe(2);
    expect(inv.eat(1, 1100)).toBeNull();
    inv.eatFail();
    expect(inv.bag[0]?.name).toBe('金创药(小量)');
    inv.eat(1, 2000);
    expect(inv.eat(0, 7001)?.makeIndex).toBe(2);
    inv.eatOk();
    expect(inv.eating).toBeNull();
    expect(inv.eat(6, 9000)).toBeNull();
  });

  it('drops the bag item on the cursor and keeps it until the answer; FAIL returns it', () => {
    const inv = new Inventory();
    inv.setBag([SWORD, CANDLE], null);
    inv.clickBag(6);
    expect(inv.dropMoving()).toEqual({ where: 0, makeIndex: 3, name: '木剑' });
    inv.clickBag(7);
    inv.dropMoving();
    inv.dropOk('木剑', 3);
    inv.dropFail('蜡烛', 1);
    expect([inv.dropped, names(inv).filter((n) => n)]).toEqual([[], ['蜡烛']]);
  });

  it('gold on the cursor (FState.pas:4853-4870)', () => {
    const inv = new Inventory();
    inv.clickGold(0);
    expect(inv.moving).toBeNull();
    inv.clickGold(50);
    expect([inv.moving?.index, inv.moving?.item.looks]).toEqual([MOVING_GOLD, 115]);
    inv.clickGold(50);
    expect(inv.moving).toBeNull();
  });
});
```

- [ ] **Step 2: Run it to see it fail**

Run: `npx vitest run packages/client/src/game/inventory.test.ts`
Expected: FAIL (`Failed to resolve import "./inventory"`).

- [ ] **Step 3: Write the inventory model**

Write `packages/client/src/game/inventory.ts` (full content):

```ts
// The client's bag, belt, worn items and the item on the cursor (g_ItemArr, g_UseItems, g_MovingItem, g_WaitingUseItem,
// g_EatingItem, DropItems). Ports MirClient/ClFunc.pas (AddItemBag 152-180, DelItemBag 196-208, ArrangeItemBag 210-245,
// GetDropItem/DelDropItem 262-292) and the click logic of MirClient/FState.pas (bag grid 4745-4829, belt 4042-4097,
// state window slots 3332-3490, CancelItemMoving 1900-1928, DropMovingItem 1931-1942) and ClMain.pas EatItem (2507-2560).
// Pure logic: the methods return the request to send; the play scene sends it.
import { clientTakeOnSlot, MAX_BAG_ITEMS, U_DRESS, USE_ITEM_SLOTS } from '@mir2/shared/game/items';
import type { ClientItem, UseItem } from '@mir2/shared/protocol/bodies';

/** Bag slots 0-5 are the belt (keys 1-6); 6-45 are the 8 x 5 bag grid (FState.pas:4710). */
export const BELT_COUNT = 6;
/** g_MovingItem.Index for the gold picked from the bag window (FState.pas:4853-4870). */
export const MOVING_GOLD = -98;
/** ClMain.pas:2511: an eat without an answer is forgotten after 5 s. */
export const EAT_TIMEOUT_MS = 5000;

/** g_MovingItem / g_WaitingUseItem: index >= 0 = bag slot, -(slot + 1) = worn slot, MOVING_GOLD = gold. */
export interface HeldItem {
  index: number;
  item: ClientItem;
}

/** A take-on, take-off, eat or drop request: CM_TAKEONITEM / CM_TAKEOFFITEM (where), CM_EAT, CM_DROPITEM. */
export interface ItemRequest {
  where: number;
  makeIndex: number;
  name: string;
}

const same = (a: ClientItem | null, b: ClientItem): boolean => a !== null && a.makeIndex === b.makeIndex && a.name === b.name;

export class Inventory {
  readonly bag: (ClientItem | null)[] = new Array(MAX_BAG_ITEMS).fill(null);
  readonly use: (ClientItem | null)[] = new Array(USE_ITEM_SLOTS).fill(null);
  moving: HeldItem | null = null;
  waiting: HeldItem | null = null;
  eating: ClientItem | null = null;
  eatTime = 0;
  readonly dropped: ClientItem[] = [];
  /** Bumped on every change (the scene saves the layout and redraws when it changes). */
  version = 0;

  constructor(private readonly sex: () => number = () => 0) {}

  private changed(): void {
    this.version++;
  }

  /**
   * ClFunc.pas:152-180 AddItemBag: ignore a duplicate (same MakeIndex and name); StdMode <= 3 (potions, food, scrolls)
   * fills the first empty belt slot first; otherwise the first empty slot 6..45.
   */
  addItemBag(it: ClientItem): boolean {
    if (this.bag.some((b) => same(b, it)) || it.name === '') return false;
    let placed = false;
    if (it.stdMode <= 3) {
      for (let i = 0; i < BELT_COUNT && !placed; i++) {
        if (!this.bag[i]) {
          this.bag[i] = it;
          placed = true;
        }
      }
    }
    for (let i = BELT_COUNT; i < MAX_BAG_ITEMS && !placed; i++) {
      if (!this.bag[i]) {
        this.bag[i] = it;
        placed = true;
      }
    }
    this.arrange();
    this.changed();
    return placed;
  }

  /** ClFunc.pas:196-208 DelItemBag (by name and MakeIndex). */
  delItemBag(name: string, makeIndex: number): void {
    for (let i = MAX_BAG_ITEMS - 1; i >= 0; i--) {
      const b = this.bag[i];
      if (b && b.name === name && b.makeIndex === makeIndex) {
        this.bag[i] = null;
        break;
      }
    }
    this.arrange();
    this.changed();
  }

  /** ClFunc.pas:210-245 ArrangeItemBag: remove duplicates; an item that is also on the cursor stays in the bag. */
  arrange(): void {
    for (let i = 0; i < MAX_BAG_ITEMS; i++) {
      const a = this.bag[i];
      if (!a) continue;
      for (let k = i + 1; k < MAX_BAG_ITEMS; k++) if (same(this.bag[k], a)) this.bag[k] = null;
      if (this.moving && same(a, this.moving.item)) this.moving = null;
    }
  }

  /** SM_BAGITEMS (ClMain.pas:5924-5990): rebuild from the list, then restore a saved layout if it holds the same items. */
  setBag(items: readonly ClientItem[], savedLayout: readonly number[] | null): void {
    this.bag.fill(null);
    this.moving = null;
    for (const it of items) this.addItemBag(it);
    if (savedLayout && savedLayout.length === MAX_BAG_ITEMS) {
      const byIndex = new Map(items.map((it) => [it.makeIndex, it]));
      const saved = savedLayout.filter((m) => m !== 0);
      if (saved.length === items.length && saved.every((m) => byIndex.has(m)) && new Set(saved).size === saved.length) {
        savedLayout.forEach((m, i) => {
          this.bag[i] = m === 0 ? null : byIndex.get(m)!;
        });
      }
    }
    this.changed();
  }

  /** The layout to keep in localStorage (instead of Delphi's .itm file): the MakeIndex per slot, 0 = empty. */
  layout(): number[] {
    return this.bag.map((b) => b?.makeIndex ?? 0);
  }

  /** SM_SENDUSEITEMS (ClMain.pas:6054-6068): the worn items. */
  setUse(list: readonly UseItem[]): void {
    this.use.fill(null);
    for (const u of list) if (u.slot >= 0 && u.slot < USE_ITEM_SLOTS) this.use[u.slot] = u.item;
    this.changed();
  }

  /** The bag item with this MakeIndex, or null. */
  findItem(makeIndex: number): ClientItem | null {
    return this.bag.find((b) => b?.makeIndex === makeIndex) ?? null;
  }

  /** FState.pas:4745-4788 DItemGridGridSelect and DBelt1Click: a click on bag slot idx (0-5 belt, 6-45 grid). */
  clickBag(idx: number): ItemRequest | null {
    if (idx < 0 || idx >= MAX_BAG_ITEMS) return null;
    if (!this.moving) {
      const it = this.bag[idx];
      if (it) {
        this.moving = { index: idx, item: it };
        this.bag[idx] = null;
        this.changed();
      }
      return null;
    }
    const mi = this.moving.index;
    if (mi === MOVING_GOLD) return null;
    let request: ItemRequest | null = null;
    if (mi < 0 && mi >= -USE_ITEM_SLOTS) {
      // From the state window into the bag: take it off (the server adds it back with SM_ADDITEM).
      if (idx >= BELT_COUNT) {
        this.waiting = this.moving;
        request = { where: -(mi + 1), makeIndex: this.moving.item.makeIndex, name: this.moving.item.name };
        this.moving = null;
      }
    } else if (idx >= BELT_COUNT || this.moving.item.stdMode <= 3) {
      // The belt takes only StdMode <= 3 (FState.pas:4060).
      const there = this.bag[idx];
      this.bag[idx] = this.moving.item;
      this.moving = there ? { index: idx, item: there } : null;
    }
    this.arrange();
    this.changed();
    return request;
  }

  /**
   * FState.pas:3332-3490 DSWWeaponClick: a click on worn slot `where` (the slot of the button). With a bag item on the
   * cursor: send it to the slot if GetTakeOnPosition fits the button (rings and bracelets choose left or right by the
   * button; an amulet only goes to the left bracelet; a dress must fit the sex); with a worn item on the cursor: put it
   * back. With an empty cursor: pick the worn item up.
   */
  clickUse(where: number): ItemRequest | null {
    if (this.moving) {
      const mv = this.moving;
      if (mv.index === MOVING_GOLD || this.waiting) return null;
      if (mv.index < 0) {
        const n = -(mv.index + 1);
        if (n < USE_ITEM_SLOTS) {
          this.use[n] = mv.item;
          this.moving = null;
          this.changed();
        }
        return null;
      }
      if (!slotFits(mv.item.stdMode, where, this.sex())) return null;
      this.waiting = { index: where, item: mv.item };
      this.moving = null;
      this.changed();
      return { where, makeIndex: mv.item.makeIndex, name: mv.item.name };
    }
    const it = this.use[where];
    if (it) {
      this.moving = { index: -(where + 1), item: it };
      this.use[where] = null;
      this.changed();
    }
    return null;
  }

  /**
   * DEVIATION (decision 8): a double click on a wearable bag item wears it in its default slot (1.76 needs a click on
   * the state window slot). The item waits like a take-on from the state window.
   */
  equipFromBag(idx: number): ItemRequest | null {
    const it = this.moving && this.moving.index === idx ? this.moving.item : this.bag[idx];
    if (!it || this.waiting) return null;
    const where = clientTakeOnSlot(it.stdMode);
    if (where < 0 || !slotFits(it.stdMode, where, this.sex())) return null;
    if (this.moving && this.moving.index === idx) this.moving = null;
    else this.bag[idx] = null;
    this.waiting = { index: where, item: it };
    this.changed();
    return { where, makeIndex: it.makeIndex, name: it.name };
  }

  /**
   * ClMain.pas:2507-2560 EatItem. idx >= 0: the bag slot (only StdMode <= 3); idx = -1: the item on the cursor (any
   * StdMode: books go to the server, which answers SM_EAT_FAIL in M3). One eat at a time; a stale one clears after 5 s.
   */
  eat(idx: number, now: number): ItemRequest | null {
    if (this.eating && now - this.eatTime > EAT_TIMEOUT_MS) this.eating = null;
    if (this.eating) return null;
    let it: ClientItem | null = null;
    if (idx >= 0 && idx < MAX_BAG_ITEMS) {
      const b = this.bag[idx];
      if (!b || b.stdMode > 3) return null;
      it = b;
      this.bag[idx] = null;
    } else if (idx === -1 && this.moving && this.moving.index >= 0) {
      it = this.moving.item;
      this.moving = null;
    }
    if (!it) return null;
    this.eating = it;
    this.eatTime = now;
    this.changed();
    return { where: 0, makeIndex: it.makeIndex, name: it.name };
  }

  /** FState.pas:4790-4829 DItemGridDblClick and DBelt1DblClick: eat StdMode <= 4 or 31, else wear (deviation). */
  dblClickBag(idx: number, now: number): { eat?: ItemRequest; takeOn?: ItemRequest } {
    const it = this.bag[idx];
    const held = this.moving && this.moving.index === idx ? this.moving.item : null;
    const target = it ?? held;
    if (!target) return {};
    if (target.stdMode <= 4 || target.stdMode === 31) {
      const r = it ? this.eat(idx, now) : this.eat(-1, now);
      return r ? { eat: r } : {};
    }
    const r = this.equipFromBag(idx);
    return r ? { takeOn: r } : {};
  }

  /** FState.pas:1931-1942 DropMovingItem: a bag item on the cursor goes down; it waits in DropItems for the answer. */
  dropMoving(): ItemRequest | null {
    const mv = this.moving;
    if (!mv || mv.index < 0) return null;
    this.moving = null;
    this.dropped.push(mv.item);
    this.changed();
    return { where: 0, makeIndex: mv.item.makeIndex, name: mv.item.name };
  }

  /** FState.pas:1900-1928 CancelItemMoving (right click): the item goes back to its slot or to the bag. */
  cancelMoving(): void {
    const mv = this.moving;
    if (!mv) return;
    this.moving = null;
    if (mv.index < 0 && mv.index !== MOVING_GOLD) {
      const n = -(mv.index + 1);
      if (n < USE_ITEM_SLOTS) this.use[n] = mv.item;
    } else if (mv.index >= 0) {
      if (!this.bag[mv.index]) this.bag[mv.index] = mv.item;
      else this.addItemBag(mv.item);
    }
    this.arrange();
    this.changed();
  }

  /** FState.pas:4853-4870 DGoldClick: pick up gold (if any) or put it back. */
  clickGold(gold: number): void {
    if (!this.moving) {
      if (gold > 0) this.moving = { index: MOVING_GOLD, item: goldItem() };
    } else if (this.moving.index === MOVING_GOLD) {
      this.moving = null;
    }
    this.changed();
  }

  // Server answers (ClMain.pas:5023-5108).

  /** SM_TAKEON_OK: the waiting item goes into its slot. */
  takeOnOk(): void {
    if (this.waiting && this.waiting.index >= 0 && this.waiting.index < USE_ITEM_SLOTS) this.use[this.waiting.index] = this.waiting.item;
    this.waiting = null;
    this.changed();
  }

  /** SM_TAKEON_FAIL: the waiting item goes back into the bag. */
  takeOnFail(): void {
    if (this.waiting) this.addItemBag(this.waiting.item);
    this.waiting = null;
    this.changed();
  }

  /** SM_TAKEOFF_OK: the item already came back with SM_ADDITEM. */
  takeOffOk(): void {
    this.waiting = null;
    this.changed();
  }

  /** SM_TAKEOFF_FAIL: the item goes back into its worn slot. */
  takeOffFail(): void {
    if (this.waiting && this.waiting.index < 0) this.use[-(this.waiting.index + 1)] = this.waiting.item;
    this.waiting = null;
    this.changed();
  }

  /** SM_EAT_OK. */
  eatOk(): void {
    this.eating = null;
    this.arrange();
    this.changed();
  }

  /** SM_EAT_FAIL: the item goes back into the bag. */
  eatFail(): void {
    if (this.eating) this.addItemBag(this.eating);
    this.eating = null;
    this.changed();
  }

  /** SM_DROPITEM_SUCCESS (DelDropItem). */
  dropOk(name: string, makeIndex: number): void {
    const i = this.dropped.findIndex((d) => d.name === name && d.makeIndex === makeIndex);
    if (i >= 0) this.dropped.splice(i, 1);
  }

  /** SM_DROPITEM_FAIL (ClientGetDropItemFail): the item comes back into the bag. */
  dropFail(name: string, makeIndex: number): void {
    const i = this.dropped.findIndex((d) => d.name === name && d.makeIndex === makeIndex);
    if (i < 0) return;
    const [it] = this.dropped.splice(i, 1);
    this.addItemBag(it);
  }

  /** The bag items in slot order (for the debug hook and tests). */
  items(): ClientItem[] {
    return this.bag.filter((b): b is ClientItem => b !== null);
  }
}

/** FState.pas:3345-3420: the buttons a StdMode may be dropped on (where = the button's slot). */
export function slotFits(stdMode: number, where: number, sex: number): boolean {
  const pos = clientTakeOnSlot(stdMode);
  if (pos < 0) return false;
  if (pos === U_DRESS) return where === U_DRESS && stdMode === (sex === 0 ? 10 : 11);
  // Rings may go left or right; bracelets (24, 26) left or right; an amulet (25) only left (clientTakeOnSlot).
  if (stdMode === 22 || stdMode === 23) return where === 7 || where === 8;
  if (stdMode === 24 || stdMode === 26) return where === 5 || where === 6;
  return where === pos;
}

/** The pseudo item for gold on the cursor (drawn with Items[115], ClMain.pas:1646-1650). */
export function goldItem(): ClientItem {
  const zero = { lo: 0, hi: 0 };
  return {
    makeIndex: 0, index: 0, name: '金币', stdMode: 0, shape: 0, weight: 0, aniCount: 0, source: 0, reserved: 0, looks: 115,
    dura: 0, duraMax: 0, ac: zero, mac: zero, dc: zero, mc: zero, sc: zero, need: 0, needLevel: 0, price: 0,
  };
}
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/client && npm run typecheck`
Expected: `Test Files  13 passed (13)`, `Tests  70 passed (70)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/client/src/game/inventory.ts packages/client/src/game/inventory.test.ts
git commit -m "client: inventory model (bag, belt, worn items, item on the cursor, pending requests)"
```

---

### Task 13: Item hint texts (`client`)

**Files:**
- Create: `packages/client/src/ui/itemHint.ts`
- Test: `packages/client/src/ui/itemHint.test.ts`

Ports `TFrmDlg.GetMouseItemInfo` (`FState.pas:4106-4620`) for the item kinds that exist in M3: potions (shape 0
"恢复", shape 1 "立即恢复"), scrolls, books (red when the job or level does not fit), weapons, armour, helmets,
necklaces, rings, bracelets, candles and the rest by `StdMode`, with `GetDuraStr` (Delphi banker's rounding) and the
Need 0-3 line (red when not useable). `GetGoldStr` (`ClFunc.pas:99-115`) adds the thousands separators. The Need
codes 4-82 need M5/M6 systems and show no Need text.

- [ ] **Step 1: Write the failing test**

Write `packages/client/src/ui/itemHint.test.ts` (full content):

```ts
import { describe, expect, it } from 'vitest';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import { duraStr, goldStr, itemHint, type HintSelf } from './itemHint';

const zero = { lo: 0, hi: 0 };
function item(f: Partial<ClientItem>): ClientItem {
  return {
    makeIndex: 1, index: 1, name: 'x', stdMode: 0, shape: 0, weight: 1, aniCount: 0, source: 0, reserved: 0, looks: 1,
    dura: 1000, duraMax: 1000, ac: zero, mac: zero, dc: zero, mc: zero, sc: zero, need: 0, needLevel: 0, price: 0, ...f,
  };
}
const me: HintSelf = { job: 0, level: 1, dc: { lo: 1, hi: 1 }, mc: zero, sc: zero };

describe('GetMouseItemInfo (FState.pas:4106-4620)', () => {
  it('wooden sword: weight and dura, attack, level requirement', () => {
    const h = itemHint(item({ name: '木剑', stdMode: 5, weight: 4, dura: 3500, duraMax: 4000, dc: { lo: 2, hi: 5 }, needLevel: 1 }), me);
    expect(h).toEqual({ name: '木剑', line1: ' 重量4 持久4/4', line2: '攻击2-5 ', line3: '需要等级1', useable: true });
    const bronze = itemHint(item({ stdMode: 5, needLevel: 5, ac: { lo: 1, hi: 2 }, mac: { lo: 0, hi: 12 }, source: -3, reserved: 1 }), me);
    expect([bronze.name, bronze.line2, bronze.line3, bronze.useable]).toEqual(['(*)x', '强度+3 ', '准确+2 攻击速度+2 幸运+1 需要等级5', false]);
  });

  it('cloth: defence pairs; a DC requirement uses the max DC', () => {
    const h = itemHint(item({ stdMode: 10, weight: 5, dura: 5000, duraMax: 5000, ac: { lo: 2, hi: 2 }, mac: { lo: 0, hi: 1 }, need: 1, needLevel: 2 }), me);
    expect(h).toEqual({ name: 'x', line1: ' 重量5 持久5/5', line2: '防御2-2 魔御0-1 ', line3: '需要攻击力2', useable: false });
  });

  it('accessories by StdMode: 20 accuracy/agility, 15 helmet defence, 21 recovery', () => {
    expect(itemHint(item({ stdMode: 20, ac: { lo: 0, hi: 2 }, mac: { lo: 0, hi: 1 } }), me).line2).toBe('准确+2 敏捷+1 ');
    expect(itemHint(item({ stdMode: 15, ac: { lo: 0, hi: 1 } }), me).line2).toBe('防御0-1 ');
    expect(itemHint(item({ stdMode: 21, ac: { lo: 1, hi: 3 } }), me).line2).toBe('体力恢复+30% 攻击速度+1 ');
  });

  it('potions show the heal (deviation: the server sends Ac/Mac for StdMode 0); scrolls and candles show the weight', () => {
    expect(itemHint(item({ stdMode: 0, ac: { lo: 30, hi: 0 } }), me).line2).toBe('恢复 30生命值');
    expect(itemHint(item({ stdMode: 0, shape: 1, ac: { lo: 70, hi: 0 }, mac: { lo: 110, hi: 0 } }), me).line2).toBe('立即恢复 70生命值 和 110魔法值');
    expect(itemHint(item({ stdMode: 0, shape: 1, mac: { lo: 40, hi: 0 } }), me).line2).toBe('立即恢复40魔法值');
    expect(itemHint(item({ stdMode: 3, weight: 1 }), me).line1).toBe('重量1');
    expect(itemHint(item({ stdMode: 30, weight: 1, dura: 8000, duraMax: 8000 }), me).line1).toBe(' 重量1 持久8/8');
  });

  it('books: the class text and the level from DuraMax', () => {
    const h = itemHint(item({ stdMode: 4, shape: 0, duraMax: 7 }), me);
    expect([h.line2, h.line3, h.useable]).toEqual(['武士秘籍', '需要等级7', false]);
    expect(itemHint(item({ stdMode: 4, shape: 0, duraMax: 1 }), me).useable).toBe(true);
  });
});

describe('number texts', () => {
  it('GetDuraStr rounds like Delphi; GetGoldStr adds commas', () => {
    expect([duraStr(2500, 4000), duraStr(3500, 4000), duraStr(150, 300, 100)]).toEqual(['2/4', '4/4', '2/3']);
    expect([goldStr(0), goldStr(999), goldStr(1000), goldStr(1234567)]).toEqual(['0', '999', '1,000', '1,234,567']);
  });
});
```

- [ ] **Step 2: Run it to see it fail**

Run: `npx vitest run packages/client/src/ui/itemHint.test.ts`
Expected: FAIL (`Failed to resolve import "./itemHint"`).

- [ ] **Step 3: Write the hint texts**

Write `packages/client/src/ui/itemHint.ts` (full content):

```ts
// Item hint texts: TFrmDlg.GetMouseItemInfo (MirClient/FState.pas:4106-4620) and GetGoldStr (MirClient/ClFunc.pas:99-115).
// The Need codes 4-82 (rebirth, credit, guild, castle, member) need M5/M6 systems; their hint lines are not shown.
import type { Range } from '@mir2/shared/game/combat';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import { bankersRound } from '@mir2/shared/util/delphi';

export interface ItemHint {
  /** Yellow name. */
  name: string;
  /** White, after the name on the same row. */
  line1: string;
  line2: string;
  /** Red when not useable. */
  line3: string;
  useable: boolean;
}

/** What the hint reads from the player (g_MySelf). */
export interface HintSelf {
  job: number;
  level: number;
  dc: Range;
  mc: Range;
  sc: Range;
}

/** GetDuraStr: Round(dura / 1000) '/' Round(duraMax / 1000) (Delphi Round = banker's rounding). */
export function duraStr(dura: number, duraMax: number, unit = 1000): string {
  return `${bankersRound(dura / unit)}/${bankersRound(duraMax / unit)}`;
}

/** ClFunc.pas:99-115 GetGoldStr: thousands separators. */
export function goldStr(gold: number): string {
  return String(gold).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

const nonZero = (r: Range): boolean => r.lo > 0 || r.hi > 0;
const pair = (r: Range): string => `${r.lo}-${r.hi}`;

/** The Need part of line 3 and the useable flag (Need 0-3; FState.pas:4255-4280). */
function need(it: ClientItem, me: HintSelf): { text: string; ok: boolean } {
  switch (it.need) {
    case 0:
      return { text: `需要等级${it.needLevel}`, ok: me.level >= it.needLevel };
    case 1:
      return { text: `需要攻击力${it.needLevel}`, ok: me.dc.hi >= it.needLevel };
    case 2:
      return { text: `需要魔法力${it.needLevel}`, ok: me.mc.hi >= it.needLevel };
    case 3:
      return { text: `需要精神力${it.needLevel}`, ok: me.sc.hi >= it.needLevel };
    default:
      return { text: '', ok: true };
  }
}

/** GetMouseItemInfo for one item. */
export function itemHint(it: ClientItem, me: HintSelf): ItemHint {
  const w = ` 重量${it.weight}`;
  const h: ItemHint = { name: it.name, line1: '', line2: '', line3: '', useable: true };
  const dura = ` 持久${duraStr(it.dura, it.duraMax)}`;
  const m = it.stdMode;
  if (m === 0) {
    h.line1 = w;
    const ac = it.ac.lo;
    const mac = it.mac.lo;
    const pct = it.shape === 3 ? '%' : '';
    const pre = it.shape === 0 ? '恢复 ' : '立即恢复 ';
    if (it.shape === 0 || it.shape === 1 || it.shape === 3) {
      if (ac > 0 && mac === 0) h.line2 = `${pre}${ac}${pct}生命值`;
      else if (mac > 0 && ac === 0) h.line2 = `${it.shape === 1 ? '立即恢复' : pre}${mac}${pct}魔法值`;
      else if (ac > 0 && mac > 0) h.line2 = `${pre}${ac}${pct}生命值 和 ${mac}${pct}魔法值`;
    }
  } else if (m >= 1 && m <= 3) {
    h.line1 = `重量${it.weight}`;
    if (it.shape === 13 && m === 3) h.line2 = `授予用户 ${it.duraMax} 点经验值`;
  } else if (m === 4) {
    h.line1 = w;
    h.line3 = `需要等级${it.duraMax}`;
    const book = ['武士秘籍', '法师秘籍', '道士秘籍'][it.shape];
    h.useable = false;
    if (book) {
      h.line2 = book;
      h.useable = me.job === it.shape && me.level >= it.duraMax;
    }
  } else if (m === 5 || m === 6) {
    if ((it.reserved & 1) !== 0) h.name = `(*)${it.name}`;
    h.line1 = w + dura;
    if (nonZero(it.dc)) h.line2 += `攻击${pair(it.dc)} `;
    if (nonZero(it.mc)) h.line2 += `魔法${pair(it.mc)} `;
    if (nonZero(it.sc)) h.line2 += `道术${pair(it.sc)} `;
    if (it.source <= -1 && it.source >= -50) h.line2 += `强度+${-it.source} `;
    if (it.source <= -51 && it.source >= -100) h.line2 += `神圣-${-it.source - 50} `;
    if (it.ac.hi > 0) h.line3 += `准确+${it.ac.hi} `;
    if (it.mac.hi > 0) h.line3 += it.mac.hi > 10 ? `攻击速度+${it.mac.hi - 10} ` : `攻击速度-${it.mac.hi} `;
    if (it.ac.lo > 0) h.line3 += `幸运+${it.ac.lo} `;
    if (it.mac.lo > 0) h.line3 += `诅咒+${it.mac.lo} `;
    const n = need(it, me);
    h.line3 += n.text;
    h.useable = n.ok;
  } else if (m === 10 || m === 11) {
    h.line1 = w + dura;
    if (nonZero(it.ac)) h.line2 = `防御${pair(it.ac)} `;
    if (nonZero(it.mac)) h.line2 += `魔御${pair(it.mac)} `;
    if (nonZero(it.dc)) h.line2 += `攻击${pair(it.dc)} `;
    if (nonZero(it.mc)) h.line2 += `魔法${pair(it.mc)} `;
    if (nonZero(it.sc)) h.line2 += `道术${pair(it.sc)}`;
    if ((it.source & 0xff) > 0) h.line3 += `幸运+${it.source & 0xff} `;
    if (((it.source >> 8) & 0xff) > 0) h.line3 += `诅咒+${(it.source >> 8) & 0xff} `;
    const n = need(it, me);
    h.line3 += n.text;
    h.useable = n.ok;
  } else if ([15, 19, 20, 21, 22, 23, 24, 26, 51, 52, 53, 54, 62, 63, 64].includes(m)) {
    h.line1 = w + dura;
    if (m === 19 || m === 53) {
      if (nonZero(it.ac)) h.line2 += `魔法躲避+${it.ac.hi}0% `;
      if (it.mac.lo > 0) h.line2 += `诅咒+${it.mac.lo} `;
      if (it.mac.hi > 0) h.line2 += `幸运+${it.mac.hi} `;
    } else if (m === 20 || m === 24 || m === 52) {
      if (nonZero(it.ac)) h.line2 += `准确+${it.ac.hi} `;
      if (nonZero(it.mac)) h.line2 += `敏捷+${it.mac.hi} `;
    } else if (m === 21 || m === 54) {
      if (it.ac.hi > 0) h.line2 += `体力恢复+${it.ac.hi}0% `;
      if (it.mac.hi > 0) h.line2 += `魔法恢复+${it.mac.hi}0% `;
      if (it.ac.lo > 0) h.line2 += `攻击速度+${it.ac.lo} `;
      if (it.mac.lo > 0) h.line2 += `攻击速度-${it.mac.lo} `;
    } else if (m === 23) {
      if (it.ac.hi > 0) h.line2 += `毒物躲避+${it.ac.hi}0% `;
      if (it.mac.hi > 0) h.line2 += `中毒恢复+${it.mac.hi}0% `;
      if (it.ac.lo > 0) h.line2 += `攻击速度+${it.ac.lo} `;
      if (it.mac.lo > 0) h.line2 += `攻击速度-${it.mac.lo} `;
    } else if (m === 62) {
      if (it.ac.hi > 0) h.line2 += `手执负重+${it.ac.hi} `;
      if (it.mac.hi > 0) h.line2 += `装备负重+${it.mac.hi} `;
      if (it.mac.lo > 0) h.line2 += `背包负重+${it.mac.lo} `;
    } else if (m === 63) {
      if (it.ac.lo > 0) h.line2 += `体力恢复+${it.ac.lo} `;
      if (it.ac.hi > 0) h.line2 += `魔法恢复+${it.ac.hi} `;
      if (it.mac.lo > 0) h.line2 += `诅咒+${it.mac.lo} `;
      if (it.mac.hi > 0) h.line2 += `运气+${it.mac.hi} `;
    } else {
      if (nonZero(it.ac)) h.line2 += `防御${pair(it.ac)} `;
      if (nonZero(it.mac)) h.line2 += `魔御${pair(it.mac)} `;
    }
    if (nonZero(it.dc)) h.line2 += `攻击${pair(it.dc)} `;
    if (nonZero(it.mc)) h.line2 += `魔法${pair(it.mc)} `;
    if (nonZero(it.sc)) h.line2 += `道术${pair(it.sc)} `;
    if (it.source <= -1 && it.source >= -50) h.line2 += `幸运+${-it.source}`;
    if (it.source <= -51 && it.source >= -100) h.line2 += `诅咒-${-it.source - 50}`;
    const n = need(it, me);
    h.line3 += n.text;
    h.useable = n.ok;
  } else if (m === 25) {
    h.line1 = w;
    h.line2 = `数量${duraStr(it.dura, it.duraMax, 100)}`;
  } else if (m === 30) {
    h.line1 = w + dura;
  } else if (m === 40) {
    h.line1 = `${w} 品质${duraStr(it.dura, it.duraMax)}`;
  } else if (m === 42) {
    h.line1 = `${w} 合成物品`;
  } else if (m === 43) {
    h.line1 = `${w} 纯度${bankersRound(it.dura / 1000)}`;
  } else {
    h.line1 = w;
  }
  return h;
}
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/client && npm run typecheck`
Expected: `Test Files  14 passed (14)`, `Tests  76 passed (76)`; `tsc` prints nothing.

- [ ] **Step 5: Commit**

```bash
git add packages/client/src/ui/itemHint.ts packages/client/src/ui/itemHint.test.ts
git commit -m "client: item hint texts (GetMouseItemInfo) and gold string"
```

---

### Task 14: Delphi window geometry, icon sprites, bag window and belt (`client`)

**Files:**
- Create: `packages/client/src/ui/uiLayout.ts`, `packages/client/src/ui/iconSprite.ts`,
  `packages/client/src/ui/bagWindow.ts`, `packages/client/src/ui/beltBar.ts`
- Test: `packages/client/src/ui/uiLayout.test.ts`

`uiLayout.ts` keeps every rectangle and image index from the Delphi form code in one place, with the file:line of
each: the bag window `DItemBag` (Prguse 3, grid 8 x 5 cells of 36 x 32 at (20, 13), gold text, close button), the
bottom bar buttons (state, bag, logout `{530, 104}` with image 136), the belt (6 cells over the bar, keys 1-6), the
state window `DStateWin` (`{568, 52, 232, 325}`, the 10 equipment slot rectangles, the doll origin, the page
backgrounds 376/377/382/383, the text columns of pages 1 and 2). `IconSprite` draws one frame of a library at a place
computed from the frame size (so the icons centre in their cells, `FState.pas` `DItemGridGridPaint`). `BagWindow` and
`BeltBar` draw the items from `Inventory`, the hover hint (Task 13) and the gold amount, and report clicks through
the widget layer (Task 11). Item icons come from `items`, the doll from `stateitem` (Task 3).

- [ ] **Step 1: Write the failing test**

Write `packages/client/src/ui/uiLayout.test.ts` (full content):

```ts
import { describe, expect, it } from 'vitest';
import { U_ARMRINGL, U_DRESS, U_WEAPON } from '@mir2/shared/game/items';
import {
  bagIconPos, bagSlot, beltRect, BOARD_TOP, centred, expPercent, nameX, STATE_SLOTS, STATE_WINDOW,
} from './uiLayout';

describe('Delphi window geometry (FState.pas)', () => {
  it('bag slots: col + row * 8 + 6; icons centred with -1/+1', () => {
    expect([bagSlot(0, 0), bagSlot(7, 0), bagSlot(0, 1), bagSlot(7, 4)]).toEqual([6, 13, 14, 45]);
    expect(bagIconPos(20, 13, 30, 28)).toEqual({ x: 22, y: 16 });
    expect(bagIconPos(20, 13, 31, 27)).toEqual({ x: 21, y: 16 });
  });

  it('belt buttons at 285 + 43 i, 59 on the board (screen y 408)', () => {
    expect([beltRect(0), beltRect(5)]).toEqual([{ x: 285, y: 59, w: 32, h: 29 }, { x: 500, y: 59, w: 32, h: 29 }]);
    expect(BOARD_TOP + beltRect(0).y).toBe(408);
    expect(centred(beltRect(1), 24, 21)).toEqual({ x: 332, y: 63 });
  });

  it('state window at 800 - 232, 52; nine equipment buttons (slots 0-8)', () => {
    expect([STATE_WINDOW.x, STATE_WINDOW.y]).toEqual([568, 52]);
    expect(STATE_SLOTS.map((s) => s.slot).sort()).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8]);
    expect(STATE_SLOTS.find((s) => s.slot === U_DRESS)!.rect).toEqual({ x: 96, y: 122, w: 53, h: 112 });
    expect(STATE_SLOTS.find((s) => s.slot === U_WEAPON)!.onDoll).toBe(true);
    expect(STATE_SLOTS.find((s) => s.slot === U_ARMRINGL)!.rect.x).toBe(169);
  });

  it('exp percent with two decimals; the name centred over 90 px', () => {
    expect([expPercent(15, 100), expPercent(1, 3), expPercent(5, 0)]).toEqual(['15.00%', '33.33%', '0.00%']);
    expect([nameX(30), nameX(31)]).toEqual([107, 106]);
  });
});
```

- [ ] **Step 2: Run it to see it fail**

Run: `npx vitest run packages/client/src/ui/uiLayout.test.ts`
Expected: FAIL (`Failed to resolve import "./uiLayout"`).

- [ ] **Step 3: Write the geometry, the icon sprite, the bag window and the belt**

Write `packages/client/src/ui/uiLayout.ts` (full content):

```ts
// The Delphi window geometry of the M3 screens (MirClient/FState.pas), as plain numbers so they can be tested without
// Pixi. Screen 800 x 600; the bottom board Prguse[1] (800 x 251) starts at y = 349.
import {
  U_ARMRINGL, U_ARMRINGR, U_DRESS, U_HELMET, U_NECKLACE, U_RIGHTHAND, U_RINGL, U_RINGR, U_WEAPON,
} from '@mir2/shared/game/items';
import { BELT_COUNT } from '../game/inventory';
import type { UiRect } from './widgets';

export const PRGUSE = 'prguse';
export const ITEMS_LIB = 'items';
export const STATE_ITEM_LIB = 'stateitem';
/** Prguse[371]: the [X] close button of the bag and state windows (drawn only while pressed). */
export const CLOSE_BUTTON = 371;

// Bag window DItemBag (FState.pas:1244-1272).
export const BAG_BG = 3;
export const BAG_GOLD = 29;
export const BAG_COLS = 8;
export const BAG_ROWS = 5;
export const BAG_WINDOW: UiRect = { x: 0, y: 0, w: 336, h: 270 };
export const BAG_GRID = { x: 20, y: 13, colW: 36, rowH: 32 };
export const BAG_GOLD_BUTTON: UiRect = { x: 10, y: 190, w: 36, h: 21 };
export const BAG_CLOSE: UiRect = { x: 309, y: 202, w: 16, h: 23 };
/** DItemBagDirectPaint (FState.pas:4643-4655): gold text and hint positions inside the window. */
export const BAG_GOLD_TEXT = { x: 65, y: 185 };
export const BAG_HINT = { x: 70, y: 215, line: 14 };

/** Bag slot of a grid cell (FState.pas:4710): col + row * 8 + 6. */
export function bagSlot(col: number, row: number): number {
  return col + row * BAG_COLS + BELT_COUNT;
}

/** DItemGridGridPaint (FState.pas:4831-4850): the icon centred in the cell, 1 px left and 1 px down. */
export function bagIconPos(cellX: number, cellY: number, w: number, h: number): { x: number; y: number } {
  return { x: cellX + Math.floor((BAG_GRID.colW - w) / 2) - 1, y: cellY + Math.floor((BAG_GRID.rowH - h) / 2) + 1 };
}

// Bottom board and belt (FState.pas:1276-1366).
export const BOARD_TOP = 349;
export const BOARD: UiRect = { x: 0, y: BOARD_TOP, w: 800, h: 251 };
export const BELT_X = 285;
export const BELT_STEP = 43;
export const BELT_Y = 59;
export const BELT_SIZE = { w: 32, h: 29 };
/** The board buttons, relative to the board: DMyState Prguse[8], DMyBag Prguse[9] (drawn only while pressed), and
 * DBotLogout Prguse[136] (137 while pressed) (FState.pas:1290-1335, DlgConf defaults). */
export const STATE_BUTTON = { x: 643, y: 61, w: 24, h: 24, image: 8 };
export const BAG_BUTTON = { x: 682, y: 41, w: 24, h: 22, image: 9 };
export const LOGOUT_BUTTON = { x: 530, y: 104, w: 28, h: 13, image: 136 };

/** DBelt{i+1} relative to the board. */
export function beltRect(i: number): UiRect {
  return { x: BELT_X + BELT_STEP * i, y: BELT_Y, w: BELT_SIZE.w, h: BELT_SIZE.h };
}

/** A frame of size (w, h) centred in a rectangle (DSWLightDirectPaint, DBelt1DirectPaint: Delphi div). */
export function centred(r: UiRect, w: number, h: number): { x: number; y: number } {
  return { x: r.x + Math.floor((r.w - w) / 2), y: r.y + Math.floor((r.h - h) / 2) };
}

// State window DStateWin (FState.pas:1015-1160, 2896-3180).
export const STATE_BG = 370;
export const STATE_PAGES = 4;
/** Left = 800 - Prguse[370].Width (232), Top = 52. */
export const STATE_WINDOW: UiRect = { x: 800 - 232, y: 52, w: 232, h: 325 };
export const STATE_CLOSE: UiRect = { x: 8, y: 39, w: 16, h: 23 };
export const STATE_PREV = { x: 7, y: 128, w: 24, h: 23, image: 373 };
export const STATE_NEXT = { x: 7, y: 187, w: 24, h: 23, image: 372 };
/** Page backgrounds at (38, 52) inside the window: the doll (male 376, female 377), page 2 382, page 3 383. */
export const STATE_PAGE_ORIGIN = { x: 38, y: 52 };
export const DOLL_MALE = 376;
export const DOLL_FEMALE = 377;
export const PAGE2_BG = 382;
export const PAGE3_BG = 383;
/** The doll layers are drawn at (31, 96) plus each frame's own offset (FState.pas:2930-2975). */
export const DOLL_ORIGIN = { x: 31, y: 96 };
/**
 * Doll hair. Delphi draws Prguse[440 + hair div 2] (male) / [441 + hair div 2] (female) (FState.pas:2934-2936) for the
 * 1.76 hair values; with the mir2-web styles 3-10 most of those frames are empty (444, 448, 449) or a picture (450), so
 * the doll uses Prguse[442] (short hair) for men and [441] (long hair) for women.
 */
export const DOLL_HAIR = [442, 441] as const;
/** Page 1 values (FState.pas:2958-2970): AC, MAC, DC, MC, SC, HP, MP at (115, 98) + 20 per row. */
export const PAGE1_TEXT = { x: 115, y: 98, row: 20 };
/** Page 2 (FState.pas:2985-3040): labels at (60, 70), values at (145, 70), 14 per row. */
export const PAGE2_TEXT = { x: 60, valueX: 145, y: 70, row: 14 };
/** The hint of the worn item under the mouse (FState.pas:3124-3153) and the character name (3160-3166). */
export const STATE_HINT = { x: 37, y: 272, line: 14 };
export const STATE_NAME = { x: 77, w: 90, y: 22 };

/** The equipment buttons DSW* of page 0 (FState.pas:1024-1070), relative to the window. */
export const STATE_SLOTS: readonly { slot: number; rect: UiRect; onDoll: boolean }[] = [
  { slot: U_NECKLACE, rect: { x: 169, y: 88, w: 34, h: 30 }, onDoll: false },
  { slot: U_HELMET, rect: { x: 115, y: 85, w: 18, h: 18 }, onDoll: true },
  { slot: U_RIGHTHAND, rect: { x: 169, y: 127, w: 34, h: 30 }, onDoll: false },
  { slot: U_ARMRINGR, rect: { x: 43, y: 177, w: 34, h: 30 }, onDoll: false },
  { slot: U_ARMRINGL, rect: { x: 169, y: 177, w: 34, h: 30 }, onDoll: false },
  { slot: U_RINGR, rect: { x: 43, y: 217, w: 34, h: 30 }, onDoll: false },
  { slot: U_RINGL, rect: { x: 169, y: 217, w: 34, h: 30 }, onDoll: false },
  { slot: U_WEAPON, rect: { x: 47, y: 70, w: 47, h: 87 }, onDoll: true },
  { slot: U_DRESS, rect: { x: 96, y: 122, w: 53, h: 112 }, onDoll: true },
];

/** FloatToStrFixFmt(100 * Exp / MaxExp, 3, 2) + '%' (FState.pas:2991). */
export function expPercent(exp: number, maxExp: number): string {
  return `${maxExp > 0 ? ((100 * exp) / maxExp).toFixed(2) : '0.00'}%`;
}

/** The character name centred over 90 px from x = 77 (FState.pas:3164). */
export function nameX(width: number): number {
  return STATE_NAME.x + Math.floor((STATE_NAME.w - width) / 2);
}
```

Write `packages/client/src/ui/iconSprite.ts` (full content):

```ts
// One library frame drawn at a position computed from its size (item icons, doll layers, window art). The frame
// loads on the first request; a newer request wins over an older one that loads later.
import { Container, Sprite, Text, type TextStyleOptions } from 'pixi.js';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';

export type Placement = (f: FrameTexture) => { x: number; y: number };

export class IconSprite {
  readonly sprite = new Sprite();
  private key = '';
  private seq = 0;

  constructor(private readonly loader: LibraryLoader, parent: Container) {
    this.sprite.visible = false;
    parent.addChild(this.sprite);
  }

  /** Shows frame `index` of `lib` (null hides). `place` gets the frame and returns the top-left. */
  show(lib: string, index: number | null, place: Placement, placeKey = ''): void {
    const key = index === null ? '' : `${lib}#${index}#${placeKey}`;
    if (key === this.key) return;
    this.key = key;
    const mine = ++this.seq;
    if (index === null) {
      this.sprite.visible = false;
      return;
    }
    void this.loader.frame(lib, index).then((f) => {
      if (mine !== this.seq || this.sprite.destroyed) return;
      if (!f) {
        this.sprite.visible = false;
        return;
      }
      const p = place(f);
      this.sprite.texture = f.texture;
      this.sprite.position.set(p.x, p.y);
      this.sprite.visible = true;
    }, () => {});
  }
}

/** Canvas text like the Delphi TextOut (Font 9 pt, transparent background). */
export const UI_FONT: TextStyleOptions = { fontFamily: 'SimSun, monospace', fontSize: 12, fill: 0xffffff };

export function uiText(parent: Container, color = 0xffffff, size = 12): Text {
  const t = new Text({ text: '', style: { ...UI_FONT, fontSize: size, fill: color } });
  parent.addChild(t);
  return t;
}

export function setText(t: Text, text: string, x: number, y: number, color?: number): void {
  if (t.text !== text) t.text = text;
  t.position.set(x, y);
  if (color !== undefined && t.style.fill !== color) t.style.fill = color;
}
```

Write `packages/client/src/ui/bagWindow.ts` (full content):

```ts
// The bag window DItemBag (MirClient/FState.pas:1244-1272 layout, 4622-4660 DItemBagDirectPaint, 4831-4850 grid paint,
// 4853-4870 DGoldClick): Prguse[3] at (0, 0), the 8 x 5 grid of 36 x 32 cells at (20, 13) for bag slots 6-45, the gold
// button Prguse[29] at (10, 190), the gold amount at (65, 185), the close button Prguse[371] at (309, 202) (drawn only
// while pressed) and the hint of the item under the mouse at (70, 215): name yellow, line 1 after it, lines 2 and 3
// 14 px lower each (line 3 red when not useable). The repair button (M5) is left out.
import { Container, Sprite } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import type { Inventory } from '../game/inventory';
import { IconSprite, setText, uiText } from './iconSprite';
import { goldStr, itemHint, type HintSelf } from './itemHint';
import {
  BAG_BG, BAG_CLOSE, BAG_COLS, BAG_GOLD, BAG_GOLD_BUTTON, BAG_GOLD_TEXT, BAG_GRID, BAG_HINT, BAG_ROWS, BAG_WINDOW,
  bagIconPos, bagSlot, CLOSE_BUTTON, ITEMS_LIB, PRGUSE,
} from './uiLayout';
import { Button, Control, Grid } from './widgets';

export interface BagHandlers {
  /** A click on bag slot 6..45 (DItemGridGridSelect). */
  slot(idx: number): void;
  /** A double click on bag slot 6..45 (DItemGridDblClick); ctrl = move to the belt. */
  slotDbl(idx: number, ctrl: boolean): void;
  gold(): void;
}

export class BagWindow {
  readonly view = new Container();
  readonly control = new Control('bag', BAG_WINDOW.x, BAG_WINDOW.y, BAG_WINDOW.w, BAG_WINDOW.h);
  readonly grid: Grid;
  readonly goldButton: Button;
  readonly closeButton: Button;
  /** Slot under the mouse (g_MouseItem), -1 = none. */
  hover = -1;
  private readonly icons: IconSprite[] = [];
  private readonly closeSprite = new Sprite();
  private readonly goldText;
  private readonly hintName;
  private readonly hint1;
  private readonly hint2;
  private readonly hint3;

  constructor(private readonly loader: LibraryLoader, private readonly inv: Inventory, h: BagHandlers) {
    this.control.visible = false;
    this.grid = this.control.add(new Grid('bag-grid', BAG_GRID.x, BAG_GRID.y, BAG_COLS, BAG_ROWS, BAG_GRID.colW, BAG_GRID.rowH));
    const g = BAG_GOLD_BUTTON;
    this.goldButton = this.control.add(new Button('bag-gold', g.x, g.y, g.w, g.h));
    this.closeButton = this.control.add(new Button('bag-close', BAG_CLOSE.x, BAG_CLOSE.y, BAG_CLOSE.w, BAG_CLOSE.h));
    this.grid.onSelect = (c, r) => h.slot(bagSlot(c, r));
    this.grid.onCellDblClick = (c, r, m) => h.slotDbl(bagSlot(c, r), m.ctrl);
    this.grid.onCellMove = (c, r) => {
      this.hover = bagSlot(c, r);
    };
    this.control.onMouseMove = () => {
      this.hover = -1;
    };
    this.goldButton.onClick = () => h.gold();
    this.closeButton.onClick = () => {
      this.control.visible = false;
    };
    const bg = new IconSprite(loader, this.view);
    bg.show(PRGUSE, BAG_BG, () => ({ x: 0, y: 0 }));
    new IconSprite(loader, this.view).show(PRGUSE, BAG_GOLD, () => ({ x: g.x, y: g.y }));
    for (let i = 0; i < BAG_COLS * BAG_ROWS; i++) this.icons.push(new IconSprite(loader, this.view));
    this.view.addChild(this.closeSprite);
    this.goldText = uiText(this.view);
    this.hintName = uiText(this.view, 0xffff00);
    this.hint1 = uiText(this.view);
    this.hint2 = uiText(this.view);
    this.hint3 = uiText(this.view);
    void loader.frame(PRGUSE, CLOSE_BUTTON).then((f) => {
      if (f && !this.closeSprite.destroyed) this.closeSprite.texture = f.texture;
    });
  }

  /** OpenItemBag (FState.pas:1885-1890): toggle. */
  toggle(): void {
    this.control.visible = !this.control.visible;
  }

  /** Redraws from the inventory and the player (cheap when nothing changed). hoverBelt = the belt slot under the mouse. */
  update(gold: number, me: HintSelf, hoverBelt: number): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    const x0 = this.control.screenX();
    const y0 = this.control.screenY();
    this.view.position.set(x0, y0);
    for (let r = 0; r < BAG_ROWS; r++) {
      for (let c = 0; c < BAG_COLS; c++) {
        const it = this.inv.bag[bagSlot(c, r)];
        const cx = this.grid.x + c * BAG_GRID.colW;
        const cy = this.grid.y + r * BAG_GRID.rowH;
        this.icons[c + r * BAG_COLS].show(ITEMS_LIB, it ? it.looks : null, (f) => bagIconPos(cx, cy, f.width, f.height));
      }
    }
    this.closeSprite.visible = this.closeButton.downed;
    this.closeSprite.position.set(this.closeButton.x, this.closeButton.y);
    setText(this.goldText, goldStr(gold), BAG_GOLD_TEXT.x, BAG_GOLD_TEXT.y);
    const slot = this.hover >= 0 ? this.hover : hoverBelt;
    const it = slot >= 0 ? this.inv.bag[slot] : null;
    if (!it) {
      for (const t of [this.hintName, this.hint1, this.hint2, this.hint3]) t.visible = false;
      return;
    }
    const h = itemHint(it, me);
    for (const t of [this.hintName, this.hint1, this.hint2, this.hint3]) t.visible = true;
    const H = BAG_HINT;
    setText(this.hintName, h.name, H.x, H.y);
    setText(this.hint1, h.line1, H.x + this.hintName.width, H.y);
    setText(this.hint2, h.line2, H.x, H.y + H.line);
    setText(this.hint3, h.line3, H.x, H.y + 2 * H.line, h.useable ? 0xffffff : 0xff0000);
  }
}
```

Write `packages/client/src/ui/beltBar.ts` (full content):

```ts
// The belt: DBelt1..6 on the bottom board (MirClient/FState.pas:1340-1366 layout, 4010-4097 paint, click, double click):
// x = 285 + 43 * i, y = 59 relative to the board, 32 x 29; the icon Items[Looks] centred, the slot number i + 1 at
// (13, 19) (PomiTextOut: Shanda Prguse has no digit frames 30-39, so the number is plain text).
import { Container } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import { BELT_COUNT, type Inventory } from '../game/inventory';
import { IconSprite, setText, uiText } from './iconSprite';
import { beltRect, centred, ITEMS_LIB } from './uiLayout';
import { Button, type Control } from './widgets';

export interface BeltHandlers {
  click(idx: number): void;
  dblClick(idx: number): void;
}

export class BeltBar {
  readonly view = new Container();
  readonly buttons: Button[] = [];
  /** Belt slot under the mouse (for the bag hint), -1 = none. */
  hover = -1;
  private readonly icons: IconSprite[] = [];

  constructor(loader: LibraryLoader, private readonly inv: Inventory, board: Control, h: BeltHandlers) {
    for (let i = 0; i < BELT_COUNT; i++) {
      const r = beltRect(i);
      const b = board.add(new Button(`belt-${i}`, r.x, r.y, r.w, r.h));
      b.onClick = () => h.click(i);
      b.onDblClick = () => h.dblClick(i);
      b.onMouseMove = () => {
        this.hover = i;
      };
      this.buttons.push(b);
      this.icons.push(new IconSprite(loader, this.view));
      setText(uiText(this.view, 0xffffff, 10), String(i + 1), b.screenX() + 13 + 8, b.screenY() + 19);
    }
  }

  update(): void {
    this.buttons.forEach((b, i) => {
      const it = this.inv.bag[i];
      this.icons[i].show(ITEMS_LIB, it ? it.looks : null, (f) => centred(b.screenRect(), f.width, f.height));
    });
  }
}
```

- [ ] **Step 4: Run the tests**

Run: `npx vitest run packages/client && npm run typecheck`
Expected: `Test Files  15 passed (15)`, `Tests  80 passed (80)`; `tsc` prints nothing. (The windows are checked on
screen in Task 18.)

- [ ] **Step 5: Commit**

```bash
git add packages/client/src/ui/uiLayout.ts packages/client/src/ui/uiLayout.test.ts packages/client/src/ui/iconSprite.ts packages/client/src/ui/bagWindow.ts packages/client/src/ui/beltBar.ts
git commit -m "client: Delphi window geometry, bag window and belt"
```

---

### Task 15: Equipment and status window (`client`)

**Files:**
- Create: `packages/client/src/ui/stateWindow.ts`

`DStateWin` (`FState.pas:1015-1160` layout, `2896-3180` paint, `3332-3490` slot clicks, `3508-3566` close and page
buttons, `3570-3640` hints). Page 0 is the paper doll: the body (Prguse 376 male / 377 female), the hair (Prguse 442
male / 441 female, see Deviations), then dress, weapon and helmet from `stateitem` at their own frame offsets; the
necklace, rings, bracelets and candle are drawn centred in their slot buttons. Page 1 shows AC, MAC, DC, MC, SC, HP,
MP; page 2 shows exp %, the three weights (red when over the limit) and the `SM_SUBABILITY` values; page 3 is the
skill page background (skills come in M4). The close, previous and next buttons are drawn only while pressed (as in
Delphi). A click on a slot calls `onSlot(slot)`; the play scene (Task 17) turns it into take-on or take-off.

- [ ] **Step 1: Write the window**

Write `packages/client/src/ui/stateWindow.ts` (full content):

```ts
// The equipment / status window DStateWin (MirClient/FState.pas:1015-1160 layout, 2896-3180 DStateWinDirectPaint,
// 3181-3330 DSWLightDirectPaint, 3332-3490 DSWWeaponClick, 3508-3566 close and page buttons, 3570-3640 hints).
// Page 0: the paper doll (Prguse 376/377), hair, dress, weapon and helmet from StateItem with their own offsets, the
// jewels centred in their buttons; page 1: AC, MAC, DC, MC, SC, HP, MP; page 2: exp, weights and sub-stats on Prguse 382;
// page 3: the skill page background Prguse 383 (skills come in M4).
import { Container, Sprite } from 'pixi.js';
import type { Ability } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import type { Inventory } from '../game/inventory';
import { IconSprite, setText, uiText } from './iconSprite';
import { itemHint, type HintSelf } from './itemHint';
import {
  CLOSE_BUTTON, DOLL_FEMALE, DOLL_HAIR, DOLL_MALE, DOLL_ORIGIN, expPercent, nameX, PAGE1_TEXT, PAGE2_BG, PAGE2_TEXT,
  PAGE3_BG, PRGUSE, STATE_BG, STATE_CLOSE, STATE_HINT, STATE_NAME, STATE_NEXT, STATE_PAGE_ORIGIN, STATE_PAGES, STATE_PREV,
  STATE_SLOTS, STATE_WINDOW, STATE_ITEM_LIB, centred,
} from './uiLayout';
import { Button, Control } from './widgets';

/** SM_SUBABILITY values (ClMain.pas:4800-4809: g_nMyHitPoint, g_nMySpeedPoint, g_nMyAntiMagic, ...). */
export interface SubAbility {
  hit: number;
  speed: number;
  antiMagic: number;
  antiPoison: number;
  poisonRecover: number;
  healthRecover: number;
  spellRecover: number;
}

export interface StateView {
  name: string;
  sex: number;
  ability: Ability | null;
  sub: SubAbility;
  me: HintSelf;
}

const SILVER = 0xc0c0c0;
const RED = 0xff0000;
const PAGE2_LABELS = ['经验值', '背包负重', '装备负重', '手执负重', '精确度', '敏捷度', '魔法防御', '中毒防御', '中毒恢复', '体力恢复', '魔法恢复'];

export class StateWindow {
  readonly view = new Container();
  readonly control = new Control('state', STATE_WINDOW.x, STATE_WINDOW.y, STATE_WINDOW.w, STATE_WINDOW.h);
  readonly slotButtons = new Map<number, Button>();
  page = 0;
  /** g_MouseStateItem: the worn slot under the mouse, -1 = none. */
  hover = -1;
  private readonly closeButton: Button;
  private readonly prevButton: Button;
  private readonly nextButton: Button;
  private readonly pageBg: IconSprite;
  private readonly hair: IconSprite;
  private readonly dollLayers: IconSprite[];
  private readonly jewels = new Map<number, IconSprite>();
  private readonly downSprites: { button: Button; sprite: Sprite }[] = [];
  private readonly page0 = new Container();
  private readonly page1 = new Container();
  private readonly page2 = new Container();
  private readonly page1Text;
  private readonly page2Values;
  private readonly nameText;
  private readonly hintName;
  private readonly hint1;
  private readonly hint2;
  private readonly hint3;

  constructor(private readonly loader: LibraryLoader, private readonly inv: Inventory, onSlot: (slot: number) => void) {
    this.control.visible = false;
    new IconSprite(loader, this.view).show(PRGUSE, STATE_BG, () => ({ x: 0, y: 0 }));
    this.pageBg = new IconSprite(loader, this.view);
    this.view.addChild(this.page0, this.page1, this.page2);
    this.hair = new IconSprite(loader, this.page0);
    // Dress, weapon, helmet in this order (FState.pas:2938-2975).
    this.dollLayers = [new IconSprite(loader, this.page0), new IconSprite(loader, this.page0), new IconSprite(loader, this.page0)];
    for (const s of STATE_SLOTS) {
      const b = this.control.add(new Button(`state-slot-${s.slot}`, s.rect.x, s.rect.y, s.rect.w, s.rect.h));
      b.onClick = () => {
        if (this.page === 0) onSlot(s.slot);
      };
      b.onMouseMove = () => {
        this.hover = this.page === 0 ? s.slot : -1;
      };
      this.slotButtons.set(s.slot, b);
      if (!s.onDoll) this.jewels.set(s.slot, new IconSprite(loader, this.page0));
    }
    this.control.onMouseMove = () => {
      this.hover = -1;
    };
    this.closeButton = this.addDownButton('state-close', STATE_CLOSE, CLOSE_BUTTON, () => {
      this.control.visible = false;
    });
    this.prevButton = this.addDownButton('state-prev', STATE_PREV, STATE_PREV.image, () => this.turn(-1));
    this.nextButton = this.addDownButton('state-next', STATE_NEXT, STATE_NEXT.image, () => this.turn(1));
    this.page1Text = Array.from({ length: 7 }, () => uiText(this.page1));
    PAGE2_LABELS.forEach((l, i) => setText(uiText(this.page2, SILVER), l, PAGE2_TEXT.x, PAGE2_TEXT.y + PAGE2_TEXT.row * i));
    this.page2Values = PAGE2_LABELS.map(() => uiText(this.page2, SILVER));
    this.nameText = uiText(this.view);
    this.hintName = uiText(this.view, 0xffff00);
    this.hint1 = uiText(this.view);
    this.hint2 = uiText(this.view);
    this.hint3 = uiText(this.view);
  }

  private addDownButton(name: string, r: { x: number; y: number; w: number; h: number }, image: number, click: () => void): Button {
    const b = this.control.add(new Button(name, r.x, r.y, r.w, r.h));
    b.onClick = click;
    const sprite = new Sprite();
    sprite.position.set(r.x, r.y);
    sprite.visible = false;
    this.view.addChild(sprite);
    this.downSprites.push({ button: b, sprite });
    void this.loader.frame(PRGUSE, image).then((f) => {
      if (f && !sprite.destroyed) sprite.texture = f.texture;
    });
    return b;
  }

  /** DPrevStateClick / DNextStateClick (FState.pas:3552-3566). */
  turn(step: number): void {
    this.page = (this.page + step + STATE_PAGES) % STATE_PAGES;
  }

  /** OpenMyStatus (FState.pas:1872-1876): F10 sets page 0 first. */
  toggle(page?: number): void {
    if (page !== undefined) this.page = page;
    this.control.visible = !this.control.visible;
  }

  update(v: StateView): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());
    for (const d of this.downSprites) d.sprite.visible = d.button.downed;
    this.page0.visible = this.page === 0;
    this.page1.visible = this.page === 1;
    this.page2.visible = this.page === 2;
    const O = STATE_PAGE_ORIGIN;
    const bg = [v.sex === 1 ? DOLL_FEMALE : DOLL_MALE, null, PAGE2_BG, PAGE3_BG][this.page];
    this.pageBg.show(PRGUSE, bg, () => O);
    if (this.page === 0) this.drawDoll(v);
    if (this.page === 1) this.drawPage1(v.ability);
    if (this.page === 2) this.drawPage2(v);
    setText(this.nameText, v.name, 0, STATE_NAME.y);
    this.nameText.x = nameX(this.nameText.width);
    this.drawHint(v.me);
  }

  private drawDoll(v: StateView): void {
    const D = DOLL_ORIGIN;
    const atOffset = (f: { offX: number; offY: number }): { x: number; y: number } => ({ x: D.x + f.offX, y: D.y + f.offY });
    this.hair.show(PRGUSE, DOLL_HAIR[v.sex === 1 ? 1 : 0], atOffset);
    [0, 1, 4].forEach((slot, i) => {
      const it = this.inv.use[slot];
      this.dollLayers[i].show(STATE_ITEM_LIB, it ? it.looks : null, atOffset);
    });
    for (const [slot, icon] of this.jewels) {
      const it = this.inv.use[slot];
      const rect = this.slotButtons.get(slot)!;
      icon.show(STATE_ITEM_LIB, it ? it.looks : null, (f) => centred({ x: rect.x, y: rect.y, w: rect.w, h: rect.h }, f.width, f.height));
    }
  }

  private drawPage1(a: Ability | null): void {
    if (!a) return;
    const T = PAGE1_TEXT;
    const rows = [
      `${a.ac.lo}-${a.ac.hi}`, `${a.mac.lo}-${a.mac.hi}`, `${a.dc.lo}-${a.dc.hi}`, `${a.mc.lo}-${a.mc.hi}`, `${a.sc.lo}-${a.sc.hi}`,
      `${a.hp}/${a.maxHp}`, `${a.mp}/${a.maxMp}`,
    ];
    rows.forEach((r, i) => setText(this.page1Text[i], r, T.x, T.y + T.row * i));
  }

  private drawPage2(v: StateView): void {
    const a = v.ability;
    if (!a) return;
    const s = v.sub;
    const T = PAGE2_TEXT;
    const values: [string, boolean][] = [
      [expPercent(a.exp, a.maxExp), false],
      [`${a.weight}/${a.maxWeight}`, a.weight > a.maxWeight],
      [`${a.wearWeight}/${a.maxWearWeight}`, a.wearWeight > a.maxWearWeight],
      [`${a.handWeight}/${a.maxHandWeight}`, a.handWeight > a.maxHandWeight],
      [String(s.hit), false],
      [String(s.speed), false],
      [`+${s.antiMagic * 10}%`, false],
      [`+${s.antiPoison * 10}%`, false],
      [`+${s.poisonRecover * 10}%`, false],
      [`+${s.healthRecover * 10}%`, false],
      [`+${s.spellRecover * 10}%`, false],
    ];
    values.forEach(([text, red], i) => setText(this.page2Values[i], text, T.valueX, T.y + T.row * i, red ? RED : SILVER));
  }

  /** FState.pas:3124-3153: the hint of g_MouseStateItem at (37, 272), white, red when Dura = 0. */
  private drawHint(me: HintSelf): void {
    const it = this.hover >= 0 ? this.inv.use[this.hover] : null;
    const texts = [this.hintName, this.hint1, this.hint2, this.hint3];
    if (!it) {
      for (const t of texts) t.visible = false;
      return;
    }
    for (const t of texts) t.visible = true;
    const h = itemHint(it, me);
    const color = it.dura === 0 ? RED : 0xffffff;
    const H = STATE_HINT;
    setText(this.hintName, h.name, H.x, H.y);
    setText(this.hint1, h.line1, H.x + this.hintName.width, H.y, color);
    setText(this.hint2, h.line2, H.x, H.y + H.line, color);
    setText(this.hint3, h.line3, H.x, H.y + 2 * H.line, color);
  }
}
```

- [ ] **Step 2: Run the tests and the typecheck**

Run: `npx vitest run packages/client && npm run typecheck`
Expected: `Test Files  15 passed (15)`, `Tests  80 passed (80)`; `tsc` prints nothing. (The window is checked on screen
in Task 18: `state-equipment.png`, `state-stats.png`, `state-weights.png`.)

- [ ] **Step 3: Commit**

```bash
git add packages/client/src/ui/stateWindow.ts
git commit -m "client: equipment and status window (paper doll, jewels, stat pages, hints)"
```

---

### Task 16: HUD, dialogs and the bottom-bar status without the M2 readout (`client`)

**Files:**
- Create: `packages/client/src/ui/hud.ts`, `packages/client/src/ui/overlay.ts`
- Modify: `packages/client/src/ui/statusBar.ts`, `packages/client/src/scenes/playScene.ts`

`Hud` owns the `UiManager`, the bottom board as a control (so clicks on the bar never reach the map), the bag window,
the belt, the state window and the board buttons (state and bag drawn only while pressed, logout with Prguse 136/137,
`FState.pas` `DMyState`/`DMyBag`/`DLogout`), the window z-order, and the item on the cursor with its name
(`g_MovingItem`). `overlay.ts` adds a small HTML dialog (`dialog(text, withInput)`, ids `dlg`, `dlg-text`,
`dlg-input`, `dlg-ok`, `dlg-cancel`) for the two Delphi `DMessageDlg` uses in M3: "drop how much gold" and the
Restart question. Decision 8 replaces the M2 money/bag readout in `statusBar.ts`; the gold now shows in the bag window.
The one-line change in `playScene.ts` follows the new `StatusBar.set` signature (Task 17 rewrites the rest).

- [ ] **Step 1: Write the HUD and the dialog**

Write `packages/client/src/ui/hud.ts` (full content):

```ts
// The M3 screen widgets in one place: the bottom board (belt, DMyState, DMyBag, DBotLogout), the bag window, the state
// window, their z-order (g_DWinMan) and the item on the cursor (ClMain.pas:1646-1667: Items[Looks] centred on the
// mouse, the name in yellow at +9, +3; gold uses Items[115]).
import { Container, Sprite } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import type { Inventory } from '../game/inventory';
import { BagWindow, type BagHandlers } from './bagWindow';
import { BeltBar } from './beltBar';
import { IconSprite, setText, uiText } from './iconSprite';
import type { HintSelf } from './itemHint';
import { StateWindow, type StateView } from './stateWindow';
import { BAG_BUTTON, BOARD, ITEMS_LIB, LOGOUT_BUTTON, PRGUSE, STATE_BUTTON } from './uiLayout';
import { Button, Control, UiManager } from './widgets';

export interface HudHandlers extends BagHandlers {
  beltClick(idx: number): void;
  beltDblClick(idx: number): void;
  stateSlot(slot: number): void;
  logout(): void;
}

export interface HudView {
  gold: number;
  me: HintSelf;
  state: StateView;
  mouse: { x: number; y: number };
}

export class Hud {
  readonly ui = new UiManager();
  /** Board sprites, then the windows (re-sorted to the z-order), then the cursor item. */
  readonly view = new Container();
  readonly board = new Control('board', BOARD.x, BOARD.y, BOARD.w, BOARD.h);
  readonly bag: BagWindow;
  readonly belt: BeltBar;
  readonly state: StateWindow;
  private readonly boardLayer = new Container();
  private readonly windowLayer = new Container();
  private readonly cursorLayer = new Container();
  private readonly cursor: IconSprite;
  private readonly cursorName;
  private readonly downSprites: { button: Button; up: Sprite | null; down: Sprite }[] = [];

  constructor(loader: LibraryLoader, private readonly inv: Inventory, h: HudHandlers) {
    this.view.addChild(this.boardLayer, this.windowLayer, this.cursorLayer);
    this.ui.add(this.board);
    this.belt = new BeltBar(loader, inv, this.board, { click: h.beltClick, dblClick: h.beltDblClick });
    this.boardLayer.addChild(this.belt.view);
    this.bag = new BagWindow(loader, inv, h);
    this.ui.add(this.bag.control);
    this.state = new StateWindow(loader, inv, h.stateSlot);
    this.ui.add(this.state.control);
    this.windowLayer.addChild(this.bag.view, this.state.view);
    // DMyState / DMyBag draw their image only while pressed (DMyStateDirectPaint); DBotLogout draws 136, 137 pressed.
    this.boardButton(loader, 'state-button', STATE_BUTTON, false, () => this.state.toggle());
    this.boardButton(loader, 'bag-button', BAG_BUTTON, false, () => this.bag.toggle());
    this.boardButton(loader, 'logout-button', LOGOUT_BUTTON, true, () => h.logout());
    this.cursor = new IconSprite(loader, this.cursorLayer);
    this.cursorName = uiText(this.cursorLayer, 0xffff00);
  }

  private boardButton(loader: LibraryLoader, name: string, r: { x: number; y: number; w: number; h: number; image: number }, upImage: boolean, click: () => void): void {
    const b = this.board.add(new Button(name, r.x, r.y, r.w, r.h));
    b.onClick = click;
    const at = (s: Sprite): Sprite => {
      s.position.set(this.board.x + r.x, this.board.y + r.y);
      s.visible = false;
      this.boardLayer.addChild(s);
      return s;
    };
    const up = upImage ? at(new Sprite()) : null;
    const down = at(new Sprite());
    void loader.frame(PRGUSE, r.image).then((f) => {
      if (f && up && !up.destroyed) up.texture = f.texture;
      if (f && !upImage && !down.destroyed) down.texture = f.texture;
    });
    if (upImage) {
      void loader.frame(PRGUSE, r.image + 1).then((f) => {
        if (f && !down.destroyed) down.texture = f.texture;
      });
    }
    this.downSprites.push({ button: b, up, down });
  }

  /** The window and control under a point; true when the map below must not get the event. */
  covers(x: number, y: number): boolean {
    return this.ui.covers(x, y);
  }

  update(v: HudView): void {
    for (const d of this.downSprites) {
      if (d.up) d.up.visible = !d.button.downed;
      d.down.visible = d.button.downed;
    }
    if (!this.ui.covers(v.mouse.x, v.mouse.y)) {
      this.bag.hover = -1;
      this.belt.hover = -1;
      this.state.hover = -1;
    } else if (this.ui.hit(v.mouse.x, v.mouse.y)?.name.startsWith('belt-') !== true) {
      this.belt.hover = -1;
    }
    this.belt.update();
    this.bag.update(v.gold, v.me, this.belt.hover);
    this.state.update(v.state);
    // Window z-order follows g_DWinMan.
    const order = this.ui.windows.map((w) => (w === this.bag.control ? this.bag.view : w === this.state.control ? this.state.view : null));
    let z = 0;
    for (const view of order) if (view) this.windowLayer.setChildIndex(view, z++);
    const mv = this.inv.moving;
    this.cursor.show(ITEMS_LIB, mv ? mv.item.looks : null, (f) => ({ x: -Math.floor(f.width / 2), y: -Math.floor(f.height / 2) }));
    this.cursorLayer.position.set(v.mouse.x, v.mouse.y);
    this.cursorName.visible = mv !== null && mv.item.name !== '金币';
    if (mv) setText(this.cursorName, mv.item.name, 9, 3);
  }
}
```

Write `packages/client/src/ui/overlay.ts` (full content):

```ts
// DOM controls over the 800x600 canvas. M1 uses positioned <input>/<select>/<button> elements
// (spec section 7 allows HTML input for text entry; real inputs also keep Chinese input methods working).
// Coordinates are game pixels; the layer is scaled by the same whole number as the canvas.
export class Overlay {
  readonly root: HTMLDivElement;

  constructor(host: HTMLElement, scale: number) {
    this.root = document.createElement('div');
    this.root.className = 'mir-ui';
    Object.assign(this.root.style, {
      position: 'absolute', left: '0', top: '0', width: '800px', height: '600px',
      transform: `scale(${scale})`, transformOrigin: '0 0', pointerEvents: 'none',
    });
    host.appendChild(this.root);
  }

  clear(): void {
    this.root.replaceChildren();
  }

  input(id: string, x: number, y: number, w: number, opts: { password?: boolean; maxLength?: number } = {}): HTMLInputElement {
    const el = document.createElement('input');
    el.type = opts.password ? 'password' : 'text';
    if (opts.maxLength) el.maxLength = opts.maxLength;
    el.autocomplete = 'off';
    return this.place(el, id, x, y, w);
  }

  button(id: string, x: number, y: number, w: number, label: string, onClick: () => void): HTMLButtonElement {
    const el = document.createElement('button');
    el.type = 'button';
    el.textContent = label;
    el.addEventListener('click', onClick);
    return this.place(el, id, x, y, w);
  }

  select(id: string, x: number, y: number, w: number, options: readonly (readonly [string, string])[]): HTMLSelectElement {
    const el = document.createElement('select');
    for (const [value, label] of options) {
      const o = document.createElement('option');
      o.value = value;
      o.textContent = label;
      el.appendChild(o);
    }
    return this.place(el, id, x, y, w);
  }

  label(id: string, x: number, y: number, w: number, text = ''): HTMLDivElement {
    const el = document.createElement('div');
    el.className = 'mir-label';
    el.textContent = text;
    this.place(el, id, x, y, w);
    el.style.pointerEvents = 'none';
    return el;
  }

  /**
   * DMessageDlg (FState.pas): a modal box at the centre with a text, an optional input (DialogSize = 1) and OK / Cancel.
   * Resolves with the input text, or null for Cancel. Ids: dlg-text, dlg-input, dlg-ok, dlg-cancel.
   */
  dialog(text: string, withInput: boolean): Promise<string | null> {
    this.closeDialog();
    return new Promise((resolve) => {
      const box = document.createElement('div');
      box.id = 'dlg';
      Object.assign(box.style, {
        position: 'absolute', left: '250px', top: '220px', width: '300px', padding: '10px', background: 'rgba(0,0,0,0.85)',
        border: '1px solid #a08050', pointerEvents: 'auto',
      });
      const label = document.createElement('div');
      label.id = 'dlg-text';
      label.className = 'mir-label';
      label.textContent = text;
      box.appendChild(label);
      let input: HTMLInputElement | null = null;
      if (withInput) {
        input = document.createElement('input');
        input.id = 'dlg-input';
        input.autocomplete = 'off';
        Object.assign(input.style, { width: '100%', marginTop: '6px' });
        box.appendChild(input);
      }
      const done = (v: string | null): void => {
        box.remove();
        resolve(v);
      };
      const row = document.createElement('div');
      row.style.marginTop = '8px';
      for (const [id, caption, value] of [['dlg-ok', 'OK', true], ['dlg-cancel', 'Cancel', false]] as const) {
        const b = document.createElement('button');
        b.id = id;
        b.type = 'button';
        b.textContent = caption;
        Object.assign(b.style, { width: '80px', marginRight: '8px' });
        b.addEventListener('click', () => done(value ? (input?.value ?? '') : null));
        row.appendChild(b);
      }
      box.appendChild(row);
      this.root.appendChild(box);
      input?.focus();
    });
  }

  /** Removes an open dialog (without an answer). */
  closeDialog(): void {
    this.root.querySelector('#dlg')?.remove();
  }

  /** True while a dialog is open. */
  hasDialog(): boolean {
    return this.root.querySelector('#dlg') !== null;
  }

  /** A red line at the top, for example after a disconnect. */
  notice(text: string): void {
    let el = this.root.querySelector<HTMLDivElement>('#notice');
    if (!el) {
      el = this.label('notice', 10, 10, 780);
      el.style.color = '#f66';
    }
    el.textContent = text;
  }

  private place<T extends HTMLElement>(el: T, id: string, x: number, y: number, w: number): T {
    el.id = id;
    Object.assign(el.style, { position: 'absolute', left: `${x}px`, top: `${y}px`, width: `${w}px`, pointerEvents: 'auto' });
    this.root.appendChild(el);
    return el;
  }
}
```

- [ ] **Step 2: Change the status bar and its caller**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/client/src/scenes/playScene.ts b/packages/client/src/scenes/playScene.ts
index 7308753714a0db49ba97456bb4a28381cb18b71a..4bbcb818f4bb8bc0078741776e33f26ed6667108 100644
--- a/packages/client/src/scenes/playScene.ts
+++ b/packages/client/src/scenes/playScene.ts
@@ -369,7 +369,7 @@ export class PlayScene implements Scene {
     if (a) {
       this.status.set({
         job: this.job, level: a.level, hp: a.hp, maxHp: a.maxHp, mp: a.mp, maxMp: a.maxMp, exp: a.exp, maxExp: a.maxExp,
-        weight: a.weight, maxWeight: a.maxWeight, gold: this.gold, bag: this.bag.map((i) => i.name),
+        weight: a.weight, maxWeight: a.maxWeight,
       });
     }
   }
diff --git a/packages/client/src/ui/statusBar.ts b/packages/client/src/ui/statusBar.ts
index ea5188ef95d0dc724782bd7d42bc6703fbc65707..583c1a6d69c1c53a961747de9f62b81fbe4744f7 100644
--- a/packages/client/src/ui/statusBar.ts
+++ b/packages/client/src/ui/statusBar.ts
@@ -1,7 +1,7 @@
 // The live parts of the bottom bar (FState.pas:3725-3845 DBottomDirectPaint) at the Delphi positions: HP/MP orbs
 // (Prguse 5 + 6 for warriors below level 28, else the split orb Prguse 4), level text at (660, 496), exp bar Prguse 7 at
-// (666, 527) and weight bar at (666, 560). Plus M2 stand-ins until the M3 windows: chat lines in the chat box and a
-// gold / bag readout at the top left of the map view.
+// (666, 527) and weight bar at (666, 560), and the chat lines in the chat box. (The M2 gold / bag readout is gone: the
+// M3 bag and state windows show those values.)
 import { Container, Rectangle, Sprite, Text, Texture } from 'pixi.js';
 import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
 import { barWidth, hasHpOnlyOrb, orbTop } from './statusMath';
@@ -21,8 +21,6 @@ export interface StatusValues {
   maxExp: number;
   weight: number;
   maxWeight: number;
-  gold: number;
-  bag: readonly string[];
 }
 
 function crop(f: FrameTexture, x: number, y: number, w: number, h: number): Texture {
@@ -40,7 +38,6 @@ export class StatusBar {
   private readonly expBar = new Sprite();
   private readonly weightBar = new Sprite();
   private readonly level = new Text({ text: '', style: { ...textStyle, fontSize: 11 } });
-  private readonly money = new Text({ text: '', style: textStyle });
   private readonly chat = new Text({ text: '', style: { ...textStyle, fontSize: 12, lineHeight: CHAT.lineHeight } });
   private readonly lines: string[] = [];
   private frames: (FrameTexture | null)[] = [];
@@ -49,9 +46,8 @@ export class StatusBar {
   constructor(private readonly loader: LibraryLoader) {
     this.level.anchor.set(0, 0);
     this.level.position.set(660, 600 - 104);
-    this.money.position.set(8, 4);
     this.chat.position.set(CHAT.x, CHAT.y);
-    this.root.addChild(this.hpBase, this.hpFill, this.mpFill, this.expBar, this.weightBar, this.level, this.money, this.chat);
+    this.root.addChild(this.hpBase, this.hpFill, this.mpFill, this.expBar, this.weightBar, this.level, this.chat);
   }
 
   async load(): Promise<void> {
@@ -117,7 +113,5 @@ export class StatusBar {
         this.weightBar.visible = true;
       }
     }
-    const bag = v.bag.length > 0 ? `  Bag ${v.bag.length}: ${v.bag.join(', ')}` : '  Bag: empty';
-    this.money.text = `HP ${v.hp}/${v.maxHp}  Lv ${v.level}  Exp ${v.exp}/${v.maxExp}  Gold ${v.gold}${bag}`;
   }
 }
PATCH
```

- [ ] **Step 3: Run the tests and the typecheck**

Run: `npx vitest run packages/client && npm run typecheck`
Expected: `Test Files  15 passed (15)`, `Tests  80 passed (80)`; `tsc` prints nothing.

- [ ] **Step 4: Commit**

```bash
git add packages/client/src/ui/hud.ts packages/client/src/ui/overlay.ts packages/client/src/ui/statusBar.ts packages/client/src/scenes/playScene.ts
git commit -m "client: HUD (board buttons, window z-order, item on the cursor), dialogs, status bar without the M2 readout"
```

---

### Task 17: Play scene: bag, belt, equipment window, eat, drop, grey death screen, Restart (`client`)

**Files:**
- Modify: `packages/client/src/scenes/playScene.ts`, `packages/client/src/game/gameApp.ts`

The play scene creates the `Hud` and handles the M3 server messages: `SM_BAGITEMS` (the layout comes back from
`localStorage` key `mir2.bag.<character>`, decision 1), `SM_SENDUSEITEMS`, `SM_ADDITEM`,
`SM_TAKEON_OK/FAIL`, `SM_TAKEOFF_OK/FAIL`, `SM_EAT_OK/FAIL`, `SM_DROPITEM_SUCCESS/FAIL`, `SM_WEIGHTCHANGED`,
`SM_CHARSTATUSCHANGED` (hit speed for the client attack timer, `ITEM_SPEED` 25), `SM_SUBABILITY`,
`SM_FEATURECHANGED` (the actor gets the new dress and weapon). Input: the HUD gets the mouse first; F9 opens the bag,
F10 the state window; keys 1-6 eat from the belt (`EatBelt`); a double-click on a bag item equips or eats it,
Ctrl+double-click moves it to the belt; a click on the map with an item on the cursor drops it (gold asks for the
amount, `CM_DROPGOLD`); a right click puts the item back. While the player is dead the stage gets a grey
`ColorMatrixFilter` (Delphi `g_boViewFog` death screen). The logout button asks "是否重新选择人物 ?"; OK sends
`CM_SOFTCLOSE` and `CM_QUERYCHR` and switches to the select scene (decision 6). `window.__mir2` gets the TEST-ONLY
debug readers `bag()`, `useItems()`, `moving()`, `windows()` and `uiRect(name)` (names `bag-slot-N`, `belt-N`,
`state-slot-N`, `state-button`, `bag-button`, `logout-button`, `state-next`, `bag-close`, ...) for Task 18.

- [ ] **Step 1: Change the play scene and the debug interface**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/packages/client/src/game/gameApp.ts b/packages/client/src/game/gameApp.ts
index b93f9c9027b5df3ad6958d03a80aef44cc2a2943..1a514fcfcd251cfe758841130006fa59dc1eaf72 100644
--- a/packages/client/src/game/gameApp.ts
+++ b/packages/client/src/game/gameApp.ts
@@ -20,6 +20,15 @@ export interface DebugActor {
   dead: boolean;
   /** Last known HP (-1 = unknown). */
   hp: number;
+  /** The feature (dress, weapon, hair, race bytes). */
+  feature: number;
+}
+
+export interface DebugBagItem {
+  slot: number;
+  name: string;
+  makeIndex: number;
+  stdMode: number;
 }
 
 export interface DebugItem {
@@ -36,8 +45,15 @@ export interface DebugStatus {
   maxExp: number;
   hp: number;
   maxHp: number;
+  mp: number;
+  maxMp: number;
   gold: number;
   bag: string[];
+  ac: { lo: number; hi: number };
+  dc: { lo: number; hi: number };
+  weight: number;
+  wearWeight: number;
+  handWeight: number;
 }
 
 /** A rectangle in game pixels (800x600). */
@@ -59,9 +75,14 @@ export interface Scene {
   debugStatus?(): DebugStatus | null;
   debugScreenRect?(id: number): DebugRect | null;
   debugChat?(): string[];
+  debugBag?(): DebugBagItem[];
+  debugUseItems?(): (string | null)[];
+  debugMoving?(): string | null;
+  debugWindows?(): { bag: boolean; state: boolean; statePage: number };
+  debugUiRect?(name: string): DebugRect | null;
 }
 
-/** Read by e2e/m1.spec.ts and e2e/m2.spec.ts. */
+/** Read by the e2e tests (e2e/mir2Debug.ts has the same shape). */
 export interface Mir2Debug {
   scene(): string;
   actors(): DebugActor[];
@@ -70,6 +91,11 @@ export interface Mir2Debug {
   status(): DebugStatus | null;
   screenRect(id: number): DebugRect | null;
   chat(): string[];
+  bag(): DebugBagItem[];
+  useItems(): (string | null)[];
+  moving(): string | null;
+  windows(): { bag: boolean; state: boolean; statePage: number } | null;
+  uiRect(name: string): DebugRect | null;
 }
 
 export class GameApp {
@@ -92,6 +118,11 @@ export class GameApp {
       status: () => this.scene?.debugStatus?.() ?? null,
       screenRect: (id) => this.scene?.debugScreenRect?.(id) ?? null,
       chat: () => this.scene?.debugChat?.() ?? [],
+      bag: () => this.scene?.debugBag?.() ?? [],
+      useItems: () => this.scene?.debugUseItems?.() ?? [],
+      moving: () => this.scene?.debugMoving?.() ?? null,
+      windows: () => this.scene?.debugWindows?.() ?? null,
+      uiRect: (name) => this.scene?.debugUiRect?.(name) ?? null,
     };
     (window as unknown as { __mir2: Mir2Debug }).__mir2 = debug;
     await this.switchTo(first(this));
diff --git a/packages/client/src/scenes/playScene.ts b/packages/client/src/scenes/playScene.ts
index 4bbcb818f4bb8bc0078741776e33f26ed6667108..251878f928d5594e5239beffbc1ce5cd617b145c 100644
--- a/packages/client/src/scenes/playScene.ts
+++ b/packages/client/src/scenes/playScene.ts
@@ -1,33 +1,42 @@
 // Game screen: map, actors and ground items with the Delphi camera, the bottom bar, mouse movement with prediction,
-// melee targeting and pickup. Ports: PlayScn.pas (draw order, camera, picking), ClMain.pas (mouse and key input,
-// AttackTarget, MouseTimer, ProcessActionMessages gating, ActionLock, ActionFailed, message handlers), Actor.pas.
-import { Container, Graphics, Sprite, type Ticker } from 'pixi.js';
+// melee targeting and pickup; M3: bag, belt, equipment window, eating, dropping, the grey death screen and Restart.
+// Ports: PlayScn.pas (draw order, camera, picking, the death colour effect 1476-1477), ClMain.pas (mouse and key input,
+// AttackTarget, MouseTimer, ProcessActionMessages gating, ActionLock, ActionFailed, message handlers 5023-5108,
+// AppLogout 1723-1741), FState.pas (windows, through ui/hud.ts), Actor.pas.
+import { ColorMatrixFilter, Container, Graphics, Sprite, type Ticker } from 'pixi.js';
 import { backPos, getNextDirection } from '@mir2/shared/game/direction';
-import { raceOf } from '@mir2/shared/game/feature';
+import { dressOf, raceOf, sexOfDress } from '@mir2/shared/game/feature';
 import { walkGridFromMap, type WalkGrid } from '@mir2/shared/game/movement';
 import { parseMap } from '@mir2/shared/map/mapFile';
-import { decodeAbility, decodeClientItem, decodeItemList, decodeStruck, type Ability, type ClientItem } from '@mir2/shared/protocol/bodies';
+import { decodeAbility, decodeClientItem, decodeItemList, decodeStruck, decodeUseItems, type Ability } from '@mir2/shared/protocol/bodies';
 import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
 import {
-  CM_BIGHIT, CM_HEAVYHIT, CM_HIT, CM_PICKUP, CM_RUN, CM_TURN, CM_WALK, SM_ABILITY, SM_ACTION_FAIL, SM_ACTION_GOOD,
-  SM_ADDITEM, SM_BAGITEMS, SM_BIGHIT, SM_DEATH, SM_DISAPPEAR, SM_GOLDCHANGED, SM_HEALTHSPELLCHANGED, SM_HEAVYHIT, SM_HIT,
-  SM_ITEMHIDE, SM_ITEMSHOW, SM_LEVELUP, SM_LOGON, SM_NEWMAP, SM_NOWDEATH, SM_RUN, SM_STRUCK, SM_SYSMESSAGE, SM_TURN,
-  SM_USERNAME, SM_WALK, SM_WINEXP,
+  CM_BIGHIT, CM_DROPGOLD, CM_DROPITEM, CM_EAT, CM_HEAVYHIT, CM_HIT, CM_PICKUP, CM_QUERYCHR, CM_RUN, CM_SOFTCLOSE,
+  CM_TAKEOFFITEM, CM_TAKEONITEM, CM_TURN, CM_WALK, SM_ABILITY, SM_ACTION_FAIL, SM_ACTION_GOOD, SM_ADDITEM, SM_BAGITEMS,
+  SM_BIGHIT, SM_CHARSTATUSCHANGED, SM_DEATH, SM_DISAPPEAR, SM_DROPITEM_FAIL, SM_DROPITEM_SUCCESS, SM_EAT_FAIL, SM_EAT_OK,
+  SM_FEATURECHANGED, SM_GOLDCHANGED, SM_HEALTHSPELLCHANGED, SM_HEAVYHIT, SM_HIT, SM_ITEMHIDE, SM_ITEMSHOW, SM_LEVELUP,
+  SM_LOGON, SM_NEWMAP, SM_NOWDEATH, SM_RUN, SM_SENDUSEITEMS, SM_STRUCK, SM_SUBABILITY, SM_SYSMESSAGE, SM_TAKEOFF_FAIL,
+  SM_TAKEOFF_OK, SM_TAKEON_FAIL, SM_TAKEON_OK, SM_TURN, SM_USERNAME, SM_WALK, SM_WEIGHTCHANGED, SM_WINEXP,
 } from '@mir2/shared/protocol/idents';
-import { actionMessage, decodeCharDesc, decodeLogon, decodeString, decodeTurn } from '@mir2/shared/protocol/messages';
-import { loByte, makeLong } from '@mir2/shared/util/delphi';
+import { actionMessage, decodeCharDesc, decodeLogon, decodeString, decodeTurn, encodeString } from '@mir2/shared/protocol/messages';
+import { hiByte, loByte, makeLong } from '@mir2/shared/util/delphi';
 import { Actor, MOVE_TICK_MS, type ActorMove } from '../actor/actor';
 import { ActorSprite, type SpriteLike } from '../actor/actorSprite';
 import { HumanActor } from '../actor/humanActor';
 import { MonsterActor } from '../actor/monsterActor';
 import { MonsterSprite } from '../actor/monsterSprite';
 import { MAP_VIEW_HEIGHT, MAP_VIEW_WIDTH, mouseToCell, worldOffset } from '../game/camera';
-import type { DebugActor, DebugItem, DebugRect, DebugStatus, GameApp, Scene } from '../game/gameApp';
+import type { DebugActor, DebugBagItem, DebugItem, DebugRect, DebugStatus, GameApp, Scene } from '../game/gameApp';
+import { Inventory, MOVING_GOLD, type ItemRequest } from '../game/inventory';
 import { planMove, type MoveMode, type PlannedMove } from '../game/ownController';
 import { pickActor } from '../game/picking';
 import { GroundItems } from '../map/groundItems';
 import { MapRenderer } from '../map/mapRenderer';
+import { Hud } from '../ui/hud';
+import type { SubAbility } from '../ui/stateWindow';
 import { StatusBar } from '../ui/statusBar';
+import { BAG_COLS } from '../ui/uiLayout';
+import { SelectScene } from './selectScene';
 
 /** FState.pas:13 BOTTOMBOARD800, drawn at (0, 600 - height) (FState.pas:1276-1284). */
 const BOTTOM_BAR = 1;
@@ -55,6 +64,17 @@ const MOUSE_TIMER_MS = 50;
 const HIT_TIME_MS = 1020;
 /** ClMain.pas:2915: after an attack the mouse does not start a walk for 1 s. */
 const WALK_AFTER_ATTACK_MS = 1000;
+/** ClMain.pas:6999 g_nItemSpeed = ClientConf.btItemSpeed (M2Share.pas:2170: 25): ms per point of item hit speed. */
+const ITEM_SPEED = 25;
+/** ClMain.pas:1723: the Restart confirmation; FState.pas:1955: the gold drop question. */
+const MSG_RESTART = '是否重新选择人物 ?';
+const MSG_DROP_GOLD = '金币 你想放下多少金币?';
+const GOLD_NAME = '金币';
+
+/** The bag layout key in localStorage (Delphi: .\Data\<server>.<char>.itm, ClMain.pas:1736). */
+export function layoutKey(charName: string): string {
+  return `mir2.bag.${charName}`;
+}
 
 interface ActorEntry {
   actor: Actor;
@@ -62,7 +82,10 @@ interface ActorEntry {
 }
 
 function toDebug(a: Actor): DebugActor {
-  return { id: a.id, name: a.name, x: a.x, y: a.y, dir: a.dir, action: a.action, race: raceOf(a.feature), dead: a.death, hp: a.hp };
+  return {
+    id: a.id, name: a.name, x: a.x, y: a.y, dir: a.dir, action: a.action, race: raceOf(a.feature), dead: a.death, hp: a.hp,
+    feature: a.feature,
+  };
 }
 
 const HIT_ACTION: Record<number, ActorMove['action']> = { [SM_HIT]: 'hit', [SM_HEAVYHIT]: 'heavyHit', [SM_BIGHIT]: 'bigHit' };
@@ -101,7 +124,15 @@ export class PlayScene implements Scene {
   private ability: Ability | null = null;
   private job = 0;
   private gold = 0;
-  private bag: ClientItem[] = [];
+  private sub: SubAbility = { hit: 0, speed: 0, antiMagic: 0, antiPoison: 0, poisonRecover: 0, healthRecover: 0, spellRecover: 0 };
+  /** m_nHitSpeed of the own actor (SM_CHARSTATUSCHANGED Series). */
+  private hitSpeed = 0;
+  private readonly inv = new Inventory(() => this.sex());
+  private hud!: Hud;
+  private bagLoaded = false;
+  private savedVersion = -1;
+  private readonly grey = new ColorMatrixFilter();
+  private greyOn = false;
   private readonly cleanups: (() => void)[] = [];
   private readonly onTick = (t: Ticker): void => this.frame(t.deltaMS);
 
@@ -131,6 +162,17 @@ export class PlayScene implements Scene {
     this.status = new StatusBar(this.app.loader);
     await this.status.load();
     this.root.addChild(this.status.root);
+    this.grey.desaturate();
+    this.hud = new Hud(this.app.loader, this.inv, {
+      slot: (idx) => this.sendRequest(CM_TAKEOFFITEM, this.inv.clickBag(idx)),
+      slotDbl: (idx, ctrl) => this.bagDblClick(idx, ctrl),
+      gold: () => this.inv.clickGold(this.gold),
+      beltClick: (idx) => this.sendRequest(CM_TAKEOFFITEM, this.inv.clickBag(idx)),
+      beltDblClick: (idx) => this.bagDblClick(idx, false),
+      stateSlot: (slot) => this.sendRequest(CM_TAKEONITEM, this.inv.clickUse(slot)),
+      logout: () => void this.restart(),
+    });
+    this.root.addChild(this.hud.view);
     this.app.pixi.stage.addChild(this.root);
     this.bindInput();
     this.app.pixi.ticker.add(this.onTick);
@@ -251,13 +293,64 @@ export class PlayScene implements Scene {
         this.gold = m.recog;
         return;
       case SM_ADDITEM: {
+        // ClMain.pas:5858-5867: AddItemBag and a chat line.
         const it = decodeClientItem(m.body);
-        this.bag.push(it);
+        this.inv.addItemBag(it);
         this.status.addChatLine(`${it.name}`);
         return;
       }
       case SM_BAGITEMS:
-        this.bag = decodeItemList(m.body);
+        this.inv.setBag(decodeItemList(m.body), this.loadLayout());
+        this.bagLoaded = true;
+        return;
+      case SM_SENDUSEITEMS:
+        this.inv.setUse(decodeUseItems(m.body));
+        return;
+      case SM_TAKEON_OK:
+      case SM_TAKEOFF_OK:
+        // ClMain.pas:5038-5056: the own feature (Recog) and the waiting item.
+        if (me) me.feature = m.recog >>> 0;
+        if (m.ident === SM_TAKEON_OK) this.inv.takeOnOk();
+        else this.inv.takeOffOk();
+        return;
+      case SM_TAKEON_FAIL:
+        this.inv.takeOnFail();
+        return;
+      case SM_TAKEOFF_FAIL:
+        this.inv.takeOffFail();
+        return;
+      case SM_EAT_OK:
+        this.inv.eatOk();
+        return;
+      case SM_EAT_FAIL:
+        this.inv.eatFail();
+        return;
+      case SM_DROPITEM_SUCCESS:
+        this.inv.dropOk(decodeString(m.body), m.recog);
+        return;
+      case SM_DROPITEM_FAIL:
+        this.inv.dropFail(decodeString(m.body), m.recog);
+        return;
+      case SM_WEIGHTCHANGED:
+        // ClMain.pas:5072-5077.
+        if (this.ability) this.ability = { ...this.ability, weight: m.recog, wearWeight: m.param, handWeight: m.tag };
+        return;
+      case SM_FEATURECHANGED: {
+        // ClMain.pas:5087-5089 -> PlayScn FeatureChanged: the new look of any actor in view (the own one too).
+        const e = this.actors.get(m.recog);
+        if (e) e.actor.feature = makeLong(m.param, m.tag) >>> 0;
+        return;
+      }
+      case SM_CHARSTATUSCHANGED:
+        // ClMain.pas:5090-5092, PlayScn.pas:2459-2462: Series = m_nHitSpeed (16-bit signed).
+        if (m.recog === me?.id) this.hitSpeed = (m.series << 16) >> 16;
+        return;
+      case SM_SUBABILITY:
+        // ClMain.pas:4800-4809.
+        this.sub = {
+          antiMagic: loByte(m.recog), hit: loByte(m.param), speed: hiByte(m.param), antiPoison: loByte(m.tag),
+          poisonRecover: hiByte(m.tag), healthRecover: loByte(m.series), spellRecover: hiByte(m.series),
+        };
         return;
       case SM_SYSMESSAGE:
         this.status.addChatLine(decodeString(m.body));
@@ -294,7 +387,11 @@ export class PlayScene implements Scene {
   debugStatus(): DebugStatus | null {
     const a = this.ability;
     if (!a) return null;
-    return { level: a.level, exp: a.exp, maxExp: a.maxExp, hp: a.hp, maxHp: a.maxHp, gold: this.gold, bag: this.bag.map((i) => i.name) };
+    return {
+      level: a.level, exp: a.exp, maxExp: a.maxExp, hp: a.hp, maxHp: a.maxHp, mp: a.mp, maxMp: a.maxMp, gold: this.gold,
+      bag: this.inv.items().map((i) => i.name), ac: a.ac, dc: a.dc, weight: a.weight, wearWeight: a.wearWeight,
+      handWeight: a.handWeight,
+    };
   }
 
   debugScreenRect(id: number): DebugRect | null {
@@ -308,6 +405,115 @@ export class PlayScene implements Scene {
     return [...this.status.chatLines()];
   }
 
+  debugBag(): DebugBagItem[] {
+    return this.inv.bag.flatMap((b, slot) => (b ? [{ slot, name: b.name, makeIndex: b.makeIndex, stdMode: b.stdMode }] : []));
+  }
+
+  debugUseItems(): (string | null)[] {
+    return this.inv.use.map((u) => u?.name ?? null);
+  }
+
+  debugMoving(): string | null {
+    return this.inv.moving?.item.name ?? null;
+  }
+
+  debugWindows(): { bag: boolean; state: boolean; statePage: number } {
+    return { bag: this.hud.bag.control.visible, state: this.hud.state.control.visible, statePage: this.hud.state.page };
+  }
+
+  /** Screen rectangle of a shown control: 'bag-slot-N' (N 6..45), 'belt-N', 'state-slot-N', or a control name. */
+  debugUiRect(name: string): DebugRect | null {
+    const slot = /^bag-slot-(\d+)$/.exec(name);
+    if (slot) {
+      const grid = this.hud.bag.grid;
+      const n = Number(slot[1]) - 6;
+      if (n < 0 || !grid.shown()) return null;
+      return grid.cellRect(n % BAG_COLS, Math.floor(n / BAG_COLS));
+    }
+    for (const w of this.hud.ui.windows) {
+      const c = w.find(name);
+      if (c) return c.shown() ? c.screenRect() : null;
+    }
+    return null;
+  }
+
+  /** The own sex (the dress byte of the feature, PlayScn.pas:2262). */
+  private sex(): number {
+    const me = this.self?.actor;
+    return me ? sexOfDress(dressOf(me.feature)) : 0;
+  }
+
+  private loadLayout(): number[] | null {
+    try {
+      const raw = localStorage.getItem(layoutKey(this.self?.actor.name ?? ''));
+      const v = raw ? (JSON.parse(raw) as unknown) : null;
+      return Array.isArray(v) && v.every((x) => typeof x === 'number') ? (v as number[]) : null;
+    } catch {
+      return null;
+    }
+  }
+
+  /** Savebags (ClMain.pas:1736): keep the slot layout in localStorage after every bag change. */
+  private saveLayout(): void {
+    if (!this.bagLoaded || this.inv.version === this.savedVersion) return;
+    this.savedVersion = this.inv.version;
+    try {
+      localStorage.setItem(layoutKey(this.self?.actor.name ?? ''), JSON.stringify(this.inv.layout()));
+    } catch {
+      // storage full or disabled: the layout is lost, as without the .itm file
+    }
+  }
+
+  /** CM_TAKEONITEM / CM_TAKEOFFITEM / CM_EAT / CM_DROPITEM: Recog MakeIndex, Param slot, body the name (ClMain.pas:3605-3643). */
+  private sendRequest(ident: number, r: ItemRequest | null): void {
+    if (!r) return;
+    this.app.send(makeMessage(ident, { recog: r.makeIndex, param: ident === CM_TAKEONITEM || ident === CM_TAKEOFFITEM ? r.where : 0 }, encodeString(r.name)));
+  }
+
+  /** DItemGridDblClick / DBelt1DblClick (FState.pas:4076-4097, 4790-4829); Ctrl moves a bag item to the belt. */
+  private bagDblClick(idx: number, ctrl: boolean): void {
+    if (ctrl && idx >= 6) {
+      const held = this.inv.moving && this.inv.moving.index === idx ? this.inv.moving.item : null;
+      const it = held ?? this.inv.bag[idx];
+      if (!it) return;
+      if (held) this.inv.moving = null;
+      else this.inv.bag[idx] = null;
+      this.inv.addItemBag(it);
+      return;
+    }
+    const r = this.inv.dblClickBag(idx, performance.now());
+    if (r.eat) this.sendRequest(CM_EAT, r.eat);
+    if (r.takeOn) this.sendRequest(CM_TAKEONITEM, r.takeOn);
+  }
+
+  /** Keys 1-6: EatItem on the belt slot (ClMain.pas:2295-2297). */
+  private eatBelt(idx: number): void {
+    this.sendRequest(CM_EAT, this.inv.eat(idx, performance.now()));
+  }
+
+  /** DBackgroundBackgroundClick (FState.pas:1944-1970): gold asks for the amount; a bag item is dropped. */
+  private async dropOnWorld(): Promise<void> {
+    const mv = this.inv.moving;
+    if (!mv) return;
+    if (mv.index === MOVING_GOLD || mv.item.name === GOLD_NAME) {
+      this.inv.moving = null;
+      const text = await this.app.overlay.dialog(MSG_DROP_GOLD, true);
+      const amount = text === null ? 0 : Number.parseInt(text.trim(), 10);
+      if (Number.isInteger(amount) && amount > 0) this.app.send(makeMessage(CM_DROPGOLD, { recog: amount }));
+      return;
+    }
+    this.sendRequest(CM_DROPITEM, this.inv.dropMoving());
+  }
+
+  /** AppLogout (ClMain.pas:1723-1741): confirm, CM_SOFTCLOSE, back to character select (which queries the list). */
+  private async restart(): Promise<void> {
+    if (this.app.overlay.hasDialog()) return;
+    if ((await this.app.overlay.dialog(MSG_RESTART, false)) === null) return;
+    this.saveLayout();
+    this.app.send(makeMessage(CM_SOFTCLOSE), makeMessage(CM_QUERYCHR));
+    await this.app.switchTo(new SelectScene(this.app, []));
+  }
+
   private createSelf(logon: GameMessage, now: number): void {
     const body = decodeLogon(logon.body);
     this.self = this.addActor(logon.recog, logon.param, logon.tag, loByte(logon.series), body.feature, now, true);
@@ -365,7 +571,20 @@ export class PlayScene implements Scene {
         (e.sprite as ActorSprite).update(e.actor as HumanActor, now);
       }
     }
+    const dead = me.actor.death;
+    if (dead !== this.greyOn) {
+      // PlayScn.pas:1476-1477: a dead player sees the map grey (g_DeathColorEffect = ceGrayScale).
+      this.greyOn = dead;
+      this.view.filters = dead ? [this.grey] : [];
+    }
     const a = this.ability;
+    const zero = { lo: 0, hi: 0 };
+    const hint = { job: this.job, level: a?.level ?? 1, dc: a?.dc ?? zero, mc: a?.mc ?? zero, sc: a?.sc ?? zero };
+    this.hud.update({
+      gold: this.gold, me: hint, mouse: this.mouse,
+      state: { name: me.actor.name, sex: this.sex(), ability: a, sub: this.sub, me: hint },
+    });
+    this.saveLayout();
     if (a) {
       this.status.set({
         job: this.job, level: a.level, hp: a.hp, maxHp: a.maxHp, mp: a.mp, maxMp: a.maxMp, exp: a.exp, maxExp: a.maxExp,
@@ -411,10 +630,11 @@ export class PlayScene implements Scene {
     return !!me && !me.death && me.isIdle() && (this.actionLockAt < 0 || now - this.actionLockAt >= ACTION_LOCK_TIMEOUT_MS);
   }
 
-  /** ClMain.pas:3986-4003 CanNextHit: g_nHitTime - min(370, Level * 14) since the last hit (no items: hit speed 0). */
+  /** ClMain.pas:3986-4003 CanNextHit: g_nHitTime - min(800, min(370, Level * 14) + hitSpeed * ItemSpeed) since the last hit. */
   private canNextHit(now: number): boolean {
     const level = this.ability?.level ?? 1;
-    const next = Math.max(0, HIT_TIME_MS - Math.min(370, level * 14));
+    const fast = Math.min(800, Math.min(370, level * 14) + this.hitSpeed * ITEM_SPEED);
+    const next = Math.max(0, HIT_TIME_MS - fast);
     if (now - this.lastHitTick > next) {
       this.lastHitTick = now;
       return true;
@@ -483,7 +703,7 @@ export class PlayScene implements Scene {
   /** g_FocusCret (monster names) and g_FocusItem (item names) on mouse-over. */
   private updateFocus(now: number): void {
     const me = this.self?.actor;
-    if (!me || this.mouse.y >= UI_TOP) {
+    if (!me || this.mouse.y >= UI_TOP || this.hud.covers(this.mouse.x, this.mouse.y)) {
       this.focus = null;
       return;
     }
@@ -502,7 +722,7 @@ export class PlayScene implements Scene {
   /** ClMain.pas:2760-2915 _DXDrawMouseDown. */
   private mouseAction(now: number): void {
     const me = this.self?.actor;
-    if (!me || this.mouse.y >= UI_TOP) return;
+    if (!me || this.mouse.y >= UI_TOP || this.hud.covers(this.mouse.x, this.mouse.y)) return;
     const cell = mouseToCell(me.view(now), this.mouse.x, this.mouse.y);
     if ((this.buttons & 2) !== 0) {
       // Right button: turn toward a target within 2 cells, else run (ClMain.pas:2786-2793).
@@ -556,6 +776,16 @@ export class PlayScene implements Scene {
       this.buttons = e.buttons;
       this.ctrl = e.ctrlKey;
       this.shift = e.shiftKey;
+      // ClMain.pas:2756-2760: a right click cancels the item on the cursor; the windows get the click first.
+      if (e.button === 2 && this.inv.moving) {
+        this.inv.cancelMoving();
+        return;
+      }
+      if (this.hud.ui.mouseDown(this.mouse.x, this.mouse.y, e.button, e.ctrlKey, e.shiftKey)) return;
+      if (this.inv.moving) {
+        if (e.button === 0) void this.dropOnWorld();
+        return;
+      }
       if (this.mouse.y >= UI_TOP) return;
       const now = performance.now();
       this.mouseDownAt = now;
@@ -567,15 +797,33 @@ export class PlayScene implements Scene {
       this.buttons = e.buttons;
       this.ctrl = e.ctrlKey;
       this.shift = e.shiftKey;
+      this.hud.ui.mouseMove(this.mouse.x, this.mouse.y, e.buttons, e.ctrlKey, e.shiftKey);
     };
     const up = (e: PointerEvent): void => {
       this.buttons = e.buttons;
+      const p = toGame(e);
+      this.hud.ui.mouseUp(p.x, p.y, e.button, e.ctrlKey, e.shiftKey);
+    };
+    const dbl = (e: MouseEvent): void => {
+      const r = canvas.getBoundingClientRect();
+      this.hud.ui.dblClick(((e.clientX - r.left) * 800) / r.width, ((e.clientY - r.top) * 600) / r.height, e.ctrlKey, e.shiftKey);
     };
     const menu = (e: Event): void => e.preventDefault();
-    // ClMain.pas:2122-2134: Z picks up (Ctrl+Z toggles item names: later).
+    // ClMain.pas:2122-2134: Z picks up (Ctrl+Z toggles item names: later); 2050-2059: F9 bag, F10 equipment page;
+    // 2295-2297: keys 1-6 use the belt. Keys typed into a dialog box do not count.
     const key = (e: KeyboardEvent): void => {
       this.shift = e.shiftKey;
+      if (e.target instanceof HTMLInputElement) return;
       if ((e.key === 'z' || e.key === 'Z') && !e.ctrlKey) this.pickup(performance.now());
+      if (e.key === 'F9') {
+        e.preventDefault();
+        this.hud.bag.toggle();
+      } else if (e.key === 'F10') {
+        e.preventDefault();
+        this.hud.state.toggle(0);
+      } else if (e.key >= '1' && e.key <= '6' && !e.ctrlKey && !e.altKey) {
+        this.eatBelt(Number(e.key) - 1);
+      }
     };
     const keyUp = (e: KeyboardEvent): void => {
       this.shift = e.shiftKey;
@@ -586,7 +834,9 @@ export class PlayScene implements Scene {
     window.addEventListener('keydown', key);
     window.addEventListener('keyup', keyUp);
     canvas.addEventListener('contextmenu', menu);
+    canvas.addEventListener('dblclick', dbl);
     this.cleanups.push(() => {
+      canvas.removeEventListener('dblclick', dbl);
       canvas.removeEventListener('pointerdown', down);
       window.removeEventListener('pointermove', move);
       window.removeEventListener('pointerup', up);
PATCH
```

- [ ] **Step 2: Run the tests and the typecheck**

Run: `npx vitest run packages/client && npm run typecheck`
Expected: `Test Files  15 passed (15)`, `Tests  80 passed (80)`; `tsc` prints nothing. (The scene is tested end to end
in Task 18.)

- [ ] **Step 3: Commit**

```bash
git add packages/client/src/scenes/playScene.ts packages/client/src/game/gameApp.ts
git commit -m "client: play scene with bag, belt, equipment window, eat, drop, grey death screen and Restart"
```

---

## Both tracks done

### Task 18: Playwright: wear, drink, die and Restart in the browser

**Files:**
- Create: `e2e/m3.spec.ts`
- Modify: `e2e/mir2Debug.ts`

Needs Tasks 1-17 and the converted `items`/`stateitem` libraries (Task 3). A new warrior opens the bag with F9,
double-clicks the wooden sword and the cloth (the look changes to dress 2 / weapon 2, DC max 6 and AC 2-2), opens the
state window with F10 and turns to pages 1 and 2, drinks the potion with key 1 at 5 HP (TEST-ONLY `POST /test/player`;
HP 10, then 19), dies next to a TEST-ONLY half-orc with 1 HP (grey screen, the candle on the ground) and comes back
with the logout button → OK → select → start (HP 14, worn items kept, empty bag). The screenshots go to
`/tmp/mir2-m3-shots/` (never commit them). `playwright.config.ts` stays as it is (`workers: 1`, test hooks on).

- [ ] **Step 1: Extend the debug types**

Apply this patch (from the repo root; it must print nothing):

```bash
git apply <<'PATCH'
diff --git a/e2e/mir2Debug.ts b/e2e/mir2Debug.ts
index 4ede1dee105fdb1dbf0b4a0604d4ec3e8b625a93..0828a2db6152b09fc420618ec43aee093d5e5c31 100644
--- a/e2e/mir2Debug.ts
+++ b/e2e/mir2Debug.ts
@@ -1,7 +1,11 @@
 // The window.__mir2 debug hook of the game client (packages/client/src/game/gameApp.ts), for the e2e tests.
-export interface DebugActor { id: number; name: string; x: number; y: number; dir: number; action: string; race: number; dead: boolean; hp: number }
+export interface DebugActor { id: number; name: string; x: number; y: number; dir: number; action: string; race: number; dead: boolean; hp: number; feature: number }
 export interface DebugItem { id: number; x: number; y: number; looks: number; name: string }
-export interface DebugStatus { level: number; exp: number; maxExp: number; hp: number; maxHp: number; gold: number; bag: string[] }
+export interface DebugStatus {
+  level: number; exp: number; maxExp: number; hp: number; maxHp: number; mp: number; maxMp: number; gold: number; bag: string[];
+  ac: { lo: number; hi: number }; dc: { lo: number; hi: number }; weight: number; wearWeight: number; handWeight: number;
+}
+export interface DebugBagItem { slot: number; name: string; makeIndex: number; stdMode: number }
 export interface DebugRect { x: number; y: number; w: number; h: number }
 export interface Mir2Debug {
   scene(): string;
@@ -11,6 +15,11 @@ export interface Mir2Debug {
   status(): DebugStatus | null;
   screenRect(id: number): DebugRect | null;
   chat(): string[];
+  bag(): DebugBagItem[];
+  useItems(): (string | null)[];
+  moving(): string | null;
+  windows(): { bag: boolean; state: boolean; statePage: number } | null;
+  uiRect(name: string): DebugRect | null;
 }
 declare global {
   interface Window { __mir2?: Mir2Debug }
PATCH
```

- [ ] **Step 2: Write the test**

Write `e2e/m3.spec.ts` (full content):

```ts
// M3 done-when: open the bag and the state window, wear the starter sword and cloth through the UI, see the look
// change, drink a potion, die next to a test-hook monster (grey screen, the bag drops) and come back with Restart.
// The monster and the HP changes come from the TEST-ONLY hooks (POST /test/spawn, POST /test/player,
// MIR2_TEST_HOOKS=1 in playwright.config.ts). Screenshots go to /tmp/mir2-m3-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';

const SHOTS = '/tmp/mir2-m3-shots';
const HOOKS = 'http://localhost:7000/test';

function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  return errors;
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SHOTS, { recursive: true });
  writeFileSync(`${SHOTS}/${name}.png`, await page.locator('#stage canvas').screenshot());
}

async function enterGame(page: Page, account: string, charName: string): Promise<void> {
  await page.goto('/');
  await page.waitForFunction(() => window.__mir2?.scene() === 'login');
  await page.fill('#login-account', account);
  await page.fill('#login-password', 'pw1234');
  await page.click('#login-new');
  await expect(page.locator('#status')).toContainText('created');
  await page.click('#login-ok');
  await page.waitForFunction(() => window.__mir2?.scene() === 'select');
  await page.click('#chr-new');
  await page.fill('#chr-name', charName);
  await page.click('#chr-create');
  await expect(page.locator('#chr-slot-0')).toContainText(charName);
  await page.click('#chr-start');
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.bag().length === 4);
}

async function hook(request: APIRequestContext, path: string, data: object): Promise<void> {
  const r = await request.post(`${HOOKS}/${path}`, { data });
  expect(r.status()).toBe(200);
}

/** The page point at the centre of a UI control (window.__mir2.uiRect, game pixels). */
async function uiPoint(page: Page, name: string): Promise<{ x: number; y: number }> {
  await page.waitForFunction((n) => window.__mir2!.uiRect(n) !== null, name);
  const r = (await page.evaluate((n) => window.__mir2!.uiRect(n), name))!;
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + (r.x + r.w / 2) * k, y: box.y + (r.y + r.h / 2) * k };
}

async function bagSlotOf(page: Page, name: string): Promise<number> {
  return page.evaluate((n) => window.__mir2!.bag().find((b) => b.name === n)!.slot, name);
}

const dressByte = (f: number): number => (f >>> 24) & 0xff;
const weaponByte = (f: number): number => (f >>> 8) & 0xff;

test('bag and state windows, wear the starter sword and cloth, drink a potion, die and Restart', async ({ page, request }) => {
  test.setTimeout(150_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Eq${tag}`;
  await enterGame(page, `e${tag}`, name);
  expect(await page.evaluate(() => window.__mir2!.bag().map((b) => [b.slot, b.name]))).toEqual([
    [0, '金创药(小量)'], [6, '蜡烛'], [7, '木剑'], [8, '布衣(男)'],
  ]);
  const naked = (await page.evaluate(() => window.__mir2!.self()))!.feature;
  expect([dressByte(naked), weaponByte(naked)]).toEqual([0, 0]);

  // F9 opens the bag (ClMain.pas:2050).
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  await page.waitForTimeout(500);
  await shot(page, 'bag-open');

  // Double clicks wear the sword and the cloth (decision 8).
  for (const [item, slot] of [['木剑', 1], ['布衣(男)', 0]] as const) {
    const p = await uiPoint(page, `bag-slot-${await bagSlotOf(page, item)}`);
    await page.mouse.dblclick(p.x, p.y);
    await page.waitForFunction(([s, n]) => window.__mir2!.useItems()[s as number] === n, [slot, item] as const, { timeout: 10_000 });
  }
  const dressed = (await page.evaluate(() => window.__mir2!.self()))!.feature;
  expect([dressByte(dressed), weaponByte(dressed)]).toEqual([2, 2]);
  await page.waitForFunction(() => window.__mir2!.status()!.dc.hi === 6);
  expect(await page.evaluate(() => window.__mir2!.status()!.ac)).toEqual({ lo: 2, hi: 2 });
  await page.waitForTimeout(800);
  await shot(page, 'equipped');

  // F10 opens the equipment page; the next-page button shows the stats.
  await page.keyboard.press('F10');
  await page.waitForFunction(() => window.__mir2!.windows()!.state);
  await page.waitForTimeout(500);
  await shot(page, 'state-equipment');
  const next = await uiPoint(page, 'state-next');
  await page.mouse.click(next.x, next.y);
  await page.waitForFunction(() => window.__mir2!.windows()!.statePage === 1);
  await page.waitForTimeout(300);
  await shot(page, 'state-stats');
  await page.mouse.click(next.x, next.y);
  await page.waitForFunction(() => window.__mir2!.windows()!.statePage === 2);
  await page.waitForTimeout(300);
  await shot(page, 'state-weights');

  // Key 1 drinks the potion on belt slot 0 at 5 HP: the pool heals 5 HP per step up to the maximum 19.
  await hook(request, 'player', { player: name, hp: 5 });
  await page.waitForFunction(() => window.__mir2!.status()!.hp === 5);
  await page.keyboard.press('1');
  await page.waitForFunction(() => window.__mir2!.status()!.hp === 10, null, { timeout: 5_000 });
  await page.waitForFunction(() => window.__mir2!.status()!.hp === 19, null, { timeout: 5_000 });
  expect(await page.evaluate(() => window.__mir2!.bag().map((b) => b.name))).toEqual(['蜡烛']);

  // Death next to a half-orc with 1 HP: grey screen, the candle drops, worn items stay.
  await hook(request, 'player', { player: name, hp: 1 });
  await hook(request, 'spawn', { player: name, monster: '半兽人', dx: 1, dy: 0 });
  await page.waitForFunction(() => window.__mir2!.self()!.dead, null, { timeout: 60_000 });
  await page.waitForFunction(() => window.__mir2!.items().some((i) => i.name === '蜡烛'), null, { timeout: 5_000 });
  await page.waitForTimeout(1500);
  await shot(page, 'dead-grey');

  // Restart (DBotLogout + confirmation) -> character select -> start: home with HP 14, worn items, empty bag.
  const out = await uiPoint(page, 'logout-button');
  await page.mouse.click(out.x, out.y);
  await page.click('#dlg-ok');
  await page.waitForFunction(() => window.__mir2?.scene() === 'select');
  await expect(page.locator('#chr-slot-0')).toContainText(name);
  await page.click('#chr-start');
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.status() !== null);
  await page.waitForFunction(() => window.__mir2!.useItems()[0] === '布衣(男)');
  const s = (await page.evaluate(() => window.__mir2!.status()))!;
  expect([s.hp, s.bag]).toEqual([14, []]);
  expect(await page.evaluate(() => window.__mir2!.useItems().slice(0, 2))).toEqual(['布衣(男)', '木剑']);
  await page.waitForTimeout(800);
  await shot(page, 'after-restart');
  expect(errors).toEqual([]);
});
```

- [ ] **Step 3: Run it**

Make sure nothing else listens on ports 7000 and 5273 (`lsof -i :7000 -i :5273` prints nothing), then run:
`npx playwright test e2e/m3.spec.ts`
Expected: `1 passed` in about 15 s, and 7 files in `/tmp/mir2-m3-shots/`: `bag-open.png`, `equipped.png`,
`state-equipment.png`, `state-stats.png`, `state-weights.png`, `dead-grey.png`, `after-restart.png`.

- [ ] **Step 4: Look at the screenshots**

Open each file (Read tool). Check: `bag-open` shows the bag window with the potion on belt slot 1, the candle, the
sword and the cloth as icons; `equipped` shows the player with the cloth and the sword; `state-equipment` shows the
paper doll with the dress and the sword and the candle in its slot; `state-stats` shows AC 2-2 and a DC that ends in 6;
`state-weights` shows the exp % and the weights; `dead-grey` shows a grey world with the corpse, the half-orc and the
candle; `after-restart` shows the player at home, dressed, with full colours. If something looks wrong, fix it before
you go on (use superpowers:systematic-debugging).

- [ ] **Step 5: Run the whole browser suite**

Run: `npm run e2e`
Expected: `11 passed` (6 M0, 2 M1, 2 M2, 1 M3).

- [ ] **Step 6: Commit**

```bash
git add e2e/m3.spec.ts e2e/mir2Debug.ts
git commit -m "e2e: M3 bag, equipment, potion, death and Restart"
```

---

### Task 19: Full verification and notes

**Files:**
- Create: `docs/notes/m3-check.md`
- Modify: `docs/HANDOVER.md` (section 2 table)

- [ ] **Step 1: Write the static part of `docs/notes/m3-check.md`**

````markdown
# M3 check (character)

Screenshots: `/tmp/mir2-m3-shots/` (not in git; the art belongs to Wemade/Actoz/Shanda)

## Done when (spec section 10)

| Item | Covered by |
|---|---|
| Inventory (bag, belt) | `inventory.test.ts`, `database.test.ts`, `world.m3.test.ts`, e2e (bag window, key 1) |
| Equipment | `items.test.ts`, `equipment.test.ts`, `server.m3.test.ts` (`SM_FEATURECHANGED` to the viewer), e2e (double-click) |
| Stats | `items.test.ts` (`recalcAbility`), `equipment.test.ts`, `actions.test.ts` (hit speed), e2e (AC 2-2, DC max 6) |
| Potions and scrolls | `consume.test.ts`, `server.m3.test.ts`, e2e (HP 5 → 10 → 19) |
| Death and revival | `death.test.ts`, `world.m3.test.ts`, `session.test.ts`, `server.m3.test.ts`, e2e (grey screen, Restart, HP 14) |
| Saved in SQLite | `database.test.ts` (items, meta, M2 migration, one transaction per save) |

## Decisions

- Decisions 1-11 of the M3 brief as listed in `docs/superpowers/plans/2026-11-14-m3-character.md`.
- Deviations from the Delphi tree: the table "Deviations from the Delphi tree" in the same plan (double-click wear,
  potion stats on the wire, helmet/ring/bracelet AC, no item wear, no worn-item drop on death, no hunger or buffs,
  bag layout in `localStorage`, map-0 `spaceMove`, doll hair frames).
- `MIR2_DIE_DROP_BAG` (default on): the bag scatters on death.
- TEST ONLY: `POST /test/player` (`{ player, hp?, give? }`) and `POST /test/spawn` with `MIR2_TEST_HOOKS=1`, loopback only.
- Libraries `items` and `stateitem` from the default folder of the Shanda archive.
````

- [ ] **Step 2: Append the date and the command output**

```bash
{
  echo
  echo "## Run of $(date +%F)"
  echo
  echo '```'
  npx vitest run 2>&1 | tail -5
  npm run typecheck && echo typecheck-ok
  npm run assets:check 2>&1 | tail -20
  npm run assets:scan-map
  npm run data:check 2>&1 | grep -v -i warning | tail -3
  npm run e2e 2>&1 | tail -5
  git ls-files | grep -iE '\.(png|wzl|wzx|wil|wix|rar|sqlite|db)$' ; echo no-art-check-done
  echo '```'
} >> docs/notes/m3-check.md
tail -45 docs/notes/m3-check.md
```

Expected in the tail: `Test Files  61 passed (61)`, `Tests  355 passed (355)`; `typecheck-ok`; 19 `OK` library
lines; 5 `OK` scan lines; `spawn lines 57, skipped 32`; `11 passed`; nothing between the e2e lines and
`no-art-check-done`. If any check fails, fix it before you go on (use superpowers:systematic-debugging).

- [ ] **Step 3: Append the visual check**

Append a section `## Visual check` to `docs/notes/m3-check.md` with one line per screenshot from Task 18 Step 3: the
file name, what it shows, and `OK` or the problem you saw. Then play for two minutes without the test hooks
(`npm run server` and `npm run dev`, open `http://localhost:5273`): create a character, wear the starter items, drink
the potion, drag an item out of the bag onto the map and pick it up again. Write one line per action with `OK` or the
problem.

- [ ] **Step 4: Update `docs/HANDOVER.md` section 2**

In the status table: set the `Code` row to `M0-M3 done (branch m3-character): asset pipeline, server (login, walk,
monsters, melee, exp, drops, pickup, saves, inventory, equipment, potions, death and revival), client scenes and
windows`; set the research row to `Research for M3, M5, M6 (M4 pending)`; set `Next step` to `M4 plan: skills (all three
classes, effects and sounds)`; add a row `M3 plan` → `docs/superpowers/plans/2026-11-14-m3-character.md`; add a row `M3 results` →
`docs/notes/m3-check.md`.

- [ ] **Step 5: Commit**

```bash
git add docs/notes/m3-check.md docs/HANDOVER.md
git commit -m "M3: record checks, decisions and handover status"
```

---

## Done when (M3, spec section 10)

- [ ] `npx vitest run` (61 files, 355 tests), `npm run typecheck` and `npm run e2e` (11 browser tests) all pass.
- [ ] `npm run assets:check` (19 OK, 0 errors), `npm run assets:scan-map` (5 OK) and `npm run data:check` exit 0.
- [ ] A player has a bag, a belt and 10 equipment slots; wearing items changes the stats (combat uses them) and the
      look that others see; potions and the town/random scrolls work on map 0; a dead player stays a grey corpse until
      Restart and comes back at home with HP 14; bag, worn items, gold and potion pools survive a server restart.
- [ ] Screenshots in `/tmp/mir2-m3-shots/` look right to the user.
- [ ] No art, no game data and no database in git.

## Self-review (2026-11-17)

- Coverage against the M3 brief: decision 1 (Tasks 1, 2, 4, 9, 12, 17), 2 (1, 5, 6, 12, 15, 17), 3 (1, 5), 4 (1, 7),
  5 (8, 17), 6 (9, 16, 17), 7 (4), 8 (11-17), 9 (3), 10 (all; e2e in 18, hooks in 9), 11 (comments in every ported
  function).
- Every code step has the complete file or an exact `git apply` patch taken from a dry-run commit on top of
  `6900706`. The expected test counts were measured after each task in that dry run; the plan was then replayed
  from scratch in a fresh clone (typecheck, unit tests, assets, e2e) before this commit.
- Names checked across tasks: `recalcAbility`, `checkTakeOn`, `itemStats`, `takeOnPosition`, `clientTakeOnSlot`,
  `ClientItem`, `encodeUseItems`, `Player.useItems`/`worn()`/`feature()`, `GameContext.home`/`spaceMove`,
  `clientTakeOnItems`, `clientUseItems`, `clientDropItem`, `scatterBagItems`, `World.starterItems`/`testSetHp`/
  `testGiveItem`, `Database.reserveMakeIndexes`/`listUseItems`, `Inventory`, `UiManager`, `Hud`, `StateWindow`,
  `layoutKey`, `window.__mir2.bag/useItems/moving/windows/uiRect`.
- Known limits: several tasks are longer than 300 plan lines because they carry complete files or long patches (code
  and tests belong together). Item wear, repair, hunger, buffs, skills, other maps and NPC shops are later milestones.
