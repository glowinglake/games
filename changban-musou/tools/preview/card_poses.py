"""card_poses: eight different standing poses for the hero cards (art, 2026-12-23).

    joints = card_joints(hero)       dict like guard_pose for rigpy.pose_joints
Selection: hero["card_pose"] may be
    a name of PRESETS ("stride" ...), or
    a dict: optional key "preset" (name) plus joint overrides (applied last), or
    missing: the preset `hero["card_preset"]` or a stable pick from the hero id.
Heroes whose guard pose holds the weapon with IK (grip_r, aim, reach) keep the guard arms and spine (the grips are in root space); only legs, pelvis
and head change.  Heroes with FK arms get the preset arms and spine as well.
"""
import zlib

# legs/head/spine/pelvis for all, arms for FK stances.   degrees.  hip x negative = leg forward, knee x positive = bend.
PRESETS = {
    "stride": {      # weight on the back leg, sword arm raised (the classic)
        "legs": {"ul_r": [16, 0, -8], "ll_r": [30, 0, 0], "ul_l": [-30, 0, 7], "ll_l": [30, 0, 0]},
        "body": {"spine": [4, -10, 0], "head": [-3, 14, 0], "pelvis_rot": [0, 6, 0]},
        "arms": {"ua_r": [-44, 22, -24], "la_r": [-62, 0, 0], "sword": [68, 0, 0], "ua_l": [-16, 0, 38], "la_l": [-40, 0, 0]}},
    "lunge": {       # deep forward lunge, weapon forward
        "legs": {"ul_r": [-52, 0, -8], "ll_r": [88, 0, 0], "ul_l": [34, 0, 6], "ll_l": [8, 0, 0]},
        "body": {"spine": [12, -6, 0], "head": [-10, 8, 0], "pelvis_rot": [0, -4, 0]},
        "arms": {"ua_r": [-70, 10, -10], "la_r": [-30, 0, 0], "sword": [60, 0, 0], "ua_l": [20, 0, 50], "la_l": [-20, 0, 0]}},
    "proud": {       # upright and calm, feet shoulder wide: lords and scholars
        "legs": {"ul_r": [-2, 0, -7], "ll_r": [8, 0, 0], "ul_l": [-3, 0, 7], "ll_l": [8, 0, 0]},
        "body": {"spine": [-3, -6, 0], "head": [-2, 10, 0], "pelvis_rot": [0, 3, 0]},
        "arms": {"ua_r": [-36, 14, -12], "la_r": [-72, 0, 0], "sword": [74, 0, 0], "ua_l": [-8, 0, 14], "la_l": [-30, 0, 0]}},
    "advance": {     # walking step towards the viewer, sword low and ready
        "legs": {"ul_r": [-34, 0, -6], "ll_r": [24, 0, 0], "ul_l": [22, 0, 6], "ll_l": [20, 0, 0]},
        "body": {"spine": [6, 14, 0], "head": [-4, -12, 0], "pelvis_rot": [0, 10, 0]},
        "arms": {"ua_r": [-30, 10, -18], "la_r": [-50, 0, 0], "sword": [58, 0, 0], "ua_l": [14, 0, 24], "la_l": [-26, 0, 0]}},
    "look_back": {   # body turned away, head over the shoulder
        "legs": {"ul_r": [8, 0, -8], "ll_r": [22, 0, 0], "ul_l": [-24, 0, 8], "ll_l": [24, 0, 0]},
        "body": {"spine": [2, -34, 0], "head": [-2, 44, 0], "pelvis_rot": [0, -12, 0]},
        "arms": {"ua_r": [-40, 20, -20], "la_r": [-70, 0, 0], "sword": [64, 0, 0], "ua_l": [-10, 0, 30], "la_l": [-44, 0, 0]}},
    "horse": {       # wide horse stance, planted
        "legs": {"ul_r": [-38, 0, -32], "ll_r": [76, 0, 0], "ul_l": [-38, 0, 32], "ll_l": [76, 0, 0]},
        "body": {"spine": [0, -8, 0], "head": [0, 12, 0], "pelvis_rot": [0, 0, 0]},
        "arms": {"ua_r": [-52, 18, -26], "la_r": [-54, 0, 0], "sword": [66, 0, 0], "ua_l": [-12, 0, 42], "la_l": [-50, 0, 0]}},
    "crouch": {      # low and coiled, ready to spring
        "legs": {"ul_r": [-44, 0, -12], "ll_r": [82, 0, 0], "ul_l": [-30, 0, 14], "ll_l": [74, 0, 0]},
        "body": {"spine": [20, -14, 0], "head": [-16, 8, 0], "pelvis_rot": [0, 8, 0]},
        "arms": {"ua_r": [-60, 8, -14], "la_r": [-50, 0, 0], "sword": [62, 0, 0], "ua_l": [0, 0, 28], "la_l": [-36, 0, 0]}},
    "mirror": {      # left foot forward, open chest, head high
        "legs": {"ul_r": [-26, 0, -9], "ll_r": [28, 0, 0], "ul_l": [10, 0, 8], "ll_l": [24, 0, 0]},
        "body": {"spine": [0, 12, 0], "head": [-6, -16, 0], "pelvis_rot": [0, -8, 0]},
        "arms": {"ua_r": [-48, 26, -30], "la_r": [-58, 0, 0], "sword": [70, 0, 0], "ua_l": [-24, 0, 44], "la_l": [-30, 0, 0]}},
}
# direction of a two-handed shaft (guard aim replaced) for heroes whose guard pose uses IK grips: the weapon rises diagonally, so the figure fills the card
AIM = {"stride": [0.22, 0.82, 0.52], "lunge": [0.05, 0.45, 0.89], "proud": [0.12, 0.96, 0.25], "advance": [0.30, 0.66, 0.69], "look_back": [-0.28, 0.84, 0.46],
       "horse": [0.38, 0.72, 0.58], "crouch": [0.05, 0.58, 0.81], "mirror": [-0.32, 0.77, 0.55]}
ORDER = list(PRESETS)
IK_KEYS = ("grip_r", "grip_l", "aim", "reach", "pole_r", "pole_l", "foot_l", "foot_r", "foot_rot_l", "foot_rot_r")


def pick(hero):
    cp = hero.get("card_pose")
    if isinstance(cp, str):
        return cp
    if isinstance(cp, dict) and cp.get("preset"):
        return cp["preset"]
    if hero.get("card_preset"):
        return hero["card_preset"]
    return ORDER[zlib.crc32(hero.get("id", "x").encode()) % len(ORDER)]


def card_joints(hero, preset=None, generic_only=False):
    guard = dict(hero.get("guard_pose", {}))
    name = preset or pick(hero)
    pv = PRESETS.get(name, PRESETS["stride"])
    j = dict(guard)
    ik_arms = "grip_r" in guard
    for k in ("foot_l", "foot_r", "foot_rot_l", "foot_rot_r"):     # legs of the preset replace the foot IK of the guard
        j.pop(k, None)
    j.update(pv["legs"])
    b = dict(pv["body"])
    if ik_arms:
        if "aim" in guard and not (isinstance(hero.get("card_pose"), dict) and "aim" in hero["card_pose"]):
            j["aim"] = AIM.get(name, AIM["stride"])
        j["head"] = b["head"]                                       # grips are in root space: keep the guard spine
        j["pelvis_rot"] = b["pelvis_rot"] if abs(b["pelvis_rot"][1]) < 1e-6 else [0, b["pelvis_rot"][1] * 0.4, 0]
    else:
        j.update(b)
        j.update(pv["arms"])
    cp = hero.get("card_pose")
    if isinstance(cp, dict):
        j.update({k: v for k, v in cp.items() if k != "preset"})
    return j, name
