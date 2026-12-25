#!/usr/bin/env python3
"""Flow simulation of a campaign JSON: a Python model of the Director rules (objectives, events, bases, lose conditions)
with a scripted player. It checks logic only (every objective and event can fire, victory is reachable, no soft lock in strange
orders). It does NOT test soldiers, damage or balance. Timing is an estimate from the walking distance (BFS on the walkable grid)
plus assumed fight times.
usage: python3 tools/check/tests/camp_flowsim.py <campaign.json> [runs] [--verbose]
"""
import json, math, random, sys
from collections import defaultdict, deque

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import validate_data as V

SPEED = 7.0
DT = 0.25


class Sim:
    def __init__(self, camp, seed, opts):
        self.c = camp
        self.rng = random.Random(seed)
        self.opts = opts
        self.t = 0.0
        self.kos = 0.0
        self.log = []
        self.notes = []
        mp = camp["map"]
        self.areas = {}
        for lm in mp.get("landmarks", []):
            if "id" in lm and ("radius" in lm or "r" in lm):
                self.areas[lm["id"]] = (tuple(lm["pos"]), lm.get("radius", lm.get("r")))
        ar = mp.get("areas") or []
        if isinstance(ar, list):
            for a in ar:
                self.areas[a["id"]] = (tuple(a["pos"]), a.get("radius", a.get("r", 6)))
        self.bases = {}
        for b in camp["bases"]:
            self.bases[b["id"]] = {"def": b, "owner": "player" if str(b["owner"]).lower() in ("player", "ally", "0") else "enemy",
                                   "pos": tuple(b["pos"]), "r": b["radius"], "hold": 0.0, "active": True}
            self.areas[b["id"]] = (tuple(b["pos"]), b["radius"])
        self.off = {}
        for o in camp["officers"]:
            start = o.get("arrive", "start") == "start"
            self.off[o["id"]] = {"def": o, "alive": start, "spawned": start, "pos": tuple(o["pos"]), "hp": 1.0, "fled": False,
                                 "team": 0 if str(o.get("team", "enemy")).lower() in ("player", "ally", "0") else 1, "away_until": None}
        self.dead = set()
        self.gates = {}
        for w in mp.get("walls", []):
            for g in w.get("gates", []):
                self.gates[g["id"]] = bool(g.get("open"))
        self.obst = V.Obstacles(mp)
        self.obj = []
        for o in camp["objectives"]:
            self.add_obj(o)
        self.events = [{"d": e, "fired": 0, "inside": False, "above": True, "next_t": (e["when"].get("t", e["when"].get("time", 0)) if e["when"].get("type") == "time" else 0),
                        "pending": []} for e in camp["events"]]
        self.timers = []
        for l in camp["lose"]:
            if l["type"] == "timer":
                self.timers.append(l["time"])
        self.state = "playing"
        self.reason = ""
        self.player = tuple(camp["start"]["pos"])
        self.task = None
        self.pending_do = []   # (due time, action, event id)
        self.pending_cap = []  # allied soldiers capture a base they were sent to
        self.pending_trig = []
        self.waves = []
        self.fired_ids = []
        self.entered = set()
        self.player_hp = 1.0
        self.idle = 0.0
        self.last_progress = 0.0
        self.weather = camp["map"].get("weather")
        self._grid = {}

    # -------------------------------------------------------------- helpers
    def L(self, what):
        self.log.append((round(self.t, 1), what))

    def add_obj(self, o):
        for x in self.obj:
            if x["id"] == o["id"]:
                return
        self.obj.append({"d": o, "id": o["id"], "type": o["type"], "main": o.get("main", True), "after": o.get("after", []),
                         "active": False, "done": False, "failed": False, "t0": 0.0, "hold": 0.0})

    def obj_by(self, i):
        for o in self.obj:
            if o["id"] == i:
                return o
        return None

    def ids(self, v):
        if v is None:
            return []
        if isinstance(v, str):
            return [v]
        return list(v)

    def area(self, spec):
        if isinstance(spec, str):
            return self.areas.get(spec)
        if isinstance(spec, list) and len(spec) in (2, 3):
            return ((spec[0], spec[1]), spec[2] if len(spec) == 3 else 6.0)
        return None

    def off_pos(self, i):
        o = self.off.get(i)
        return o["pos"] if o else None

    def dist(self, a, b):
        return math.hypot(a[0] - b[0], a[1] - b[1])

    # path length by BFS on a 2 m grid with the gates that are open now
    def path_len(self, a, b):
        key = tuple(sorted(g for g, o in self.gates.items() if o))
        if key not in self._grid:
            free, meta = self.obst.grid(set(key), cell=2.0)
            self._grid[key] = (free, meta)
        free, meta = self._grid[key]
        hx, hz, cell, nx, nz = meta

        def idx(p):
            return min(nz - 1, max(0, int((p[1] + hz) / cell))), min(nx - 1, max(0, int((p[0] + hx) / cell)))
        iz, ix = idx(b)
        tz, tx = idx(a)
        # cache by destination (b); read at the source cell (a)
        ck = (key, iz, ix)
        if ck not in self._grid:
            import numpy as np
            dist = -np.ones((nz, nx), dtype=np.float32)
            dq = deque()
            if not free[iz, ix]:
                # nearest free cell
                best = None
                for r in range(1, 6):
                    for dz in range(-r, r + 1):
                        for dx in range(-r, r + 1):
                            zz, xx = iz + dz, ix + dx
                            if 0 <= zz < nz and 0 <= xx < nx and free[zz, xx]:
                                best = (zz, xx)
                                break
                        if best:
                            break
                    if best:
                        break
                if best:
                    iz2, ix2 = best
                else:
                    iz2, ix2 = iz, ix
            else:
                iz2, ix2 = iz, ix
            dist[iz2, ix2] = 0
            dq.append((iz2, ix2))
            while dq:
                z, x = dq.popleft()
                for dz, dx, c in ((1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1), (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)):
                    zz, xx = z + dz, x + dx
                    if 0 <= zz < nz and 0 <= xx < nx and free[zz, xx] and dist[zz, xx] < 0:
                        if dz and dx and not (free[z, xx] and free[zz, x]):
                            continue
                        dist[zz, xx] = dist[z, x] + c
                        dq.append((zz, xx))
            self._grid[ck] = dist * cell
        d = self._grid[ck][tz, tx]
        if d < 0:
            # target cell may be blocked itself: look around
            best = None
            for r in range(1, 5):
                for dz in range(-r, r + 1):
                    for dx in range(-r, r + 1):
                        zz, xx = tz + dz, tx + dx
                        if 0 <= zz < nz and 0 <= xx < nx and self._grid[ck][zz, xx] >= 0:
                            v = self._grid[ck][zz, xx]
                            if best is None or v < best:
                                best = v
                if best is not None:
                    break
            return best
        return float(d)

    # -------------------------------------------------------------- Director side
    def tick_director(self):
        c = self.c
        # events
        self.poll_events()
        # pending delayed actions
        due = [p for p in self.pending_do if p[0] <= self.t]
        self.pending_do = [p for p in self.pending_do if p[0] > self.t]
        for _, a, eid in due:
            self.do(a, eid)
        # objectives
        for o in self.obj:
            if o["active"] and not o["done"] and not o["failed"]:
                self.eval_obj(o)
        self.activate()
        # triggers from pending completions
        while self.pending_trig:
            kind, info = self.pending_trig.pop(0)
            self.fire(kind, info)
        self.check_lose()
        if self.state == "playing":
            self.check_victory()

    def activate(self):
        for o in self.obj:
            if o["active"] or o["done"]:
                continue
            if o["type"] == "protect":
                o["active"] = True
                continue
            if all((self.obj_by(a) or {}).get("done") for a in o["after"]):
                o["active"] = True
                o["t0"] = self.t
                self.L("objective active: %s" % o["id"])

    def complete(self, o):
        o["done"] = True
        self.L("OBJECTIVE DONE %s" % o["id"])
        self.pending_trig.append(("objective", {"id": o["id"]}))

    def eval_obj(self, o):
        d = o["d"]
        t = o["type"]
        if t == "defeat":
            ids = self.ids(d.get("target"))
            if d.get("target") in ("all_officers", "all"):
                ids = [i for i, x in self.off.items() if x["team"] == 1]
            need = d.get("count") or len(ids)
            have = sum(1 for i in ids if i in self.dead)
            if d.get("time") and not o["main"]:
                if self.t - o["t0"] > d["time"] and have < need and not o.get("failed"):
                    o["failed"] = True
                    self.L("OBJECTIVE FAILED (time) %s" % o["id"])
                    self.pending_trig.append(("objective_failed", {"id": o["id"]}))
                    return
            if have >= max(1, need):
                self.complete(o)
        elif t == "capture":
            ids = self.ids(d.get("target"))
            need = d.get("count") or len(ids)
            have = sum(1 for i in ids if self.bases[i]["owner"] == "player")
            if have > o.get("have", 0):
                for h in range(o.get("have", 0) + 1, have + 1):
                    self.pending_trig.append(("objective_progress", {"id": o["id"], "have": h}))
                o["have"] = have
            if have >= need:
                self.complete(o)
        elif t == "reach":
            ar = self.area(d.get("target"))
            if ar and self.dist(self.player, ar[0]) <= ar[1]:
                self.complete(o)
        elif t == "survive":
            if self.t - o["t0"] >= d["time"]:
                self.complete(o)
        elif t == "kos":
            if self.kos - o.get("kos0", 0) >= d["count"]:
                self.complete(o)
        elif t == "defend_base":
            b = self.bases.get(d["target"])
            if b and b["owner"] == "player":
                o["hold"] += DT
            else:
                o["hold"] = 0
            if o["hold"] >= d["time"]:
                self.complete(o)
        elif t == "protect":
            pass

    def check_victory(self):
        mains = [o for o in self.obj if o["main"] and o["type"] != "protect"]
        if mains and all(o["done"] for o in mains):
            self.state = "victory"
            self.L("VICTORY")

    def check_lose(self):
        for tm in self.timers:
            if self.t >= tm:
                self.state = "defeat"
                self.reason = "timer"
                self.L("DEFEAT timer")
        for l in self.c["lose"]:
            if l["type"] == "ally_dead" and l["target"] in self.dead:
                self.state = "defeat"
                self.reason = "ally_dead " + l["target"]

    # -------------------------------------------------------------- events
    def when_ok(self, e):
        w = e["d"]["when"]
        cond = w.get("cond")
        if cond:
            oid, st = cond.split(".")
            o = self.obj_by(oid)
            if not o:
                return False
            if st in ("open", "active"):
                return o["active"] and not o["done"] and not o["failed"]
            if st == "failed":
                return o["failed"]
            if st == "done":
                return o["done"]
        return True

    def run_event(self, e):
        if not self.when_ok(e):
            return
        e["fired"] += 1
        self.L("event %s" % e["d"]["id"])
        if e["d"]["id"] not in self.fired_ids:
            self.fired_ids.append(e["d"]["id"])
        for a in e["d"]["do"]:
            dly = a.get("delay", 0)
            if dly:
                self.pending_do.append((self.t + dly, a, e["d"]["id"]))
            else:
                self.do(a, e["d"]["id"])

    def fire(self, kind, info):
        for e in self.events:
            if e["d"].get("once", True) and e["fired"]:
                continue
            w = e["d"]["when"]
            if kind != "objective_progress" and w["type"] != kind:
                continue
            ok = False
            if kind == "objective_progress":
                ok = w["type"] == "objective" and w.get("progress") == info["have"] and info["id"] in self.ids(w.get("id"))
                if ok:
                    self.run_event(e)
                continue
            if kind == "objective" and "progress" in w:
                continue
            if kind in ("objective", "officer_dead", "base_captured", "objective_failed"):
                wid = w.get("id")
                pref = w.get("id_prefix")
                if pref is not None:
                    ok = str(info.get("id", "")).startswith(pref)
                else:
                    ok = wid in ("*", None) or str(info.get("id")) in self.ids(wid)
                if kind == "base_captured" and int(w.get("team", 0)) != int(info.get("team", 0)):
                    ok = False
            if ok:
                self.run_event(e)

    def poll_events(self):
        for e in self.events:
            once = e["d"].get("once", True)
            if once and e["fired"]:
                continue
            w = e["d"]["when"]
            wt = w["type"]
            if wt == "start":
                if not e["fired"]:
                    self.run_event(e)
            elif wt == "time":
                if self.t >= e["next_t"]:
                    self.run_event(e)
                    if not once:
                        e["next_t"] += max(1.0, w.get("every", w.get("t", 1)))
            elif wt == "kos":
                need = max(1, w.get("count", 1))
                if self.kos >= need * (e["fired"] + 1):
                    self.run_event(e)
            elif wt == "enter":
                ar = self.area(w.get("area")) if "area" in w else ((tuple(w["pos"]), w.get("radius", 6)))
                if ar:
                    inside = self.dist(self.player, ar[0]) <= ar[1]
                    if inside and not e["inside"]:
                        self.run_event(e)
                    e["inside"] = inside
            elif wt == "hp_below":
                tg = w.get("target", "player")
                r = w.get("ratio", 0.5)
                cur = self.player_hp if tg == "player" else (self.off[tg]["hp"] if tg in self.off and self.off[tg]["alive"] else -1)
                if cur >= 0:
                    if cur < r:
                        if e["above"]:
                            e["above"] = False
                            self.run_event(e)
                    else:
                        e["above"] = True

    # -------------------------------------------------------------- actions
    def do(self, a, eid):
        ty = a["type"]
        if ty == "spawn_officer":
            oid = a.get("officer") if isinstance(a.get("officer"), str) else a.get("id")
            o = self.off.get(oid)
            if not o:
                self.notes.append("spawn_officer unknown %s" % oid)
                return
            if o["team"] == 0 and o["def"].get("hero") == self.c["_player_hero"]:
                self.L("spawn skipped (player is %s): %s" % (o["def"].get("hero"), oid))
                return
            if "pos" in a:
                o["pos"] = tuple(a["pos"])
            o["alive"] = True
            o["spawned"] = True
            self.dead.discard(oid)
        elif ty == "objective_add":
            ob = a.get("objective") or a.get("objectives")
            for x in (ob if isinstance(ob, list) else [ob]):
                self.add_obj(x)
        elif ty == "open_gate":
            g = a.get("id", a.get("gate"))
            if a.get("state") == "closed":
                self.gates[g] = False
            else:
                self.gates[g] = True
            self.L("gate %s %s" % (g, "open" if self.gates[g] else "closed"))
        elif ty == "retreat":
            for i in self.ids(a.get("ids", a.get("id"))):
                o = self.off.get(i)
                if not o:
                    continue
                if a.get("withdraw") or a.get("leave"):
                    o["alive"] = False
                    self.dead.add(i)
                    self.L("officer withdraws (counts as down): %s" % i)
                    self.pending_trig.append(("officer_dead", {"id": i, "team": o["team"]}))
                elif a.get("to") is not None:
                    o["pos"] = tuple(self.area(a["to"])[0])
                    self.L("officer relocates %s -> %s" % (i, a["to"]))
                    if a.get("return_after"):
                        o["away_until"] = self.t + a["return_after"]
                        o["hp"] = max(o["hp"], a.get("heal_to", o["hp"]))
                else:
                    o["alive"] = False
                    o["fled"] = True
                    self.L("officer leaves the map WITHOUT counting as defeated: %s" % i)
        elif ty == "spawn_wave":
            self.waves.append((self.t, a))
            tgt = a.get("to") if isinstance(a.get("to"), str) else a.get("base")
            if a.get("team", 1) == 0 and tgt in self.bases and self.bases[tgt]["owner"] == "enemy":
                self.pending_cap.append((self.t + self.opts.get("ally_capture", 60.0), tgt))
        elif ty == "timer":
            if a.get("cancel"):
                self.timers = []
            else:
                if a.get("replace"):
                    self.timers = []
                self.timers.append(self.t + a["time"])
        elif ty == "morale":
            pass
        elif ty in ("say", "message", "camera", "music", "weather", "fire_attack", "order", "ally_order", "intensity", "grant", "buff"):
            if ty == "weather":
                self.weather = a.get("weather") or a.get("kind") or self.weather
        else:
            self.notes.append("unhandled action type %s" % ty)

    # -------------------------------------------------------------- scripted player
    def officer_down(self, i):
        o = self.off[i]
        o["alive"] = False
        o["hp"] = 0
        self.dead.add(i)
        self.L("officer down %s" % i)
        self.fire("officer_dead", {"id": i, "team": o["team"]})

    def pick_task(self):
        """A task = (kind, target, ...)."""
        act = [o for o in self.obj if o["active"] and not o["done"] and not o["failed"] and o["main"] and o["type"] != "protect"]
        if self.opts.get("shuffle"):
            self.rng.shuffle(act)
        # optional detours
        if self.opts.get("detours") and self.rng.random() < self.opts["detours"]:
            enemy_bases = [i for i, b in self.bases.items() if b["owner"] == "enemy" and b["active"]]
            if enemy_bases:
                return ("capture", self.rng.choice(enemy_bases), None)
        for o in act:
            d = o["d"]
            t = o["type"]
            if t == "reach":
                ar = self.area(d["target"])
                return ("walk", ar[0], o["id"])
            if t == "defeat":
                ids = [i for i in (self.ids(d["target"]) if d["target"] not in ("all_officers", "all") else [k for k, v in self.off.items() if v["team"] == 1])
                       if i not in self.dead]
                ready = [i for i in ids if self.off[i]["alive"]]
                if ready:
                    return ("fight", self.rng.choice(ready) if self.opts.get("shuffle") else ready[0], o["id"])
                return ("wait", None, o["id"])
            if t == "capture":
                left = [i for i in self.ids(d["target"]) if self.bases[i]["owner"] != "player" and self.bases[i]["active"]]
                if left:
                    return ("capture", self.rng.choice(left) if self.opts.get("shuffle") else left[0], o["id"])
                return ("wait", None, o["id"])
            if t == "defend_base":
                return ("stay", d["target"], o["id"])
            if t == "survive":
                return ("wait", None, o["id"])
            if t == "kos":
                continue
        return ("wait", None, None)

    def step_player(self):
        if self.task is None:
            self.task = list(self.pick_task()) + [0.0, None]   # kind target oid elapsed state
            self.task_start = self.t
        kind, target, oid, el, st = self.task
        self.kos += 1.2 * DT if self.t > 8 else 0.0
        if self.opts.get("cheese") and abs(self.t - 20.0) < DT / 2:
            for i, o in list(self.off.items()):
                if o["team"] == 1 and o["alive"]:
                    self.officer_down(i)
        moved = False
        if kind in ("walk", "fight", "capture", "stay"):
            if kind == "walk":
                dest = target
            elif kind == "fight":
                dest = self.off[target]["pos"]
            else:
                dest = self.bases[target]["pos"]
            if self.dist(self.player, dest) > (1.5 if kind != "capture" and kind != "stay" else 2.0):
                # follow a path: straight-line step scaled by path-length ratio so the time matches the BFS distance
                pl = self.path_len(self.player, dest)
                sl = self.dist(self.player, dest)
                scale = (pl / sl) if (pl and sl > 1) else 1.0
                step = SPEED * DT / max(1.0, scale)
                f = min(1.0, step / max(sl, 1e-6))
                self.player = (self.player[0] + (dest[0] - self.player[0]) * f, self.player[1] + (dest[1] - self.player[1]) * f)
                moved = True
        if not moved:
            if kind == "walk":
                self.task = None
                return
            if kind == "fight":
                o = self.off[target]
                dur = 70.0 if o["def"].get("boss") else 28.0
                if self.off[target]["def"].get("hero") in ("hua_xiong",):
                    dur = 45.0 * self.opts.get("duel_speed", 1.0)
                el += DT
                o["hp"] = max(0.0, 1.0 - el / dur)
                self.task[3] = el
                if o["hp"] <= 0 and o["alive"]:
                    self.officer_down(target)
                    self.task = None
                elif not o["alive"]:
                    self.task = None
            elif kind == "capture":
                el += DT
                self.task[3] = el
                if el >= self.opts.get("capture_t", 22.0):
                    b = self.bases[target]
                    b["owner"] = "player"
                    self.L("base captured %s" % target)
                    self.fire("base_captured", {"id": target, "team": 0})
                    self.task = None
            elif kind == "stay":
                el += DT
                self.task[3] = el
                b = self.bases[target]
                if self.obj_by(oid) and (self.obj_by(oid)["done"]):
                    self.task = None
            elif kind == "wait":
                el += DT
                self.task[3] = el
                if el > 6:
                    self.task = None
        # task obsolete?
        if self.task:
            ob = self.obj_by(self.task[2]) if self.task[2] else None
            if ob is not None and (ob["done"] or ob["failed"]):
                self.task = None
        # allied officers attrition while an enemy boss lives
        boss_alive = any(v["alive"] and v["team"] == 1 and v["def"].get("boss") and v["spawned"] for v in self.off.values())
        for i, o in self.off.items():
            if o["team"] == 0 and o["alive"] and o["spawned"] and boss_alive and i != "player":
                o["hp"] = max(0.1, o["hp"] - 0.012 * DT)
        # away officers return
        for i, o in self.off.items():
            if o["away_until"] is not None and self.t >= o["away_until"]:
                o["away_until"] = None
                self.L("officer returns %s" % i)

    def allies_capture(self):
        due = [p for p in self.pending_cap if p[0] <= self.t]
        self.pending_cap = [p for p in self.pending_cap if p[0] > self.t]
        for _, b in due:
            if self.bases[b]["owner"] == "enemy":
                self.bases[b]["owner"] = "player"
                self.L("base captured by allies %s" % b)
                self.pending_trig.append(("base_captured", {"id": b, "team": 0}))

    def run(self, tmax=2400):
        while self.state == "playing" and self.t < tmax:
            self.t += DT
            self.step_player()
            self.allies_capture()
            self.tick_director()
            if self.t - self.last_progress > 200:
                self.state = "stalled"
                break
            if self.log and self.log[-1][0] > self.last_progress:
                self.last_progress = self.log[-1][0]
        return self.state


def load(path):
    return json.load(open(path))


def main():
    path = sys.argv[1]
    runs = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 12
    verbose = "--verbose" in sys.argv
    camp = load(path)
    heroes = sys.argv[3:] if len(sys.argv) > 3 else []
    all_events = [e["id"] for e in camp["events"]]
    fired_any = defaultdict(int)
    results = []
    for k in range(runs):
        camp["_player_hero"] = camp["default_heroes"][0] if k % 3 else "zhao_yun"
        opts = {"cheese": k % 4 == 3, "shuffle": k % 2 == 1, "detours": 0.0 if k < 2 else 0.08, "capture_t": 14 + (k % 5) * 4, "duel_speed": 0.6 + (k % 4) * 0.4}
        s = Sim(camp, 1000 + k, opts)
        st = s.run()
        results.append((st, s.t, s.kos, len(s.fired_ids)))
        for i in s.fired_ids:
            fired_any[i] += 1
        if verbose and k == 0 or st != "victory":
            print("--- run %d (%s) state=%s t=%.0f kos=%d hero=%s opts=%s" % (k, path.split("/")[-1], st, s.t, s.kos, camp["_player_hero"], opts))
            for t, w in s.log:
                print("%7.1f %s" % (t, w))
            for n in sorted(set(s.notes)):
                print("NOTE", n)
    print("runs:", len(results))
    ts = [r[1] for r in results if r[0] == "victory"]
    print("victories: %d/%d; time min/avg/max: %s" % (len(ts), len(results), (round(min(ts)), round(sum(ts) / len(ts)), round(max(ts))) if ts else None))
    print("events never fired in any run:", [e for e in all_events if not fired_any[e]])
    print("events fired in all runs:", len([e for e in all_events if fired_any[e] == runs]), "of", len(all_events))
    partial = {e: fired_any[e] for e in all_events if 0 < fired_any[e] < runs}
    print("events fired in some runs only:", partial)


if __name__ == "__main__":
    main()
