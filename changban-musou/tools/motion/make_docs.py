#!/usr/bin/env python3
"""Writes docs/MOTIONS.md from the clips in next/game/data/motions (tables) plus the hand-written parts below.
  python3 -I tools/motion/make_docs.py [preview dir to copy into docs/motions_previews]"""
import glob, json, os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
DIR = os.path.join(ROOT, "next", "game", "data", "motions")
DOC = os.path.join(ROOT, "docs", "MOTIONS.md")
PREV = os.path.join(ROOT, "docs", "motions_previews")

GROUPS = [
    ("Locomotion and idles", lambda n: n.startswith(("idle_", "walk", "run", "strafe_", "march", "crouch_walk", "carry_walk", "start_run", "stop_", "turn_", "combat_step_", "panic_"))),
    ("Air and dodges", lambda n: n.startswith(("jump_", "air_fall", "roll", "dodge_"))),
    ("Hits, stagger, falls, lying, get-up", lambda n: n.startswith(("hit_", "stagger_", "stun_", "knock", "lying_", "getup_"))),
    ("Deaths", lambda n: n.startswith("death_")),
    ("Blocks", lambda n: n.startswith(("block_", "guard_break"))),
    ("Strikes: sword", lambda n: n.startswith("strike_") and any(k in n for k in ("slash", "sword", "lunge", "combo_3", "cross_cut", "heavy", "spin_slash"))),
    ("Strikes: polearm (with `ik` grips)", lambda n: n.startswith("strike_pole")),
    ("Strikes: unarmed (punches, elbow, palm, kicks)", lambda n: n.startswith(("strike_punch", "strike_palm", "strike_elbow", "strike_kick"))),
    ("Strikes: air, ground, ranged", lambda n: n.startswith("strike_")),
    ("Emotes and gestures", lambda n: True),
]

HEAD = """# MOTIONS: captured and keyframed body motion on our 22-bone rig

Owner: motion lead (`tools/motion/**`, `next/game/data/motions/**`). Pipeline details and every spec key: `tools/motion/README.md`.
{count} clips, 30 fps, all retargeted by `tools/motion/retarget.py` from CC0 / CC BY captures (credits at the end, also in `assets/CREDITS.md`).
Index with durations, hit times and speeds: `next/game/data/motions/index.json`. Preview sheets (our rig in colour over the gray source skeleton, green dot = planted foot):
`docs/motions_previews/<name>.png` (stick figure rig). A sample of {hero_count} clips is also rendered on the real skinned hero (zhao_yun with sword; the polearm and spear clips on guan_yu with his glaive, thrust_1 and sweep with `--face hit`; via `tools/preview/pose_sheet.py`): `docs/motions_previews/hero_<name>.jpg`, listed in the tables. Render more with `tools/motion/hero_sheet.py` (see below).

## Using a clip in code (already implemented in `PoseMath.clip` and `PoseMath.clip_pose`)
Every array has `n` entries, `fps` = 30. Pose keys are exactly the keys of `Rig.solve`:
`j` = {pelvis_rot, spine, head, ua_l, la_l, hand_l, ua_r, la_r, hand_r, ul_l, ll_l, ul_r, ll_r} (degrees, rig level: `spine` is the whole spine, `pelvis_rot` separate), `pelvis` = offset
added to the neutral pelvis (0, 0.895, 0), `foot_l/foot_r` = ankle IK targets with `foot_rot_l/r` (root space, planted ankle y = 0.102), `contact_l/r` (0/1, planted),
`travel` = [x_left, z_forward] cumulative root path and `yaw` = degrees cumulative (left = positive), both relative to the clip start; `loop` = the n frames are one period;
`dur` = n/30 for loops and (n-1)/30 otherwise. With `foot_*` present the Rig does leg IK: do not call `ground()`, the pelvis height is already absolute (jumps and crouches included).
`feet_ik: false` (3 clips: panic_run, panic_run_b, run_female) = the foot targets are 8 to 12 cm off what the legs can reach; use the FK leg angles of the clip instead.
Joint angles are Godot YXZ Euler triples chosen for continuity: values beyond +-180 appear when an arm keeps turning (victory, cheer, spins); that is the same rotation, not an error.
`ik` (polearm clips only) = per-frame `grip_r`, `grip_l`, `aim`, `reach` in the same keys and units as move data. `meta.peak` = {hand_l, hand_r, foot_l, foot_r, head: [time s, speed m/s]}: the fastest moment, i.e. the hit time of a strike.
Root motion: loops have a constant velocity (`meta.root_mps`), so a fighter moving at that speed has planted feet that do not slide. If your gameplay speed differs, scale the playback rate by v / `root_mps`.
Foot sliding is solved against the clip's own `travel` and `yaw`: a hit reaction or fall that is played without applying them will slide its feet by design.

## Hero authors: `tools/motion/to_keys.py`
`python3 -I tools/motion/to_keys.py <clip> <t0> <t1> <n> [--speed S | --dur D] [--ik] [--feet] [--hands] [--face hit]` prints `n` move keys (ARCHITECTURE 4.1 format: `t, spin, lift, pose`)
for the clip range, at hero level (spine split inverted), with time scaling. Example: `to_keys.py strike_slash_hr 0.05 0.5 5 --dur 0.4`. Then exaggerate (bigger angles, shorter times) and add the weapon path (`sword`, `hand_r`).
`--ik` adds `grip_r grip_l aim reach` of polearm clips, `--feet` adds foot IK targets. `--face hit` measures `spin` from the body heading at the strongest hand peak instead of the first key: boxing-derived strikes (`strike_pole_thrust_1`, `strike_pole_sweep`, `strike_punch_*`) turn the body 40-60 degrees during the blow and `strike_pole_stab_low`/`strike_thrust_sword` start with a 110-degree wind-up twist, so without it the strike goes sideways. The first key then has a non-zero spin (the hero starts turned).
The note of each strike says where its hit is; the helper prints the hand peak times to stderr.
Check a clip on a real hero mesh (Blender background, no Godot): `python3 -I tools/motion/hero_sheet.py <clip> ... --hero guan_yu [--face hit]` writes jpg sheets to /tmp/motion_hero_sheets.

## Naming and mapping
Locomotion `idle_* walk run run_fast run_b run_back strafe_* march start_run stop_* turn_* combat_step_*`, air `jump_start jump_air jump_land air_fall roll dodge_*`, reactions `hit_* stagger_* stun_loop knockback knockdown_* lying_* getup_*`,
`death_1..8`, `block_raise block_hold block_hit guard_break`, `strike_*`, emotes `victory_* taunt_* cheer_* command_* panic_* defeat_kneel surrender salute bow_greet laugh`. A suffix `_b`, `_c` = another variant, `_l` or `_m` = mirrored.
Hits from the four sides: `hit_f` front, `hit_b` back, `hit_l` left, `hit_r` right (the body jerks away from the blow). Several are made with `react_dir`, which turns the recoil of one capture while the body keeps facing forward.

"""

TAIL = """
## What is real capture and what is not (be honest about it)
* Real optical motion capture: ACCAD (boxing, taekwondo, walks, runs, stances, taunts, victories, lies, falls, gestures), 100STYLE (walking and running styles).
* Hand-keyed game animation (CC0, Quaternius Universal Animation Library 1 and 2): all sword slashes and combos, shield blocks, hit/knockback/death, jump, roll. These are fast and punchy.
* Synthetic parts: `strike_spear_*` use real ACCAD footwork and torso with the hands placed by IK on a shaft that points forward (no capture of a spear exists); `react_add` / `react_gain` recoils on light hits are added by our code on top of a small capture.
* There is NO real sword or spear capture with a free commercial license. Sword and polearm clips use a keyframed sword, or the arm and torso of unarmed capture (punch, lunge) with hands placed on a shaft by IK.
* Retargeting solves the limb directions and torso/head orientation of the source on our proportions (scale by pelvis height). The result is judged only on the stick-figure rig; check the skinned hero with `tools/preview/pose_sheet.py` before shipping a move.

## Credits and licenses
* Open Motion Project by ACCAD / The Ohio State University, CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/). Credit: "Open Motion Project by ACCAD/The Ohio State University". Proof on disk: `assets-src/scout/accad/LICENSE_STATEMENT.txt` and the saved source page `license_page_2026-12-23.html` (the page states: "Open Motion Project by ACCAD/The Ohio State University is licensed under a Creative Commons Attribution 3.0 Unported License"). CC BY 3.0 allows use in a game, also commercial, with credit; the statement is on the web page, not inside the zip files.
* All 23 former CMU clips were replaced on 2026-12-23 with verified CC0 (Quaternius UAL1/UAL2) and CC BY 3.0 (ACCAD) clips; zero CMU clips remain in `data/motions/`.
* The 100STYLE Dataset by Ian Mason, Sebastian Starke, Taku Komura, CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), zenodo record 8127870. Note on disk: `assets-src/scout/100style/LICENSE.txt`.
* Universal Animation Library and Universal Animation Library 2 (Standard) by Quaternius, CC0 1.0. Proof on disk: the `License.txt` inside each pack (`assets-src/scout/quaternius-ual/ual1/Animation Library[Standard]/License.txt`, `.../ual2/Universal Animation Library 2 [Standard]/License.txt`). Both zips came from the OpenGameArt pages of the author by plain GET.

## Sources that are NOT used
* KayKit Character Animations (Kay Lousberg): the GLB files came from a third-party GitHub mirror without a license file, so the CC0 claim cannot be proven. All KayKit clips were removed on 2026-12-23 (`hit_heavy_f` and `stagger_2` were rebuilt from UAL1 and ACCAD), the KayKit extraction cache and code were deleted, and the credit line was removed. The GLBs stay under `assets-src/scout/kaykit-animations/` marked NOT USED.
* itch.io: one anonymous POST was sent to `quaternius.itch.io/universal-animation-library-2/download_url` while looking for the UAL2 download. Agent Guard flagged it. The answer was a one-time download address that I did NOT fetch, and I made no further itch.io request. No file used in this project came through that request: UAL1 and UAL2 come from OpenGameArt (plain GET), ACCAD from accad.osu.edu, 100STYLE from zenodo (range requests).
Each clip file carries `src`, `license` and `credit`.
"""

GOOD = "victory_1 victory_2 cheer_1 taunt_2 salute bow_greet command_4 surrender panic_idle defeat_kneel idle_look carry_walk idle_sit_down idle_sit_talk " \
       "walk run_fast getup_back strike_kick_round death_2 death_5 knockdown_back roll block_hold dodge_f stun_loop strike_combo_3 strike_pole_overhead " \
       "strike_pole_thrust_2 strike_pole_thrust_3 hit_f hit_head hit_heavy_f stagger_1 idle_1h".split()
OKAY = {"strike_pole_thrust_1": "reads as a diagonal poke; use `--face hit`", "strike_pole_sweep": "turns about 50 degrees; use `--face hit`",
        "strike_spear_thrust_1": "shaft forward, synthetic hands, body stays boxer-bowed", "strike_spear_thrust_2": "as thrust_1, slower step",
        "strike_spear_lunge": "as thrust_1, deeper step", "stagger_2": "backward stumble, arms thrown out, reads from far away",
        "strike_pole_stab_low": "starts with a 110 degree wind-up twist, then a deep lunge, shaft forward and down",
        "strike_thrust_sword": "starts with a 110 degree wind-up twist, then a dash and lunge", "cheer_3": "plays in place (root travel and turn removed)"}
WEAK = {"victory_4": "judged weak by the emote helper", "taunt_4": "judged weak by the emote helper", "command_1": "judged weak by the emote helper",
        "laugh": "judged weak by the emote helper", "strike_elbow": "not for main strikes", "strike_cross_cut": "not for main strikes",
        "strike_palm": "not for main strikes", "strike_slash_dl": "not for main strikes", "strike_slash_hr": "not for main strikes: very deep lunge and a wide sweep",
        "run_female": "weak: moves little and has no usable foot targets (`feet_ik` false)", "jump_air": "weak: nearly static pose",
        "air_fall": "weak: nearly static pose", "strafe_run_l": "weak: moves only 1.4 m/s", "strafe_run_r": "weak: moves only 1.4 m/s",
        "panic_run": "moves only 1.7-2.8 m/s: scale playback by v / `root_mps` when soldiers flee faster"}

def judgement(n, c):
    out = []
    if n in WEAK: out.append("**weak**: " + WEAK[n])
    elif n in OKAY: out.append("**ok**: " + OKAY[n])
    elif n in GOOD: out.append("**good**")
    if n.startswith("strike_") and c["pelvis"][0][1] < -0.25:
        out.append("starts already in the wind-up of another move (pelvis %.0f cm low at frame 0): blend in from the guard pose" % (-c["pelvis"][0][1] * 100))
    if c.get("feet_ik") is False: out.append("`feet_ik` false: skip foot IK")
    return ". ".join(out) + ("." if out else "")

def main():
    clips = {}
    for p in sorted(glob.glob(os.path.join(DIR, "*.json"))):
        if p.endswith("index.json"): continue
        c = json.load(open(p)); clips[c["name"]] = c
    if len(sys.argv) > 1:
        os.makedirs(PREV, exist_ok=True)
        for f in glob.glob(os.path.join(sys.argv[1], "*.png")):
            if os.path.splitext(os.path.basename(f))[0] in clips: shutil.copy(f, PREV)
    nh = len([f for f in os.listdir(PREV) if f.startswith("hero_")]) if os.path.isdir(PREV) else 0
    out = [HEAD.replace("{count}", str(len(clips))).replace("{hero_count}", str(nh))]
    used = set()
    for title, fn in GROUPS:
        names = [n for n in sorted(clips) if n not in used and fn(n)]
        if not names: continue
        used.update(names)
        out.append("\n## %s (%d)\n" % (title, len(names)))
        out.append("| clip | s | loop | m/s | hit s | source (frames, speed) | what it is, best use | sheet |")
        out.append("|---|---|---|---|---|---|---|---|")
        for n in names:
            c = clips[n]; m = c["meta"]; pk = m.get("peak", {})
            best = max(pk.items(), key=lambda kv: kv[1][1]) if pk else None
            hit = "%.2f" % best[1][0] if best and n.startswith("strike_") else ""
            j = judgement(n, c)
            note = ((j + " " if j else "") + c.get("note", "") + (" **Use:** " + c["use"] if c.get("use") else "")).replace("|", "/").replace("\n", " ")
            fr = m.get("src_frames", ["", ""])
            src = "%s [%s-%s] x%.2f" % (c["src"], fr[0], fr[1], m.get("speed_factor", 1.0))
            sheet = "docs/motions_previews/%s.png" % n if os.path.exists(os.path.join(PREV, n + ".png")) else ""
            if os.path.exists(os.path.join(PREV, "hero_%s.jpg" % n)): sheet += " , on the real hero: docs/motions_previews/hero_%s.jpg" % n
            out.append("| %s | %.2f | %s | %.1f | %s | %s | %s | %s |" % (n, c["dur"], "yes" if c.get("loop") else "", m.get("root_mps", 0), hit, src, note, sheet))
    out.append(TAIL)
    open(DOC, "w").write("\n".join(out))
    print("wrote", DOC, len(clips), "clips")

if __name__ == "__main__":
    main()
