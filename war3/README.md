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

## Lighting and graphics

**High** is the default. Moving cloud shadows, soft sunlight, contact shading, mist, torchlight and spell flashes follow the 3D scene. The river picks up bridge shadows and moonlight. The camera softens distant scenery more in the menu than in battle. Unit labels, selection markers and commands stay sharp.

Use **Ultra** for additional multisampling on a fast GPU. **Medium** skips light shafts and drifting motes. **Low** skips the offscreen effects, shadow maps and local lights.

[Daylight](docs/day.jpg) · [Night](docs/night.jpg) · [Hero spell](docs/strike.jpg)

## First battle

Three workers start gathering gold and timber. Select the barracks northeast of your castle and queue swordsmen and archers. Build a farm with a worker before you run out of supply. The first enemy wave mobilizes at 90 seconds. The rival spends its income on raids and redirects reinforcements when you threaten its base. Attacking its workers or destroying its barracks limits later waves.

Two orange markers on the minimap indicate neutral camps. Clear one to earn a skill point through combat XP, 120 gold and a healing potion. The hero starts with one point. Upgrade Smite for +40 damage, Mend for +55 healing, or War Cry for four extra seconds per rank. A day lasts 200 seconds including night, when allied vision shrinks by 26%. Terrain outside sight is dimmed. Enemy structures remain marked, while moving enemies disappear.

Research siegecraft at the citadel for 160 gold and 90 timber. After 15 seconds, you can build ballistas at the barracks. They outrange towers and deal quadruple damage to buildings. Escort them with swordsmen and archers.

Select the army with F2. Press A, then click the ground across the river to advance and fight. Crossing at either bridge works. Right-clicking an enemy focuses the group on that target. Heroes gain levels from kills and return at home 20 seconds after falling.

| Control | Action |
| --- | --- |
| Left click / drag / Shift-click | Select a unit, group or structure and adjust the group |
| Right click | Move, attack, gather, build, repair or set a rally point |
| Arrow keys / middle drag / minimap | Move the camera |
| Mouse wheel or Page Up / Page Down | Zoom and tilt the perspective camera |
| [ or ] / Space | Rotate / reset camera at home |
| Shift + right click | Queue a waypoint or target |
| F1 / F2 | Find hero / select all combat units |
| Ctrl + number / number | Assign / recall a group |
| M / A / S / H | Move / attack-move / stop / hold |
| Q + click / W / E | Area strike / nearby healing / army attack speed |
| Hero T / Y / U | Upgrade Q / W / E respectively, up to rank 3 |
| Hero R | Drink a potion for up to 240 HP |
| Citadel B / barracks B | Research siegecraft / train a ballista |
| Worker F / T / B | Place a farm, tower or barracks on open western ground |
| Citadel W / barracks G or A | Recruit a worker / swordsman or archer |
| R / X at a production building | Set rally point / refund last queued unit |
| Esc | Cancel targeting, close a dialog or pause |
| X in replay | Cycle 1×, 2× and 4× playback |

**Menu → Save game** writes one local save. Finishing or leaving a battle records the last replay separately. Settings, save and replay live in browser storage for the current origin. Replays use tick-stamped orders and depend on the simulation version. The 3D version stores saves and replays separately from the previous 2D prototype because neutral camps and new simulation rules change deterministic playback. Previous browser data is left intact. There is one map and one relaxed AI opponent.

## Verify

```sh
npm run typecheck
npm test
npm run build
```

Start the dev server at http://127.0.0.1:5173 with `npm run dev -- --host 127.0.0.1`. With Google Chrome installed, run `npm run e2e` from a second terminal. It uses an isolated Playwright profile. Screenshots are written to the temporary directory. With the same server running, `npm run test:lighting` captures fixed cameras at different zoom levels, checks WebGL errors and compares brightness across spell casts, day, night and graphics presets. It writes `/tmp/ember-light-*.jpg` for visual review.

## Source and media

- `src/game.ts` runs combat, production, the rival economy and command history at 20 ticks per second. `src/navigation.ts` shares the river geometry and crossings with the terrain generator.
- `src/view.ts` manages the perspective camera, 3D picking, rendering and minimap. `src/scene/` builds indexed 3D models, articulated fighters, instanced trees, blended ground materials, fog of war and animated water. The minimap, labels and tactical markers use a 2D overlay. `src/main.ts` handles the menus, input, replay and battle HUD. `src/preferences.ts` handles settings and audio.
- [ART.md](ART.md) lists the built-in image generation prompts and atlas files. The two supplied recordings guided the menu, palette and settlement designs. The new texture atlases supply eight materials to the 3D meshes. The legacy illustrations are used only in the UI. The battle mechanics and combat interface are original additions.
- `public/emberfall.mp3` is an edited loop from the supplied IMG_1310 2.MOV audio, combining 0–12.3 and 46–90 seconds with a crossfade, high-pass filtering and level adjustment. The phone recordings themselves are outside the project. Short action effects use Web Audio.
