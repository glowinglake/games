# M7 Delphi facts: login, character select, create character, message box

Scope: SWH800 mode (800x600). Read-only research. No repo code was changed.

Citation format: `File.pas:line`. Delphi root is `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/MirClient/`. The `.pas` files are GBK. Line numbers are the same in the UTF-8 view.
`FState.dfm` is a binary DFM. I decoded it with a throwaway script. I cite it as `FState.dfm (object NAME)` because there are no text line numbers.
Anything marked **INFERRED** was not read directly.

---

## 0. Ground rules that apply to every dialog

### 0.1 Mode and libraries
- `SWH = SWH800`, `SCREENWIDTH = 800`, `SCREENHEIGHT = 600`. (`Share.pas:16-18`, `Share.pas:24-25`)
- `CUSTOMLIBFILE = 0`. So the login background is `g_WChrSelImages.Images[22]`, not a Main frame. (`Share.pas:21`, `IntroScn.pas:883-887`)
- `g_WMainImages` = `Data\Prguse.wil` = our lib `prguse`. (`Share.pas:47`, `MShare.pas:590`)
- `g_WMain2Images` = `Prguse2.wil` = our lib `prguse2`. (`Share.pas:48`, `MShare.pas:596`)
- `g_WChrSelImages` = `Data\ChrSel.wil` = our lib `chrsel`. (`Share.pas:53`, `MShare.pas:610`)
- All frame numbers below are `prguse` unless the text says `chrsel`.

### 0.2 Draw order each frame
1. `DScreen.DrawScreen` runs the current scene's `PlayScene`. It draws backgrounds, figures and scene text. (`ClMain.pas:1629`, `DrawScrn.pas:280`)
2. `g_DWinMan.DirectPaint` draws the dialogs (panels, then pressed buttons). (`ClMain.pas:1630`, `DWinCtl.pas:1109-1123`)
3. A modal window (the message box) is drawn last. (`DWinCtl.pas:1118-1122`)

So panels and pressed buttons are always above the figures and scene text.

### 0.3 Images, offsets, transparency
- `Images[i]` returns only a surface. The `px/py` offsets come from a separate call (`GetImage`) that UI code does not use. (`WIL.pas:77`, `WIL.pas:485-488`) So UI frames are drawn at the given x,y. Atlas `offX/offY` must be ignored for these dialogs.
- Colour index 0 (black) is transparent. (`WIL.pas:275`) This matches our converter rule `(r|g|b)==0 -> alpha 0`. (`packages/assets/src/wzl.ts`)
- `Draw(x, y, rect, d, TRUE)` means "draw with transparency". `FALSE` means opaque (used for the two full-screen backgrounds). (`IntroScn.pas:889`, `IntroScn.pas:1479`)

### 0.4 Where a control is on screen
- A control's `Left/Top` is relative to its `DParent`. The screen position is the sum along the parent chain. (`DWinCtl.pas:326-350`)
- Panels `DLogIn`, `DNewAccount`, `DChgPw`, `DMsgDlg` have parent `DBackground` at (0,0). `DSelectChr` is at (0,0). `DCreateChr` has parent `DSelectChr`. (`FState.dfm (objects DBackground, DLogIn, DNewAccount, DChgPw, DMsgDlg, DSelectChr, DCreateChr)`, `FState.pas:922-925`)
- `SetImgIndex(lib, i)` sets `Width/Height` from the frame, and stores `WLib` and `FaceIndex`. (`DWinCtl.pas:608-622`) So every button hit-rect is its own frame size.
- A control with no `OnDirectPaint` draws its `FaceIndex` frame at `SurfaceX(Left), SurfaceY(Top)`. Then it draws its visible children. (`DWinCtl.pas:624-640`) This is how every panel is drawn.

### 0.5 Key rule for all buttons on login and select screens
The **normal** look of the buttons is **baked into the panel or background image**. I checked this by exporting frames 60, 63, 65, 73 and viewing them. The button frames set by `SetImgIndex` are the **pressed** images. They are drawn only while `Downed` is true. See section 5.

The message box is the exception. Its panel (frame 360) is empty. Its buttons draw a normal frame and a pressed frame (`FaceIndex` and `FaceIndex+1`).

---

## 1. Login dialog (`DLogIn`)

### 1.1 Background and panel
| Item | Library / frame | Size | Screen position | Source |
|---|---|---|---|---|
| Background | `chrsel` 22 | 800x600 | (0,0), opaque | `IntroScn.pas:886-890` |
| Panel `DLogIn` | `prguse` 60 | 296x254 | (252,173) | `FState.pas:771-776` |

The panel position is `((800-w) div 2, (600-h) div 2)`. (`FState.pas:774-775`)
The panel is shown in `OpenScene`. `EnableFocus=False`, `ClickCount=csNone`, not draggable. (`IntroScn.pas:568`, `FState.dfm (object DLogIn)`)

### 1.2 Buttons
Left/Top is relative to the panel. The `+1` in the Delphi code is part of the numbers below. The Delphi comment says the pressed art is drawn one pixel right and down so the button "moves". (`FState.pas:783-785`)

| Control | Pressed frame | Size | Rel Left,Top | Screen Left,Top | Click action | Source |
|---|---|---|---|---|---|---|
| `DLoginNew` | `prguse` 61 | 100x32 | (25,207) | (277,380) | `LoginScene.NewClick` | `FState.pas:786-789`, `FState.pas:2474-2477` |
| `DLoginOk` | `prguse` 62 | 76x33 | (169,163) | (421,336) | `LoginScene.OkClick` | `FState.pas:790-792`, `FState.pas:2479-2482` |
| `DLoginChgPw` | `prguse` 53 | 128x33 | (130,207) | (382,380) | `LoginScene.ChgPwClick` | `FState.pas:793-795`, `FState.pas:2489-2492` |
| `DLoginClose` | `prguse` 64 | 16x23 | (252,28) | (504,201) | `FrmMain.Close` | `FState.pas:796-798`, `FState.pas:2484-2487` |

- Close button has no `+1` because the art already has an inset. (`FState.pas:797`)
- All four use `OnDirectPaint = DLoginNewDirectPaint`. It draws `WLib.Images[FaceIndex]` at `SurfaceX(Left), SurfaceY(Top)` only when `Downed`. (`FState.pas:2460-2472`)
- Click sounds: `DLoginNew/Ok/ChgPw` are `csStone`, `DLoginClose` is `csNorm`. (`FState.dfm`, `FState.pas:2494-2500`)
- In a browser, `DLoginClose` has nothing to close. Suggest: hide it or make it a no-op. (**INFERRED** design choice)

### 1.3 Edit boxes (account and password)
These are real `TEdit`s on the form. Positions are **screen** coordinates, not panel-relative. (`IntroScn.pas:544-565`)

| Field | Screen Left,Top | Width x Height | Panel-relative | Max length | Source |
|---|---|---|---|---|---|
| ID | (350,258) | 112x16 | (98,85) | 14 | `IntroScn.pas:552-558`, `IntroScn.pas:269` |
| Password | (350,290) | 112x16 | (98,117) | 10 | `IntroScn.pas:559-565`, `IntroScn.pas:282` |

How the numbers come from the code: `cx = 800 div 2 = 400`, `cy = 600 div 2 = 300`. ID Left = `cx-50`, Top = `cy-42`. Password Top = `cy-10`. (`IntroScn.pas:544-561`)

Style (`IntroScn.pas:263-289`):
- Background colour `clBlack`, text colour `clWhite`. No border (`bsNone`).
- `Font.Size := 10`.
- Password uses `PasswordChar := '*'`.
- Edits are created with `Visible := FALSE`. They become visible and the ID gets focus in the first `PlayScene` call. (`IntroScn.pas:876-881`)
- The exported frame 60 has two black slots at roughly rel (98,83) to (236,101) and (98,115) to (236,133). The edit rects sit inside them.
- Font name: not set on the edit. It follows the form font, which is set to `g_sCurFontName = '宋体'`. (`MShare.pas:228`, `ClMain.pas:1413`) **INFERRED** that the edit inherits it.

### 1.4 Enter and Tab behaviour
ID box (`IntroScn.pas:583-592`):
- Enter: `Key := #0`. Store `LowerCase(text)` in `m_sLoginId`. If it is not empty, focus the password box. If empty, nothing happens.

Password box (`IntroScn.pas:594-611`):
- Key `~` and `'` are replaced by `_`. (line 596)
- Enter: read ID (lower case) and password. If both are not empty: `FrmMain.SendLogin`, clear both boxes, hide both boxes. (lines 601-607)
- If one is empty: if ID is visible and empty, focus ID. (line 609)
- `DLoginOk` click calls the same code with a fake Enter key. (`IntroScn.pas:1035-1041`)

After a wrong password, `PassWdFail` shows both boxes again and focuses ID. (`IntroScn.pas:613-619`)

Tab: no Delphi code handles Tab on these boxes. The default VCL tab order of the visible `TEdit`s applies. **INFERRED**. For the web port, Tab from ID to password is the natural choice.

Login door transition (after a good login): `OpenLoginDoor` hides the dialog. It then plays `chrsel` frames `23 + m_nCurFrame` (10 frames, 300 ms each) at `((800-w) div 2 + 1, (600-h) div 2 - 23)`. For 496x361 frames that is (153,96). Then a fade, then the select scene. (`IntroScn.pas:863-869`, `IntroScn.pas:891-922`)

### 1.4a Text that Delphi draws on the login panel
None. The labels "user name" and "password" are part of frame 60. (checked by viewing the frame)

### 1.5 New account dialog (`DNewAccount`)
| Item | Frame | Size | Screen | Source |
|---|---|---|---|---|
| Panel | `prguse` 63 | 640x473 | (80,63) | `FState.pas:886-891` |
| `DNewAccountOk` | 62 (pressed) | 76x33 | rel (158,416), screen (238,479) | `FState.pas:893-895` |
| `DNewAccountCancel` | 52 (pressed) | 96x33 | rel (446,419), screen (526,482) | `FState.pas:896-898` |
| `DNewAccountClose` | 64 (pressed) | 16x23 | rel (587,33), screen (667,96) | `FState.pas:899-901` |

- Pressed frames are drawn by `DccCloseDirectPaint` (only when `Downed`). (`FState.dfm (objects DNewAccountOk/Cancel/Close)`, `FState.pas:2836-2845`)
- The panel itself is drawn by `DNewAccountDirectPaint`. It uses `DMenuDlg.WLib.Images[FaceIndex]`, and `DMenuDlg` uses `g_WMainImages`. (`FState.pas:2767-2778`, `FState.pas:1407`)
- Help text: colour `clSilver`, left x = 476 (`800 div 2 - 320 + 386 + 10`), first line y = 187 (`600 div 2 - 237 + 119 + 5`), line pitch 14 px. (`FState.pas:2779-2786`) The text list is filled when an edit gets focus (`EdNewOnEnter`). (`IntroScn.pas:776-852`) The black help box in frame 63 is at about rel (385..590, 117..403).

New-account edit boxes (origin `nx = 800 div 2 - 320 = 80`, `ny = 600 div 2 - 237 = 63`, so the panel origin). (`IntroScn.pas:294-295`)

| Field | Screen Left,Top | Size | Max len | Source |
|---|---|---|---|---|
| Account `m_EdNewId` | (241,180) | 116x16 | 10 | `IntroScn.pas:297-307` |
| Password `m_EdNewPasswd` | (241,201) | 116x16 | 10 | `IntroScn.pas:309-319` |
| Confirm `m_EdConfirm` | (242,222) | 116x16 | 10 | `IntroScn.pas:320-330` |
| Your name | (241,251) | 116x16 | 20 | `IntroScn.pas:331-341` |
| ID number (SSNo) | (241,270) | 116x16 | 18 | `IntroScn.pas:342-352` |
| Birthday | (241,290) | 116x16 | 10 | `IntroScn.pas:353-363` |
| Quiz 1 / Answer 1 / Quiz 2 / Answer 2 | (241,320) / (241,340) / (241,360) / (241,380) | 162x16 | 20/12/20/12 | `IntroScn.pas:364-407` |
| Phone / Mobile / E-Mail | (241,411) / (241,431) / (241,450) | 116/116/162 x16 | 14/13/40 | `IntroScn.pas:408-454` |

All have black background, white text, no border. Tags: 11. (`IntroScn.pas:304`)

**What a minimal new-account path needs (we only need account + password):**
- Use frame 63 as the panel. Use the first three edit boxes (account, password, confirm) at the rects above.
- Keep `DNewAccountOk` (frame 62), `DNewAccountCancel` (frame 52), `DNewAccountClose` (frame 64) at the positions above. Their normal art is already in the panel.
- Rules to copy: account length >= 3 (`IntroScn.pas:626`); password length >= 4 (`IntroScn.pas:703`); confirm must equal password (`IntroScn.pas:711`); space, `~`, `'` blocked in password boxes (`IntroScn.pas:694-695`); account is sent lower case (`IntroScn.pas:1111`).
- Enter flow: account -> password -> confirm. (`IntroScn.pas:743-745`)
- After submit Delphi calls `NewAccountClose`, which returns to the login panel. (`IntroScn.pas:1141`, `IntroScn.pas:1145-1149`)
- Delphi English mode fills the ID number with a fixed string instead of asking. (`IntroScn.pas:1115-1118`) Our server ignores all other fields. So reusing that idea (hide or leave empty) is fine. **INFERRED**
- The panel art has labelled black boxes for all other fields. Leaving them empty will look unfinished. Option: leave them empty, or paint a dark cover. Decision for the M7 owner.
- Our current `CM_ADDNEWUSER` only needs account and password. (`packages/client/src/scenes/loginScene.ts`)
- Delphi's `CheckUserEntrys` requires all fields. We must not copy that check. (`IntroScn.pas:1048-1101`)

### 1.6 Change password dialog (`DChgPw`), for completeness
- Panel `prguse` 50, 420x299, at (190,150). (`FState.pas:906-911`)
- `DChgpwOk` pressed frame 81 (76x32) rel (181,253). `DChgpwCancel` frame 52 (96x33) rel (276,252). (`FState.pas:912-916`)
- Edits (screen): ID (429,268), current (429,300), new (429,327), repeat (429,358), each 137x16. (`IntroScn.pas:458-526`)
- We probably do not need it in M7.

---

## 2. Character select scene (`TSelectChrScene`, `DSelectChr`)

### 2.1 Background
- `prguse` 65, 800x600, drawn at `((800-w) div 2, (600-h) div 2) = (0,0)`, opaque. (`IntroScn.pas:1470-1481`)
- The image already contains the stone frames, the two "No 1" and "No 2" boxes, and the labels for name/level/job, and the button labels. (checked by viewing the frame)

### 2.2 Buttons
`DSelectChr` is at (0,0) with size 800x600. (`FState.pas:922-925`) Screen position = (`Left`, `Top`) below. Frames are the pressed art, drawn only while `Downed`, at `(Left, Top)`. (`FState.pas:2807-2819`)

| Control | Pressed frame | Size | Screen Left,Top | Click action | Source |
|---|---|---|---|---|---|
| `DscSelect1` | `prguse` 66 | 76x33 | (133,453) | select slot 0 | `FState.pas:926`, `FState.pas:934-936` |
| `DscSelect2` | `prguse` 67 | 76x33 | (685,454) | select slot 1 | `FState.pas:927`, `FState.pas:938-939` |
| `DscStart` | `prguse` 68 | 44x21 | (385,456) | start game | `FState.pas:928`, `FState.pas:941-942` |
| `DscNewChr` | `prguse` 69 | 120x21 | (348,486) | new character | `FState.pas:929`, `FState.pas:944-945` |
| `DscEraseChr` | `prguse` 70 | 120x21 | (347,506) | erase character | `FState.pas:930`, `FState.pas:947-948` |
| `DscExit` | `prguse` 72 | 56x20 | (379,547) | exit (`FrmMain.Close`) | `FState.pas:932`, `FState.pas:953-954`, `IntroScn.pas:1328-1331` |
| `DscCredits` | none (`SetImgIndex` is commented out) | n/a | hot area (84,200), 106x17 from the DFM | does nothing | `FState.pas:931`, `FState.pas:950-951`, `FState.dfm (object DscCredits)`, `IntroScn.pas:1324-1326` |

Notes:
- Click handler for all of them is `DscSelect1Click`. (`FState.pas:2821-2830`)
- Sounds: `DscSelect1/2` `csStone`; the other five `csNorm`. (`FState.dfm`)
- `DscCredits` art (frame 71, 92x20) exists, but Delphi never assigns it. The credits label is only baked in the background. We can skip this button.

Button actions in detail:
- Select 1/2: only if that slot is `Valid` and not already `Selected`. Calls `FrmMain.SelectChr(name)`, sets `Selected`, starts unfreeze (`Unfreezing`, `AniIndex=0`, `DarkLevel=0`, `EffIndex=0`), plays `s_meltstone`. The other slot gets `Selected := FALSE`. (`IntroScn.pas:1230-1262`)
- Start: needs a valid selected slot. Starts fade and sends `SendSelChr(name)`. If no character: message box "create a new character first". (`IntroScn.pas:1265-1280`)
- New character: finds the first not-`Valid` slot. If both slots are valid, message box "only two characters per account". (`IntroScn.pas:1283-1297`)
- Erase: needs a valid, selected, not frozen slot with a name. Shows a Yes/No/Cancel box (section 4). Only `mrYes` sends `SendDelChr`. (`IntroScn.pas:1300-1322`)

### 2.3 Initial state from the server list
- `ClientGetReceiveChrs` clears both slots, adds up to two characters (`name/job/hair/level/sex`), and marks the slot whose name starts with `*` as selected. If no star: slot 0 is selected and not frozen, slot 1 frozen. (`ClMain.pas:5682-5716`, `IntroScn.pas:1333-1357`)
- `ClearChrs`: slot 0 `Selected=TRUE`, `FreezeState=FALSE`; slot 1 `FreezeState=TRUE`. (`IntroScn.pas:1333-1342`)

### 2.4 Figures: where and which frames (`chrsel` library)
Constants: `SELECTEDFRAME = 16`, `FREEZEFRAME = 13`, `EFFECTFRAME = 14`. (`IntroScn.pas:13-15`)
Let `job` = 0 warrior, 1 wizard, 2 taoist. `sex` = 0 male, 1 female. (`IntroScn.pas:1487-1527`, `FState.pas:2877-2882`)

Frame numbers, all in `chrsel`:
| State | Formula | Frames | Source |
|---|---|---|---|
| Selected, standing (loop) | `40 + job*40 + sex*120 + aniIndex` | 16 frames, aniIndex 0..15, 300 ms per frame | `IntroScn.pas:1584-1585`, `IntroScn.pas:1605-1611` |
| Frozen (stone) still | `60 + job*40 + sex*120` | 1 frame | `IntroScn.pas:1599-1603` |
| Unfreeze (when you select) | `60 + job*40 + sex*120 + aniIndex` | 13 frames, aniIndex 0..12, 50 ms per frame | `IntroScn.pas:1536-1560` |
| Freeze (when you deselect) | `60 + job*40 + sex*120 + (12 - aniIndex)` | 13 frames, reverse order, 50 ms per frame | `IntroScn.pas:1562-1581` |
| Select light effect | `4 + effIndex` | `effIndex` +1 every 50 ms, drawn with `DrawBlend(..., 1)` | `IntroScn.pas:1539-1541`, `IntroScn.pas:1548-1551` |

Frame sizes: stand and frozen frames are 300x360 where present. The light effect is not present (see section 6).

Draw position (screen, 800x600, so the `(SCREENWIDTH-800) div 2` terms are 0). `bx,by` = position for frozen, unfreeze, freeze frames. `fx,fy` = position for the standing loop. (`IntroScn.pas:1485-1535`)

| Class | Sex | bx,by | fx,fy |
|---|---|---|---|
| Warrior (0) | male | (71,52) | (71,52) |
| Warrior (0) | female | (65,55) | (65,55) |
| Wizard (1) | male | (77,46) | (77,46) |
| Wizard (1) | female | (171,97) | (141,83) |
| Taoist (2) | male | (85,63) | (85,63) |
| Taoist (2) | female | (164,103) | (141,83) |

These are for slot 0. For slot 1 add (+340, +2) to bx,by and fx,fy. (`IntroScn.pas:1528-1535`)
Light-effect position `ex,ey`: slot 0 = (90,58); slot 1 = (430,60). (`IntroScn.pas:1485-1486`, `IntroScn.pas:1529-1530`)

Other draw rules:
- Figures are drawn with transparency.
- While a slot is selected and `DarkLevel > 0`, the stand frame is drawn darkened with `MakeDark(dd, 30 - DarkLevel)`. `DarkLevel` drops by 1 every 25 ms. (`IntroScn.pas:1587-1596`, `IntroScn.pas:1612-1616`) This is a short fade-in. Exact `MakeDark` maths was not read. **INFERRED** that it is a brightness ramp (`cliUtil.pas:738-760`).
- When a slot is not selected and not frozen, it starts the freeze animation. (`IntroScn.pas:1562-1567`)
- Hair is not drawn separately. The figures include hair.
- The "selected slot highlight" is not a separate graphic. The selected slot shows the living animated figure plus the effect light. The other slot shows the frozen stone figure. The "Select" button of a slot only shows pressed art while pressed.

### 2.5 Text on the select scene
All text is drawn by `BoldTextOut`. It draws the string in black at (x-1,y), (x+1,y), (x,y-1), (x,y+1), then white at (x,y). (`ClFunc.pas:606-617`) Colours: white `clWhite`, outline `clBlack`. (`IntroScn.pas:1624-1626`)
Font: the surface canvas font was assigned from the form font (`Font.Height = -12`, i.e. 12 px) and the name set to `g_sCurFontName = '宋体'` (SimSun). (`ClMain.pas:1411-1415`, `ClMain.dfm (object frmMain Font.Height)`, `MShare.pas:228`) Weight: normal. **INFERRED** that nothing resets the size between frames.

| Text | Slot 0 (x,y) | Slot 1 (x,y) | Source |
|---|---|---|---|
| Name | (117,493) | (671,495) | `IntroScn.pas:1624`, `IntroScn.pas:1634` |
| Level (number) | (117,522) | (671,524) | `IntroScn.pas:1625`, `IntroScn.pas:1635` |
| Job name | (117,552) | (671,554) | `IntroScn.pas:1626`, `IntroScn.pas:1636` |
| Server name | centred on x=400, y=7 | same | `IntroScn.pas:1641-1647` |

- Text is drawn only if the slot is `Valid` and `Name <> ''`. (`IntroScn.pas:1484`, `IntroScn.pas:1621`, `IntroScn.pas:1631`)
- Job names: 0 = 战士, 1 = 魔法师, 2 = 道士. (`MShare.pas:138-140`, `MShare.pas:871-882`)
- The server name is drawn inside the same `Valid` loop, so it shows when at least one slot is valid. (`IntroScn.pas:1641-1647`)
- The y values are the top of the text. Baked label boxes in frame 65 are at about x 110..210, y 490..510 (name), 520..538 (level), 548..570 (job), for slot 0.

---

## 3. Create character dialog (`DCreateChr`)

### 3.1 Panel
- `prguse` 73, 300x417. (`FState.pas:958-963`)
- Position set by `MakeNewChar`: slot 0 -> (420,15); slot 1 -> (70,15). (`IntroScn.pas:1366-1373`) So the panel sits on the opposite side from the figure being made.
- The dialog sets `Visible := TRUE`, marks the slot `Valid`, `FreezeState := FALSE`, selects it, and clears `UserChr` (so job 0, sex 0, name empty). (`IntroScn.pas:1360-1383`)
- The panel art has job icons (warrior, wizard, taoist, and a `?` slot), two sex icons, a name field and an OK button baked in. Hair arrow buttons are **not** visible in the art. (checked by viewing frame 73)

### 3.2 Buttons
Left/Top are relative to the panel. (`FState.pas:976-996`)

| Control | Pressed frame | "Selected" frame | Size | Rel L,T | Screen L,T slot 0 / slot 1 | Click | Source |
|---|---|---|---|---|---|---|---|
| `DccWarrior` | 74 | 55 | 44x36 | (48,157) | (468,172) / (118,172) | job 0 | `FState.pas:964`, `FState.pas:977-978` |
| `DccWizzard` | 75 | 56 | 44x36 | (93,157) | (513,172) / (163,172) | job 1 | `FState.pas:965`, `FState.pas:979-980` |
| `DccMonk` | 76 | 57 | 44x36 | (138,157) | (558,172) / (208,172) | job 2 | `FState.pas:966`, `FState.pas:981-982` |
| `DccMale` | 77 | 58 | 44x35 | (93,231) | (513,246) / (163,246) | sex 0 | `FState.pas:969`, `FState.pas:985-986` |
| `DccFemale` | 78 | 59 | 44x35 | (138,231) | (558,246) / (208,246) | sex 1 | `FState.pas:970`, `FState.pas:987-988` |
| `DccLeftHair` | 79 | none | 36x27 | (76,308) | (496,323) / (146,323) | no-op | `FState.pas:972`, `FState.pas:990-991`, `IntroScn.pas:1450-1452` |
| `DccRightHair` | 80 | none | 36x27 | (170,308) | (590,323) / (240,323) | no-op | `FState.pas:973`, `FState.pas:992-993`, `IntroScn.pas:1454-1456` |
| `DccOk` | 62 | none | 76x33 | (101,359) | (521,374) / (171,374) | create | `FState.pas:975`, `FState.pas:996-997` |
| `DccClose` | 64 | none | 16x23 | (247,30) | (667,45) / (317,45) | cancel | `FState.pas:976`, `FState.pas:998-999` |
| `DccReserved` | none | none | DFM only | DFM (459,20), 28x25 | not set at runtime | job 3 (ignored) | `FState.pas:967`, `FState.dfm (object DccReserved)`, `IntroScn.pas:1436` |

Paint rule (`DccCloseDirectPaint`, `FState.pas:2836-2872`):
- If `Downed`: draw `FaceIndex` frame (the pressed frame).
- Else, for job and sex buttons only: if that value is the current choice, draw the "selected" frame 55..59 from the same library. Otherwise draw nothing.
- Frames 55-59 are drawn at the same position and size as the pressed frames (44x36 or 44x35).
- `DccReserved` gets no art at runtime (`FState.pas:967` is commented out). The `?` icon is only baked in the panel. Job index 3 is rejected by `SelChrNewJob` (`job in [0..2]`).

Click effects:
- Job or sex button: set the value on `ChrArr[NewIndex].UserChr`. Then `SelectChr(NewIndex)`, which sets `Selected`, `DarkLevel = 30`, restarts timers. This restarts the fade-in of the preview. Only if the value changed. (`IntroScn.pas:1434-1448`, `IntroScn.pas:1391-1399`)
- Hair arrows do nothing. On OK, hair is a random value `1 + Random(5)`. (`IntroScn.pas:1427`)
- OK: name is `Trim(EdChrName.Text)`. If not empty: sends `SendNewChr(LoginId, name, hair, job, sex)`, closes the dialog. (`IntroScn.pas:1413-1431`) Empty name: nothing happens.
- Close: slot becomes not valid, dialog and edit hidden. If it was slot 1, slot 0 becomes selected and unfrozen again. (`IntroScn.pas:1401-1411`)

### 3.3 Name edit box
- Screen rect: Left = `DCreateChr.Left + 71`, Top = `DCreateChr.Top + 107`, size 137x16. (`IntroScn.pas:1377-1378`, `IntroScn.pas:1185-1186`)
  - slot 0: (491,122); slot 1: (141,122).
- Black background, white text, no border, `MaxLength = 14`, `ImeMode = LocalLanguage`. (`IntroScn.pas:1182-1194`)
- No Enter handling. `EdChrnameKeyPress` is empty. (`IntroScn.pas:1385-1388`) So OK must be clicked. Enter doing "OK" would be our own addition.
- Panel frame 73 shows the name slot at about rel (68..208, 105..123).

### 3.4 Preview figure
- It is the normal select-scene figure of the new slot. Same code as section 2.4. There is no separate preview drawing.
- State right after `MakeNewChar`: `Valid`, `Selected`, `FreezeState = FALSE`, `DarkLevel = 30`, job 0, sex 0. So it shows the standing loop `chrsel 40 + job*40 + sex*120 + aniIndex` at `fx,fy` for that slot, with the fade-in. (`IntroScn.pas:1374-1382`, `IntroScn.pas:1584-1598`)
- Picking another job or sex swaps frames at once and restarts the fade. (`IntroScn.pas:1438`, `IntroScn.pas:1446`)
- Name text is only drawn once `Name <> ''`, so nothing is printed during creation. (`IntroScn.pas:1621`, `IntroScn.pas:1631`)
- Note: slot 0 is also the slot that holds the dialog on the right at x=420. Slot 0's figure is on the left (bx 65..171). No overlap.

---

## 4. Message box and delete confirmation (`DMsgDlg`)

### 4.1 API
`FrmDlg.DMessageDlg(text, buttons) -> TModalResult`. It blocks in a loop until the dialog hides. (`FState.pas:2022-2234`, loop at `FState.pas:2197-2219`)
Select-scene uses:
- Start without character: `[mbOk]`. (`IntroScn.pas:1279`)
- Two characters limit: `[mbOk]`. (`IntroScn.pas:1294`)
- Erase: `[mbYes, mbNo, mbCancel]`. Text: `"<name>" ...cannot be restored.\ ...same name unusable for a while.\ Do you really want to delete?` (Chinese). Lines are split on `\`. (`IntroScn.pas:1312-1316`)

### 4.2 Panel and buttons (default `DialogSize = 1`)
`DialogSize` is 1 at start and is reset to 1 after each box. (`FState.pas:633`, `FState.pas:2228`) Our screens never change it.

| Item | Frame | Size | Rel L,T | Screen L,T | Source |
|---|---|---|---|---|---|
| Panel `DMsgDlg` | `prguse` 360 | 452x179 | n/a | (174,210) | `FState.pas:2107-2119`, `FState.pas:2141-2142` |
| Ok | normal 361, pressed 362 | 80x34 | (324,126) | (498,336) | `FState.pas:757`, `FState.pas:2175-2179` |
| Yes | normal 363, pressed 364 | 80x34 | see below | see below | `FState.pas:758`, `FState.pas:2167-2171` |
| Cancel | normal 365, pressed 366 | 80x34 | (324,126) | (498,336) | `FState.pas:759`, `FState.pas:2155-2160` |
| No | normal 367, pressed 368 | 80x34 | see below | see below | `FState.pas:760`, `FState.pas:2161-2166` |

Button layout rule (`FState.pas:2091-2092`, `FState.pas:2155-2180`): start at `lx = 324`, `ly = 126`. Place Cancel first, then No, then Yes, then Ok. After each placed button `lx := lx - 110`. If Ok is the only button, it takes `lx = 324`.
- `[Ok]`: Ok at rel (324,126).
- `[Yes, No, Cancel]`: Cancel (324,126), No (214,126), Yes (104,126). Screen: Cancel (498,336), No (388,336), Yes (278,336).
- Small (`DialogSize 0`, frame 381, 188x105) and tall (`DialogSize 2`, frame 380, 256x359) variants exist. We do not need them. (`FState.pas:2094-2132`)

Text (`DMsgDlgDirectPaint`, `FState.pas:2407-2443`):
- Origin rel (39,38) for size 1. (`FState.pas:2114-2115`)
- Split on `\`. One line per piece. Line pitch 14 px. `BoldTextOut` white with black outline. Empty pieces print nothing but still advance `ly` by 14, because the increment is outside the `if data <> ''` test. (`FState.pas:2438-2441`)

Panel frame 360 is an empty dark frame. The button frames 361.. contain the text on the buttons ("OK" etc.). (checked by viewing frames 360 and 361)

### 4.3 Button paint, click, keys
- Paint: `d := Downed ? Images[FaceIndex+1] : Images[FaceIndex]`, drawn at `SurfaceX(Left), SurfaceY(Top)`. (`FState.pas:2327-2332`) The `DSServer*` code in the same handler does not apply.
- Click on a button: set `DialogResult` (`mrOk/mrYes/mrCancel/mrNo`) and hide the dialog. (`FState.pas:2236-2243`)
- Enter: if only Ok is visible -> `mrOk`. If only Yes is visible -> `mrYes`. Otherwise nothing. (`FState.pas:2248-2257`)
- Esc: if Cancel is visible -> `mrCancel`. (`FState.pas:2258-2263`) With Ok only, Esc does nothing.
- The dialog is modal. `ShowModal` sets `ModalDWindow` and focuses the dialog. (`DWinCtl.pas:870-876`) While modal, all mouse and key input goes to it only. (`DWinCtl.pas:922-931`, `DWinCtl.pas:954-960`, `DWinCtl.pas:1009-1016`)
- While open, all visible HTML-like edit boxes are hidden (`HideAllControls`) and restored after. (`FState.pas:2182`, `FState.pas:2223`, `FState.pas:705-719`) For us: hide the login or name `<input>` while the box is up.
- The dialog is `Floating`, so the user can drag it. The position is clamped to the window. (`FState.pas:2136`, `DWinCtl.pas:821-840`) Dragging is optional for us.
- Click sound: `csStone`. (`FState.dfm (objects DMsgDlgOk...)`)

---

## 5. How a pressed button works (`DWinCtl.pas`)

### 5.1 State machine (`TDButton`)
- `MouseDown` on the button (hit test passes): `Downed := TRUE` and the button captures the mouse. (`DWinCtl.pas:666-676`)
- `MouseMove` while captured: `Downed := InRange(x,y)`. So the button un-presses when the mouse leaves it, and re-presses when it comes back. (`DWinCtl.pas:655-664`)
- `MouseUp`: release capture. If the mouse is still in range: play the click sound, then call `OnClick`. Always set `Downed := FALSE`. (`DWinCtl.pas:678-701`)
- No hover state. No hover frame.

### 5.2 What is drawn
- There is no `frame+1` rule in `TDButton` itself. Each `OnDirectPaint` chooses. (`DWinCtl.pas:624-632`)
- Login, select and create buttons: draw `FaceIndex` only while `Downed`. This frame is the pressed art. (`FState.pas:2460-2472`, `FState.pas:2807-2819`, `FState.pas:2836-2845`)
- Message box buttons: `FaceIndex` normally, `FaceIndex+1` while `Downed`. (`FState.pas:2327-2330`)
- Job and sex buttons also draw a "selected" frame when idle (section 3.2).
- The Delphi `+1` on Left/Top moves the pressed art one pixel right and down. (`FState.pas:783-785`) The numbers in this file already include it.

### 5.3 Hit test (`InRange`)
- The point must be inside `[Left, Left+Width) x [Top, Top+Height)`. Width and Height come from the frame in `FaceIndex`. (`DWinCtl.pas:405`, `DWinCtl.pas:608-622`)
- Then, if the control has a `WLib`, the pixel at (x-Left, y-Top) of that frame must be non-zero (not transparent). Else the click misses. (`DWinCtl.pas:410-415`)
- A control with no `WLib` (like `DscCredits`) uses only the rectangle.
- Panels are also `TDWindow`/`TDButton`. A panel gets mouse-down only when the click is on a non-transparent pixel of its frame. A panel with `EnableFocus=False` does not take focus. (`DWinCtl.pas:514-521`)

### 5.4 Event order and focus rules
- `TDWinManager` sends mouse events to top-level controls in list order, stopping at the first that returns true. (`DWinCtl.pas:1021-1028`)
- A control tests its children first, from last to first (top-most first). (`DWinCtl.pas:499-504`)
- A mouse capture overrides everything: events go to the capturing control. (`DWinCtl.pas:1017-1020`, `DWinCtl.pas:222-232`)
- A modal window overrides everything. (`DWinCtl.pas:1009-1016`)
- `MouseDown` sets keyboard focus to the control if `EnableFocus`. (`DWinCtl.pas:518`) All the login, select and create buttons and panels have `EnableFocus = False`. Only `DMsgDlg` has `EnableFocus = True`. (`FState.dfm`)
- Clicking `DBackground` releases focus. (`DWinCtl.pas:505-513`)
- Keys: handled by the focused control, found by walking down from the top. (`DWinCtl.pas:421-455`, `DWinCtl.pas:917-975`) For login and select screens, keys go to the real `TEdit` that has focus. `g_DWinMan.KeyDown/KeyPress` run first in the form handlers. (`ClMain.pas:2032`, `ClMain.pas:2288`)
- Click sounds: `csStone` -> `s_rock_button_click`, `csGlass` -> `s_glass_button_click`, `csNorm` -> `s_norm_button_click`. (`FState.pas:2494-2500`)

---

## 6. Do the frames exist in our converted atlases?

### 6.1 Where the files are
- `packages/client/public/assets/libs/<lib>/c<k>.idx` + `c<k>_p<n>.png` + `manifest.json` + `report.json`.
- A copy of the same is in `packages/client/dist/assets/libs/`.
- Index format: `"MIDX"`, u32 version=1, u32 frameCount, u16 pageCount, then 14 bytes per frame: `u16 page (0xFFFF = empty), u16 x, u16 y, u16 w, u16 h, i16 offX, i16 offY`. (`packages/shared/src/assets/atlasFormat.ts:1-7`, `:37-70`)
- Chunk size 1000. Frame `N` is in chunk `N div 1000`, entry `N mod 1000`. (`packages/assets/src/atlasWriter.ts:29,43-45`)
- I read the `.idx` files with a throwaway script in `/tmp/m7/idx.mjs`. Not in the repo.

### 6.2 `prguse` frames: all present
Every frame used by sections 1-4 exists. The `offX/offY` of every frame in this list is the same value (7,-44). Delphi ignores offsets here (section 0.3), so ignore them too.

| Frame | w x h | Use |
|---|---|---|
| 50 | 420x299 | change-password panel |
| 52 | 96x33 | cancel (pressed) |
| 53 | 128x33 | change-password button (pressed) |
| 55, 56, 57 | 44x36 each | job selected: warrior, wizard, taoist |
| 58, 59 | 44x35 each | sex selected: male, female |
| 60 | 296x254 | login panel |
| 61 | 100x32 | login "New" (pressed) |
| 62 | 76x33 | OK (pressed) |
| 63 | 640x473 | new-account panel |
| 64 | 16x23 | close X (pressed) |
| 65 | 800x600 | select-scene background |
| 66, 67 | 76x33 each | select 1 / select 2 (pressed) |
| 68 | 44x21 | start (pressed) |
| 69, 70 | 120x21 each | new / erase (pressed) |
| 71 | 92x20 | credits (unused by Delphi) |
| 72 | 56x20 | exit (pressed) |
| 73 | 300x417 | create-character panel |
| 74, 75, 76 | 44x36 each | job buttons (pressed) |
| 77, 78 | 44x35 each | sex buttons (pressed) |
| 79, 80 | 36x27 each | hair arrows (pressed) |
| 81 | 76x32 | change-password OK (pressed) |
| 360 | 452x179 | message box panel |
| 361-368 | 80x34 each | Ok, Ok-down, Yes, Yes-down, Cancel, Cancel-down, No, No-down |
| 380 | 256x359 | tall message panel (unused) |
| 381 | 188x105 | small message panel (unused) |

### 6.3 `chrsel`: MOST FRAMES ARE EMPTY (blocker for the select scene)

Fixed in M7 Task 2: `chrsel` now comes from `Legend of mirt`; 451 frames decode.
`chrsel/report.json` says `frameCount 618, decoded 34, empty 584, errors 0`. The empty frames come from zero offsets in the source `chrsel.wzx` (the source file is sparse), not from a decode error. (`packages/assets/src/wzl.ts:23-24`, `packages/assets/src/library.ts:42`, source file `packages/assets/source/shanda/Shanda Mir 2/Legend of mir/data/chrsel.wzx`, 2520 bytes.)

Non-empty frames in `chrsel` (all w x h shown, offsets are 7,-44):
| Frames | Size | Meaning |
|---|---|---|
| 22 | 800x600 | login background: OK |
| 24-32 | 496x361 | login door animation frames 1..9: OK. **Frame 23 (the first door frame) is EMPTY.** Delphi skips an empty frame, so there is one blank door frame at the start. |
| 40-55 | 300x360 | warrior male, standing loop (16 of 16) |
| 60 | 300x360 | warrior male, frozen still |
| 80-86 | 300x360 | wizard male, standing loop (7 of 16) |

Coverage per figure (script `/tmp/m7/combo.mjs`):
| Figure | Stand (16 frames) | Frozen still + unfreeze (13 frames) |
|---|---|---|
| Warrior male (40-55, 60-72) | 16/16 present | **1/13** (only frame 60) |
| Warrior female (160-175, 180-192) | **0/16 EMPTY** | **0/13 EMPTY** |
| Wizard male (80-95, 100-112) | **7/16** (80-86) | **0/13 EMPTY** |
| Wizard female (200-215, 220-232) | **0/16 EMPTY** | **0/13 EMPTY** |
| Taoist male (120-135, 140-152) | **0/16 EMPTY** | **0/13 EMPTY** |
| Taoist female (240-255, 260-272) | **0/16 EMPTY** | **0/13 EMPTY** |
| Select light effect (chrsel 4-17) | **0/14 EMPTY** | |

Result: with the converted data, only the male warrior figure can be drawn correctly (standing loop and frozen still, but no unfreeze or freeze animation). A male wizard has a 7-frame stand loop. All other class and sex combinations have no art. The light effect has no art either.

This is a data problem, not a code problem. The M7 plan needs a decision, for example:
- draw the frozen state with a dimmed copy of the stand frame, and skip animations that are missing;
- show a fallback (for example the `hum` library body) for missing figures;
- find the missing frames in another source library.
I did not look for the missing frames in other source files. See Gaps.

### 6.4 Our current select scene
`packages/client/src/scenes/selectScene.ts` and `loginScene.ts` already draw only `chrsel 22` and `prguse 65`. (`packages/client/src/scenes/loginScene.ts:17`)

---

## 7. Gaps and INFERRED items

Not found or not read:
- The exact `MakeDark` and `DrawBlendEx` maths (`cliUtil.pas:738`, `cliUtil.pas:902-960`). I did not read them in full. The effect blend `1` is assumed to be an additive-style blend. **INFERRED** from the name and because `chrsel` frames 4+ are lighting art.
- The Delphi form handlers that route key events to `TEdit` (VCL). Tab between the two login edits: no Delphi code, so VCL default tab order. **INFERRED**.
- Edit font name and size on the login and name edits. Only `Font.Size := 10` is set on the two login edits (`IntroScn.pas:268`, `IntroScn.pas:281`). The others use the form font (Courier New, Height -12 in `ClMain.dfm`, then name changed to 宋体 at `ClMain.pas:1413`). **INFERRED** that the edits inherit it through `ParentFont`.
- Surface text font size for `BoldTextOut` is 12 px SimSun, normal weight. **INFERRED** (`ClMain.pas:1411-1415`).
- Whether any frame exists for the missing `chrsel` figures in other libraries. I only checked `chrsel`, `prguse`, `prguse2`. Not searched: `hum`, `prguse3`, the remaining source `.wzl` files.
- Why the source `chrsel.wzx` is sparse (maybe the Shanda client keeps a different select-screen layout). I did not open the `.wzl` header directly. Stated cause (offset 0 in `.wzx`) is from `readWzx` / `decodeWzlFrame` logic and the 584 "empty" count.
- `DscCredits` hot area, `DccReserved` hot area: both are DFM-only rectangles. I did not test them at runtime.
- The DFM was decoded by a throwaway script. Design-time `Width/Height` in the DFM are not used at runtime for controls that call `SetImgIndex` (it overwrites them). For `DscCredits` and `DccReserved` the DFM values stay.
- Selected-slot highlight: I found no code for any extra highlight frame. If a highlight exists in the art it is baked into frame 65. **INFERRED**.
- Atlas `offX/offY` = (7,-44) for every `prguse` and `chrsel` frame I listed. It looks like a constant from the library header, not true per-frame data. Not investigated.
- Whether `DrawBlend` for the effect is drawn under or over the figure: the figure is drawn first, then the effect (`IntroScn.pas:1540-1541`), so the effect is over it.
- The new-account help text strings (Chinese) are in `IntroScn.pas:776-852`. Not copied here.
- The font and layout of the `m_EdYourName` and the other extra new-account edit boxes: positions come from the code, but I did not view each against the art. Only the first three (account, password, confirm) were checked against frame 63.
