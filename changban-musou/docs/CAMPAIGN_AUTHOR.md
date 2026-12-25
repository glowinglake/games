# Campaign author guide
You turn one brief from docs/CAMPAIGNS.md into a finished, shippable campaign. Read docs/ARCHITECTURE.md (all rules; Godot only through tools/godot.sh from 01:00), docs/MAP_KIT.md, docs/INTERFACES.md, docs/SOUND_KEYS.md.
File you own: `next/game/data/campaigns/<id>.json`. If the map kit or the Director lacks something, ask its owner (world, ai).

Steps
1. Map: theme, size, terrain, walls, gates, landmarks, props, light, weather. Draw it as a top-down image with a small Python script of your own in tools/check/tests or /tmp, LOOK, and check scale: 25-60 s to run between main places, open arenas of 18 m radius or more for big fights, no dead ends, no unreachable places.
2. Battle flow: a clear first goal within 10 seconds, a fight within 15 seconds, a surprise about every 90 seconds, a mid-battle turn, and a strong last fight. Length for an average player: 6-12 minutes.
3. Officers, bases, waves, morale, and allies as in the brief. The unique idea of the campaign must matter for victory.
4. Story: short lines, at most 90 characters each, with character. Historical facts correct. Intro and both endings.
5. Difficulty fits the order number. All 30 heroes must be able to win in free battle.
6. Checks: validate_data.py clean; gdsim run of the whole campaign with a scripted player: every objective and event triggers, victory and defeat are both reachable, no soft lock if things happen in a strange order; after 01:00, one engine run with screenshots.
Report at most 15 lines: what is special, simulated length, K.O. count, checks passed, known weak points.

## Data check is ready
`python3 tools/check/validate_data.py --partial --campaign <id>` checks only your campaign. Zero errors before you finish.

## Rule for fallback_after (03:15, lead)
`fallback_after` completes an objective by itself. Use it ONLY for objectives that depend on somebody else (escort, an officer who must walk, a mechanic that can fail). Never for `defeat`, `capture`, `defend_base`, or a `reach` of the player: otherwise a player wins by waiting, also against the final boss. If such an objective takes too long, fix its cause: HP, healing, distance, marker. Each win report must say which objectives were completed by fallback (`director.fallbacks_used`).
`tests/autoplay.gd` plays the campaign again since 03:15; use `--free` for Free Battle.
