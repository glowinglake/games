# Requests and decisions of fork S1 (gdsim transpiler)

Read by the lead and by S2 (gdrt.obj / gdrt.engine / singletons). Newest first.

## Decisions about the object-model contract
1. **Setters/getters inside the class** (OBJ_CONVENTIONS.md says the setter is not called when a member is written by its bare name inside the
   class). Godot 4 calls the setter for bare `x = v` and `self.x = v` everywhere, except inside the accessor of that same variable. gdsim
   follows Godot 4 (Python `property`; the accessor bodies use the backing attribute `_gd_b_<name>`; the initializer of the variable does not call the setter).
2. **Coroutines**: a function containing `await` is emitted as a Python generator `_gd_co_<name>` plus a wrapper `name = _r_coro(_gd_co_<name>)`
   that calls `obj.start_coroutine()`; callers never see a raw generator. `_init` coroutines work (the wrapper starts them).
3. **Signals** are declared as `_gd_signals = {"name": nparams}` (dict form of `GDObject._gd_sigmap`).
4. **Enums** are `gdsim_rt.EnumDict(obj.GDEnum)` whose `keys()/values()` return `Array` (as GDScript Dictionaries do). S2: you may put this into
   `GDEnum` itself.
5. **`new()` of non-script classes**: the transpiler emits `_r_newn(cls, *args)` (uses `cls.new` when present, else `cls(*args)`), because
   `gdrt.rand.RandomNumberGenerator`, `gdrt.misc.JSON` ... have no `new`.
6. **Native classes that gdrt implements itself** (`RandomNumberGenerator`, `JSON`, `FileAccess`, `DirAccess`, `RegEx`, `RegExMatch`,
   `Marshalls`, `HashingContext`, `ConfigFile`) are taken from `gdrt.rand` / `gdrt.misc` by gdsim, not from `engine.cls()` (the generic API stub
   of `RandomNumberGenerator` returned 0.0 from every method). S2: register them in `engine._classes` to make `engine.cls("RandomNumberGenerator")` right.

## Open points for S2 (gdrt.engine / singletons)
- `gdrt/engine_res.py` is imported by `engine._load_hand()` but did not exist when I started (gdsim tolerates `ImportError` from `new_tree()`).
- `GDScript.new()` with `source_code` + `reload()` (used by next/game/tests/director_checks.gd) is not supported by gdsim.
- Time: `config.sim_time` is 0.0 after `new_tree()`, so scripts that print `Time.get_ticks_usec()` differences print 0 ms. gdsim does not touch it.

## Findings in other people's scripts / tests (run through gdsim)
- `tools/check/tests/ai_officer.gd`: the mock sim has no `pos_of` (officer_ai.gd:1624 `_front_soldier`), the test stops with a script error after 16 of 24 runs.
- `tools/check/tests/world_walls.gd`: check "corner_tower footprint" expects >= 4 segments, kit_walls.gd gives 3.
- `next/game/tests/run_tests.gd` uses the removed class `Combo`.

## gdrt findings (gdrt/containers)
- `Array([&"a"]) == Array(["a"])` is False in gdrt; in Godot `[&"a"] == ["a"]` is true (String and StringName compare equal in `==`).

## Late findings (S1, end of task)

- gdrt/containers: `Packed*Array.append_array(Array)` must accept an Array (Godot converts Array to Packed*Array for builtin method arguments). gdsim_rt._patch_gdrt() patches it locally; please fix in gdrt and then remove the patch.
- Engine stub: `CylinderMesh.get_mesh_arrays()` returns an empty Array. `world_flora.gd:181` (`reed_mesh`) then fails with IndexError, so a full scene-level `Battle._ready` run does not work yet.
- `GDScript.new()` + `source_code` + `reload()` is not supported (used by next/game/tests/director_checks.gd).
- tests (not transpiler): `ai_officer.gd` mock lacks `pos_of` (officer_ai.gd:1624); `world_walls.gd` corner_tower expects >=4 segments but gets 3; `camp2_flow.gd` guandu: events `g_four_without_o5a..d` never fire and an idle player is still `playing` at 1600 s; `campaign_autoplay.gd` bot gets 0 KOs in all four campaigns (direct BattleCore test gets KOs, so combat works); `camp4_flow.gd` did not finish in 280 s on a loaded machine (inconclusive).
