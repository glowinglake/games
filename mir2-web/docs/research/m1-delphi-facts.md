# Mir2 M1 research (Delphi behaviour reference)

Scope: camera, actor drawing, movement, visibility, login flow, spawn, timings.
Source root: `/Users/yinyi/tmp/mir2-delphi-src/MIR2-origin-delphi/GameOfMir/`.
All paths below are relative to that root. Line numbers are from the original files
(CRLF stripped only, so lines match). Items marked INFERRED were not read directly.

Scratch helpers (outside the repo, safe to delete):
- `/tmp/m1r/shift.js`: port of `TActor.Shift` (Delphi banker's rounding). Prints the tables in section 2.3.
- `/tmp/m1r/worder.json`: `WORDER` as `[2][600]` numbers (weapon draw order, section 2.4).
- `/tmp/ms/{c,s,...}`: UTF-8 copies of the Delphi sources.

Common constants:
- `UNITX=48, UNITY=32, HALFX=24, HALFY=16, LOGICALMAPUNIT=40` (`MirClient/Grobal2.pas:43-49`).
- Directions (`MirClient/Grobal2.pas:17-24`): 0 UP, 1 UPRIGHT, 2 RIGHT, 3 DOWNRIGHT, 4 DOWN, 5 DOWNLEFT, 6 LEFT, 7 UPLEFT.
  Clockwise from north. y grows downward. dx/dy: 0(0,-1) 1(+1,-1) 2(+1,0) 3(+1,+1) 4(0,+1) 5(-1,+1) 6(-1,0) 7(-1,-1)
  (`M2Server/ObjBase.pas:2007-2037` WalkTo, `MirClient/ClFunc.pas:357-370` GetNextPosXY).
- Screen: `SWH = SWH800` (`MirClient/Share.pas:19`), `SCREENWIDTH=800, SCREENHEIGHT=600` (`Share.pas:24-25`).
  Map view surface = 800 x 445 (`PlayScn.pas:15-16`; `Share.pas:31-32` = SCREENHEIGHT-155). It is blitted at (0,0) (`SOFFX=SOFFY=0`, `PlayScn.pas:21-22,1474,1480`); the bottom 155 px belong to the UI panel.

---

## 1. Client camera math

### 1.1 Variables
- `Map.m_ClientRect` (`PlayScn.pas:1084-1090`, 800x600 branch): `Left=Rx-9, Top=Ry-9, Right=Rx+9, Bottom=Ry+8`.
  `Rx/Ry = g_MySelf.m_nRx/m_nRy`, the render cell (NOT `m_nCurrX`). See 2.3: Rx flips from the old cell to the new cell mid-step.
- `Map.UpdateMapPos(Rx,Ry)` (`MapUnit.pas:248-286`): `m_nBlockLeft = max(0,(Rx div 40 - 1)*40)`, same for `m_nBlockTop`.
  `m_MArr` holds a 120x120 window (3x3 blocks of 40) of the map; local index = world coordinate - `m_nBlockLeft/Top`
  (`MapUnit.pas:150-179`, `LoadMapArr` loads `(cx-1)*40 .. (cx+2)*40`). Because Block origins are multiples of 40, local parity = world parity.
- `AAX = 16` (`PlayScn.pas:20`).
- `defx = -UNITX*2 - g_MySelf.m_nShiftX + AAX + 14 = -66 - sx` (`PlayScn.pas:1130`).
- `defy = -UNITY*2 - g_MySelf.m_nShiftY = -64 - sy` (`PlayScn.pas:1131`).
  (`sx, sy` = `g_MySelf.m_nShiftX/Y`, the player's own walk shift.)

### 1.2 Tile pass (`DrawTileMap`, `PlayScn.pas:541-598`; called at 1115)
- It only redraws `m_MapSurface` when `m_ClientRect.Left/Top` changed (`PlayScn.pas:546-549`).
- `m_MapSurface` size = `(800+192+30) x (445+128)` (`PlayScn.pas:453`).
- Background (`wBkImg & 0x7FFF`, `Tiles` lib, index-1): only local `i` and `j` both even (`PlayScn.pas:561`). Image is 96x64 (2x2 cells).
  Surface position: `nX = AAX+14-UNITX + (i - (Left-BlockLeft-2))*48`, `nY = -UNITY*2 + (j - (Top-BlockTop-1))*32` (`PlayScn.pas:555-571`).
- Middle (`wMidImg`, `SmTiles` lib, index-1, transparent): `nY` starts at `-UNITY` (NOT `-UNITY*2`) (`PlayScn.pas:581-594`). Any i,j.
- Copy to the object surface (`PlayScn.pas:1118-1123`): source rect `(144+sx, 64+sy, 144+sx+800, 64+sy+445)` -> dest (0,0).

### 1.3 Resulting screen pixels (800x600, `Left=px-9`, `Top=py-9`, player at cell (px,py))
Let `X(x) = (x-px)*48 + 366 - sx` and `Y(y) = (y-py)*32 + 192 - sy`
(derivation: `(x-Left)*48 + defx` and `(y-Top-1)*32 + defy`, `PlayScn.pas:1141-1145, 1307, 1366`).
With player shift 0 (standing): `X(x) = (x-px)*48 + 366`, `Y(y) = (y-py)*32 + 192`.

| Thing | Screen top-left | Source |
|---|---|---|
| Background tile (even x and y, 96x64) | `(X(x), Y(y))` | derived from 1.2 |
| Middle tile (48x32) | `(X(x), Y(y) + 32)` (one cell LOWER than background) | derived from 1.2, see Open question 1 |
| Front object, 48x32 flat (pass 1) | `(X(x), Y(y))` | `PlayScn.pas:1137-1175` (`mmm = m + UNITY - h`, `m = Y(y)`) |
| Front object, other size (pass 2, row sorted) | `(X(x), Y(y) + 32 - h)`; bottom edge at `Y(y)+32` | `PlayScn.pas:1195-1233` |
| Front object, blend flag (`btAniFrame & 0x80`) | `DrawBlend` at `(X(x) + ax - 2, Y(y) + ay - 68)`, `ax,ay` = lib offsets | `PlayScn.pas:1236-1246` |
| Actor base point `(dx,dy)` passed to `DrawChr` | `(X(Rx_a), Y(Ry_a))` (row loop uses `m + DownDrawLevel*32` for y) | `PlayScn.pas:1307-1309` |
| Dropped item | `ix = X(x)`, `iy = Y(y)`, sprite centred with `+HALFX-(w/2)`, `+HALFY-(h/2)` | `PlayScn.pas:1277-1289` |

Animated front objects: `fridx += (m_nAniCount mod (ani + ani*anitick)) div (1+anitick)`; `m_nAniCount` +1 every 50 ms
(`PlayScn.pas:963-968,1146-1152`). Open door: `fridx += doorOffset & 0x7F` when `(doorOffset & 0x80)` and `(doorIndex & 0x7F) > 0`
(`PlayScn.pas:1153-1157`). Object lib: `btArea` (`GetObjs`, `MShare.pas`).

### 1.4 Where the player is on screen
- The player is always drawn at the same place: `dx = (Rx-Left)*48 + defx` already contains `-sx`, and `DrawChr` adds `+m_nShiftX` again, so they cancel
  (`PlayScn.pas:1366`, `Actor.pas:3842`). World scrolls, player does not.
- Player cell origin: **(366, 192)**. Cell rectangle `[366,414) x [192,224)`. Cell centre (390, 208).
  Body sprite is drawn at `(366 + px_img, 192 + py_img)` where `px_img/py_img` are the library offsets of the frame.
- The helper `ScreenXYfromMCXY` (`PlayScn.pas:1846-1857`) uses `364 + 24 - sx` and `192 + 16 - sy` for the cell centre. It is 2 px different from the drawing formula in x. Use the drawing formula for drawing.
- Mouse -> cell (`CXYfromMouseXY`, `PlayScn.pas:1859-1868`):
  `ccx = Round((mx - 364 + sx - 48)/48) + Rx`, `ccy = Round((my - 192 + sy - 32)/32) + Ry` (Delphi `Round` = banker's).
  With sx=sy=0: cell Rx spans mx in [388, 436) and cell Ry spans my in [208, 240). This pick grid is shifted by about (+22,+16) px from the drawn cell grid. Copy the formula as is.
- Visible rows/cols: objects loop `i = Left-BlockLeft-2 .. Right-BlockLeft+2`, `j = Top-BlockTop .. Bottom-BlockTop+LONGHEIGHT_IMAGE(35)` (`PlayScn.pas:1137-1141`).

### 1.5 Layer / draw order per frame (`TPlayScene.PlayScene`, `PlayScn.pas:918-1480`)
1. Clear `m_ObjSurface`; blit tile surface (1114-1123).
2. Pass 1: all front objects that are exactly 48x32 (not blended), row by row (1136-1175).
3. Ground magic effects (1178-1187).
4. Pass 2, row by row `j`: (a) non-48x32 front objects and blended objects of that row, (b) events, (c) dropped items, (d) actors whose `m_nRy - BlockTop - DownDrawLevel == j` (actor list order, `DrawChr(..., blend=FALSE, boFlag=TRUE)`), (e) flying magic (1195-1320).
5. Self (`blend=TRUE`), focus actor and magic target are drawn again on top with blend=TRUE (1357-1385). This is the see-through overlay; `DrawEffSurface` with `blend` uses `DrawBlend(...,0)` (`Actor.pas:1983-2012`). Optional for M1.
6. Actor effects, magic effects, item flash, names (focus/self only on hover, `DrawScrn.pas:325-345`).
7. If dead: grey-scale effect on the whole view (1476-1478). Fog/light only if `g_boViewFog` (`SM_NEWMAP` Series != 0).
No shadow code exists in `Actor.pas`/`PlayScn.pas` (grep "shadow" = 0 hits): shadows are not drawn by the client (INFERRED: baked into art or absent).

---

## 2. Actor drawing (`MirClient/Actor.pas`)

### 2.1 Position
- Body: `DrawChr(dsurface, dx, dy, ...)` draws `m_BodySurface` at `(dx + m_nPx + m_nShiftX, dy + m_nPy + m_nShiftY)` (human: `Actor.pas:3841-3842`; generic: `2087-2092`).
  `m_nPx,m_nPy` = the image placement offsets returned by `GetCachedImage(index, ax, ay)` (`Actor.pas:3721`).
- Hair at `(dx + m_nHpx + shift)`, weapon at `(dx + m_nWpx + shift)`; each uses its own lib offsets (`Actor.pas:3722-3769`).
- Here `dx,dy` is the cell origin from table 1.3 and `m_nShiftX/Y` is the per-frame walk shift from 2.3.

### 2.2 Library indices
- `HUMANFRAME = 600` (`Actor.pas:15`).
- Body: `Hum.wil[600*dress + frame]`, `dress = Shape*2 + sex` (`ClMain.pas:6905-6915`, `Actor.pas:3721`). Fallback to dress 0 of same sex if nil.
- Hair: `Hair.wil[HairOffset + frame]`, `HairOffset = 600*(2*h + sex)` where `h = clamp(HAIRfeature, haircount-1)` and `h = 0` means no hair
  (`Actor.pas:3186-3192` and `1893-1906`). `haircount = ImageCount div 600 div 2`.
- Weapon: `Weapon.wil[600*weapon + frame]` where `weapon = Shape*2 + sex`; drawn only if `weapon >= 2` and weapon not hidden (`Actor.pas:3752-3768`, `3835`, `3848`).
- `sex = dress mod 2` (`PlayScn.pas:2262`). Frame index = `start + dir*(frame+skip) + n`.
- Files: `Data\Hum.wil`, `Data\Hair.wil`, `Data\Weapon.wil` (`Share.pas:59-61`). M0 only converted `hum.wzl`; no Hair/Weapon lib in `packages/assets/source/shanda/.../data` (see Open question 2).

### 2.3 Walk / run shift (`TActor.Shift`, `Actor.pas:1779-1884`)
- `Shift(dir, step, cur, max)`; walk: step=1, run: step=2, max = frame count = 6 (`Actor.pas:1391-1397, 3216-3223, 3280-3291`).
- `cur` runs 0..6. `cur=0` at action start (`CalcActorFrame`, shift 0); then `cur = frame - startFrame + 1` after each frame advance (`Actor.pas:2706-2711`).
- `m_nCurrX/Y` is set to the DESTINATION cell at action start (`Actor.pas:1569-1572`). `m_nRx/Ry` (render cell) and shift are computed from it.
- Formula: `ss = Round((max-cur+v)/max) * step` (Delphi banker's rounding: 0.5 -> 0). `v` = +2 for diagonal UP dirs (1,7), -2 for diagonal DOWN dirs (3,5), -1 for DOWN (4), 0 otherwise (and v=0 if max<6).
  While `ss == step` the actor is rendered relative to the previous cell (Rx,Ry = Curr - dir*step, shift = `+Round(un/max*cur)` along dir); after that relative to the new cell (shift = `-Round(un/max*(max-cur))` along dir). `unx=48*step`, `uny=32*step`.
- Tables from `/tmp/m1r/shift.js`. Entry = `[Rx-CurrX, Ry-CurrY, shiftX, shiftY]`, cur = 0,1,2,3,4,5,6.

step 1 (walk):
```
dir0 [0,1,0,0] [0,1,0,-5] [0,1,0,-11] [0,0,0,16] [0,0,0,11] [0,0,0,5] [0,0,0,0]
dir1 [-1,1,0,0] [-1,1,8,-5] [-1,1,16,-11] [-1,1,24,-16] [-1,1,32,-21] [0,0,-8,5] [0,0,0,0]
dir2 [-1,0,0,0] [-1,0,8,0] [-1,0,16,0] [0,0,-24,0] [0,0,-16,0] [0,0,-8,0] [0,0,0,0]
dir3 [-1,-1,0,0] [0,0,-40,-27] [0,0,-32,-21] [0,0,-24,-16] [0,0,-16,-11] [0,0,-8,-5] [0,0,0,0]
dir4 [0,-1,0,0] [0,-1,0,5] [0,0,0,-21] [0,0,0,-16] [0,0,0,-11] [0,0,0,-5] [0,0,0,0]
dir5 [1,-1,0,0] [0,0,40,-27] [0,0,32,-21] [0,0,24,-16] [0,0,16,-11] [0,0,8,-5] [0,0,0,0]
dir6 [1,0,0,0] [1,0,-8,0] [1,0,-16,0] [0,0,24,0] [0,0,16,0] [0,0,8,0] [0,0,0,0]
dir7 [1,1,0,0] [1,1,-8,-5] [1,1,-16,-11] [1,1,-24,-16] [1,1,-32,-21] [0,0,8,5] [0,0,0,0]
```
step 2 (run):
```
dir0 [0,2,0,0] [0,2,0,-11] [0,2,0,-21] [0,0,0,32] [0,0,0,21] [0,0,0,11] [0,0,0,0]
dir1 [-2,2,0,0] [-2,2,16,-11] [-2,2,32,-21] [-2,2,48,-32] [-2,2,64,-43] [0,0,-16,11] [0,0,0,0]
dir2 [-2,0,0,0] [-2,0,16,0] [-2,0,32,0] [0,0,-48,0] [0,0,-32,0] [0,0,-16,0] [0,0,0,0]
dir3 [-2,-2,0,0] [0,0,-80,-53] [0,0,-64,-43] [0,0,-48,-32] [0,0,-32,-21] [0,0,-16,-11] [0,0,0,0]
dir4 [0,-2,0,0] [0,-2,0,11] [0,0,0,-43] [0,0,0,-32] [0,0,0,-21] [0,0,0,-11] [0,0,0,0]
dir5 [2,-2,0,0] [0,0,80,-53] [0,0,64,-43] [0,0,48,-32] [0,0,32,-21] [0,0,16,-11] [0,0,0,0]
dir6 [2,0,0,0] [2,0,-16,0] [2,0,-32,0] [0,0,48,0] [0,0,32,0] [0,0,16,0] [0,0,0,0]
dir7 [2,2,0,0] [2,2,-16,-11] [2,2,-32,-21] [2,2,-48,-32] [2,2,-64,-43] [0,0,16,11] [0,0,0,0]
```
(Visual position is continuous: previous cell + dir*48*cur/6 along each axis. The table only shows where the cell switch happens, which matters for the camera (`m_ClientRect`) and the y-sort row.)
- Idle: `DefaultMotion` calls `Shift(dir,0,1,1)` so `Rx=CurrX, shift=0` (`Actor.pas:2137-2147`).
- Frame stepping for walk/run is driven by `PlayScene`, not by `ftime`: see section 7.

### 2.4 Layer order for a human (`THumActor.DrawChr`, `Actor.pas:3769-3964`)
Order inside `if m_btRace = 0`:
1. wing/effect behind (only if `m_btEffect <> 0`, dirs 3,4,5). `Effect` = `Effectfeature(FeatureEx)`, 0 for M1.
2. Weapon if `m_nWpord = 0` and `not blend` and `m_btWeapon >= 2` (weapon BEHIND body) (3835).
3. Body (3841).
4. Hair (3844).
5. Weapon if `m_nWpord = 1` (weapon IN FRONT) (3848).
6. wing/effect front (dirs 0,7,1,6,2), bubble shield, spell/hit/weapon effects (3830-3960).
- `m_nWpord = WORDER[sex][m_nCurrentFrame]` (frame = absolute frame index in the 600 block) (`Actor.pas:3787-3788`; table `Actor.pas:465-551`, two rows of 600; extracted to `/tmp/m1r/worder.json`).
  Per action and direction (1 = weapon in front), male and female equal except warmode:
  - stand (4 frames/dir): dir0 0000, dir1-3 1111, dir4-7 0000.
  - walk (6 frames/dir): dir0 0, dir1-3 1, dir4-7 0.
  - run: dir0 0, dir1-3 1, dir4 `001111`, dir5 `001110`, dir6-7 0.
  - hit: `111000 111000 111000 111111 111111 111000 000000 111100` for dirs 0..7.
  - warmode: male `0111 0000`, female `1111 0000`.
  So for walk/stand the weapon is drawn behind the body for dirs 0 and 4-7, in front for 1-3.
- Colour effects (`GetDrawEffectValue`, `Actor.pas:2037-2069`): bright when focused; poison/paralysis tints from `m_nState` high bits; `0x00800000` = transparent (forces blend).

---

## 3. Movement

### 3.1 Client: how a move starts
- Input (`ClMain.pas:2760-2915`, `DXDrawMouseDown`):
  - Left click on empty ground: `g_ChrAction = caRun` if Ctrl held else `caWalk`; `g_nTargetX/Y = clicked cell` (only if > 1000 ms since last attack) (2905-2913). Holding the button repeats (`DXDrawMouseMove` re-sends mouse down after 300 ms, 2685-2687).
  - Left click on own cell = pick up item (2899-2903).
  - Right click: if target within 2 cells -> `CM_TURN` toward it, else `caRun` to it (2788-2793). Other mouse paths (attack etc.) not needed for M1.
- `ProcessActionMessages` runs every idle frame (`ClMain.pas:1628`, body 1852-2013):
  gate = `g_nTargetX >= 0 and CanNextAction and ServerAcceptNextAction`.
  - `CanNextAction` = `g_MySelf.IsIdle` (no current action, no queued msg) and not paralysed (`m_nState & $04000000`) and `GetTickCount - g_dwDizzyDelayStart > g_dwDizzyDelayTime` (`ClMain.pas:3978-3986`).
  - `ServerAcceptNextAction` = false while `ActionLock` is set (set when a CM_ is sent, cleared by `+GOOD`/`+FAIL`; auto-clears after 10 s) (`ClMain.pas:3962-3973`).
  - Direction `ndir = GetNextDirection(cur, target)` (`ClFunc.pas:399-423`; same function on server `M2Share.pas:3488-3515`).
  - Walk: `IsUnLockAction` (not within 1 s after a FAIL, not map moving) and `CanWalk>0`; next cell = `cur + dir`. If blocked by map/actor: try `PrivDir(dir)` then `NextDir(dir)` (side-step, +-1 dir, `ClFunc.pas:594-605`), else send `CM_TURN` if dir differs and cancel target (1895-1925).
  - Run: needs `g_boCanStartRun or g_nRunReadyCount >= 1`, else counter++ and it does a walk first (1930, 1983). `g_boCanStartRun` default False (`MShare.pas:423`), set by SM_SERVERCONFIG (`ClMain.pas:7000`). Run needs `GetDistance >= 2`, `CanRun>0` (`Actor.pas:1747-1760`: `Abil.HP >= RUN_MINHEALTH(10)`), and `PlayScene.CanRun` (both cells walkable, no visible living actor on them; `PlayScn.pas:2016-2031`). If any fails -> falls back to walk. Run target = `cur + 2*dir` (`ClFunc.pas:371-383`).
  - The chosen move is queued with `g_MySelf.UpdateMsg(CM_WALK|CM_RUN, x, y, dir)` (x,y = destination cell).
- The actor converts it in `ReadyAction` (`Actor.pas:1454-1600`): for CM_WALK/CM_RUN it checks `PlayScene.CanWalk/CanRun` again, stores `RealActionMsg := msg`, and turns the ident into `SM_WALK/SM_RUN` (`msg.Ident - 3000`). It then sets `m_nCurrX/Y := msg.x/y`, `m_btDir := msg.dir` (client prediction: position changes immediately) and calls `CalcActorFrame`. It also saves `m_nOldx/y/Dir` for rollback.
- Same `ProcessActionMessages` pass then sends the packet: if `RealActionMsg.Ident > 0` -> `SendActMsg(ident, X, Y, Dir)`, clears it (`ClMain.pas:1991-2005`).

### 3.2 Message layout (client -> server)
`SendActMsg` (`ClMain.pas:3575-3583`): `MakeDefaultMsg(ident, MakeLong(x,y), 0, dir, 0)`:

| Field | Value |
|---|---|
| Ident | `CM_TURN`=3010, `CM_WALK`=3011, `CM_RUN`=3013 (`Grobal2.pas:177-180`) |
| Recog (i32) | `x` in low 16 bits, `y` in high 16 bits |
| Param | 0 |
| Tag | dir (0..7) |
| Series | 0 |
| Body | none |

- CM_TURN: x,y = current cell, dir = new facing.
- CM_WALK: x,y = the one-step destination. CM_RUN: x,y = the two-step destination.
- Server maps them (`UsrEngn.pas:1745-1775`): `SendActionMsg(self, Ident, wParam=Tag(dir), nParam1=LoWord(Recog)=x, nParam2=HiWord(Recog)=y, 0, '')`.
- The server IGNORES the client dir for walk/run: it recomputes `GetNextDirection(curr, (x,y))` (`ObjBase.pas:9565, 9640`). Dir is used only for CM_TURN (`ObjBase.pas:17011`).

### 3.3 Server handlers (`M2Server/ObjBase.pas`)
- Dispatch: CM_TURN `4912-4958`, CM_WALK `4960-5015`, CM_RUN `5063-5120`. Each: if the Client* function returns True -> `m_dwActionTick = now` and send ack `+GOOD/<tick>`; if False and `dwDelayTime = 0` -> `+FAIL/<tick>`; if `dwDelayTime > 0` -> the message is re-queued with delay (`SendDelayMsg`), or `+FAIL` if the queue already holds `nMaxWalkMsgCount(1)` such msgs (overspeed counter). `sSTATUS_GOOD='+GOOD/'`, `sSTATUS_FAIL='+FAIL/'` (`Common/Grobal2.pas:1335-1336`).
- `ClientWalkXY` (`9586-9693`): fail if `not m_boCanWalk`, dead, or paralysed. If not late-delivered: `CheckActionStatus` (struck pause `dwStruckTime`=100 ms; different-action gap `dwActionIntervalTime`; `25225-25360`), then `now - m_dwMoveTick >= dwWalkIntervalTime`, else `dwDelayTime = interval - elapsed`. Then `WalkTo(dir)`. Success only if the new cell equals the requested (x,y).
- `WalkTo` (`1995-2072`): sets `m_btDirection`; target cell must be inside the map and `MoveToMovingObject(cur, Self, new, boFlag=False) > 0` which requires `chFlag = 0` (map walkable) AND no living, visible moving object on the cell (`Envir.pas:287-380`). Then `Walk(RM_WALK)`; on failure the move is undone.
- `ClientRunXY` (`9502-9584`): needs `m_boCanRun`; `RunTo(dir, False, x, y)` (`9244-9340`): BOTH intermediate cell and landing cell must pass `CanWalkEx` (map walkable and, since `boDiableHumanRun=False`, no living object) and the landing `MoveToMovingObject(..., True)`; moves 2 cells. Success only if landing = requested (x,y) (or map change). Also `Dec(m_nHealthTick..)` regen side effects (ignore).
- `ClientChangeDir` (`16987-17021`): same checks (`dwTurnIntervalTime`, `m_dwTurnTick`); only if `(x,y) == current cell`: set direction, `Walk(RM_TURN)`.
- `CheckActionStatus` is skipped when same ident repeats (`25245-25252`); the per-ident interval then applies (walk/run/turn interval check in each Client* function).
- Walk cell flags: `chFlag=1` if `wBkImg & $8000`, `chFlag=2` if `wFrImg & $8000` (`Envir.pas:952-961`). Map file: header 52 bytes (`wWidth u16, wHeight u16, title string[16] (17 bytes), UpdateDate f64, reserved 23`), then `width*height` cells of 12 bytes `{wBkImg u16, wMidImg u16, wFrImg u16, btDoorIndex, btDoorOffset, btAniFrame, btAniTick, btArea, btLight}`, column-major: index `x*height + y` (`Envir.pas:17-35, 276-285, 922-962`; client `MapUnit.pas:150-179`).
- Quirk (ignore): `ClientWalkXY` has a gold-deduction anti-cheat keyed on `m_boClientFlag` (`9643-9690`); `m_boClientFlag` is never set (`UsrEngn.pas:784` commented), so it runs but only touches GameGold. Do not port.

### 3.4 Broadcast (server -> other clients)
`Walk(nIdent)` (`ObjBase.pas:20169-20270`) ends with `SendRefMsg(nIdent, m_btDirection, curX, curY, 0, '')` (`20267`). `SendRefMsg` (`19590-`) sends to all players within `nSendRefMsgRange = 12` (`M2Share.pas:1813`), refreshing the list every 500 ms. The mover itself gets NO SM_WALK/RUN/TURN (`<> Self` tests).

| RM_ | SM_ | Recog | Param | Tag | Series | Body | Source |
|---|---|---|---|---|---|---|---|
| RM_WALK 10002 | SM_WALK 11 | actor id | new x | new y | `MakeWord(dir, light)` = dir + light<<8 | TCharDesc | `ObjBase.pas:5292-5300` |
| RM_RUN 10003 | SM_RUN 13 | same | same | same | same | TCharDesc | `5312-5320` |
| RM_TURN 10001 | SM_TURN 10 | same | x | y | same | TCharDesc (+ optional `name/colorIdx` string) | `5430-5463` |

- `TCharDesc = { Feature i32, Status i32 }` (`Grobal2.pas:719-722`).
- After each SM_TURN the server also sends `SM_FEATURECHANGED 41`: Recog=id, Param=LoWord(feature), Tag=HiWord(feature), Series=FeatureEx (`ObjBase.pas:5454-5461`).
- Actor id on the wire is `Integer(TBaseObject)` (a pointer). Any unique int32 works. The client keys actors by it (`PlayScn.pas:2124-2133`).
- Client receive (`ClMain.pas:4588-4612, 4486-4519`): SM_WALK/SM_RUN for `Recog == own id` are ignored (RUSH excepted). Others -> `PlayScene.SendMsg(ident, id, x, y, cdir, feature, state)`. In `PlayScene.SendMsg` (`PlayScn.pas:2374-2470`): unknown id -> `NewActor` (appear) first; `Lobyte(cdir)` = dir, `Hibyte(cdir)` = light; then `actor.SendMsg` queues it.
- Remote actor execution: `ReadyAction` sets `CurrX/Y := msg.x/y` (destination), plays 6 frames; run sets `m_nMoveStep=2` (`Actor.pas:3280-3291`). If >= 2 messages are queued the actor advances 2 frames per tick to catch up (`Actor.pas:2685-2690`).

### 3.5 Failure handling
- `+FAIL/<tick>` -> `ActionFailed` (`ClMain.pas:4005-4011`, parse at `4214-4222`): clear target, `ActionFailLock := TRUE` (blocks new moves for 1000 ms, `IsUnLockAction` `4013-4020`), `g_MySelf.MoveFail` (`Actor.pas:2788-2796`): stop action, `CurrX/Y/Dir := m_nOldx/y/Dir` (the cell before the move), clear queued messages. `ActionLock` cleared.
- `+GOOD/<tick>` -> `ActionLock := FALSE` only (`4214-4217`).
- No corrected position is sent by the server on failure (`RM_MOVEFAIL` exists, `ObjBase.pas:5367`, but is never queued by any code: grep). The client assumes the server stayed on the old cell. `SM_MOVEFAIL 28` handler in client (`ClMain.pas:4639-4648`) = `ActionFailed` + `SM_TURN`.
- Anti-speedhack in client: the tick in GOOD/FAIL feeds `CheckSpeedHack` (`ClMain.pas:4135-4177`): if client elapsed > server elapsed + 3000 ms 7 times in a row, the client shows a message and closes. NOT needed in our TS client; do not port.

---

## 4. Visibility, Feature, names

### 4.1 Appear / disappear
- Appear: no dedicated message. Any SM_TURN/WALK/RUN/DIGUP/DEATH/SKELETON/ALIVE for an unknown id creates the actor (`PlayScn.pas:2434-2443`, `NewActor` `2145-2262`).
- Server announces a newly visible actor with `RM_TURN` + name: `SendMsg(BaseObject, RM_TURN, dir, x, y, 0, GetShowName)` -> client gets `SM_TURN` with TCharDesc then `EncodeString(name + '/' + nameColorIdx)`; also dead ones as RM_DEATH/RM_SKELETON (`ObjBase.pas:25704-25728`; handler `5430-5463`).
  Client parses name from the body after `TCharDesc` (`ClMain.pas:4486-4505`): `name` before the first `/`; the name may itself contain `\`-separated parts (`m_sUserName` = first part, `m_sDescUserName` = rest); colour = `GetRGB(Str_ToInt(str))`.
- A player entering the map also broadcasts `RM_TURN` from `AddToMap` (`ObjBase.pas:18686-18695`, `SendRefMsg(RM_TURN, dir, x, y, 0, '')`).
- View range: player `m_nViewRange = 12` (`ObjBase.pas:15294`; base class 5 at `1218`). Visible actor list is recomputed in `SearchViewRange` (`25510-25760`); actors leaving the 25x25 square get `RM_DISAPPEAR`.
- Disappear: `SM_DISAPPEAR 30` (also `SM_HIDE 29`, `SM_GHOST` 803): Recog = id, no body, others 0 (`ObjBase.pas:5551-5556`). Client: if `Recog <> own id` -> `PlayScene.SendMsg(SM_HIDE)` -> `DeleteActor(id)` removes it at once (`ClMain.pas:4962-4968`, `PlayScn.pas:2341-2358`).
- Name lookup by hover: `CM_QUERYUSERNAME 80` (Recog=id, Param=x, Tag=y) -> `SM_USERNAME 42` (Recog=id, Param=nameColourIdx, body=`EncodeString(name)`) or `SM_GHOST` (`UsrEngn.pas:1650-1654`, `ObjBase.pas:2638-2652`, client `ClMain.pas:2650-2656, 4944-4952`). Names are only drawn for the hovered actor and the player on hover (`DrawScrn.pas:325-345`).
  Default name colour index 255 (`ObjBase.pas:1223`, `GetNamecolor` `19197-19202`).

### 4.2 `Feature` packing (`MirClient/Grobal2.pas:2660-2706`, same in Common)
`MakeHumanFeature(race, dress, weapon, hair) = MakeLong(MakeWord(race, weapon), MakeWord(hair, dress))`, so as u32:

| Bits | Field | Reader |
|---|---|---|
| 0-7 | race (0 = human, 50 = NPC, other = monster RaceImg) | `RACEfeature` |
| 8-15 | weapon | `WEAPONfeature` |
| 16-23 | hair | `HAIRfeature` |
| 24-31 | dress | `DRESSfeature` |

- Monster: `MakeMonsterFeature(raceImg, weapon, appr u16)` = `raceImg | weapon<<8 | appr<<16`; `APPRfeature` = bits 16-31 (`Grobal2.pas:2678-2681,2705`).
- FeatureEx (u16, sent as Series of SM_FEATURECHANGED / hi of SM_LOGON lTag1): low byte = horse, high byte = dress effect type (`Horsefeature`, `Effectfeature`; server `ObjBase.pas:19982-19990`: `MakeWord(horseType, dressEffType)` / `MakeWord(0, dressEffType)`). M1: 0.
- Server human feature (`TBaseObject.GetFeature`, `ObjBase.pas:19992-20012`): `dress = StdItem.Shape*2 + gender` (0 shape if none), `weapon = StdItem.Shape*2 + gender`, `hair = m_btHair*2 + gender`, `race = 0`.
  Naked new character: dress = gender (0 male / 1 female), weapon = gender (client draws weapon only if >= 2), hair = `hair*2 + gender`.
- Client NewActor (`PlayScn.pas:2252-2262`): `sex = dress mod 2` for race 0.
- `Status` (TCharDesc.Status, `m_nCharStatus`, `ObjBase.pas:20055-20065`): `(m_nCharStatusEx & 0xFFFFF) | bits ($80000000 >> i for each active status timer)`. Client uses `m_nState` bits: `0x00800000` transparent, `0x04000000` paralysed, high 4 bits poison tints (`Actor.pas:2037-2069`, `STATE_OPENHEATH` flag in `ReadyAction` 1467-1469). M1: 0.
- SM_FEATURECHANGED client handler: `actor.m_nFeature = MakeLong(Param, Tag); m_nFeatureEx = MakeLong(Series,0); FeatureChanged` (`ClMain.pas:5087-5089`, `PlayScn.pas:2453-2457`, `Actor.pas:1886-1929`).
- `m_nLight` (high byte of dir/Series) is the light radius shown via `AddLight` only in fog mode.

---

## 5. Login / select / enter flow

The original has 3 hops (LoginGate/LoginSrv, SelGate/DBServer, RunGate/M2Server). Each message is `#<n><6-bit-encoded 12-byte DefaultMessage + body>!` (`ClMain.pas:3373-3383`). Body strings use `/` as separator. Our single-WS design can merge the hops but should keep the logical fields. `TDefaultMessage` = `Recog i32, Ident u16, Param u16, Tag u16, Series u16` (`Common/Grobal2.pas:498-504`).

### 5.1 Step table

| # | Dir | Ident | Recog / Param / Tag / Series | Body | Source |
|---|---|---|---|---|---|
| 1 | C->S | `CM_IDPASSWORD` 2001 | 0/0/0/0 | `account + "/" + password` | `ClMain.pas:3395-3403`; server `LoginSrv/LMain.pas:1190-1215` |
| 2a | S->C | `SM_PASSOK_SELECTSERVER` 529 | Recog=idCost (0 if free), Param/Tag = ipCost lo/hi, **Series = server count** | `name/status/name/status/...` (client reads `min(6, Series)` pairs) | `LMain.pas:1271-1287, 1350-1360`; client `ClMain.pas:5617-5664` |
| 2b | S->C | `SM_PASSWD_FAIL` 503 | **Recog = code**: 0 or other = ID missing/unknown, -1 wrong password, -2 3 wrong tries (locked 60 s), -3 already logged in/kicked, -4 create failed, -5 banned | none | `LMain.pas:1291`; client `ClMain.pas:4245-4260` |
| 3 | C->S | `CM_SELECTSERVER` 104 | 0/0/0/0 | server name | `ClMain.pas:3424-3430`; `LMain.pas:962` |
| 4 | S->C | `SM_SELECTSERVER_OK` 530 | Recog = sessionID | `selGateIp/selGatePort/sessionID` (client stores the 3rd as `Certification`) | `LMain.pas:1409-1411`; client `ClMain.pas:5581-5615` |
|   | S->C | `SM_STARTFAIL` 526 | 0 | none (server full) | `LMain.pas:1413` |
| 5 | C->S | `CM_QUERYCHR` 100 | 0/0/0/0 | `account + "/" + certification` | `ClMain.pas:3448-3454`; `DBServer/UsrSoc.pas:535-545, 606-668` |
| 6a | S->C | `SM_QUERYCHR` 520 | Recog = char count, Param 0, Tag 1, Series 0 | up to 2 entries: `[*]name/job/hair/level/sex/` ; `*` prefix = last selected | `UsrSoc.pas:644-661`; client `ClMain.pas:5682-5724` |
| 6b | S->C | `SM_QUERYCHR_FAIL` 527 | | none (client quits) | `UsrSoc.pas:666` |
| 7 | C->S | `CM_NEWCHR` 101 | 0/0/0/0 | `account/name/hair/job/sex` (all decimal text; hair = `1+Random(5)`, job 0..2, sex 0/1) | `ClMain.pas:3440-3446`; `IntroScn.pas:1427-1430` |
| 8a | S->C | `SM_NEWCHR_SUCCESS` 521 | 0 | none (client then re-sends CM_QUERYCHR) | `UsrSoc.pas:847`; `ClMain.pas:4332-4334` |
| 8b | S->C | `SM_NEWCHR_FAIL` 522 | **Recog = code**: 0 illegal name chars / too short (< 3) / extra fields, 2 name taken or denied, 3 already has 2 chars, 4 internal error | none | `UsrSoc.pas:758-850`; client `ClMain.pas:4336-4344` |
| 9 | C->S | `CM_DELCHR` 102 | 0/0/0/0 | char name | `ClMain.pas:3456-3462`; `UsrSoc.pas:561-575, 690-718` |
| 9r | S->C | `SM_DELCHR_SUCCESS` 523 / `SM_DELCHR_FAIL` 524 | 0 | none (soft delete: `boDeleted=True`) | `UsrSoc.pas:714-716` |
| 10 | C->S | `CM_SELCHR` 103 | 0/0/0/0 | `account + "/" + charName` | `ClMain.pas:3464-3473`; `UsrSoc.pas:576-590, 722-815` |
| 11 | S->C | `SM_STARTPLAY` 525 | 0 | `gateIp/port` of run server | `UsrSoc.pas:919-926`; client `ClMain.pas:5729-5765` |
| 12 | C->S | raw (not a DefaultMessage) | | `"**" + account/char/certification/CLIENT_VERSION_NUMBER(120040918)/RUNLOGINCODE(9)` | `ClMain.pas:3475-3506`; server `RunSock.pas:396-440` |

Name rules (`UsrSoc.pas:782-813`): trim, length >= 3, reject chars `0xA1 space / @ ? ' " \ . , : ; ` ~ ! # $ % ^ & * ( ) - _ + = | [ { ] }`. Max 2 characters per account per server (`ChrCountOfAccount < 2`). New data: sex/job/hair from the request; `sCurMap` empty (so spawn rule in section 6) (`UsrSoc.pas:266-286`).
Job: 0 warrior, 1 wizard, 2 taoist (`M2Share.pas:130-132`). Sex: 0 male, 1 female (client `IntroScn.pas`, `gMan`).

### 5.2 First game messages after `**...` login
Server `TPlayObject.UserLogon` (`ObjBase.pas:16344-16570`) calls `Initialize` (adds to map and broadcasts RM_TURN, `18686`), `SendMsg(RM_LOGON)` and ends with `RM_ABILITY` (`16568`). `RM_LOGON` handler (`ObjBase.pas:5616-5627`) sends, in order:

| # | Ident | Fields | Body | Source |
|---|---|---|---|---|
| a | `SM_NEWMAP` 51 | Recog = actor id, **Param = x, Tag = y, Series = darkness** (0 = day/no fog; `DayBright`, `ObjBase.pas:4283-4294`) | `EncodeString(mapName)` | `ObjBase.pas:5618-5619`; client `ClMain.pas:4421-4431` -> `Map.LoadMap` |
| b | `SM_CHANGELIGHT` 654 | Recog = id, Param = light | none | `ObjBase.pas:5950` |
| c | `SM_LOGON` 50 | Recog = actor id, **Param = x, Tag = y, Series = `MakeWord(dir, light)`** | `TMessageBodyWL` (16 bytes): `lParam1 = Feature`, `lParam2 = Status`, `lTag1 = MakeLong(MakeWord(allowGroup,0), FeatureEx)`, `lTag2 = 0` | `SendLogon` `16780-16800`; client `ClMain.pas:4440-4466` |
| d | `SM_FEATURECHANGED` 41 | Recog=id, Param=lo16(feature), Tag=hi16, Series=FeatureEx | none | `16795-16799` |
| e | `SM_SERVERCONFIG` 5007 (`Common/Grobal2.pas:429`) | optional; run-permission flags + `TClientConf` | | `SendServerConfig` `16803-16845`; client `ClMain.pas:6975-7011` |
| f | `SM_USERNAME` 42 for self | Recog=id, Param=colour | name | `ClientQueryUserName(Self,..)` `2638` |
| g | `SM_MAPDESCRIPTION` 54 | Recog = music id or -1 | `EncodeString(mapDesc)` | `ObjBase.pas:16316-16322`; client `ClMain.pas:5820-5829` |
| h | `SM_ABILITY` 52 | Recog = gold, Param = job (`MakeWord(job,99)`), Tag/Series = gameGold lo/hi | `TAbility` 50 bytes: `Level u16; AC,MAC,DC,MC,SC u32 (packed lo/hi bytes); HP,MP,MaxHP,MaxMP u16; Exp,MaxExp u32; Weight,MaxWeight,WearWeight,MaxWearWeight,HandWeight,MaxHandWeight u16` | `ObjBase.pas:5687-5700`, `Common/Grobal2.pas:734-753`; client `ClMain.pas:4792-4798` |


### 5.3 Minimal set to enter a map and see yourself
1. `SM_NEWMAP` (mapName, x, y, darkness=0). Without it the map is not loaded (`PlayScn.pas:2384-2404`).
2. `SM_LOGON` (id, x, y, dir|light, Feature, Status). This creates `g_MySelf` and calls `ChangeScene(stPlayGame)` (`PlayScn.pas:2405-2417`, `ClMain.pas:4440-4466`). Feature must have race 0 for `THumActor`.
3. `SM_ABILITY` with `HP >= 10`, else the client downgrades RUN to walk (`Actor.pas:1747-1760`). Also `MaxHP`, level for UI.
4. Optional but cheap: `SM_FEATURECHANGED`, `SM_USERNAME`(self), `SM_MAPDESCRIPTION`, `SM_SERVERCONFIG` (run-through-human flags; `boCanStartRun`).
The client answers SM_LOGON with `CM_QUERYBAGITEMS` (`ClMain.pas:4452`); ignoring it is harmless for M1.
Account creation (`CM_ADDNEWUSER` 2002, `SM_NEWID_SUCCESS` 504 / `SM_NEWID_FAIL` 505, body `TUserEntry`+`TUserEntryAdd` binary) is a separate flow (`ClMain.pas:3406-3413`, `4262-4290`); not read in detail.

---

## 6. New character start

- Server loads the new character; `sHomeMap = ''` triggers `GetHomeInfo` and level 0 -> level 1 init (`UsrEngn.pas:496-527`):
  Level 1, AC 0, MAC 0, DC/MC/SC `MakeLong(1,2)`, **HP = MP = MaxHP = MaxMP = 15**, Exp 0, MaxExp 100, Weight 0, MaxWeight 30; `m_boNewHuman = True`.
- Config (`M2Server/M2Share.pas:1690-1692` defaults; shipped `MirServer/Mir200/!Setup.txt:85-87`): **`HomeMap = '0'`, `HomeX = 289`, `HomeY = 618`** (Bichon). `JobHomePointSystem = 0` (`!Setup.txt:800`), `StartPointSize = 2`. Warrior/Wizard/Taoist per-job homes exist (`M2Share.pas:1696-1704`; map 0 at (289,618)/(650,631)/(334,266)) but are only used if `boJobHomePoint` is on (`UsrEngn.pas:2427-2455`).
- Position: `GetRandHomeX/Y` = `Home - 2 + Random(3)` (`UsrEngn.pas:2484-2492`). If not walkable: up to 5 retries of `-3 + Random(6)` on both axes (`UsrEngn.pas:633-638`); then fallback to exactly `g_Config.sHomeMap/nHomeX/nHomeY` (`UsrEngn.pas:640-652`).
- `StartPoint.txt` is not in the repo and `g_StartPoint` is never filled (`svMain.pas:1276` only creates it; `LocalDB.pas:1579-1612` fills a different list `g_StartPointList`, used for recall points only). So `GetHomeInfo` takes the "no start points" branch, which has a typo: `nX := g_Config.nHomeX; nX := g_Config.nHomeY;` (`UsrEngn.pas:2476-2480`), so Home X becomes 618 and Home Y stays 0. The random spot therefore lies near (616..618, -2..0) and is not walkable. INFERRED: after the retry loop the code takes the fallback and the character lands at **map "0", (289, 618)**. Recommended for our server: spawn at map `0`, (289, 618) (optionally +-2 random).
- Initial look: no equipment is worn. The bag gets candle, basic drug, wooden sword and a cloth item (`ObjBase.pas:16400-16427`, names from config `sCandle`, `sBasicDrug`, `sWoodenSword`, `sClothsMan/Woman`). Feature of a naked human = section 4.2: `race 0, dress = sex, weapon = sex, hair = hair*2+sex` (server) -> see Open question 3 for hair.
- Starting `dir` = `HumData.btDir` (0 for new record).

---

## 7. Timings

### 7.1 Client animation
- All actors: `PlayScene` makes a "move tick" every >= 100 ms (`PlayScn.pas:955-961`). On each tick `Move()` advances walk/run actors by exactly 1 frame (2 for other actors with >= 2 queued msgs), resets `m_boLockEndFrame`, and `Shift` is evaluated (`PlayScn.pas:974-981`, `Actor.pas:2637-2786`).
  Walk/run `ftime` is NOT used (`THumActor.Run` returns early for WALK/RUN, `Actor.pas:3586-3596`). Therefore: **6 frames x 100 ms = 600 ms per step, for both walk (1 cell) and run (2 cells).** (`HA.ActWalk.ftime=90` -> 540 ms is not used; `HA.ActRun.ftime=120` not used.)
  Cadence trace: ReadyAction on tick 0 (frame 1 immediately), frame 6 and end on tick 5, next ReadyAction on tick 6 (because `m_boLockEndFrame` blocks `ProcMsg` until the next tick) = 600 ms cycle when the ack has arrived.
- Turn: `SM_TURN` plays the 4 stand frames at `HA.ActStand.ftime = 200` ms (`Actor.pas:3168-3180`, `Run` 3600-3620).
- Idle (`DefaultMotion`): starts 200 ms after the last step ended (`m_dwSmoothMoveTime`), stand frame changes every **500 ms** (hard coded), 4 frames, `frame = 0 + dir*8 + cf` (`Actor.pas:3669-3681, 3485-3502`). Animated map objects: 50 ms ticks.
- Hit frame times etc. are in `HA` (`Actor.pas:76-91`); `frames.ts` already mirrors them.
- HA table (`Actor.pas:76-91`): stand 0/4/4/200, walk 64/6/2/90, run 128/6/2/120, rush-left 128/3/5, warmode 192/1/0, hit 200/6/2/85, spell 392/6/2/60, struck 472/3/5/70, die 536/4/4/120 (start/frame/skip/ftime).

### 7.2 Server interval checks
- Compiled defaults (`M2Share.pas:2119-2121`): `dwRunIntervalTime = 600`, `dwWalkIntervalTime = 600`, `dwTurnIntervalTime = 600`; also `dwActionIntervalTime = 350` (`2142`), `dwStruckTime = 100` (`2134`), `dwDropOverSpeed = 10` (`2112`), `nMaxWalk/Run/TurnMsgCount = 1` (`2107-2110`), `btSpeedControlMode = 0`.
- Config override: `Config.ReadInteger('Setup','RunIntervalTime'...)` etc. (`M2Share.pas:10629-10639`) from `.\!Setup.txt` (`M2Share.pas:1393`). The shipped `MirServer/Mir200/!Setup.txt` sets **`RunIntervalTime=400`, `WalkIntervalTime=400`, `TurnIntervalTime=400`, `ActionIntervalTime=320`, `HitIntervalTime=600`, `MagicHitIntervalTime=600`, `DropOverSpeed=85`, `StruckTime=100`, `SpeedControlMode=0`, `MaxRunMsgCount=1`, `MaxWalkMsgCount=1`, `MaxTurnMsgCount=1`, `OverSpeedKickCount=2`, `KickOverSpeed=0`** (`!Setup.txt:340-355, 623, 745`).
- Check logic: `dwCheckTime = now - m_dwMoveTick` (walk and run share `m_dwMoveTick`; turn uses `m_dwTurnTick`). If `< interval`: `dwDelayTime = interval - dwCheckTime` and the move is re-queued (`SendDelayMsg`) rather than rejected (mode 0). `Inc(m_dwMoveCount)`; if the wait is more than 1/3 of the interval it needs 4 hits before a "reset" (`ObjBase.pas:9523-9550, 9605-9631`). Different consecutive action types (walk after hit etc.) use `dwActionIntervalTime` (`25225-25350`).
- Client cadence (600 ms) is slower than 400 ms and equal to the compiled 600 ms default, so a 600 ms server interval would be on the edge (jitter -> delays), the shipped 400 ms gives slack. INFERRED: use 400 ms (shipped value), or 600 ms minus tolerance.

### 7.3 Client's own throttle
- Next move only when idle (animation done) and `ActionLock` off (needs the server ack) -> in practice one step per `max(600 ms, RTT + 600 ms)` (the next ProcMsg waits for the next 100 ms tick after the ack).
- Extra locks: 1000 ms after FAIL (`ActionFailLock`), 10 s ack timeout (`ServerAcceptNextAction`), `g_dwLastAttackTick` 1000 ms after an attack, 300 ms mouse-hold repeat, `g_dwDizzyDelayTime` (300 ms after RUSH, 1000 ms after BACKSTEP, `Actor.pas:2724,2766`).

---

## Open questions / uncertain

1. **Middle (SmTiles) layer vertical offset.** Delphi draws mid tiles with `nY` starting at `-UNITY` while background starts at `-UNITY*2` (`PlayScn.pas:555 vs 581`), i.e. mid tile is 32 px lower than the background/front-flat tile for the same cell (table 1.3). Crystal draws both at the same Y (`/Users/yinyi/tmp/Crystal/Client/MirScenes/GameScene.cs:10689-10760`) and the existing M0 code uses `y*32` for both. Needs a visual check on a real map in M1 (risk R4).
2. **Hair encoding mismatch and missing libs.** Server sends `hair = m_btHair*2 + gender` in the feature (`ObjBase.pas:20011`), but the client treats `HAIRfeature` as a raw style index and then multiplies by 2 and adds sex (`Actor.pas:3186-3192`), and the character-create UI sends `1 + Random(5)` (`IntroScn.pas:1427`). The pair looks inconsistent. Because we write both ends, define one convention (suggest: feature hair byte = raw style index 0..N, 0 = bald; lib offset `600*(2*style + sex)`). Also `Hair.wil` / `Weapon.wil` were not in the 10 converted M0 libraries; confirm they exist in the Shanda archive and in what format (`Hair.wil` size decides `haircount`; the code comment says 3 styles for an old file).
3. **Walk interval value.** 600 ms (compiled) vs 400 ms (shipped `!Setup.txt`). See 7.2.
4. **Spawn point** is INFERRED from a typo path (section 6); both config sources say `(0, 289, 618)`.
5. **2 px / pick-grid differences** in section 1.4: drawing formula says player origin x=366, `ScreenXYfromMCXY` says 364; mouse picking grid is offset about half a cell from the drawn grid. Use drawing formula for drawing and `CXYfromMouseXY` for picking.
6. **Run landing mismatch.** `ClientRunXY` returns False (so FAIL) if the player moved but landed on a cell different from the requested one; the server position has already changed in that case (desync possible). Our client always requests `cur + 2*dir`, so it should not happen; keep the server strict.
7. `SM_SERVERCONFIG` (5007) body `TClientConf` (`Common/Grobal2.pas:1688-1710`) and `SM_GAMEGOLDNAME` (5008) fields not decoded in detail; not needed for M1.
8. **Account creation / session certificate** (`CM_ADDNEWUSER`, `Certification`) were not traced in full; in a single-server design the "certification" (sessionID >= 2, `RunSock.pas:431`) can be replaced by our own token.
9. **Shadows**: none found in client code; INFERRED not drawn.
10. **Dead/other actor types** (monsters via `MonsterAction` tables, NPCs, `SM_DEATH`, `SM_STRUCK`) are out of M1 scope and not covered here.
11. **`g_boCanRunHuman` default False**: until SM_SERVERCONFIG arrives, other living players block the client's run path check (`PlayScn.pas:2033-2058`). The server also blocks run through living objects (`boDiableHumanRun=0`, `!Setup.txt:218`). Keep both consistent.
