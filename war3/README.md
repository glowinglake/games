# 烬落 · Emberfall

A 3D single-player fantasy RTS for desktop browsers with WebGL 2. Destroy the enemy keep on the eastern bank while protecting your citadel. The game starts in Chinese, like the supplied menu footage. The English button at the bottom of the panel changes the whole interface.

![Emberfall 3D settlement, captured in Chrome](docs/settlement.jpg)

## Run

Use Node 24+ and npm.

```sh
npm ci
npm run dev
```

Open the local URL printed by Vite. Pick one of four portraits and press **遭遇战 / Skirmish**. The browser starts audio on the first interaction. The tutorial uses the same skirmish with on-screen prompts.

### Cursor lock and window size

Enable **锁定鼠标 / Lock cursor** before starting a match, or enable it under **F10 → Settings**. The browser captures the mouse when you start or resume play. Push against an edge to pan continuously, even with another monitor beside the game. **Esc** releases the mouse and pauses play. Click **返回 / Back** to resume and lock again. While locked, use right-click to cancel targeting and the return arrow to leave a command submenu.

For a smaller play area, choose **小窗口 / Play in frame** or open `/frame.html`. Drag the lower-right corner while the mouse is free. The game uses the frame edges for scrolling. Choose **铺满标签页 / Fill tab** on the main menu to return to the full tab. Both sizes share settings, saves and replays. Cursor lock is optional and requires browser support for Pointer Lock.

During locked play, the game limits how many 3D frames can wait on the GPU. If rendering falls behind, it reduces extra 3D rendering resolution on high-density displays. The HUD, labels and cursor retain their resolution. Resizing, changing quality or returning to the menu resets this adjustment. With Vite on port 5173 and Chrome installed, `npm run benchmark:cursor` estimates the delay from a cursor update to the next presented animation frame.

## Lighting and graphics

**High** is the default. Moving cloud shadows, soft sunlight, contact shading, mist, torchlight and spell flashes follow the 3D scene. The river picks up bridge shadows and moonlight. The camera softens distant scenery more in the menu than in battle. Unit labels, selection markers and commands stay sharp.

Use **Ultra** for additional multisampling on a fast GPU. **Medium** skips light shafts and drifting motes. **Low** skips the offscreen effects, shadow maps and local lights.

[Daylight](docs/day.jpg) · [Night](docs/night.jpg) · [Hero spell](docs/strike.jpg)

## Factions & Opening

[Orc settlement](docs/orc.jpg) · [Night Elf settlement](docs/nightelf.jpg)

Choose **Humans**, **Undead**, **Orcs**, or **Night Elves** and a starting hero before pressing **遭遇战 / Skirmish**. All four factions start with 1 main hall and 5 idle workers (500 Gold / 150 Lumber / 5/12 Food, No Upkeep). Humans face Undead. Orcs face Night Elves. You can play either side of either matchup. The first hero is free and hall upgrades unlock a second and third hero slot.

- **Human Alliance:** Peasants gather gold and lumber and power-build together (extra Peasants accelerate construction). Build Farms, Barracks, Lumber Mill, Blacksmith, Scout Towers (→ Guard / Cannon / Arcane Tower), Altar of Kings, Arcane Vault, Arcane Sanctum, Workshop, and Gryphon Aviary. Summon up to 3 of the 4 Heroes (**Paladin**, **Mountain King**, **Archmage**, **Blood Mage**) with 16 spells, 16 upgrades, and Arcane Vault items.
- **Undead Night Court:** Gravetenders channel gold continuously at a Gold Mine, haul lumber from Timber Groves, and start self-completing building rituals so they can leave immediately once construction begins. Night Courts and Graveyards emit healing ritual ground (4 HP/s within 180 / 125) and Undead units see farther at night. Nearby ground deaths grant **Souls** (up to 12), spent on **Raise Shades** (`V`), **Feast** (`V`), **Wail** (`V`), or refilled via the **Soul Jar** at the Night Market. Summon up to 3 of the 4 Lords (**Bone Regent**, **Rime Queen**, **Lamplighter**, **Dusk Huntress**) with 16 spells across all 11 matching structures (Ossuary, Deadwood Mill, Ember Forge, Watchstones, Altar of Echoes, Night Market, Dirge Chapel, Boneworks, Dragon Tomb) and 16 upgrades.
- **Orcs · Cinderjaw Clans** — Send Haulers to gather wood for Fury. Each timber delivery earns 1 Fury, and a troop hitting an enemy building earns 2 gold and 1 Fury. Build an Oath Pyre for **Redmane**, **Storm Mother**, **Packmaster** or **Kilnsmith**. Use `V` on a Cleaver, Wolf Rider or Camp to spend 2 Fury on War Drums for 9 seconds. An Oath Pyre or Bonemender can spend 3 to summon two Ember Wolves for 22 seconds. The Caravan sells a Hunting Horn that grants 3 Fury and speeds up nearby attacks.
- **Night Elves · Starbough Enclave** — Send Sparks to gather lumber directly at groves. Starbough Trees and Dew Pools generate Dew on a shared timer every 18 seconds by day and every 8 seconds at night. At night your troops see farther and recover 3 HP per second while disengaged. Build a Moon Dais for **Starling**, **Briar Sage**, **Lunarch** or **Vesper**. Use `V` at a Tree, Dew Pool or Bloomkeeper to spend 2 Dew on healing and mana. Longbows and Starseers can spend 3 on Briar Net to bind enemy troops. The Bower sells a Dew Vial that restores 80 hero mana and grants 3 Dew.

Fury and Dew each cap at 12. Both factions have three hall tiers, eleven build options, sixteen research paths, and upgrades for their watchtowers. In Classic controls use `F8` for an idle worker, then `B` → `A` for the hero altar, `B` → `B` for infantry and `B` → `F` for food. Press `F9` for the selected faction’s guide.

Neutral orange camps on the minimap drop gold, XP, and healing/mana potions. A day lasts 200 seconds; Human sight shrinks at night while Undead sight grows.

## Controls & Hotkeys

Toggle **Classic** or **Grid (QWER/ASDF/ZXCV)** in Settings.

| Control | Action |
| --- | --- |
| Left click / drag / Shift-click | Select a unit, group (up to 12) or structure |
| Right click | Move, attack, gather, build, repair or set a rally point |
| Arrow keys / screen edge / middle drag / minimap | Move the camera |
| Mouse wheel or Page Up / Page Down | Zoom and tilt the perspective camera |
| `[` or `]` / Space | Rotate / reset camera at home |
| Shift + right click | Queue a waypoint or target |
| F1 / F3 / F4 / F2 | Select primary / 2nd / 3rd hero / all combat units |
| F8 / `.` | Cycle idle workers |
| Tab / Shift + Tab | Cycle forward / backward through subgroups |
| Ctrl or Option + click / double-click | Select matching units or buildings on screen |
| Ctrl or Option + 0–9 | Assign or replace a group of up to 12 troops or matching buildings. Use Option if macOS reserves Ctrl for Spaces. |
| Shift + number | Add the current selection to a group |
| Number or group portrait | Recall a group. Press or click twice to center the camera. |
| Right-click a group portrait | Clear the group without giving orders |
| M / S / H / A / P | Move / Stop / Hold / Attack-move / Patrol |
| Worker B / R / G | Build Structure menu (11 buildings) / Repair or Ritual / Gather |
| Main hall P / U / Y | Train worker / Upgrade hall tier (I → II → III) / Rally point |
| Hero O / Q / W / E / R | Abilities submenu / Cast spells |
| Orc V | War Drums or Wolf Totem |
| Night Elf V | Dewspring or Briar Net |
| Undead V | Spend Souls (`Raise Shades`, `Feast`, `Wail`) |
| Numpad 7/8/4/5/1/2 | Use hero inventory slots |
| F9 / F10 / F11 / F12 | Quests & Guide / Menu / Allies & Intel / Battle Log |
| Esc | Cancel targeting, submenu, construction/queue or pause |
| X in replay | Cycle 1×, 2× and 4× playback |

**Menu → Save game** writes one local save (preserving faction and command history). Finishing or leaving a battle records the last replay separately. Settings, save and replay live in browser storage for the current origin. There is one map and one relaxed AI opponent.

**Save compatibility** — Both saves and replays reconstruct the game from tick-stamped orders. Emberfall refuses unversioned recordings and recordings from a different simulation version. A failed load leaves the stored data intact. The next save replaces the save slot, and finishing or leaving a new match replaces the replay slot. Bump `RULESET_VERSION` in `src/simulation/entity.ts` when a rules change could alter the outcome of an existing command log.

## Verify

```sh
npm run typecheck
npm test
npm run build
```

Start the dev server at http://127.0.0.1:5173 with `npm run dev -- --host 127.0.0.1`. With Google Chrome installed, run `npm run e2e` from a second terminal (covers all four factions, live portraits, save/load/replay, and compact 1024×600 layout). With the same server running, `npm run test:lighting` captures fixed cameras including the Night Court, Cinderjaw and Starbough rosters (`/tmp/ember-light-court.jpg`, `/tmp/ember-light-orc.jpg`, `/tmp/ember-light-nightelf.jpg`), checks WebGL errors, and compares brightness across spell casts, day, night and graphics presets.

### Performance checks

Run `npm run benchmark:movement` in Node to compare unit separation against the previous all-pairs implementation for spread-out and clustered armies. The unit tests also check that unit coordinates match exactly over successive ticks, including when the simulation reuses buffers.

Run `npm run benchmark` with Chrome and the same Vite server. It measures the opening, 24 nearby soldiers, an offscreen army, and a wide view on High at 1440×900 with a 2× display scale. Each scene gets 14 warm-up frames and 100 measured frames. Close other GPU-heavy apps for consistent comparisons.

The report separates browser frame intervals from CPU time spent submitting the scene and picking the Town Hall. It also times a 12-unit cross-river order through its first simulation tick and checks that a moving worker stays selectable. Frame timing varies with hardware and background load.

The renderer interpolates consecutive simulation ticks, including unit markers. This adds up to one tick (50 ms at normal speed) of visual delay. Commands, combat and replay timing use the authoritative simulation state. Distant grass and tree branches use less detail in the camera view.

## Source and media

- `src/game.ts` exposes the simulation API. `src/simulation/game.ts` coordinates 20 ticks per second. The other modules in that folder handle commands, combat, movement, construction, production, AI and replay. Keep these modules and `src/navigation.ts` independent of the DOM, Three.js and audio.
- `src/factions/` defines units, abilities, heroes, upgrades and combat rules. A unit’s `kind` is its shared role in orders and production. Its `unitId` identifies the faction unit, so a Bone Titan and a Phoenix can have different stats and movement. The `faction` of each entity determines its roster and abilities. Use `changeRole` for transformations and `skillsFor` for unit commands and targeting.
- `src/main.ts` wires up the session and frame loop. `src/input/` translates keyboard and pointer events into orders. `src/ui/` handles selection, menus, the HUD, command cards and inventory. Settings live in `src/preferences.ts` and browser audio in `src/audio/`.
- `src/view.ts` coordinates rendering. `src/scene/` contains the camera, picking, models, animation, lighting, fog of war and overlays, including the minimap.
- [ART.md](ART.md) lists the built-in image generation prompts and atlas files. The two supplied recordings guided the menu, palette and settlement designs. The new texture atlases supply eight materials to the 3D meshes. The legacy illustrations are used only in the UI. The battle mechanics and combat interface are original additions.
- The browser loops [The Watchfires](public/emberfall.mp3), a 3:55 stereo orchestral score. Short action effects use Web Audio.

### Editing the music

Import [Watchfires.mid](music/Watchfires.mid) with its tempo map and place [Opening.flac](music/Opening.flac) at the start of bar 1 without time stretching. The MIDI has 19 instrument tracks plus a conductor track with tempo changes and section markers. The two cello tracks share a channel, as do the two horn tracks. The glockenspiel and tremolo strings alternate on channel 14 using program changes. Both editing files stay outside the browser build.

The opening combines an arrangement of the theme with 35.45 seconds of the previous loop, starting at 18.33 seconds. That loop came from the supplied `IMG_1310 2.MOV`. The recording has been filtered to reduce hum. A sustained violin note connects the last bar of the recording to the cello melody over pipe organ chords. The oboe echoes the opening phrase as the march begins. Brass, strings and organ bring the theme back at bar 65.

| Time | Bar | Section |
| --- | ---: | --- |
| 0:00 | 1 | Ashes at Dawn |
| 0:43 | 17 | The Riders of the Pass |
| 1:21 | 33 | River Glass |
| 2:09 | 49 | The Siege |
| 2:48 | 65 | The Banners Rise |
| 3:31 | 81 | Homeward |

The game mix uses individual instrument samples from [Versilian Studios Chamber Orchestra Community Edition](https://github.com/sgossner/VSCO-2-CE) (CC0), layered brass and strings, and stereo hall reverb. The end of the reverb carries into the opening. MIDI playback depends on the instruments in your editor. The MP3 includes the complete mix.
