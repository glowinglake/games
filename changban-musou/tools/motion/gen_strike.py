# HISTORICAL: this table produced the first version of clips/strike.json (written by the strike helper).
# strike.json was edited by hand afterwards (notes, polearm options, new clips): do NOT re-run this script over it.
# Generates /Users/yinyi/changban-musou/tools/motion/clips/strike.json (spec) from the table below.
# Hit times in notes are filled from the outputs of the previous run (meta.peak).
import json, os, sys
OUT = "/Users/yinyi/changban-musou/tools/motion/clips/strike.json"
MOT = "/Users/yinyi/changban-musou/next/game/data/motions"
C = []
def add(name, src, hit, note, use, tags, **kw):
    d = {"name": name, "src": src}; d.update(kw)
    d["tags"] = ["strike"] + tags; d["_hit"] = hit; d["_note"] = note; d["use"] = use
    C.append(d)

# ---------------- sword, weapon arm = right ----------------
add("strike_slash_hl", "ual2:Sword_Regular_B", "hand_r",
    "Horizontal backhand cut: starts at the left, sweeps across to the right side, big follow-through turn to the right.", "light sword cut from the left", ["sword","slash"], hold_end=0.2)
add("strike_slash_hr", "ual2:Sword_Regular_B", "hand_r",
    "Horizontal forehand cut from the right across to the left. Capture played backwards (follow-through becomes the wind-up).", "light sword cut from the right", ["sword","slash","reversed"], reverse=True, hold_end=0.15)
add("strike_slash_dr", "ual2:Melee_Hook", "hand_r",
    "Diagonal downward cut from high on the right, forward lunge, ends low.", "diagonal cut from the right", ["sword","slash"])
add("strike_slash_dl", "ual2:Sword_Regular_A", "hand_r",
    "Diagonal downward cut from high on the left to low right. Capture of the rising cut played backwards.", "diagonal cut from the left", ["sword","slash","reversed"], reverse=True, hold_end=0.15)
add("strike_slash_up", "ual2:Sword_Regular_A", "hand_r",
    "Rising diagonal cut from low right up to high left, body turns left.", "rising cut", ["sword","slash"], hold_end=0.2)
add("strike_slash_overhead", "ual2:OverhandThrow", "hand_r",
    "One-hand overhead chop: arm goes up and back, then chops down in front with a big step.", "single overhead chop", ["sword","slash"], frames=[0,24])
add("strike_thrust_sword", "ual2:Sword_Dash_RM", "hand_r",
    "Dash into a deep lunge with the sword arm fully extended forward (thrust). Root travels about 3 m.", "lunging thrust", ["sword","thrust"], frames=[0,34], root="exact")
add("strike_lunge_slash", "ual1:Sword_Attack_RM", "hand_r",
    "Wide wind-up, long forward lunge (about 1.4 m) with a downward diagonal cut, then recover.", "long lunge cut", ["sword","slash","lunge"], frames=[3,36], root="exact")
add("strike_spin_slash", "ual2:Sword_Regular_Combo", "hand_r",
    "Leap and full turn (yaw shows about 340 deg) ending in a low lunge cut. Third cut of the UAL combo.", "spinning cut", ["sword","slash","spin"], frames=[24,62])
add("strike_combo_3", "ual2:Sword_Regular_Combo", "hand_r",
    "Three-cut chain: rising cut, horizontal back cut, leaping spin cut. Sped up from 3 s.", "three-cut light chain", ["sword","combo"], frames=[0,58], speed=1.55)
add("strike_heavy_overhead", "ual1:Sword_Attack", "hand_r",
    "Slow, big wind-up (arms wide and high), then a two-handed overhead chop with the shaft; same capture as strike_pole_overhead, slowed down.", "heavy two-handed chop", ["polearm","heavy","overhead"], frames=[3,30], speed=0.8, hold_start=0.1, polearm={"rear":"r"})
add("strike_cross_cut", "ual1:Sword_Attack", "hand_r",
    "Both hands cross: right hand cuts diagonally down to the left while the left hand rises across it (X of two blades, for dual-blade heroes). Same capture as slash_dr family, faster.", "X cut with two blades", ["sword","dual","cross"], frames=[3,28], speed=1.1)

add("strike_slash_hl_m", "ual2:Sword_Regular_B", "hand_l",
    "Mirror of strike_slash_hl: the LEFT hand cuts from the right across to the left (forehand for the left hand). For left-hand or dual-blade heroes.", "left-hand horizontal cut", ["sword","slash","left"], mirror=True, hold_end=0.2)
add("strike_slash_up_m", "ual2:Sword_Regular_A", "hand_l",
    "Mirror of strike_slash_up: the LEFT hand cuts a rising diagonal from low left to high right.", "left-hand rising cut", ["sword","slash","left"], mirror=True, hold_end=0.2)
add("strike_slash_dr_m", "ual2:Melee_Hook", "hand_l",
    "Mirror of strike_slash_dr: the LEFT hand cuts diagonally down from high left, lunge.", "left-hand diagonal cut", ["sword","slash","left"], mirror=True)

# ---------------- two-handed polearm ----------------
add("strike_pole_thrust_1", "accad:Male2_E3_CrossLeft", "hand_l",
    "Straight shaft thrust from a boxing cross (real mocap), small step, shaft angled forward-left.", "spear thrust", ["polearm","thrust"], frames=[8,40], speed=1.2, polearm={"rear":"r"})
add("strike_pole_thrust_2", "ual1:Punch_Jab", "hand_l",
    "Very quick shaft jab (game-style), almost no body motion.", "fast spear poke", ["polearm","thrust"], frames=[0,16], polearm={"rear":"r"})
add("strike_pole_thrust_3", "ual1:Punch_Cross", "hand_r",
    "Shaft thrust with hip turn from a cross punch, right hand leads.", "spear thrust with turn", ["polearm","thrust"], frames=[0,24], polearm={"rear":"l"})
add("strike_pole_sweep", "accad:Male2_E5_HookLeft", "hand_l",
    "Horizontal shaft sweep from a hook punch: shaft swings across the front at chest height.", "horizontal sweep", ["polearm","sweep"], frames=[16,46], speed=1.25, polearm={"rear":"r"})
add("strike_pole_overhead", "ual1:Sword_Attack", "hand_r",
    "Shaft raised high behind, then brought down diagonally in front with a lunge.", "overhead smash", ["polearm","overhead"], frames=[3,32], polearm={"rear":"l"})
add("strike_pole_spin", "ual2:Sword_Regular_Combo", "hand_r",
    "Leap and full body turn with the shaft swung around (yaw shows the turn).", "spinning polearm attack", ["polearm","spin"], frames=[24,62], polearm={"rear":"r"})
add("strike_pole_stab_low", "ual2:Sword_Dash_RM", "hand_r",
    "Dash into a deep lunge, shaft tip pointing forward and down (low stab). Root travels about 3 m.", "low stab / lunge", ["polearm","thrust","low"], frames=[0,34], root="exact", polearm={"rear":"l"})

# ---------------- unarmed ----------------
add("strike_punch_jab", "ual1:Punch_Jab", "hand_l",
    "Quick straight jab with the left hand, guard stays up.", "jab", ["unarmed","punch"], frames=[0,18])
add("strike_punch_cross", "ual1:Punch_Cross", "hand_r",
    "Straight right cross with hip turn.", "cross", ["unarmed","punch"], frames=[0,24])
add("strike_punch_hook", "accad:Male2_E6_HookRight", "hand_r",
    "Right hook swinging in from the side (real mocap, sped up).", "hook punch", ["unarmed","punch"], frames=[20,52], speed=1.3)
add("strike_punch_upper", "accad:Male2_E8_UppercutRight", "hand_r",
    "Right uppercut: dip, then drive up.", "uppercut", ["unarmed","punch"], frames=[6,38], speed=1.3)
add("strike_punch_combo", "accad:Male2_Extended_1", "auto",
    "Alternating punch string (jab, cross, hooks; the first one is cut by the window start), real boxing mocap sped up.", "punch string", ["unarmed","punch","combo"], frames=[271,349], speed=1.65)
add("strike_palm", "cmu:13_17", "hand_r",
    "Straight right-arm thrust with a forward step and lean (boxing lunge used as a palm-heel strike; the hand shape is the hero's).", "palm strike", ["unarmed","palm"], frames=[4381,4561], speed=1.3)
add("strike_elbow", "accad:Male2_Extended_1", "hand_r",
    "Bent-arm horizontal swing of the right elbow after a quick left jab (low amplitude: exaggerate).", "elbow strike", ["unarmed","elbow"], frames=[60,86], speed=1.2)

add("strike_punch_hook_l", "accad:Male2_E5_HookLeft", "hand_l",
    "Left hook swinging in from the side (real mocap, sped up).", "left hook", ["unarmed","punch","left"], frames=[16,46], speed=1.3)
add("strike_punch_upper_l", "accad:Male2_E7_UppercutLeft", "hand_l",
    "Left uppercut: dip, then drive up.", "left uppercut", ["unarmed","punch","left"], frames=[15,45], speed=1.3)

# ---------------- kicks ----------------
add("strike_kick_front", "accad:Male2_G2_FrontKick", "foot_r",
    "Front kick with the right leg to hip height.", "front kick", ["kick"], frames=[8,42], speed=1.3)
add("strike_kick_side", "accad:Male2_G3_SidekickLeadingRight", "foot_r",
    "Side kick with the right leg, body leans away.", "side kick", ["kick"], frames=[4,38], speed=1.3)
add("strike_kick_round", "accad:Male2_G15_RoundhouseBodyRight", "foot_r",
    "Roundhouse kick with the right leg.", "roundhouse kick", ["kick"], frames=[6,40], speed=1.3)
add("strike_kick_spin_back", "accad:Male2_G4_SpinningBackKick", "foot_l",
    "Spinning back kick, full turn (yaw about 330 deg) ending in the kick with the left leg.", "spin kick", ["kick","spin"], frames=[12,56], speed=1.3)
add("strike_kick_axe", "accad:Male2_G6_AxeKick", "foot_r",
    "Right leg raised straight up, then chopped down (axe kick).", "axe kick", ["kick"], frames=[28,70], speed=1.3)
add("strike_kick_jump", "accad:Male2_Form_1", "foot_r",
    "Standing jump with a high right front kick (taekwondo form), lands on both feet.", "jump kick", ["kick","jump"], frames=[366,406])
add("strike_kick_combo", "accad:Male2_Extended_3", "auto",
    "Kick, kick, and a turning kick in sequence (real mocap, sped up). Yaw shows the turn.", "kick chain", ["kick","combo"], frames=[779,840], speed=1.4)

add("strike_kick_front_l", "accad:Male2_G2_FrontKick", "foot_l",
    "Front kick with the left leg (mirror of strike_kick_front).", "left front kick", ["kick","left"], frames=[8,42], speed=1.3, mirror=True)
add("strike_kick_side_l", "accad:Male2_G1_SidekickLeadingLeft", "foot_l",
    "Side kick with the left leg.", "left side kick", ["kick","left"], frames=[14,48], speed=1.3)
add("strike_kick_round_l", "accad:Male2_G14_RoundhouseBodyLeft", "foot_l",
    "Roundhouse kick with the left leg.", "left roundhouse kick", ["kick","left"], frames=[4,38], speed=1.3)

# ---------------- air and ground ----------------
add("strike_air_slash", "ual2:Sword_Regular_C", "hand_r",
    "Jump with a turn, downward diagonal cut at the top of the jump, lands in a lunge.", "jump slash", ["sword","air"], frames=[4,38])
add("strike_air_slam", "ual2:Sword_Regular_C", "hand_r",
    "Jump, then plunge with the shaft raised overhead and brought down; lands in a lunge, shaft tip near the ground.", "plunging two-handed slam", ["polearm","air","slam"], frames=[4,36], polearm={"rear":"r"})
add("strike_ground_slam", "ual2:OverhandThrow", "hand_r",
    "Shaft raised straight up, then slammed down in front with a big step; the body ends crouched forward with the tip near the ground.", "ground slam", ["polearm","slam"], frames=[0,21], polearm={"rear":"r"})
add("strike_leap_attack", "accad:Male2_C19_RunToJumpToWalk", "auto",
    "Run-up, jump forward (about 3.4 m), land low. Arms are the capture's (free): the hero adds its weapon pose.", "leaping attack body", ["air","leap"], frames=[10,52], root="exact", arms="free")

# ---------------- ranged ----------------
add("strike_bow_draw", "cmu:79_86", "hand_r",
    "Raise the bow, nock and draw the string to the cheek (left arm out, right hand pulled back).", "bow draw", ["ranged","bow"], frames=[217,409], speed=1.2)
add("strike_bow_shoot", "cmu:79_86", "hand_r",
    "Hold the drawn bow, release, follow-through and lower. Release is the fastest right-hand moment.", "bow release", ["ranged","bow"], frames=[433,589], speed=1.0)
add("strike_throw", "ual2:OverhandThrow", "hand_r",
    "Overhand throw: wind-up with arm back, step, release in front.", "throw", ["ranged","throw"], frames=[0,28])

sys.path.insert(0, "/tmp/strike_explore/scripts")
def extra_note(c, m):
    """Special hit/timing text for combos, bow and leap (computed from the output clip)."""
    import events as E
    n = c["name"]
    if n in ("strike_combo_3", "strike_punch_combo", "strike_kick_combo"):
        thr = {"strike_combo_3": 20.0, "strike_punch_combo": 7.5, "strike_kick_combo": 8.0}[n]
        keep = {"strike_combo_3": ("hand_r",), "strike_punch_combo": ("hand_l", "hand_r"), "strike_kick_combo": ("foot_r", "foot_l")}[n]
        ev = [e for e in E.events(m, thr, thr, 0.16) if e[1] in keep]
        out = []
        for t, nm, sp, p, ch in ev:
            if out and t - out[-1][0] < (0.3 if n == "strike_combo_3" else 0.12): continue
            out.append((t, nm, sp))
        lab = lambda x: x.replace("hand_r","R hand").replace("hand_l","L hand").replace("foot_r","R foot").replace("foot_l","L foot")
        word = "Cuts" if n == "strike_combo_3" else ("Kicks" if n == "strike_kick_combo" else "Punches")
        return " %s land at " % word + ", ".join("%.2f s (%s)" % (t, lab(nm)) for t, nm, sp in out) + "."
    if n == "strike_bow_draw":
        import post
        P = post.fk_positions(m, ["hand_l", "hand_r"])
        d = [sum((P["hand_l"][k][j]-P["hand_r"][k][j])**2 for j in range(3))**0.5 for k in range(m["n"])]
        k = max(range(m["n"]), key=lambda i: d[i]); k2 = next(i for i in range(m["n"]) if d[i] > 0.9*max(d))
        return " No hit: the draw reaches full extent at about %.2f s and is held to the end." % (k2 / m["fps"])
    if n == "strike_leap_attack":
        ys = [v[1] for v in m["pelvis"]]; ka = max(range(m["n"]), key=lambda i: ys[i])
        take = next(k for k in range(m["n"]) if not m["contact_l"][k] and not m["contact_r"][k])
        land = next(k for k in range(ka, m["n"]) if m["contact_l"][k] or m["contact_r"][k])
        return " Take-off at %.2f s, apex at %.2f s, touchdown (the impact) at %.2f s; travels %.1f m." % (take/m["fps"], ka/m["fps"], land/m["fps"], (m["travel"][-1][0]**2+m["travel"][-1][1]**2)**0.5)
    return None

def build():
    peaks = {}
    for c in C:
        fn = os.path.join(MOT, c["name"] + ".json")
        if os.path.exists(fn):
            m = json.load(open(fn))
            peaks[c["name"]] = (m["meta"]["peak"], m["dur"])
    spec = []
    for c in C:
        d = {k: v for k, v in c.items() if not k.startswith("_")}
        note = c["_note"]
        if c["name"] in peaks:
            pk, dur = peaks[c["name"]]
            h = c["_hit"]
            if h == "auto":
                limb = max(("hand_l","hand_r","foot_l","foot_r"), key=lambda x: pk[x][1]); t, v = pk[limb]
            else:
                limb = h; t, v = pk[h]
            ex = extra_note(c, json.load(open(os.path.join(MOT, c["name"] + ".json"))))
            if ex: note = note + ex
            else:
              note = note + " Hit at %.2f s (%s, %.1f m/s)." % (t, limb.replace("hand_r","right hand").replace("hand_l","left hand").replace("foot_r","right foot").replace("foot_l","left foot"), v)
        d["note"] = note
        spec.append(d)
    return spec

if __name__ == "__main__":
    spec = build()
    json.dump(spec, open(OUT, "w"), indent=1)
    print("wrote", OUT, len(spec), "clips")
