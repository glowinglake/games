# Changban: 1-vs-many action game (approved 2026-12-22)

Zhao Yun, with a sword, fights through Cao Cao's army at Changban at dusk.

- Engine: Godot 4.8, stored in `tools/godot-download`. No system install, no accounts.
- Assets: made in code or Blender, or free downloads that need no account (CC0).
- Look: realistic at battle distance (dusk, fog, fire, helmets). Not Unreal quality.
- Speed target: 60 FPS at 2560x1440 with 300 active soldiers. Always measured, never assumed.

## Milestones
1. Combat test: simple models, full crowd, combos, dodge, musou, hit effects, sound.
2. Realistic look: characters, armor, battlefield, lighting.
3. Full battle: officer Xiahou En, base capture, escape, menus, win and lose conditions.

## Structure (game/scripts)
| File | Job | Depends on |
|---|---|---|
| combo.gd | Attack table and combo state machine | nothing |
| crowd_sim.gd | Soldier AI, separation, hits, physics | nothing |
| crowd_view.gd | Draws all soldiers with one MultiMesh | crowd_sim |
| hero.gd | Hero body, poses, movement, sword trail | combo |
| world.gd | Ground, sky, fog, fires, banners | nothing |
| fx.gd, sfx.gd, hud.gd | Sparks, generated sound, screen overlay | nothing |
| main.gd | Input, camera, hit-stop, rules, bot mode | all |

Rule: at most 3 soldiers attack at the same time (attack tokens).
