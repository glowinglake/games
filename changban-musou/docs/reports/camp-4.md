# camp-4 report: hefei (section 7) and dingjun (section 8), 2026-12-23

Files: next/game/data/campaigns/hefei.json, dingjun.json (data only). Tests I added: tools/check/tests/camp4_flow.gd (real Director, mock crowd), camp4_autoplay.gd (real BattleCore, boosted bot).

## What is special
- hefei (Zhang Liao, 800 against 100000): rain dawn, counted reserve (ally_reserve 800 shown as a count), clock that resets at each step, gate pressure (garrison 30 at the East Gate, `base_lost` only until the mound), palisade with two breaches, optional Siege Park that stops the ladder waves, Wu flank officers (bonus clock reset), time skip (fade), ford and bridge with Sun Quan leaving by `leap`, Li Dian down = morale hit, not a loss. Last fight: defeat Sun Quan at the ford, 120 s defend_base.
- dingjun (Huang Zhong, hold then strike): hold the hill, Fa Zheng guardian to protect, three assaults, red flag signal, then buff zones, field fire on the north fence, squad orders (camp_half advances), camp gate opens, Xiahou Yuan boss (charger) with a stroke at the end (morale -1), Zhao Yun cameo. `base_lost` hill camp only until o2.

## Verified by tool
- validate_data.py --only campaigns --campaign hefei dingjun: 0 errors, 26 warnings (all unread-param / unknown-key for the DIRECTOR.md [new] forms; grep shows director.gd reads delay, cond, hp_floor and zones, so the checker list is behind; `leap`, `speed`, buff keys not grepped).
- Real BattleCore autoplay (camp4_autoplay.gd, win, boosted bot): final data: hefei VICTORY 417-462 s (two runs), rank A, 312 K.O.; dingjun VICTORY 322 s, rank A, 203 K.O. (par 400 / 380). 0 director warnings. Same data gave different times on different runs (other agents change the engine meanwhile); earlier data gave hefei 383-686 s and dingjun 461-593 s.
- Idle and dead modes, real engine: hefei idle = defeat base_lost 28 s; dead = player_dead 23 s; dingjun idle = base_lost 45 s (earlier player_dead 178 s); dead = player_dead 23 s. All PASS.
- Bugs found by the runs and fixed: (1) hefei clock was re-armed by killing a flank officer after the mound (timer defeat at 304 s): e05 now has cond `!o3.done`. (2) hefei encirclement of 90 soldiers at once: now 72, one group every 2 s; o4 needs 50 K.O. (3) dingjun o6 got `fallback_after` 540 (boss that heals cannot block the win).
- camp4_flow.gd (real Director, mock crowd), both campaigns: scripted win, every main objective, every event fired (allowed: ladder waves the Siege Park stops, South Ferry, Li Dian down), no data warnings, lower-bound length 5.0 / 4.7 min, idle loses by timer, player death loses, teleport/strange orders do not crash.
- Engine screenshots (tests/tour.gd, windowed): dingjun briefing (objectives, officers, map) and battle start (palisade, Wei camp gate, banners, dialogue names with seals); hefei rain dawn start (readable after sun 0.9 -> 1.9). Found and fixed: willow on the player start (camera in the fronds), raw hero ids as speaker names (now dicts with name_cn), generic officers without name_cn.
- conflicts.py (my script, points against kit footprints): hefei 1 benign (wu_reserve base inside its own camp), dingjun 0.

## Only read / not verified
- Not seen in the engine: buff zones, field fire, `leap`, squad garrisons, `reserve_*` HUD, camera fade cut, weather wind (the Director emits them; I did not check the world/engine side). Not seen: hefei ford, bridge, time skip; dingjun north gate, boss fight, signal flag.
- Human length and difficulty: bot only. A bot with 3x damage finishes in 7-8 min (hefei) and 5.4 min (dingjun; the 200 s hold alone gives a floor of about 4.7 min); a human is slower. A plain bot (1x damage, no guard or dodge, mode `hard`) dies in hefei at 147 s (encirclement) and in dingjun at 265 s (boss), but the same bot also dies in changban at 229 s, so it says little about a human. No human playtest.
- Boss heal loop: no `retreat_hp` key exists, so Xiahou Yuan retreats at 10 percent and heals; the boss fight lasted 316 s in one autoplay run (up to 630 s in another). Safety net: o6 `fallback_after` 540 s completes the objective by itself. Weak point.
- Run-to-run length changes a lot after small data or engine changes (hefei 383 to 686 s). The bot takes the Siege Park at 57-90 s in some runs and at 123-195 s in others, which cancels the ladder waves.
- Generic officers use donor hero models by weapon keyword. Same look for player and foe when the player kingdom equals the foe kingdom is open (see requests.md).
- tools/check/gdsim.py did not exist; the flow test ran in real Godot via tools/godot.sh.

## Requests (also in docs/reports/requests.md)
checker: accept DIRECTOR.md forms and `enemy_kingdom`. engine: `OfficerAI.order` gets a Vector2 where a Dictionary is expected (battle_core.gd:871); merge `start` and `bases` into the map block for scatter `center`; hero-id speaker names. ai: `retreat_hp` officer key.
