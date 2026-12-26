# mir2-web

mir2-web is a browser remake of the Legend of Mir 2 (version 1.76) client and server.
Use it for private play or play on your home network.
The server and the game run on your own computer.

## What you need

- Node 24 or newer.
- A desktop browser: Chrome, Edge, Firefox or Safari.

## Quick start

All converted game assets, maps, sounds, and a pre-populated save database (`data/mir2.sqlite`) are bundled in this repository. After cloning, install dependencies and start the server:

```bash
cd mir2-web
npm install
npm start
```

### Optional: regenerate assets or mid-frames

If you ever need to re-fetch/reconvert assets from scratch, `npm run setup` (requires `bsdtar` and optionally `ffmpeg`) downloads and converts them automatically. To regenerate interpolated animation frames for `技能补帧` and `人物补帧` (in the `F12` panel):

```bash
npm run mid-frames -w @mir2/assets
```

## Play

```bash
npm start
```

1. Open `http://localhost:7000` in your browser.
2. Click 新用户 (New account). Enter an account name and a password. Click 提交 (Submit).
3. Enter the same account name and password on the login panel. Click 提交 (Log in).
4. On the character screen, click 创建人物 (New character).
5. Choose a class and a sex. Enter a name. Click 提交 (OK).
6. Click 开始 (Start). You enter the game.

The first start builds the client. This takes a short time.
Later starts rebuild the client only when the source files change.

Press `Ctrl+C` in the terminal to stop the server.

### Buttons on the login and character screens

The buttons use the original Chinese art.

| Screen | Button | Meaning |
|---|---|---|
| Login | 新用户 | New account |
| Login | 提交 | Log in (Submit) |
| Login | 修改密码 | Change password (not available) |
| Character | 开始 | Start |
| Character | 创建人物 | New character |
| Character | 删除人物 | Delete character |
| Character | 退出 | Exit: asks to log out, then goes back to the login screen |
| Character | 选择 | Select (choose a character) |
| New character | Three job icons | Warrior, wizard, taoist |
| New character | Two sex icons | Male, female |
| New character | 提交 | OK (create the character) |

## The world

You can play these regions and all their dungeons:

| Region | Dungeons |
|---|---|
| 比奇省 (Bichon) | 兽人古墓, 洞穴, 废矿 and its mine floors, 沃玛自然洞穴 |
| 沃玛森林 (Woma forest) | 沃玛寺庙 (Woma temple) |
| 毒蛇山谷 (Serpent valley) | 山谷矿区 (valley mine) |
| 盟重省 (Mongchon) | 祖玛寺庙 (Zuma temple), 石墓, 地牢, 香石墓穴, Sabuk castle |
| 白日门 (Day gate) | 不归路 |
| 丛林迷宫 / 赤月峡谷 (Red-moon canyon) | 赤月峡谷 entrances, square, corridors, 抉择之地, 山谷秘道, 恶魔祭坛, 赤月魔穴 |
| 封魔谷 (Demon-seal valley) | 封魔殿 floors (崎路 to 封魔殿) |
| 苍月岛 (Cangyue island) | 尸魔洞 (Corpse-demon cave), 骨魔洞 (Bone-demon cave), 牛魔寺庙 (Bull-demon temple) |
| 魔龙城 (Demon-dragon city) | 魔龙 suburbs, passes, 魔龙岭, 魔龙谷, 龙源血路, 魔龙血域, 魔龙军营, 魔龙宫殿 |
| 幻境 (Mirage, H001–H010) | 10-floor double-EXP dungeon with classic bosses (enter via 幻境使者 in town) |

Use the 传送员 (Teleporter) NPC to travel between 比奇, 毒蛇山谷, 盟重, 白日门, 封魔谷, 苍月岛 and 魔龙城.
To go to 苍月岛 on foot, talk to 海边老人 (Old man by the sea) on the 比奇 coast. To go to 魔龙城, use 远古比奇传送石
(Ancient Bichon teleport stone) on 苍月岛 at level 40 or higher.

The bottom-left corner shows the map name and your position.

Custom additions not in the original 1.76 game:
- **AI bot heroes (`机器人` button)**: live bots hunt, trade on the market (`寄售`), form guilds, fight 沙巴克 sieges, and defend towns during `怪物攻城`.
- **`刷怪` tab (inside `机器人`)**: refresh all monsters on your current dungeon floor, set **`自动喝药`** (HP/MP auto-potion lines), and toggle **`自动挂机`** (full-map current-map auto-hunt, gold + `>= 1M` loot only, optional low-HP escape).
- **Minimap & `Tab` map**: shows bot dots (white), monster dots (red), gate destinations, and live **boss respawn timers**.
- **Auto Magic Shield (`自动魔法盾`)**: top-right toggle button and `F12` switch for wizards; locks/renews `魔法盾` automatically while still allowing manual casts.
- **Custom items & skills**: `吸血手镯` (melee lifesteal), `地牢逃脱石` (reusable escape stone), and `魔法恢复` (wizard passive that restores `1/7–1/4` of spell damage as MP across levels `0–3`).

If you set up the game before these regions came, run `npm run setup` again. It downloads the new maps and art.

## Play with friends on your network

1. Start the server with `npm start` on your computer.
2. Find the IP address of your computer. On macOS, run `ipconfig getifaddr en0`.
3. Your friends open `http://<your IP>:7000` in their browser.

Your computer and your friends must be on the same network.

## Controls

Mouse:

| Input | Action |
|---|---|
| Left click on the ground | Walk there. Hold the button to keep walking. |
| Ctrl + left click | Run |
| Right click far away | Run toward the point. Hold the button to keep running. |
| Right click within 2 cells | Turn toward the point |
| Left click on a monster | Attack |
| Left click on an NPC | Talk |
| Left click on your own cell | Pick up an item |
| Shift + left click | Attack a player or swing in place |
| Double click on an item in the bag or belt | Use the item |

Keyboard:

| Key | Action |
|---|---|
| F1 to F8 (or free letters) | Cast the skill bound to this key (click a skill in `F11` to bind F1–F8 or a letter key) |
| F9 | Bag |
| F10 | Equipment |
| F11 | Skills |
| F12 | Graphics & smoothing panel (xBRZ/CAS filter, spell/body mid-frames, `自动魔法盾`, debug slow-motion) |
| Z | Pick up an item |
| 1 to 6 | Use the item in the belt slot |
| Enter | Open the chat box |
| ! | Chat to everyone near you (shout) |
| @ | Open the chat box for a command, for example `@AttackMode` |
| / | Whisper to the last player |
| S | Group window |
| G | Guild window |
| M | Change the minimap: off, see-through, solid |
| Tab | Show or hide the map of the whole region (Escape also closes it). Not in the original game. |
| W or T | Ask the player in front of you to trade |
| Ctrl + H | Change the attack mode |
| Ctrl + A | Pets rest (hold their place) or attack (`@Rest`) |
| Arrow up and down | Scroll the chat |
| Page up and Page down | Scroll the chat by 8 lines |

## Settings

Set these environment variables before `npm start`. Example: `MIR2_PORT=7001 npm start`.

| Variable | Default | Meaning |
|---|---|---|
| `MIR2_PORT` | `7000` | Port of the server |
| `MIR2_DB` | `data/mir2.sqlite` | Path of the save file. A relative path starts from the folder where you run `npm start`. |
| `MIR2_DIE_DROP_BAG` | `1` | Human players never lose items on death. AI bots drop 20% of backpack items randomly when `1`; set `0` so bots also keep their bag. |
| `MIR2_BOTS` | `1000` | Initial online AI bot count when the database has none yet (the `机器人` panel saves changes in the database). `0` turns bots off. |
| `MIR2_PATH_WORKERS` | `4` | Worker threads for long bot A* searches (`0` runs them on the main thread). |
| `MIR2_SHOW_HP_BAR` | `1` | Set to `0` to hide the red HP bar over every player, monster and NPC |
| `MIR2_SHOW_HP_NUMBER` | `1` | Set to `0` to hide the HP numbers (`HP/MaxHP`) over every player and monster |
| `MIR2_FREE_TELEPORT` | `1` | Set to `0` so NPC teleports (传送员 and others) cost gold. Not in the original game. |
| `MIR2_EXP_DIVISOR` | `2000` | Every level needs this many times less experience (`1` for original). Not in the original game. |
| `MIR2_SKILL_TRAIN_DIVISOR` | `20` | Every skill level needs this many times fewer training points, at least 10 (`1` for original). Not in the original game. |
| `MIR2_PLAYER_SPEED` | `1.5` | Players walk, run, turn and hit this many times faster (1 to 3). Monsters, spells and NPCs keep their speed. Not in the original game. |
| `MIR2_AUTO_PICKUP` | `1` | Set to `0` to disable picking up items under you without a click. Items you dropped yourself stay on the ground. Not in the original game. |
| `MIR2_AUTO_FIRE_SWORD` | `1` | Set to `0` to disable auto Flaming Sword. While it is on, the 烈火剑法 key turns auto Flaming Sword on and off, recharging 0.5 s after each fire hit for 1 MP (waits while MP is below 8). Test: `MIR2_AUTO_FIRE_SWORD=1 npx playwright test e2e/autoFireSword.spec.ts`. Not in the original game (original: one charge per key press, 7 MP, 10 s lock). |
| `MIR2_MAX_SUMMONS` | `10` | The most summons (变异骷髅 and 神兽 together) a taoist may have. Not in the original game (GeeM2: 1). |
| `MIR2_SUMMONS_PER_CAST` | `2` | How many summons one cast of 召唤骷髅 or 召唤神兽 makes (1 amulet charge per cast), while the limit leaves room. Not in the original game. |
| `MIR2_TAOIST_SPEED` | `2` | Taoists walk, run, turn, hit and cast this many times faster (on top of `MIR2_PLAYER_SPEED`, at most x3 in all), and their summons walk this many times faster. Not in the original game. |
| `MIR2_SUMMON_ATTACK_SPEED` | `3` | Taoist summons (变异骷髅 and 神兽) hit this many times faster (1 to 10) without changing the taoist itself. Not in the original game. |
| `MIR2_SUMMON_DC_MULT` | `5` | Multiplies the attack (DC) of taoist summons (变异骷髅 and 神兽, 1 to 20). Not in the original game. |
| `MIR2_DB_BACKUPS` | `10` | At each start the server copies the database to `data/backups/` and keeps this many copies. `0` turns it off. |

### Browser settings

| Setting | Default | Meaning |
|---|---|---|
| Smooth movement | on | Players, monsters and the map glide every screen frame. Open `http://localhost:7000/?smooth=0` to use the original 8-pixel steps. Open `?smooth=1` to turn it on again. The browser remembers your choice. |
| Mini map mode | hidden | The browser remembers the mini map mode (M key) after logout. The original game starts with it hidden each time. |

## Saves and reset

The server saves all accounts, characters, market listings, guilds and bots in `data/mir2.sqlite`.
A pre-populated `data/mir2.sqlite` ships with this repository so a fresh clone starts with an active world right away.
To start again from zero, stop the server and delete `data/mir2.sqlite` (and any `data/mir2.sqlite-wal` / `-shm` files).
This deletes all accounts, characters and bots.

## Problems

| Problem | Fix |
|---|---|
| The port is in use | Run `MIR2_PORT=7001 npm start`. Open `http://localhost:7001`. |
| `npm start` prints `Missing: ...` | Run `npm run setup`. |
| The download stops | Run `npm run setup` again. |
| The screen is black | Reload the page. Use a current desktop browser. |

## For developers

- Read `docs/HANDOVER.md` first.
- Run `npm run dev` for the client with hot reload (Vite on port 5273). Run `npm run server` in a second terminal.
- Run the full check before you commit:

```bash
npm run typecheck && npm run build && npm run assets:check && npm run assets:scan-map && npm run data:check && npm run scripts:check && npm test && npm run e2e
```

`npm run e2e` starts its own game server on port 7010 and Vite on port 5274, with an empty in-memory database.
It does not use a server you started yourself. If a port is in use, the run stops at once.
To keep a test server running between runs, start it with `MIR2_TEST_HOOKS=1` and set `MIR2_E2E_REUSE=1`.
