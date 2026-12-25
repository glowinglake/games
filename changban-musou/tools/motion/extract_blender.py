"""Blender (background) side of the motion retargeter: dumps skeleton landmarks of source clips.

Run:  tools/slot.sh blender --background --factory-startup --python-exit-code 1 \
        --python tools/motion/extract_blender.py -- <outdir> <jobs.json>

jobs.json: list of {"key": cache key, "path": file, "rig": rig type, "action": GLB action name or null,
                     "f0": optional first frame, "f1": optional last frame, "max_fps": 60}
Output <outdir>/<key>.json.gz:
  {"fps", "frames": [source frame numbers], "lm": {landmark: [[x,y,z] per sample]},
   "or": {"pelvis"|"chest"|"head": [[9 floats, columns left,up,forward in world] per sample]},
   "rest": {"lm": {landmark: [x,y,z]}}}
World = Blender world (Z up). No game code is imported or run here.
"""
import bpy, sys, os, json, gzip, math

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, JOBS = argv[0], argv[1]
os.makedirs(OUT, exist_ok=True)

# landmark -> (bone, "head"|"tail"); {S} = side token
def side(tpl, l, r):
    return {k: (v[0].replace("{S}", l), v[1]) for k, v in tpl.items()}

def both(tpl, left, right):
    d = {}
    for k, v in tpl.items():
        d[k + "_l"] = (v[0].replace("{S}", left), v[1])
        d[k + "_r"] = (v[0].replace("{S}", right), v[1])
    return d

RIGS = {}
def rig(name, center, per_side, left, right, orient, hint=""):
    m = dict(center)
    m.update(both(per_side, left, right))
    RIGS[name] = {"lm": m, "orient": orient}

LIMB = lambda hip, knee, ankle, toe, sh, elb, wr, clav=None: {
    "hip": (hip, "head"), "knee": (knee, "head"), "ankle": (ankle, "head"), "toe": (toe, "head"), "toe_tip": (toe, "tail"),
    "sh": (sh, "head"), "elb": (elb, "head"), "wr": (wr, "head"), "hand_tip": (wr, "tail")}

rig("cmu", {"pelvis": ("Hips", "head"), "spine_mid": ("Spine", "head"), "spine_top": ("Spine1", "head"), "neck": ("Neck", "head"),
            "head": ("Head", "head"), "head_top": ("Head", "tail")},
    LIMB("{S}UpLeg", "{S}Leg", "{S}Foot", "{S}ToeBase", "{S}Arm", "{S}ForeArm", "{S}Hand"), "Left", "Right",
    {"pelvis": "Hips", "chest": "Spine1", "head": "Head"})
rig("accad", {"pelvis": ("Hips", "head"), "spine_mid": ("Spine", "head"), "spine_top": ("Spine1", "head"), "neck": ("Neck", "head"),
              "head": ("Head", "head"), "head_top": ("Head", "tail")},
    LIMB("{S}UpLeg", "{S}Leg", "{S}Foot", "{S}ToeBase", "{S}Arm", "{S}ForeArm", "{S}Hand"), "Left", "Right",
    {"pelvis": "Hips", "chest": "Spine1", "head": "Head"})
rig("s100", {"pelvis": ("Hips", "head"), "spine_mid": ("Chest2", "head"), "spine_top": ("Chest4", "head"), "neck": ("Neck", "head"),
             "head": ("Head", "head"), "head_top": ("Head", "tail")},
    LIMB("{S}Hip", "{S}Knee", "{S}Ankle", "{S}Toe", "{S}Shoulder", "{S}Elbow", "{S}Wrist"), "Left", "Right",
    {"pelvis": "Hips", "chest": "Chest4", "head": "Head"})
rig("ual1", {"pelvis": ("DEF-hips", "head"), "spine_mid": ("DEF-spine.002", "head"), "spine_top": ("DEF-spine.003", "head"), "neck": ("DEF-neck", "head"),
             "head": ("DEF-head", "head"), "head_top": ("DEF-head", "tail")},
    LIMB("DEF-thigh.{S}", "DEF-shin.{S}", "DEF-foot.{S}", "DEF-toe.{S}", "DEF-upper_arm.{S}", "DEF-forearm.{S}", "DEF-hand.{S}"), "L", "R",
    {"pelvis": "DEF-hips", "chest": "DEF-spine.003", "head": "DEF-head"})
rig("ual2", {"pelvis": ("pelvis", "head"), "spine_mid": ("spine_02", "head"), "spine_top": ("spine_03", "head"), "neck": ("neck_01", "head"),
             "head": ("Head", "head"), "head_top": ("Head", "tail")},
    LIMB("thigh_{S}", "calf_{S}", "foot_{S}", "ball_{S}", "upperarm_{S}", "lowerarm_{S}", "hand_{S}"), "l", "r",
    {"pelvis": "pelvis", "chest": "spine_03", "head": "Head"})
            "head": ("head", "head"), "head_top": ("head", "tail")},
    LIMB("upperleg.{S}", "lowerleg.{S}", "foot.{S}", "toes.{S}", "upperarm.{S}", "lowerarm.{S}", "hand.{S}"), "l", "r",
    {"pelvis": "hips", "chest": "chest", "head": "head"})

def m3(m):
    return [[m[i][j] for j in range(3)] for i in range(3)]

def flat(m):  # columns left, up, forward of a 3x3 mathutils matrix -> list of 9 (row-major)
    return [round(m[i][j], 5) for i in range(3) for j in range(3)]

_LAST = {"path": None, "arm": None}
def import_file(path):
    if _LAST["path"] == path and path.lower().endswith((".glb", ".gltf", ".fbx")):
        return _LAST["arm"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = path.lower().rsplit(".", 1)[-1]
    if ext == "bvh":
        bpy.ops.import_anim.bvh(filepath=path, update_scene_fps=False, update_scene_duration=True, rotate_mode="NATIVE")
    elif ext in ("glb", "gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    else:
        bpy.ops.import_scene.fbx(filepath=path)
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    _LAST["path"] = path; _LAST["arm"] = arms[0]
    return arms[0]

def bvh_fps(path):
    with open(path) as fh:
        for line in fh:
            if line.startswith("Frame Time"):
                return 1.0 / float(line.split(":")[1])
    return 30.0

def extract(job):
    path = job["path"]
    arm = import_file(path)
    spec = RIGS[job["rig"]]
    scn = bpy.context.scene
    bones = arm.pose.bones
    ext = path.lower().rsplit(".", 1)[-1]
    if ext == "bvh":
        fps = bvh_fps(path)
        act = arm.animation_data.action
    else:
        fps = float(scn.render.fps)
        act = bpy.data.actions[job["action"]]
        arm.animation_data_create(); arm.animation_data.action = act
    fa, fb = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    f0 = max(fa, int(job.get("f0", fa))); f1 = min(fb, int(job.get("f1", fb)))
    step = max(1, int(round(fps / float(job.get("max_fps", 60)))))
    # rest data
    mw = arm.matrix_world
    mw3 = mw.to_3x3().normalized()
    rest_lm = {}
    for lm, (bn, which) in spec["lm"].items():
        b = arm.data.bones.get(bn)
        if b is None: continue
        p = mw @ (b.head_local if which == "head" else b.tail_local)
        rest_lm[lm] = [p.x, p.y, p.z]
    # canonical rest frame from the hips line
    hl = [rest_lm["hip_l"][i] - rest_lm["hip_r"][i] for i in range(3)]
    n = math.hypot(hl[0], hl[1]); left = (hl[0] / n, hl[1] / n, 0.0)
    fwd = (left[1] * 1.0 - 0.0, 0.0 - left[0] * 1.0, 0.0)  # left x up(0,0,1)
    from mathutils import Matrix, Vector
    F = Matrix(((left[0], 0, fwd[0]), (left[1], 0, fwd[1]), (0, 1, 0)))  # columns: left, up, forward
    rest_delta = {}
    orient_rest = {}
    for key, bn in spec["orient"].items():
        b = arm.data.bones[bn]
        orient_rest[key] = (mw3 @ b.matrix_local.to_3x3().normalized())
    out = {"fps": fps, "step": step, "frames": [], "lm": {k: [] for k in spec["lm"] if k in rest_lm}, "or": {k: [] for k in spec["orient"]},
           "rest": {"lm": rest_lm}, "rig": job["rig"], "source": os.path.basename(path), "action": job.get("action")}
    for f in range(f0, f1 + 1, step):
        scn.frame_set(f)
        out["frames"].append(f)
        for lm, (bn, which) in spec["lm"].items():
            if lm not in rest_lm: continue
            pb = bones[bn]
            p = mw @ (pb.head if which == "head" else pb.tail)
            out["lm"][lm].append([round(p.x, 5), round(p.y, 5), round(p.z, 5)])
        for key, bn in spec["orient"].items():
            pb = bones[bn]
            cur = mw3 @ pb.matrix.to_3x3().normalized()
            delta = cur @ orient_rest[key].inverted()   # world-space rotation relative to rest
            out["or"][key].append(flat(delta @ F))
    out["rest_frame"] = flat(F)
    fn = os.path.join(OUT, job["key"] + ".json.gz")
    with gzip.open(fn, "wt") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print("OK", job["key"], "samples", len(out["frames"]), "fps", fps, "step", step)

jobs = json.load(open(JOBS))
# group by file so each file is imported once per job (GLB actions need only one import, but keep it simple)
cache = {}
for job in jobs:
    try:
        extract(job)
    except Exception as e:
        import traceback
        print("FAIL", job["key"], repr(e)); traceback.print_exc()
