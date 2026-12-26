# Mir2 M3 research (inventory, equipment, stats, potions, death/revival, SQLite save)

Scope: M3 = "Inventory, equipment, stats, potions, death and revival; data saved in SQLite".
Source root: `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/`. Server = `M2Server/` (GBK) + `Common/`, client = `MirClient/` (CP949 tool, text is really GBK).
Line numbers = original file lines (same as `/tmp/m2r/s/*.pas` and `/tmp/m2r/c/*.pas`, the UTF-8 scratch copies; scratch text in the client copies is mojibake, decode the originals with GBK). `INFERRED` = not read directly.
Format follows `m1-delphi-facts.md` / `m2-delphi-facts.md`. Already known there and NOT repeated: framing, TAbility 50 B, SM_ABILITY/SM_SUBABILITY layout, Feature packing, kill exp, level table, `RecalcLevelAbilitys` formulas and weights (M2 5.3), item drop on floor / pickup (M2 6), `Die` basics (M2 4.3).
GeeM2 data: `/tmp/geem2.sql` (StdItems table, 686 rows, `Idx` 0..685 contiguous), `/tmp/m2r/geem2/setup.u8` (UTF-8 copy of `!setup.txt`).

---

## 1. Inventory

### 1.1 Sizes and records
- Bag = 46 slots **including the 6 belt slots**: `MAXBAGITEM = 46` (`Common/Grobal2.pas:70`), `TBagItems = array[0..45] of TUserItem` (`:806`), client `MAXBAGITEMCL = 46` (`MirClient/Share.pas:90`). Server keeps a flat list `m_ItemList` (TList of `pTUserItem`); there is NO slot position on the server. `AddItemToBag` fails when `Count >= 46` (`ObjBase.pas:9859-9867`); pickup checks `IsEnoughBag` (`2077-2082`) and `IsAddWeightAvailable` (`2085-2090`, `Weight + w <= MaxWeight`).
- `TUserItem` = 24 bytes (`Grobal2.pas:787-795`): `MakeIndex i32, wIndex u16, Dura u16, DuraMax u16, btValue[14] u8`. `wIndex = StdItems.Idx + 1` (`UsrEngn.pas:1447-1456` `GetStdItem` does `Dec(idx)`; `CopyToUserItemFromName` sets `wIndex := i + 1`, `UsrEngn.pas:1609-1632`). `LoadItemsDB` requires `Idx` to be 0,1,2.. in order or it aborts (`LocalDB.pas:342-350`); GeeM2 `Idx` is contiguous (checked).
- Created item: `FillChar 0; wIndex=Idx+1; MakeIndex=GetItemNumber(); Dura=DuraMax=Std.DuraMax` (`UsrEngn.pas:1620-1627`). No random upgrade here (random stats are `RandomUpgradeItem`, only used for monster drops, `ItmUnit.pas:~200-420`; skip in M3).
- `MakeIndex` = global counter `g_Config.nItemNumber`, `Inc` then return, wraps to 1 above `MaxInt div 2 - 1` (`M2Share.pas:3610-3618`). It is persisted in `!setup.txt` `[Setup] ItemNumber=2676793` (`setup.u8:79`) (persist INFERRED; key exists). It is unique per item instance, used by client and server to name an item in every message. Items rolled for monsters at spawn also burn a MakeIndex (M2 6.1).
- `GetItemName(UserItem)` = std name unless a custom name is stored (`ItmUnit.pas`, `GetCustomItemName`); skip custom names.
- New character starts with 4 items in this order: candle, small HP potion, wooden sword, cloth (man/woman) (`ObjBase.pas:16400-16427`; names `蜡烛`, `金创药(小量)`, `木剑`, `布衣(男)`/`布衣(女)`, `M2Share.pas:1615-1619`, GeeM2 `setup.u8:3462-3466`). Std Idx: 17, 1, 6, 4/5. Nothing is worn. (M1 §6 already lists this.)

### 1.2 Client bag layout is CLIENT-ONLY
- `g_ItemArr[0..45]`: slots 0-5 = belt (keys 1-6), slots 6-45 = bag grid 8 columns x 5 rows (`FState.dfm` DItemGrid: `ColCount=8, RowCount=5, ColWidth=36, RowHeight=32`; slot idx = `col + row*8 + 6`, `FState.pas:4710,4748,4834`).
- `AddItemBag` (`ClFunc.pas:152-180`): ignores duplicates (same MakeIndex + Name); if `StdMode <= 3` (potion/food/scroll) it fills the first empty belt slot 0..5 first; otherwise (or belt full) the first empty slot 6..45; then `ArrangeItemBag` (`ClFunc.pas:200-243`) dedups.
- On `SM_BAGITEMS` the client rebuilds from the list, then loads `.\Data\<server>.<char>.itm` (local file) and, if the saved list holds exactly the same (name, MakeIndex, dura) items, restores the saved slot layout (`ClMain.pas:5924-5990`, save in `AppLogout/AppExit` `1723-1752`). So the original keeps your arrangement only on one PC. **TS decision**: store slot position (0-45) per item on the server (non-original, simple, survives browsers).
- Drag: click a grid cell picks the item up (`g_MovingItem`), click another cell drops/swaps (`DItemGridGridSelect`, `FState.pas:4745-4788`); right-button held while moving also acts as "select". Belt cell accepts only `StdMode <= 3` (`DBelt1Click`, `4042-4074`). Double-click a bag/belt cell with `StdMode <= 4` or `31` => eat (`DItemGridDblClick` `4790-4829`, `DBelt1DblClick` `4076-4097`). Ctrl+double-click moves a bag item to the belt (`AddItemBag` again, `4797-4802`). Keys `'1'..'6'` eat belt slot `key-'1'` (`ClMain.pas:2295-2297`; `EatItem` `2507-2560`). `F9` toggles the bag (`ClMain.pas:2050`, `FState.pas:1885`), `F10` equipment page, `F11` skill page (`2052-2059`).
- Drop on ground: while carrying an item, click the world (`DBackgroundBackgroundClick`, `FState.pas:1944-1970`) => `DropMovingItem` (`1930-1940`): sends `CM_DROPITEM`, stores the item in the local `DropItems` list (`ClFunc.pas:262-292`) so a FAIL can restore it. Only items picked from the bag (`g_MovingItem.Index >= 0`) are droppable this way. Gold drop is a dialog + `CM_DROPGOLD 1016` (out of M3 scope).

### 1.3 Messages
| Msg | Direction / layout | Source |
|---|---|---|
| `CM_QUERYBAGITEMS 81` | client sends after `SM_LOGON` | `ClMain.pas:4450`; server `ObjBase.pas:4667-4670` |
| `SM_BAGITEMS 201` | Recog = player id, Series = count, body = for each item `EncodeBuffer(TClientItem) + '/'` | `ObjBase.pas:15888-15960`, client `ClMain.pas:5924-5990` (split on '/') |
| `SM_ADDITEM 200` | Recog = player id, Series = 1, body = one `TClientItem`. Client adds to bag + chat line "<name> put in bag" | `ObjBase.pas:2094-2147`, client `5858-5867` |
| `SM_UPDATEITEM 203` (`Grobal2.pas:250`) | body one `TClientItem`; client updates bag AND worn slots with same (Name, MakeIndex) | `ObjBase.pas:22920-22968`, client `5869-5883` |
| `SM_DELITEM 202` | body one `TClientItem`; client deletes by (Name, MakeIndex) from bag and from worn slots (clears `g_UseItems[i].S.Name`). Server also uses it when a worn item breaks (dura 0) | `ObjBase.pas:22871-22918`, client `5885-5899`, break `18970-19006, 22495-22560` |
| `SM_DELITEMS 709` | body = `EncodeString("name/makeindex/name/makeindex/...")` | `ObjBase.pas:6034-6038`, client `5901-5922` |
| `CM_DROPITEM 1000` | Recog = MakeIndex, body = `EncodeString(name)` | `ClMain.pas:3605-3611` |
| `SM_DROPITEM_SUCCESS 600` / `SM_DROPITEM_FAIL 601` | Recog = MakeIndex, body = `EncodeString(name)` | `ObjBase.pas:4679-4684`; client `5023-5030` (FAIL => `AddItemBag` back from local drop list) |
| `SM_WEIGHTCHANGED 622` | Recog = bag Weight, Param = WearWeight, Tag = HandWeight | `ObjBase.pas:5765-5773`, client `5072-5077` |
| `SM_GOLDCHANGED 653` | Recog = gold, Param/Tag = gameGold lo/hi | client `5078-5086` |
| `SM_SENDUSEITEMS 621` | body = `EncodeString`-less concatenation `"<slot>/<TClientItem enc>/"` repeated, slot = decimal 0..12 | `ObjBase.pas:16915-16965`, client `6054-6068` |
| `SM_DURACHANGE 642` | Param = worn slot, Recog = Dura, Tag/Series = lo/hi of DuraMax | `ObjBase.pas:5837-5845`, client `5125-5127, 6132-6140` |
| `SM_ITEMSHOW 610` / `SM_ITEMHIDE` | ground items, see M2 6.3 | |

`ClientDropItem` (`ObjBase.pas:16213-16270`) fails (`SM_DROPITEM_FAIL`) when: `boInSafeDisableDrop and InSafeZone` (GeeM2 `InSafeDisableDrop=0`, `setup.u8:804`), `not m_boCanDrop` or map flag `NOTHROWITEM`, `GetTickCount - m_DealLastTick <= 3000` (trade only), no item with that MakeIndex AND case-insensitive name equal, or `DropItemDown` finds no free cell (M2 6.2). With `ControlDropItem` and `Price < CanDropPrice(500)` the item is just destroyed (GeeM2 `ControlDropItem=0`, `setup.u8:803`). On success `Dispose`, `WeightChanged()` (=> `SM_WEIGHTCHANGED`). Server sends no extra "DELITEM"; the client already removed it locally.

### 1.4 `TClientItem` (wire item) size: RESOLVES M2 open question 4
`TStdItem` is a `packed record` of 66 bytes (`Grobal2.pas:540-559`; the comment "60 bytes" is stale): `Name String[20] (1 len + 20) = 21; StdMode, Shape, Weight, AniCount, Source(shortint), reserved, NeedIdentify = 7 (28); Looks u16 (30); DuraMax u32 (34); AC, MAC, DC, MC, SC u32 = 20 (54); Need u32 (58); NeedLevel u32 (62); Price u32 (66)`.
`TClientItem = record S:TStdItem; MakeIndex i32; Dura u16; DuraMax u16` (`Grobal2.pas:562-568`, NOT packed) => 66 + 2 pad + 4 + 2 + 2 = **76 bytes** (client `.dof` `A=4`, Delphi default `A8`; both align the Integer to 4). INFERRED from layout rules, not from a binary. Old-client path `TOClientItem` (`m_nSoftVersionDateEx = 0`) = 52 bytes with 16-bit stats; ignore. The TS project defines its own binary bodies anyway (M1 decision); the Delphi layout matters only for field MEANING:
- `S.Name` = item name, `Looks` = icon, `Weight`, `Shape`, `AniCount`, `Source`, `Reserved` (bit 1 = "(*)" prefix in weapon hint), `Need`, `NeedLevel`, `Price`, `DuraMax`(std).
- `S.AC/MAC/DC/MC/SC` are `MakeLong(lo, hi)` = (min, max) pairs as the client hints print `Lo-Hi` (`FState.pas` hint code ~4200-4420). Built server-side by `TItem.GetItemAddValue` (`ItmUnit.pas:117-190`): weapon `DC = (Dc, Dc2 + btValue[0])`, `MC`, `SC` likewise; `AC = (Ac + btValue[3], Ac2 + btValue[5])` = (luck, accuracy); `MAC = (Mac + btValue[4], Mac2 + btValue[6])` = (curse, speed code); armor/accessory `AC = (Ac, Ac2 + btValue[0])` ... `SC = (Sc, Sc2 + btValue[4])`. **Every other StdMode (potions, scrolls, food, books...) gets `AC=MAC=DC=MC=SC=0, Source=0, Reserved=0` on the wire** (`:174-182`), so potion hint lines that read `S.AC/S.MAC` (e.g. "restores 30 HP") never show in the original (INFERRED consequence; see open questions).
- `Dura/DuraMax` (item instance) are the values shown/used. Equipment hint prints `Round(dura/1000)/Round(duraMax/1000)` (`FState.pas:4112-4118`); GeeM2 `DuraMax` of wood sword = 4000 => "4/4".

---

## 2. Equipment

### 2.1 Slots
13 slots in 1.76 data structures (`THumItems = array[0..12]`, `Grobal2.pas:797-798`; `U_*` consts `:43-55`): 0 `U_DRESS`, 1 `U_WEAPON`, 2 `U_RIGHTHAND` (candle/torch/horse item), 3 `U_NECKLACE`, 4 `U_HELMET`, 5 `U_ARMRINGL`, 6 `U_ARMRINGR`, 7 `U_RINGL`, 8 `U_RINGR`, 9 `U_BUJUK` (amulet/poison powder), 10 `U_BELT`, 11 `U_BOOTS`, 12 `U_CHARM`.
**Only 0-9 are usable**: `CheckUserItems` (`M2Share.pas:3513-3529`) has no case for 10-12 (commented out), the client drops belt/boots/charm buttons (`FState.pas:1075-1100` commented) and `MakeSaveRcd/GetHumData` skip them (`ObjBase.pas:24950-24960`, `UsrEngn.pas:2395-2404`). The client array and `SM_SENDUSEITEMS` still carry 13 entries.

Slot acceptance by StdMode (server `CheckUserItems`):
| slot | StdMode accepted |
|---|---|
| DRESS | 10, 11 |
| WEAPON | 5, 6 |
| RIGHTHAND | 28, 29, 30 |
| NECKLACE | 19, 20, 21 |
| HELMET | 15 |
| ARMRINGL | 24, 25, 26 |
| ARMRINGR | 24, 26 |
| RINGL, RINGR | 22, 23 |
| BUJUK | 25, 51 (client never targets slot 9; it puts amulets (25) into ARMRINGL, see 2.3) |

Client `GetTakeOnPosition` (`ClFunc.pas:620-637`) maps: 5,6 weapon; 10,11 dress; 15,16 helmet; 19-21 necklace; 22,23 ring (left default); 24,26 armring (right default); 28,29,30 righthand; 25,51 bujuk. The window button decides left/right ring and armring (`FState.pas:3332-3430`); amulet (25) lands in the LEFT armring button. Male-only dress (10) / female-only (11) is checked on the client too (`3347-3360`).

### 2.2 Take on / take off
- `CM_TAKEONITEM 1003`: Recog = MakeIndex, Param = target slot, body = `EncodeString(name)` (`ClMain.pas:3621-3627`; server `ObjBase.pas:4694-4697` passes `(Param, Recog, name)`). `CM_TAKEOFFITEM 1004` same layout, Param = slot (`3629-3635`, `4698-4701`). Client sends take-off with `where = -(Index+1)` of the slot it picked (`FState.pas:4765`).
- `ClientTakeOnItems` (`ObjBase.pas:17072-17219`): find bag item by MakeIndex AND name (case-insens.); `CheckUserItems(where)` slot/StdMode; `CheckTakeOnItems` (below) with the item's Std values; `CheckItemBindUse`; then if the slot is occupied: refuse if old item locked (`btValue[7] <> 0` for modes 15,19-24,26 unless `m_boUserUnLockDurg`; or `Reserved and 2/4`; or `InDisableTakeOffList`) => fail `-4` (or `0`); old item copied to `TakeOffItem`. Move item into `m_UseItems[where]`, `DelBagItem(idx)`, old item `AddItemToBag` + `SendAddItem`. Then `RecalcAbilitys()`, queue `RM_ABILITY` (=> `SM_ABILITY`) and `RM_SUBABILITY`, send `SM_TAKEON_OK`, `FeatureChanged()` (`17160-17169`). NOTE: take-on does NOT call `WeightChanged()` (`DelBagItem` does not either); the bag weight in `m_WAbil.Weight` is recomputed inside `RecalcAbilitys` (`ObjBase.pas:3360` `m_WAbil.Weight := RecalcBagWeight()`), so the following `SM_ABILITY` carries the right value.
- `SM_TAKEON_OK 615`: Recog = Feature (u32), Param = FeatureEx (client ignores Param). Client sets `g_MySelf.m_nFeature`, `FeatureChanged`, moves the waiting item into `g_UseItems[where]` (`ClMain.pas:5038-5045`). `SM_TAKEON_FAIL 616`: Recog = `-1` (item/slot/requirement fail; reason text sent as separate `SysMsg`), `-4` (cannot take the old one off), `0`; client ignores the value and `AddItemBag(g_WaitingUseItem.Item)` (`5046-5050`). The server did not touch the bag on failure.
- `ClientTakeOffItems` (`ObjBase.pas:17221-17298`): fails if trading or `where >= 13` (`-1`), slot empty (`-2`), bag full (`-3`), locked (`-4`). On success: copy to bag, `m_UseItems[where].wIndex := 0`, `SendAddItem`, `RecalcAbilitys`, `RM_ABILITY`, `RM_SUBABILITY`, `SM_TAKEOFF_OK 619` (Recog = Feature, Param = FeatureEx), `FeatureChanged()`. FAIL `620`: Recog = code; client restores the picked item in its slot (`ClMain.pas:5051-5067`).
- `FeatureChanged()` = `SendRefMsg(RM_FEATURECHANGED ...)` => `SM_FEATURECHANGED 41` to EVERY player in view incl. self: Recog = id, Param/Tag = lo/hi of Feature, Series = FeatureEx (`ObjBase.pas:20134-20137`, handler `5775-5782`; client `ClMain.pas:5087-5089`). Feature: `dress = Std.Shape*2 + gender`, `weapon = Std.Shape*2 + gender`, hair `Hair*2+gender` (M1 4.2, `ObjBase.pas:19992-20012`); Dura is NOT checked for the look. The weapon sprite is drawn only if weapon feature >= 2.

### 2.3 Requirements (`CheckTakeOnItems`, `ObjBase.pas:22970-23250`)
Order: (1) StdMode 10 needs male, 11 needs female (`sWearNotOfWoMan` "非女性用品." / `sWearNotOfMan` "非男性用品."); (2) weight; (3) `Need` switch. Messages are `SysMsg` red hint texts (`M2Share.pas:2977-2991`): "等级不够." / "攻击力不够." / "魔法力不够." / "道术不够." / "腕力不够." / "负重力不够.".
- Weight: slot 1 (weapon) or 2 (righthand): `Std.Weight <= m_WAbil.MaxHandWeight`. Other slots: `Std.Weight + GetUserItemWeitht(where) <= MaxWearWeight`, where `GetUserItemWeitht(where)` = sum of weights of ALL worn items except the target slot, the weapon slot 1 and the righthand slot 2 (`ObjBase.pas:23306-23323`).
- `Need` (item column `Need`, value in `NeedLevel`): `0` level (`m_Abil.Level >= NeedLevel`); `1` DC (`HiWord(WAbil.DC)`, i.e. max DC, `>=`); `2` MC (max); `3` SC (max); `4` rebirth level; `5` credit points; `6` guild member; `60` guild master; `7` castle member; `70` castle master; `10..13` = class `LoWord(NeedLevel)` AND level / DC / MC / SC `HiWord(NeedLevel)`; `40..43` rebirth + level/DC/MC/SC; others (8, 81, 82, 44, members) not read in detail. GeeM2 equipment uses `Need` 0-3 almost only (checked: weapon/armor/jewelry `Need` values: 0 (many), 1, 2, 3).
- Candidates checked by the client hint (`useable` red/white text) use the same rules (`FState.pas:4200-4330`) so tooltips go red when you cannot wear.

### 2.4 Durability and breaking
Weapon: `DuraChange` per hit (M2 4.2) -> at `Dura <= 0` the item is deleted: `SendDelItems` (SM_DELITEM) + `wIndex := 0` + `SM_DURACHANGE` (`ObjBase.pas:18970-19012`). Armor: each worn slot `Random(8) = 0` per damage event loses damage-based dura, deleted at 0 + `FeatureChanged` + `RecalcAbilitys` (`22495-22565`). `RecalcAbilitys` ignores items with `Dura <= 0` (`2943`). `SM_DURACHANGE` is sent only when `Round(dura/1000)` changes (`22514, 22555`; weapon `1.03` divisor variant `18970-19012`). Candle: `UseLamp` decrements dura by 1 per call only if `boDecLampDura` (INFERRED, config not checked) and deletes at 0 (`15825-15870`); `m_nLight := 3` while a righthand item with `Dura > 0` is worn (`3388-3391`). Repair is NPC-only; out of M3.

---

## 3. Stats

### 3.1 `RecalcAbilitys` (`ObjBase.pas:2818-3530`; player wrapper `25433-25437`)
Inputs and result (`m_Abil` = base from level/bonus, saved; `m_WAbil` = effective, sent to client):
1. `m_WAbil := m_Abil`, keep current HP/MP (`2839-2845`); reset Weight, WearWeight, HandWeight (0), anti-poison 0, `m_nAntiMagic := 1` (!), luck 0, `m_AddAbil` zeroed.
2. For each worn slot 0..12 with `wIndex > 0` and `Dura > 0` (`2943-3101`): `TItem.ApplyItemParameters(m_AddAbil)` (`ItmUnit.pas:556-650`) adds the STD item numbers (NOT `btValue`!): 
   - weapon (ITEM_WEAPON = StdMode 5,6): `HitPoint += Ac2`; `nHitSpeed += (Mac2 > 10 ? Mac2-10 : -Mac2)`; luck `+= Ac`, curse `+= Mac`;
   - armor (10,11): `AC += (Ac, Ac2)`, `MAC += (Mac, Mac2)`, luck `+= LoByte(Source)`, curse `+= HiByte(Source)`;
   - accessory (15,19-24,26,51-54,62-64): by StdMode: 19: antiMagic `+= Ac2`, curse `+= Mac`, luck `+= Mac2`; 20,24: `HitPoint += Ac2`, `SpeedPoint += Mac2`; 21: healthRecover `+= Ac2`, spellRecover `+= Mac2`, `nHitSpeed += Ac - Mac`; 23: antiPoison `+= Ac2`, poisonRecover `+= Mac2`, hitSpeed `+= Ac - Mac`; 62 (boots): hand/bag/wear weight limits `+= Ac2/Mac/Mac2`; 63 (charm): `HP += Ac, MP += Ac2`; 52/53/54/64 variants behind `boAddUserItemNewValue`. Modes 15 (helmet), 22 (ring), 26 (glove/bracelet) fall in no case => only the common `DC/MC/SC` part below applies, and for armor-type items `Ac/Mac` are added... **CHECK**: helmet/ring/26 are ITEM_ACCESSORY but not listed in the `case`, so their `Ac,Ac2,Mac,Mac2` are NOT added (`ItmUnit.pas:582-640`; the old generic `else` is commented out at `641-662`). INFERRED: GeeM2 helmets (e.g. 青铜头盔 `Ac2=1`) would then give nothing; verify this quirk before copying it (see open questions).
   - then for ALL types: `DC += (Dc, Dc2)`, `MC += (Mc, Mc2)`, `SC += (Sc, Sc2)` as (min, max) pairs (`ItmUnit.pas:645-648`).
   - weight: dress => `WearWeight += w`; weapon, righthand => `HandWeight += w`; every other slot => `WearWeight += w` (`2949-2961, 3093-3095`).
   - `btValue` upgrades are only shown by `GetItemAddValue` on the wire; this source never adds them to `m_AddAbil` (`awk` over `2818-3400`: only `btValue[5]` for dress effect at `3124`). So upgrades are cosmetic in this tree. M3 has no upgrades anyway.
3. `m_WAbil.Weight := RecalcBagWeight()` (sum of `Std.Weight` of `m_ItemList`, `18533-18549`, `3360`). Equipment weight lives only in Wear/Hand fields.
4. `RecalcHitSpeed` (`18551-...`): `Hit = DEFHIT(5) + BonusAbil.Hit div BonusTick.Hit` (+ skill terms: basic sword `Round(9/3*lvl)`, etc.), `Speed = DEFSPEED(15) + bonus` and **Taoist +3** (`18556-18568`). `DEFHIT=5, DEFSPEED=15` (`M2Share.pas:128-129`). Bonus points (`m_BonusAbil`, `RM_ADJUST_BONUS`) default 0; skip for M3.
5. After the item loop: `m_btSpeedPoint += AddAbil.wSpeedPoint`, `m_btHitPoint += AddAbil.wHitPoint`, antiPoison/poisonRecover/healthRecover/spellRecover/antiMagic `+=`, `m_nLuck += btLuck - btUnLuck`, `m_nHitSpeed := AddAbil.nHitSpeed`; `MaxWeight/MaxWearWeight/MaxHandWeight += AddAbil.*`; `MaxHP = min(65535, m_Abil.MaxHP + AddAbil.wHP)`, same MP; **`AC/MAC/DC/MC/SC = MakeLong(AddAbil.lo + Abil.lo, AddAbil.hi + Abil.hi)`** (`3394-3416`). Clamped each half to `MAXHUMPOWER` (`3524-3528`, value not read).
6. Skipped in M3: suites (魔血, 祭祀, 神秘...), rings with special AniCount/Shape (111-183: transparency, teleport, paralysis, revival, magic shield etc. `2965-3100`), status buffs (`m_wStatusTimeArr`, `m_wStatusArrValue` potions `3419-3445`), PK-lose-exp items, rebirth.
- Worked example (my arithmetic, GeeM2 data; not run in the engine): new male warrior L1 wearing 木剑 (Dc 2, Dc2 5, Weight 4) + 布衣(男) (Ac 2, Ac2 2, Mac 0, Mac2 1, Weight 5): `DC = (1+2, 1+5) = 3-6`, `AC = (0+2, 0+2) = 2-2`, `MAC = (0+0, 0+1) = 0-1`, `HandWeight 4 / Max 12`, `WearWeight 5 / Max 15`, `Hit 5`, `Speed 15`.
- Base weights per class and level come from M2 5.3 (`MaxWeight 50+Round(L/3*L)` etc.). Starting values: Warrior L1 `MaxWeight 50, MaxWear 15, MaxHand 12`.

### 3.2 What the client shows
- `SM_ABILITY 52` (login, level up, equip change, `RM_ABILITY` queued) body = `m_WAbil` (effective). Client keeps it in `g_MySelf.m_Abil` and uses it for the status pages: AC, MAC, DC, MC, SC print `Lo-Hi` (`FState.pas:2950-2960`), HP/MP print `cur/max`. Page 2 (exp/weight): exp % = `100*Exp/MaxExp` (2 decimals), bag weight `Weight/MaxWeight`, wear weight, hand weight (red when over max), accuracy (`g_nMyHitPoint`), agility (`g_nMySpeedPoint`), magic defence `+AntiMagic*10 %`, poison defence/recover `*10 %`, HP/MP recover `*10 %` (`FState.pas:3004-3045`). Labels (GBK): 经验值, 背包负重, 装备负重, 手执负重, 精确度, 敏捷度, 魔法防御, 中毒防御, 中毒恢复, 体力恢复, 魔法恢复.
- `SM_SUBABILITY 752` (M2 5.4): Recog `= MakeLong(MakeWord(antiMagic,0),0)`, Param `= MakeWord(hit, speed)`, Tag `= MakeWord(antiPoison, poisonRecover)`, Series `= MakeWord(healthRecover, spellRecover)` (`ObjBase.pas:6147-6155`; client `ClMain.pas:4800-4809`). Server starts `antiMagic = 1` so a naked char shows "魔法防御 +10%" (INFERRED quirk, `2840`).
- `SM_HEALTHSPELLCHANGED 53`: Recog = object id, Param = HP, Tag = MP, Series = MaxHP (`ObjBase.pas:5715-5722`; client sets HP, MP, MaxHP only, `ClMain.pas:4835-4842`). MaxMP only arrives with `SM_ABILITY`.
- Login order after `SM_LOGON` (`ObjBase.pas:16584-16591`): `RM_ABILITY, RM_SUBABILITY, RM_ADJUST_BONUS, RM_DAYCHANGING, RM_SENDUSEITEMS, RM_SENDMYMAGIC`; `m_Abil.MaxExp` is re-read from the exp table (`16583`); `RecalcLevelAbilitys + RecalcAbilitys` ran before (`16496-16497`). Bag list is delivered when the client answers with `CM_QUERYBAGITEMS`.

---

## 4. Potions and consumables

### 4.1 `CM_EAT 1006` (`ClMain.pas:3637-3643` Recog = MakeIndex, body = name; server `ObjBase.pas:4702-4705` -> `ClientUseItems`, `17300-17450`)
- Allowed only if `m_boCanUseItem` and not dead (`m_boDeath`), else `RM_MENU_OK` text "当前无法进行此操作！！！" (`17335-17445`). Item looked up by MakeIndex only (name is NOT compared here). StdMode 0,1,2,3 => `EatItems(Std)`; 4 => `ReadBook` (skill book: consumed if the class and level fit; out of M3); 31 => bundle (`AniCount = 0`: needs 6 free bag slots and gives 6 items from the `UnbindList`; else a script). Other modes: nothing, FAIL.
- On success: `Dispose` item, `WeightChanged()` (=> `SM_WEIGHTCHANGED`), `SM_EAT_OK 635` (no parameters). Otherwise `SM_EAT_FAIL 636` (no parameters) and the client puts the item back (`ClMain.pas:5099-5108`). There is no server-side eat cooldown (no config found). Client guard: one eat in flight (`g_EatingItem`), cleared after 5 s (`ClMain.pas:2507-2535`).
- `EatItems` (`ObjBase.pas:23324-23420`): map flag `NODRUG` => red text "此地图不允许使用任何药品." and fail.
  - **StdMode 0** potions by `Shape`: `0` = heal over time: `m_nIncHealth += Std.AC` and `m_nIncSpell += Std.MAC` (no cap; the old capped version is commented out) — note these are the RAW std columns `Ac` (HP amount) and `Mac` (MP amount), `AC/MAC` here are the TItem 16-bit values; `1` = instant: `IncHealthSpell(Std.AC, Std.MAC)` (HP/MP clipped to max, `3615-3622`); `2` = unlock-curse flag (`m_boUserUnLockDurg`); other shapes: same as 0 (3, 4 etc. are NPC quest potions, GeeM2 `许中医的药*`).
  - **StdMode 1** food: `m_nHungerStatus += DuraMax div 10`, cap 5000 (hunger system, optional).
  - **StdMode 2**: returns True with no effect (e.g. 包子, 传送石 variants in GeeM2 use scripts, skip).
  - **StdMode 3** scrolls: `Shape = 12` = timed buff (DC/MC/SC/speed/HP/MP for `MAC2` seconds); else `EatUseItems(Shape)` (`23513-23600`): `1` teleport to home map (random cell, `BaseObjectMove(m_sHomeMap,'','')`), `2` random teleport on current map (not if map flag `NORANDOMMOVE`), `3` teleport to home point (`m_sHomeMap`, `m_nHomeX/Y`; red-name players go to `sRedHomeMap`), `4` weapon luck (祝福油), 5+ guild/castle moves. All send `RM_SPACEMOVE_FIRE` to nearby players first (teleport effect).
- **Heal-over-time engine** (`TBaseObject.Run`, `ObjBase.pas:3780-3855`): while `m_nIncHealth > 0 or m_nIncSpell > 0 or m_nIncHealing > 0` and alive, every `dwInChsTime = 600 - min(400, Level*10)` ms (L1 590 ms, L20 400 ms floor), `nHP = min(m_nPerHealth, m_nIncHealth)`, `nMP = min(m_nPerSpell, m_nIncSpell)`, subtract them from the pools, then `m_nPerHealth = m_nPerSpell = Level div 10 + 5` (initial 5, `1254-1256`), `IncHealthSpell(nHP, nMP)` => `HealthSpellChanged` => `SM_HEALTHSPELLCHANGED` to the player (and to viewers if `m_boShowHP`, `2239-2248`). Pools are zeroed when HP (resp. MP) reaches max, and on death (`20790-20792`). The pools are saved (`btIncHealth/btIncSpell/btIncHealing` bytes, `MakeSaveRcd` `24916-24918`; bytes, so >255 wraps in the original).
  Example: 金创药(小量) `Ac=30` at L1: 6 ticks x 5 HP over ~3.5 s; L30 (8 HP/tick every 400 ms) ~1.6 s.
- **Natural regen** (`3716-3780`): every `HealthFillTime` units (one unit = 20 ms, `dwC = elapsed/20`) HP `+= MaxHP div 75 + 1`; every `SpellFillTime` MP `+= MaxMP div 18 + 1`. Delphi default 300/? vs GeeM2 `HealthFillTime=450` (=9 s), `SpellFillTime=800` (=16 s) (`setup.u8:134,139`; GeeM2 also has per-class `_Human_Warrior=350` etc., not used by this source). `RM_HEALTHSPELLCHANGED` after each step. `m_nHealthTick` is reduced by combat (`6863, 8841`: -30 / -60 on hits) = slower regen after fighting.
- GeeM2 potion data (`Stdmode 0`, `Idx name shape weight ac mac looks`): 1 金创药(小量) 0 1 30 0 398; 2 魔法药(小量) 0 1 0 40 394; 96 金创药(中量) 0 2 70 0 400; 97 魔法药(中量) 0 2 0 110 396; 159 太阳水 1 2 70 110 16; 161 强效金创药 0 3 110 0 28; 162 强效魔法药 0 3 0 180 29; 193 强效太阳水 1 4 110 180 312; 505/506 特量 150/240; 507/508 巨量 210/320. All `DuraMax = 1`, one potion per bag slot (no stacking: `OverLap` column exists in GeeM2 but this Delphi tree does not read it).
- Scrolls (StdMode 3): 回城卷 Idx 134 shape 3 (home), 随机传送卷 163 shape 2 (random), 地牢逃脱卷 80 shape 1, 祝福油 135 shape 4 (weapon luck).

---

## 5. Death and revival

- Death trigger: `TBaseObject.Run` `if m_WAbil.HP = 0 then Die` (`ObjBase.pas:3752-3762`; a revival ring item with `Shape/AniCount in {114,160,161,162}` refills HP once per `RevivalTime` (60 s) instead; skip). `Die` (`20765-21064`): `m_boDeath := True`, `m_nIncHealth/IncSpell/IncHealing := 0`; no exp loss from monsters (exp loss only inside `PKDie` and `PKDieLostExp/Level` items; GeeM2 `KilledLostExp=0`, `setup.u8:942`); `boPK` only if killer is a player. Broadcast `SM_NOWDEATH 34` incl. to self (M2 4.3). Group membership is dropped on death (`21040-21044`).
- **Item loss on player death** (`20990-21025`):
  - `DropUseItems(nil)` (equipment, each slot 0..8 `Random(30) = 0` => `Random(15)` if PK level > 2, `20689-20762`) runs only if `KillByMonstDropUseItem` (killed by monster) / `KillByHumanDropUseItem` (by player). GeeM2: `KillByMonstDropUseItem=0`, `KillByHumanDropUseItem=0` (`setup.u8:819-820`) => equipment never drops. Delphi default for monster kills is True (`M2Share.pas:2026`).
  - `ScatterBagItems(nil)` if `boDieScatterBag` (GeeM2 `DieScatterBag=1`, `setup.u8:813`; Delphi default True `M2Share.pas:2019`). The ACTIVE version (`ObjBase.pas:20598-20648`) drops EVERY bag item with `DropItemDown(item, 3 wide, True, nil, Self)` (M2 6.2), no probability: `DieScatterBagRate` (GeeM2 200) is only read by the config UI, not by `ScatterBagItems`; the older `Random(3)` version is inside a comment block (`20553-20595`). Items that find no free cell stay in the bag. Skipped when map flag `NODROPITEM`/`m_boNoItem`. No `SM_DELITEMS` is sent for them (client list is stale until re-login, then `SM_BAGITEMS` is rebuilt).
  - Gold: `DieDropGold=0` in GeeM2 (`setup.u8:818`; Delphi default False) => gold is kept.
  - So with GeeM2 settings a dying player loses the whole BAG (belt included) onto the floor; worn items and gold stay. Floor items are visible to everyone and live `ClearDropOnFloorItemTime` (GeeM2 30 min), `FloorItemCanPickUpTime` rules in M2 6.4 (owner priority only if `ItemOfCreat` set; here nil).
- **Revival**: the 1.76 client has NO "you died" dialog and no revive message. Death sets `m_boDeath` and the screen turns grey (`PlayScn.pas:1476-1477`; effect `g_DeathColorEffect` from `SM_SERVERCONFIG`/ClientConf `btDieColor` default grey, `ClMain.pas:6979, 6996`). The dead actor cannot walk/run/hit/eat. The player must use the "Restart" (logout, `CM_SOFTCLOSE 1009`, button `DBotLogout`, image 136; confirmation text "是否重新选择人物?") or "Exit" button; both skip the 10 s "in combat" guard when dead (`ClMain.pas:2140-2170`, `FState.pas:5775-5805`, `AppLogout 1723-1741`).
  - Server: `CM_SOFTCLOSE` sets `m_boReconnection/m_boSoftClose`; `MakeGhost` + `SendHumanLogOutMsg` (`ObjBase.pas:4751-4755, 6573-6592`); the char is saved (`UsrEngn.pas:978-989`).
  - Re-entering the world (`UsrEngn.pas:576-607`): `if Abil.HP <= 0` (saved HP is `m_WAbil.HP` = 0): `ClearStatusTime`; map := `m_sHomeMap`, x,y := `HomeX-2+Random(5), HomeY-2+Random(5)` (GeeM2 home map `0`, `289,618` `setup.u8:81-83`; the start point list `startpoint.txt` has more); red-name (`PKLevel >= 2`) => `RedDieHomeMap` (`3`, `839..851 x 668..680`). **HP := 14**, MP unchanged (saved value). Exp, level, gold unchanged. If `CanWalk` fails at the chosen cell it retries 5 times with `+-3` random shifts, then falls back to the configured home (`625-651`).
  - `SM_ALIVE 27` exists (client `ClMain.pas:4786-4790`, `Actor.pas:1463`) but only a GM command `ReAlive` sends it (`ObjBase.pas:21199`, M2 4.3).
- **TS design**: faithful = dead state + "Restart" -> char select -> re-enter at home with HP 14. A cheap in-place alternative (non-original): server timer or a button that does the same move + `SM_ALIVE`-less re-enter. Keep the faithful path because M1 already has select/enter flow.

---

## 6. Saving

### 6.1 What is persisted (`THumData`, `Grobal2.pas:889-950`; `MakeSaveRcd` `ObjBase.pas:24860-24990`; `GetHumData` `UsrEngn.pas:2288-2430`)
`sChrName, sCurMap, wCurX, wCurY, btDir, btHair, btSex, btJob, nGold`; `Abil` fields written: `Level, HP, MP` (HP/MP from `m_WAbil`), `MaxHP, MaxMP, Exp, MaxExp, Weight..MaxHandWeight` (AC/MAC/DC/MC/SC are NOT written; recomputed at login); `wStatusTimeArr[12]`; `sHomeMap, wHomeX, wHomeY`; `BonusAbil` + `nBonusPoint`; `btCreditPoint, btReLevel`; `sStoragePwd`; `nGameGold, nGamePoint, nPayMentPoint, nPKPoint`; flags `btAllowGroup, btAttatckMode, btIncHealth/Spell/Healing, btFightZoneDieCount, boLockLogon, wContribution, nHungerStatus, dBodyLuck`, quest arrays; `HumItems[13]` (13 x `TUserItem`: slots 3 and 4 are stored swapped, `ObjBase.pas:24951-24952` and read back swapped, `UsrEngn.pas:2395-2397` — a no-op round trip), `BagItems[46]` (the `m_ItemList` in order, up to 46), `Magic[20]` (`wMagIdx, btLevel, btKey, nTranPoint`), `StorageItems[50]` (warehouse).
Items persist as `TUserItem`: `MakeIndex, wIndex, Dura, DuraMax, btValue[14]`. Slot positions of the bag are NOT stored.
Also persisted outside the char: `nItemNumber` (next MakeIndex).

### 6.2 When M2Server saves (`UsrEngn.pas`)
- Periodically per player every `SaveHumanRcdTime` (Delphi default 10 min `M2Share.pas:1794`; GeeM2 `600000` = 10 min `setup.u8:951`): `PlayObject.DealCancelA; SaveHumanRcd` (`UsrEngn.pas:948-955`).
- On leaving the game (ghost: logout, disconnect, kick, `CM_SOFTCLOSE`): `SaveHumanRcd` (`UsrEngn.pas:978-991`).
- Map change inside one server: NOT saved separately (INFERRED: no other `SaveHumanRcd` call exists in the tree; I searched `*.pas`: only these two). Server shutdown saves all (INFERRED, not read).
- The actual write is queued to the front engine/DBServer (`FrnEngn.pas:123-165`, retry up to 50 times).
- DBServer file format (`THumDataInfo`: header + `THumData`) is a flat record file; irrelevant for SQLite.

### 6.3 Proposed SQLite schema (extends `packages/server/src/db/database.ts`, tables `accounts`, `characters` already exist: name, account, job, sex, hair, level, map, x, y, dir, last_selected, created_at)
```sql
ALTER TABLE characters ADD COLUMN exp        INTEGER NOT NULL DEFAULT 0;
ALTER TABLE characters ADD COLUMN hp         INTEGER NOT NULL DEFAULT 0;   -- 0 = new char or dead: loader sets full / 14
ALTER TABLE characters ADD COLUMN mp         INTEGER NOT NULL DEFAULT 0;
ALTER TABLE characters ADD COLUMN gold       INTEGER NOT NULL DEFAULT 0;
ALTER TABLE characters ADD COLUMN home_map   TEXT    NOT NULL DEFAULT '0';
ALTER TABLE characters ADD COLUMN home_x     INTEGER NOT NULL DEFAULT 289;
ALTER TABLE characters ADD COLUMN home_y     INTEGER NOT NULL DEFAULT 618;
ALTER TABLE characters ADD COLUMN inc_health INTEGER NOT NULL DEFAULT 0;   -- potion pools, optional
ALTER TABLE characters ADD COLUMN inc_spell  INTEGER NOT NULL DEFAULT 0;
ALTER TABLE characters ADD COLUMN items_seeded INTEGER NOT NULL DEFAULT 0; -- starter items given once
CREATE TABLE IF NOT EXISTS items (
  make_index INTEGER PRIMARY KEY,                -- global unique, from meta.item_seq
  owner      TEXT NOT NULL COLLATE NOCASE REFERENCES characters(name) ON DELETE CASCADE,
  std_idx    INTEGER NOT NULL,                   -- wIndex = StdItems.Idx + 1 (or store Idx)
  dura       INTEGER NOT NULL,
  dura_max   INTEGER NOT NULL,
  place      INTEGER NOT NULL,                   -- 0 = bag/belt, 1 = worn
  slot       INTEGER NOT NULL,                   -- place 0: 0..45 (0-5 belt); place 1: 0..9 (U_*)
  bt_value   BLOB                                -- 14 bytes or NULL (unused in M3)
);
CREATE INDEX IF NOT EXISTS items_owner ON items(owner);
CREATE UNIQUE INDEX IF NOT EXISTS items_slot ON items(owner, place, slot);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value INTEGER NOT NULL);  -- 'item_seq'
-- later milestones: magics(owner, magic_id, level, key, train_point), storage items = place 2
```
Rules to mirror the original: save on logout/disconnect and every 10 min (`SaveHumanRcdTime`), in ONE transaction per character (delete + insert items); HP saved as the live value (0 when dead) so the "HP <= 0 => home, HP 14" rule at login works unchanged; do not persist AC/DC/...(derived) nor weights; ground items are not persisted (INFERRED, original keeps map items only in memory). Recommended extra (non-original): also save right after equipment change, level up, death (dirty flag), cheap with `node:sqlite`.
MakeIndex: keep a monotonic counter (`meta.item_seq`) incremented in the same transaction as the item insert; use the Delphi range (`1 .. MaxInt/2 - 1`, wrap to 1).

---

## 7. Client UI (Prguse = `Data\Prguse.wil` = Shanda `prguse.wzl`, `Share.pas:47`; screen 800x600, `Share.pas:17-25`)
Coordinates are screen px; `DBottom` = bottom board `Prguse[1]` (800x251 in Shanda, `m0-ui-check.md`) at `Top = 600-251 = 349`; children of `DBottom` use coordinates relative to it (`FState.dfm`: DBelt1, DMyBag, DMyState... have `DParent = DBottom`; DItemBag and DStateWin have `DParent = DBackground` = screen; DSW* buttons are children of DStateWin; DGold child of DItemBag).

### 7.1 Bag window `DItemBag` (`FState.pas:1244-1272, 4622-4660, 4831-4850`)
- Background `Prguse[3]` at (0,0) screen. Grid origin (20,13) inside it, 8x5 cells of 36x32 (`DItemGrid` 286x163). Icon = `Items.wil[Looks]` (`g_WBagItemImages`, `Data\Items.wil`, `Share.pas:66`), centred in the cell with offset (-1,+1): `x = cell.left + (36 - w) div 2 - 1`, `y = cell.top + (32 - h) div 2 + 1`.
- Gold icon button `Prguse[29]` at (10,190); gold text white at `(Left+65, Top+185)` via `GetGoldStr` (thousands separators INFERRED). Close `[X]` `Prguse[371]` at (309,202); repair button `Prguse[64]` at (10,10) 48x22 (out of M3).
- Hover hint inside the window: item name yellow at `(Left+70, Top+215)`, then `line1` white right after the name on the same row, `line2` at `+14`, `line3` at `+28` (red when `not useable`) (`4638-4655`). Lines per type (GBK texts decoded): name; line1 `" 重量" + Weight` (+ `" 持久" + dura/1000 '/' duraMax/1000` for 5,6,10,11,15,19-26,30); weapons line2 `攻击 lo-hi 魔法 lo-hi 道术 lo-hi`, line3 `准确+ 攻击速度+/- 幸运+ 诅咒+ ... 需要等级 N / 需要攻击力 / 需要魔法力 / 需要精神力`; armor line2 `防御 lo-hi 魔御 lo-hi 攻击.. 魔法.. 道术..`, line3 `幸运+ 诅咒+ 需要..`; potions: line1 weight only (+ line2 text from `S.AC/MAC` that the server zeroes, see 1.4); books: `需要等级 DuraMax`, class text 武士/法师/道士秘籍 (`FState.pas:4106-4600`, GBK strings via `iconv -f GBK`).
- Item moving: the picked item follows the mouse at the cursor (`g_MovingItem`, drawn in `DrawScrn`/`FState` with the same bag icon; INFERRED location `DrawScrn.pas`, not read), `ItemClickSound` plays on pick/drop.

### 7.2 Equipment / status window `DStateWin` (`FState.pas:1017-1100, 2896-3180, 3332-3500, 3570-3640`)
- Window `Prguse[370]`, `Left = 800 - width`, `Top = 52`; close `[X]` `Prguse[371]` at (8,39); page arrows `DPrevState/DNextState` `Prguse[373]/[372]` at (7,128) / (7,187); `MAXSTATEPAGE` pages: 0 equipment, 1 stats, 2 exp/weight/sub-stats, 3 skills (`DStMag1..5` at x=46, y=59,96,134,171,208 31x33; page arrows 213,113/143).
- Page 0: paper doll background `Prguse[376]` (male) / `[377]` (female) at `(Left+38, Top+52)`. Character layers drawn at base `(Left+31, Top+96)` PLUS each image's own offset (`GetCachedImage` returns `ax, ay`): hair `Prguse[440 + hair div 2]` (male) / `[441 + hair div 2]` (female) (`m_btHair` there is the hair index; INFERRED sign), then dress `StateItem[dress.Looks]`, weapon `StateItem[weapon.Looks]`, helmet `StateItem[helmet.Looks]` (all `Data\StateItem.wil` via `GetWStateImg`, `ClMain.pas:6800-6860`; index `>= 10000` selects extra libs `St<N>.wil`, ignore).
- Slot buttons, relative to `DStateWin` (add 38 / 52 offsets already in the numbers): Necklace (169,88) 34x30; Helmet (115,85) 18x18; RightHand ("Light") (169,127) 34x30; ArmRingR (43,177), ArmRingL (169,177), RingR (43,217), RingL (169,217) each 34x30; Weapon (47,70) 47x87; Dress (96,122) 53x112 (`FState.pas:1025-1070`). Jewel icons (necklace, righthand, rings, armrings) are `StateItem[Looks]` centred in the button (`3181-3330`); weapon/dress/helmet are only drawn on the doll. Buttons 9-12 (bujuk, belt, boots, charm) are disabled.
- Interaction: click a slot while carrying an item => `CM_TAKEONITEM(where, MakeIndex, name)` and remember `g_WaitingUseItem` (restored on FAIL); click a filled slot with empty hand => pick it up (`g_MovingItem.Index = -(slot+1)`); drop it on a bag cell => `CM_TAKEOFFITEM` (`FState.pas:4760-4768`).
- Hover on a slot sets `g_MouseStateItem`; the hint is drawn inside the window at `(Left+37, Top+272)` name yellow, line1 same row, line2 `+TextHeight+2`, line3 `+2*(...)`, font size 9, white (red if `Dura = 0`) (`3124-3153`). Character name centred at `Left+77+(90-width)/2, Top+22`; guild text centred at `Left+40+(168-w)/2, Top+55`.
- Page 1 texts (labels are part of the background): column at `(Left+115, Top+98)`, rows +0,+20,.. : AC, MAC, DC, MC, SC (`lo-hi`), HP `cur/max`, MP `cur/max` (`2950-2960`). Page 2: starting `(Left+60, Top+70)`, rows +14 (see 3.2); background `Prguse[382]`.

### 7.3 Bottom bar and belt (`FState.pas:1275-1366, 3725-3850, 4010-4100`)
- Board `Prguse[1]` drawn at (0,349): top 120 px with transparency, rest opaque (`3736-3748`).
- HP/MP orb: `Prguse[4]` (both orbs side by side, 'HP' left half, 'MP' right half). Warrior below level 28 shows a single HP orb: bottom `Prguse[5]` (empty) at (38, btop+90), then `Prguse[6]` (full) clipped from the top by `Round(h/MaxHP*(MaxHP-HP))` (`3787-3797`). Otherwise both from `Prguse[4]`: HP half `rc.Right = w div 2 - 1`, drawn at `(40, btop+91+clipTop)`; MP half `rc.Left = w div 2 + 1, rc.Right = w - 1`, drawn at `(40 + rc.Left, btop+91+clipTop)`, with `clipTop = Round(h / Max * (Max - cur))` (`3798-3815`); `btop = 600 - board height`. HP/MP numbers are not drawn there (INFERRED: in the hint/other windows).
- Level number: `PomiTextOut` at (660, 496) (`3820`). Exp bar: `Prguse[7]` drawn at (666, 527) with width `Round(w / (MaxExp/Exp))` = `w*Exp/MaxExp`; bag-weight bar: same image at (666, 560) with width `w*Weight/MaxWeight` (`3822-3850`, drawn only if `MaxExp > 0 and MaxWeight > 0`). Exp % text lines are commented out. Hunger icon `Prguse[16..19]` at (754, 553) when `g_nMyHungryState in 1..4`. Day/night icon `Prguse[12..15]` at (748, 79 + boardTop) (`3750-3764`).
- Buttons (child of DBottom, relative): `DMyState Prguse[8]` (643,61), `DMyBag [9]` (682,41), `DMyMagic [10]` (722,21), `DOption [11]` (764,11) (`FState.pas:1318-1329`); mini-map/trade/guild/group/bonus/friend/exit/logout buttons at positions from `DlgConf` (defaults in comments: 219,104; 249,104; 279,104; ...; exit 560,104; logout 530,104; images 130,132,134,128,140,530,138,136).
- Belt: `DBelt1..6` at `x = 400 - 115 + 43*i = 285 + 43i`, `y = 59` (relative to board => screen y 408), size 32x29; each draws the belt item icon `Items[Looks]` centred plus the slot number `i+1` at `(Left+13, Top+19)` with `PomiTextOut`; `Tag = i` = `g_ItemArr` index (`FState.pas:1368-1400, 4010-4027`).
- Chat board text starts at (209, 600-128) (`3858-3875`).

### 7.4 Ground and body art needed in M3
Ground items: `DnItems.wil[Looks]` (`Share.pas:68`, M2 6.3); bag/belt: `Items.wil`; state doll/jewels: `StateItem.wil`; worn look on the map: `Hum.wil` (dress) / `Weapon.wil` via Feature (M1 2). Libraries NOT yet converted by M0 (`m0-ui-check.md` lists 10): need `items`, `stateitem`, `dnitems` (Shanda files `items.wzl 3.4 MB`, `stateitem.wzl 11 MB`, `dnitems.wzl 1.1 MB`, `shanda-rar-file-list.txt:176,310,736`) and `weapon` (already converted).

---

## 8. Item data (GeeM2 `StdItems`, `/tmp/geem2.sql:78-145`, 686 rows)
Columns: `Idx, Name, Stdmode, Shape, Weight, Anicount, Source, Reserved, Looks, DuraMax, Ac, Ac2, Mac, Mac2, Dc, Dc2, Mc, Mc2, Sc, Sc2, Need, NeedLevel, Price, Stock, Color, OverLap, HP, MP, Light, Horse, Element, Expand1-5, InsuranceCurrency, InsuranceGold, Element1-24`. The Delphi loader reads only `IDX, NAME, STDMode, SHAPE, WEIGHT, ANICOUNT, SOURCE, RESERVED, Looks, DURAMAX, AC, AC2, MAC, MAC2, DC, DC2, MC, MC2, SC, SC2, NEED, NEEDLEVEL, PRICE, stock` (`LocalDB.pas:271-300`); everything else (Color, OverLap, HP, MP, Light, Horse...) is ignored. `DuraMax` is truncated with `Word()` (`:283`). `ItemsACPowerRate` / `ItemsPowerRate` (GeeM2 both 10 => x1, `setup.u8:946-947`) scale AC/MAC and DC/MC/SC columns (`Round(v * rate/10)`).
`ItemType` is derived: StdMode 5,6 weapon; 10,11 armor; 15,19-24,26,51-54,62-64 accessory; else etc. (`LocalDB.pas:305-311`).

Column meaning (client hints `FState.pas:4106-4600`, server code above):
| col | weapon (5,6) | armor (10,11) | necklace/ring/bracelet/helmet | potion (0) |
|---|---|---|---|---|
| `Shape` | weapon sprite id (feature `Shape*2+gender`) | dress sprite id (`Shape*2+gender`) | helmet: look (INFERRED) | 0 heal over time, 1 instant, 2 unlock curse |
| `Weight` | hand weight | wear weight | wear weight | bag weight |
| `AniCount` | special effect id (111-183) | dress effect | special effect | potion: used as sound? (102-111, not read) |
| `Source` | `>0` strength, `-1..-50` holy+, `-51..-100` holy- | `Lo=luck, Hi=curse` bytes | - | - |
| `Ac, Ac2` | luck, accuracy | AC lo, hi | see 3.1 per mode (20,24: Ac2 accuracy; 21: Ac,Ac2 recover; 23: Ac2 antipoison; 19: Ac2 antimagic) | HP amount (Ac) |
| `Mac, Mac2` | curse, attack speed (`>10` = +speed) | MAC lo, hi | 20,24: Mac2 agility; 19: luck | MP amount (Mac) |
| `Dc/Dc2, Mc/Mc2, Sc/Sc2` | min, max attack | min, max (bonus) | min, max (bonus) | - |
| `Need, NeedLevel` | requirement (2.3) | same | same | not checked on eat |
| `Looks` | icon index in Items/StateItem/DnItems | same | same | icon in Items |
| `DuraMax` | x1000 display units | same | same | 1 |
| `Price` | NPC shop price | | | |
StdMode values present in GeeM2 (count): 0 (22) potions; 1 (2) food; 2 (10) misc (包子, 传送石); 3 (35) scrolls and oils; 4 (117) skill books; 5 (54) / 6 (12) weapons; 7 (9) stones (魔血石 etc.); 10 (23) male armor; 11 (23) female armor; 15 (22) helmets; 19 (5), 20 (62), 21 (2) necklaces; 22 (78), 23 (2) rings; 24 (5), 26 (62) bracelets/gloves; 25 (11) amulets and powders (`灰色药粉`, slot ARMRINGL/BUJUK); 28/29/30 (30) righthand (candles, torches, medals); 31 (26) bundles (药包); 40 (2) meat; 41-47 (about 50) monster drops and quest items; 50 letters; 55,57,59 gems; 62 (8) boots, 64 (7) belts (1.70 slots, cannot be worn here).

---

## Open questions / uncertain
1. **Helmet/ring/bracelet(26) stats**: `ApplyItemParameters` has no `case` for StdMode 15, 22, 26 and the old generic `else` is commented out (`ItmUnit.pas:582-662`) => in this tree those items give no `Ac/Mac/Ac2/Mac2` to the wearer (only `Dc/Mc/Sc`). That looks like a bug of this Delphi copy (original Mir2 adds AC for them). Decide: follow the real game (add AC/MAC for 15,22,26 as armor does) or this tree. I recommend the real game (INFERRED intent) and note it in the plan.
2. **`btValue` upgrades** never reach `m_AddAbil` here (only the wire item shows them). M3 skips random upgrades (they exist on monster drops later).
3. **Death bag scatter**: GeeM2 `DieScatterBag=1` drops the entire bag (incl. belt potions) on EVERY death, no chance roll. Very punishing for a LAN game; keep as a constant (`DIE_SCATTER_BAG`) and pick a default with the user. Equipment and gold never drop with the GeeM2 flags.
4. **Revival UX**: faithful = grey screen + Restart/Exit buttons only; there is no on-screen hint (the player learns it). Consider printing a system chat line "You died" (non-original).
5. **Potion hint text**: because `GetItemAddValue` zeroes AC/MAC for non-equipment, the client potion hint shows nothing about the heal. If the TS wire carries Std `Ac/Mac` for StdMode 0, the client hint (`FState.pas:4140-4180`) would print "恢复 N 生命值" (non-original but better). Not decided.
6. `SM_UPDATEITEM 203` is only needed if the dura of a bag item changes (lamp); skip in M3.
7. **Eat race**: the server finds the item by MakeIndex only and has no cooldown. The client allows one eat in flight (`g_EatingItem`, 5 s timeout, `ClMain.pas:2507-2535`), so double eating is unlikely from the real client; a TS client should keep the same guard. On `SM_EAT_FAIL` the client re-adds the item locally (`ClMain.pas:5104-5107`), so the server must send FAIL only when the item still exists.
8. **Class on `Need 10..13`** and many rare `Need` codes (guild, castle, member, rebirth) are not needed for GeeM2 map-0 equipment; implement 0-3 only.
9. **`HealthFillTime` / `SpellFillTime` units** (20 ms units) are read from the code; the real feel (9 s per +MaxHP/75+1 tick at GeeM2 450) should be play-tested; the Delphi default `SpellFillTime` was not read (GeeM2 800).
10. **Exact bottom-bar HP/MP text and hover numbers** (DrawScrn) and the carried-item cursor drawing (`DrawScrn`/`PlayScn`) were not read; `g_MovingItem` drawing and "HP 123/456" labels on the orbs (if any) need a quick look when the client UI is written.
11. **Floor items on shutdown/restart** and server-shutdown save are INFERRED (not read).
12. **Hair index on the doll** (`440 + hair div 2` vs the feature's `hair*2+gender`) and whether `Prguse[440..]` frames exist in the converted `prguse` (1786 frames converted, so indices < 1786 are present; 440+ and 376/377/370/382/29/64 should be verified visually).
