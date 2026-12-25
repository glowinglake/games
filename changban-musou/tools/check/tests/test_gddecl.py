"""Unit tests of gddecl (declaration-level checks). Run: python3 -m unittest discover -s tools/check/tests -p 'test_gddecl.py'

Each case is a tiny script; `expect` lists (line, code) pairs that must appear (only codes owned by gddecl are compared)
and `absent` codes that must not appear anywhere (false-positive guards).
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import gdcheck  # noqa: E402

MINE = {"class-name-clash", "unknown-type", "cyclic-inheritance", "member-redefined", "override-sig", "native-clash",
        "annotation-misuse", "export-type", "onready-with-export", "get-node-default-without-onready", "property-accessor",
        "unused-signal", "empty-file", "redundant-static-unload", "missing-tool", "shadow", "dup-decl",
        "enum-variable-without-default", "unused-private-class-variable", "abstract-rule", "syntax"}


def run(src, files=None, project_godot=None):
    """Check `src` as res://main.gd in a temporary project (extra files: name -> text)."""
    old_env = os.environ.get("GDCHECK_DISABLE")
    os.environ["GDCHECK_DISABLE"] = "gdanalyze"  # test this stage on its own (restored below)
    try:
        return _run(src, files, project_godot)
    finally:
        if old_env is None:
            os.environ.pop("GDCHECK_DISABLE", None)
        else:
            os.environ["GDCHECK_DISABLE"] = old_env


def _run(src, files=None, project_godot=None):
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "project.godot"), "w") as f:
            f.write(project_godot if project_godot is not None else "config_version=5\n")
        for name, txt in (files or {}).items():
            os.makedirs(os.path.dirname(os.path.join(d, name)) or d, exist_ok=True)
            with open(os.path.join(d, name), "w") as f:
                f.write(txt)
        path = os.path.join(d, "main.gd")
        with open(path, "w") as f:
            f.write(src)
        diags = gdcheck.check_file(path)
        return [(x.line, x.severity, x.code) for x in diags if x.code in MINE]


CASES = [
    # name, source, expected (line, code), absent codes
    ("class_name_native", "class_name Timer\nextends Node\n", [(1, "class-name-clash")], ()),
    ("class_name_builtin", "class_name Vector2\nextends Node\n", [(1, "class-name-clash")], ()),
    ("class_name_ok", "class_name MyThing\nextends Node\n", [], ("class-name-clash",)),
    ("inner_class_hides_native", "extends Node\nclass Timer:\n\tpass\n", [(2, "class-name-clash")], ()),
    ("extends_unknown", "extends Wibble\n", [(1, "unknown-type")], ()),
    ("var_unknown_type", "extends Node\nvar x: Wibble\n", [(2, "unknown-type")], ()),
    ("param_unknown_type", "extends Node\nfunc f(a: Wibble) -> void:\n\tpass\n", [(2, "unknown-type")], ()),
    ("return_unknown_type", "extends Node\nfunc f() -> Wibble:\n\treturn null\n", [(2, "unknown-type")], ()),
    ("local_cast_unknown", "extends Node\nfunc f(a) -> void:\n\tvar b = a as Wibble\n\tprint(b)\n", [(3, "unknown-type")], ()),
    ("is_unknown", "extends Node\nfunc f(a) -> bool:\n\treturn a is Wibble\n", [(3, "unknown-type")], ()),
    ("array_unknown_elem", "extends Node\nvar x: Array[Wibble] = []\n", [(2, "unknown-type")], ()),
    ("types_ok", "extends Node\nvar a: Error = OK\nvar b: Node.ProcessMode = Node.PROCESS_MODE_INHERIT\nvar c: Array[int] = []\n"
     "var d: Dictionary[String, Array] = {}\nvar e: Node3D\nvar f: Key = KEY_A\nvar g: Variant\nvar h: Callable\nvar i: PackedVector3Array\n"
     "enum Phase { A, B }\nvar j: Phase = Phase.A\nclass Inner:\n\tvar x: int = 0\nvar k: Inner\nvar m: Mesh.PrimitiveType\n"
     "var n: Vector3.Axis = Vector3.AXIS_X\nvar o: Image.Format\n", [], ("unknown-type",)),
    ("local_const_preload_type", "extends Node\nfunc f() -> void:\n\tconst Foo = preload(\"helper.gd\")\n\tvar x: Foo = null\n\tprint(x)\n",
     [], ("unknown-type",)),
    ("member_native_property", "extends Node3D\nvar position: Vector3\n", [(2, "member-redefined")], ()),
    ("member_native_signal", "extends Node\nvar ready: int\n", [(2, "member-redefined")], ()),
    ("member_native_class", "extends RefCounted\nvar Image: int = 0\n", [(2, "member-redefined")], ()),
    ("member_native_constant", "extends Node\nconst NOTIFICATION_READY = 1\n", [(2, "member-redefined")], ()),
    ("member_builtin_type", "extends RefCounted\nvar Color: int = 0\n", [(2, "member-redefined")], ()),
    ("member_parent_script_var", "extends \"parent.gd\"\nvar hp: int = 1\n", [(2, "member-redefined")], ()),
    ("member_parent_script_ok", "extends \"parent.gd\"\nvar other: int = 1\nfunc heal() -> void:\n\tpass\n", [], ("member-redefined",)),
    ("override_process_no_delta", "extends Node\nfunc _process() -> void:\n\tpass\n", [(2, "override-sig")], ()),
    ("override_ready_param", "extends Node\nfunc _ready(x) -> void:\n\tpass\n", [(2, "override-sig")], ()),
    ("override_input_type", "extends Node\nfunc _input(e: Vector2) -> void:\n\tpass\n", [(2, "override-sig")], ()),
    ("override_return", "extends Node\nfunc _unhandled_input(e: InputEvent) -> bool:\n\treturn true\n", [(2, "override-sig")], ()),
    ("override_ok", "extends Node\nfunc _process(delta: float) -> void:\n\tpass\nfunc _ready():\n\tpass\nfunc _input(event):\n\tpass\n"
     "func _physics_process(_d) -> void:\n\tpass\nfunc _notification(what: int) -> void:\n\tpass\nfunc _init() -> void:\n\tpass\n"
     "func _to_string() -> String:\n\treturn \"x\"\nfunc _get_configuration_warnings() -> PackedStringArray:\n\treturn PackedStringArray()\n"
     "func _unhandled_input(event: InputEvent) -> void:\n\tpass\nfunc _enter_tree() -> void:\n\tpass\n", [], ("override-sig", "native-clash")),
    ("override_set_ok", "extends Object\nfunc _set(property: StringName, value: Variant) -> bool:\n\treturn false\n"
     "func _get(property: StringName) -> Variant:\n\treturn null\n", [], ("override-sig",)),
    ("override_script_parent_ok", "extends \"parent.gd\"\nfunc heal(n: int = 1) -> void:\n\tpass\n", [], ("override-sig",)),
    ("override_script_parent_bad", "extends \"parent.gd\"\nfunc heal() -> void:\n\tpass\n", [(2, "override-sig")], ()),
    ("override_script_parent_ret", "extends \"parent.gd\"\nfunc heal(n: int) -> int:\n\treturn 0\n", [(2, "override-sig")], ()),
    ("native_clash", "extends Node\nfunc queue_free() -> void:\n\tpass\n", [(2, "native-clash")], ()),
    ("native_clash_to_string", "extends RefCounted\nfunc to_string() -> String:\n\treturn \"\"\n", [(2, "native-clash")], ()),
    ("native_clash_free", "extends RefCounted\nfunc free(p: Vector2, r: float) -> bool:\n\treturn true\n",
     [(2, "native-clash"), (2, "override-sig")], ()),
    ("ann_unknown", "extends Node\n@exports var a: int = 1\n", [(2, "annotation-misuse")], ()),
    ("ann_onready_non_node", "extends RefCounted\n@onready var a = 1\n", [(2, "annotation-misuse")], ()),
    ("ann_onready_static", "extends Node\n@onready static var a = 1\n", [(2, "annotation-misuse")], ()),
    ("ann_export_const", "extends Node\n@export const A = 1\n", [(2, "annotation-misuse")], ()),
    ("ann_export_func", "extends Node\n@export func f() -> void:\n\tpass\n", [(2, "annotation-misuse")], ()),
    ("ann_tool_twice", "@tool\n@tool\nextends Node\n", [(2, "annotation-misuse")], ()),
    ("ann_tool_late", "extends Node\n@tool\nvar a := 1\n", [(2, "annotation-misuse")], ()),
    ("ann_tool_ok", "@tool\nclass_name Foo\nextends Node\n", [], ("annotation-misuse",)),
    ("ann_tool_inline_ok", "@tool extends Node\nvar a := 1\n", [], ("annotation-misuse",)),
    ("ann_range_args", "extends Node\n@export_range(0) var a: int = 1\n", [(2, "annotation-misuse")], ()),
    ("ann_range_arg_type", "extends Node\n@export_range(\"a\", \"b\") var a: float = 1.0\n", [(2, "annotation-misuse")], ()),
    ("ann_warning_name", "extends Node\n@warning_ignore(\"nope\")\nfunc f() -> void:\n\tpass\n", [(2, "annotation-misuse")], ()),
    ("ann_icon_ok", "@icon(\"res://x.svg\")\nextends Node\n", [], ("annotation-misuse",)),
    ("ann_group_ok", "extends Node\n@export_group(\"A\")\n@export var a: int = 1\n@export_subgroup(\"B\", \"b_\")\n@export var b := 2.0\n", [],
     ("annotation-misuse", "export-type")),
    ("ann_region_unbalanced", "extends Node\n@warning_ignore_restore(\"unused_variable\")\nvar a := 1\n", [(2, "annotation-misuse")], ()),
    ("ann_two_exports", "extends Node\n@export @export_range(0, 1) var a: float = 0.5\n", [(2, "annotation-misuse")], ()),
    ("export_object", "extends Node\n@export var a: Object = null\n", [(2, "export-type")], ()),
    ("export_no_type", "extends Node\n@export var a\n", [(2, "export-type")], ()),
    ("export_range_string", "extends Node\n@export_range(0, 10) var a: String = \"\"\n", [(2, "export-type")], ()),
    ("export_ok", "extends Node\n@export var a: int = 1\n@export var b := 2.0\n@export var c: Node\n@export var d: Texture2D\n"
     "@export var e: Array[Node3D]\n@export var f: PackedStringArray\n@export_range(0.0, 1.0, 0.1) var g := 0.5\n"
     "@export_range(0, 10) var h: int = 3\n@export_enum(\"A\", \"B\") var i: String = \"A\"\n@export_enum(\"A\", \"B\") var j: int = 0\n"
     "@export_file(\"*.json\") var k: String = \"\"\n@export_flags(\"A\", \"B\") var l: int = 0\n@export var m: Color = Color.RED\n"
     "@export var n: Dictionary = {}\n@export var o: Vector3 = Vector3.ZERO\n@export_multiline var p: String = \"\"\n"
     "@export var q: Resource\n@export_color_no_alpha var r: Color = Color.RED\n@export_node_path(\"Node3D\") var s: NodePath\n"
     "@export_range(0, 1) var t: float = 0.5\n@export_range(1, 100, 1, \"or_greater\") var u: int = 1\n@export var v := Vector2.ZERO\n"
     "@export_exp_easing var w: float = 1.0\n@export var x := \"abc\"\n@export var y: bool = true\n@export var z := 1\n",
     [], ("export-type", "annotation-misuse")),
    ("export_node_in_refcounted", "extends RefCounted\n@export var a: Node\n", [(2, "export-type")], ()),
    ("onready_export", "extends Node\n@export @onready var t: Node = null\n", [(2, "onready-with-export")], ()),
    ("get_node_default", "extends Node\nvar l: Label = $Label\n", [(2, "get-node-default-without-onready")], ()),
    ("get_node_default_call", "extends Node\nvar l = get_node(\"A\")\n", [(2, "get-node-default-without-onready")], ()),
    ("get_node_onready_ok", "extends Node\n@onready var l: Label = $Label\n@onready var m := get_node(\"A\") as Node3D\n", [],
     ("get-node-default-without-onready",)),
    ("setget_missing", "extends RefCounted\nvar hp: int = 0: set = set_hp\n", [(2, "property-accessor")], ()),
    ("setget_ok", "extends RefCounted\nvar hp: int = 0: set = set_hp, get = get_hp\nfunc set_hp(v: int) -> void:\n\thp = v\n"
     "func get_hp() -> int:\n\treturn hp\nvar mp: int:\n\tget:\n\t\treturn 1\n\tset(v):\n\t\tprint(v)\n", [], ("property-accessor",)),
    ("setget_signature", "extends RefCounted\nvar hp: int = 0: set = set_hp\nfunc set_hp() -> void:\n\tpass\n", [(2, "property-accessor")], ()),
    ("unused_signal", "extends Node\nsignal died\n", [(2, "unused-signal")], ()),
    ("used_signal", "extends Node\nsignal died\nfunc f() -> void:\n\tdied.emit()\n", [], ("unused-signal",)),
    ("used_signal_string", "extends Node\nsignal died\nfunc f() -> void:\n\temit_signal(\"died\")\n", [], ("unused-signal",)),
    ("ignored_signal", "extends Node\n@warning_ignore(\"unused_signal\")\nsignal died\n", [], ("unused-signal",)),
    ("empty_file", "# nothing\n", [(1, "empty-file")], ()),
    ("static_unload_redundant", "@static_unload\nextends RefCounted\nvar a := 1\n", [(1, "redundant-static-unload")], ()),
    ("static_unload_ok", "@static_unload\nextends RefCounted\nstatic var a := 1\n", [], ("redundant-static-unload",)),
    ("enum_dup", "extends Node\nenum E { A, B, A }\n", [(2, "dup-decl")], ()),
    ("enum_default", "extends Node\nenum E { A = 1, B }\nvar e: E\n", [(3, "enum-variable-without-default")], ()),
    ("enum_default_ok", "extends Node\nenum E { A, B }\nvar e: E\n", [], ("enum-variable-without-default",)),
    ("param_shadow_member", "extends Node\nvar hp := 1\nfunc f(hp: int) -> void:\n\tprint(hp)\n", [(3, "shadow")], ()),
    ("param_shadow_native_prop", "extends Node\nfunc f(name: String) -> void:\n\tprint(name)\n", [(2, "shadow")], ()),
    ("param_shadow_global_fn", "extends RefCounted\nfunc f(min: int) -> void:\n\tprint(min)\n", [(2, "shadow")], ()),
    ("param_shadow_ignored", "extends Node\n@warning_ignore(\"shadowed_variable_base_class\")\nfunc f(name: String) -> void:\n\tprint(name)\n", [],
     ("shadow",)),
    ("param_shadow_ignored_wrong_name", "extends Node\n@warning_ignore(\"unused_variable\")\nfunc f(name: String) -> void:\n\tprint(name)\n",
     [(3, "shadow")], ()),
    ("region_ignore", "extends Control\n@warning_ignore_start(\"shadowed_variable_base_class\")\nfunc f(name: String) -> void:\n\tprint(name)\n"
     "@warning_ignore_restore(\"shadowed_variable_base_class\")\nfunc g(size: int) -> void:\n\tprint(size)\n", [(6, "shadow")], ()),
    ("native_clash_ignored", "extends Node\n@warning_ignore(\"native_method_override\")\nfunc queue_free() -> void:\n\tpass\n", [],
     ("native-clash",)),
    ("abstract_ok", "@abstract\nclass_name AbsBase\nextends Node\n@abstract func f() -> void\nfunc g() -> void:\n\tpass\n", [],
     ("annotation-misuse",)),
    ("member_parent_func_var", "extends \"parent.gd\"\nvar heal: int = 1\n", [(2, "member-redefined")], ()),
    ("abstract_class_missing", "extends Node\n@abstract func f() -> void\n", [(1, "abstract-rule")], ()),
    ("abstract_impl_missing", "extends \"abs_base.gd\"\nfunc g() -> void:\n\tpass\n", [(1, "abstract-rule")], ()),
    ("abstract_impl_ok", "extends \"abs_base.gd\"\nfunc f() -> void:\n\tpass\n", [], ("abstract-rule",)),
    ("abstract_child_abstract_ok", "@abstract\nextends \"abs_base.gd\"\n", [], ("abstract-rule",)),
    ("func_no_body", "extends Node\nfunc f() -> void\n", [(2, "syntax")], ()),
    ("abstract_with_body", "@abstract\nextends Node\n@abstract func f() -> void:\n\tpass\n", [(4, "syntax")], ()),
    ("cycle", "extends Node\nclass A extends B:\n\tpass\nclass B extends A:\n\tpass\n", [(2, "cyclic-inheritance")], ()),
    ("missing_tool", "extends \"tool_parent.gd\"\nvar a := 1\n", [(1, "missing-tool")], ()),
    ("unused_private", "extends Node\nvar _x := 1\nvar _y := 2\nfunc f() -> int:\n\treturn _y\n", [(2, "unused-private-class-variable")], ()),
]

FILES = {
    "parent.gd": "class_name Parent\nextends Node\nvar hp: int = 1\nfunc heal(n: int) -> void:\n\tpass\n",
    "helper.gd": "extends RefCounted\n",
    "tool_parent.gd": "@tool\nextends Node\n",
    "abs_base.gd": "@abstract\nclass_name AbsB\nextends Node\n@abstract func f() -> void\n",
}


class TestDecl(unittest.TestCase):
    def test_cases(self):
        for name, src, expect, absent in CASES:
            with self.subTest(name):
                got = run(src, FILES)
                gotset = {(l, c) for l, s, c in got}
                for e in expect:
                    self.assertIn(e, gotset, "%s: expected %s, got %s" % (name, e, got))
                gotcodes = {c for l, s, c in got}
                for c in absent:
                    self.assertNotIn(c, gotcodes, "%s: unexpected %s in %s" % (name, c, got))

    def test_autoload_clash(self):
        pg = 'config_version=5\n[autoload]\nGameState="*res://state.gd"\n'
        got = run("class_name GameState\nextends Node\n", {"state.gd": "extends Node\n"}, pg)
        self.assertIn((1, "error", "class-name-clash"), got)

    def test_project_warning_level(self):
        pg = "config_version=5\n[debug]\ngdscript/warnings/unused_signal=0\ngdscript/warnings/shadowed_variable_base_class=2\n"
        got = run("extends Node\nsignal died\nfunc f(name: String) -> void:\n\tprint(name)\n", {}, pg)
        self.assertNotIn("unused-signal", [c for l, s, c in got])
        self.assertIn((3, "error", "shadow"), got)

    def test_global_class_dup(self):
        got = run("class_name Parent\nextends Node\n", dict(FILES, **{"a_first.gd": "class_name Parent\nextends Node\n"}))
        self.assertIn((1, "error", "class-name-clash"), got)


def run_project(files, project_godot="config_version=5\n"):
    """Check a whole temporary project; returns {res path: [(line, severity, code)]} for non-empty entries."""
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "project.godot"), "w") as f:
            f.write(project_godot)
        for name, txt in files.items():
            os.makedirs(os.path.dirname(os.path.join(d, name)) or d, exist_ok=True)
            with open(os.path.join(d, name), "w") as f:
                f.write(txt)
        res = gdcheck.check_project(d)
        return {k: [(x.line, x.severity, x.code) for x in v] for k, v in res.items() if v}


class TestProject(unittest.TestCase):
    def test_unknown_action(self):
        r = run_project({"a.gd": "extends Node\nfunc f() -> bool:\n\treturn Input.is_action_pressed(\"jump\") or Input.is_action_pressed(\"ui_accept\")\n"})
        self.assertIn((3, "warning", "unknown-action"), r.get("res://a.gd", []))
        self.assertEqual([x for x in r.get("res://a.gd", []) if x[2] == "unknown-action"].__len__(), 1)

    def test_defined_action_project_godot(self):
        pg = "config_version=5\n[input]\njump={\n\"deadzone\": 0.5,\n\"events\": []\n}\n"
        r = run_project({"a.gd": "extends Node\nfunc f() -> bool:\n\treturn Input.is_action_pressed(\"jump\")\n"}, pg)
        self.assertNotIn("unknown-action", [c for k, v in r.items() for l, s, c in v])

    def test_defined_action_add_action(self):
        r = run_project({"a.gd": "extends Node\nfunc _ready() -> void:\n\tInputMap.add_action(\"fire\")\n"
                         "func f() -> bool:\n\treturn Input.is_action_pressed(\"fire\")\n"})
        self.assertNotIn("unknown-action", [c for k, v in r.items() for l, s, c in v])

    def test_defined_action_table(self):
        r = run_project({"c.gd": "class_name Ctl\nextends RefCounted\nconst NAMES := [\"left\", \"right\"]\n"
                         "static func setup() -> void:\n\tfor n in NAMES:\n\t\tInputMap.add_action(n)\n",
                         "a.gd": "extends Node\nfunc f() -> float:\n\treturn Input.get_axis(\"left\", \"right\")\n"})
        self.assertNotIn("unknown-action", [c for k, v in r.items() for l, s, c in v])

    def test_get_vector_actions(self):
        r = run_project({"a.gd": "extends Node\nfunc f() -> Vector2:\n\treturn Input.get_vector(\"a\", \"b\", \"c\", \"d\")\n"})
        self.assertEqual(len([x for x in r.get("res://a.gd", []) if x[2] == "unknown-action"]), 4)

    def test_missing_main_scene_and_autoload(self):
        pg = 'config_version=5\n[application]\nrun/main_scene="res://main.tscn"\n[autoload]\nG="*res://g.gd"\n'
        r = run_project({"a.gd": "extends Node\n"}, pg)
        got = r.get("res://project.godot", [])
        self.assertEqual(sorted(c for l, s, c in got), ["bad-path", "bad-path"])

    def test_scene_missing_resource(self):
        r = run_project({"a.gd": "extends Node\n", "main.tscn": '[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://nope.gd" id="1"]\n'
                         '[ext_resource type="Script" path="res://a.gd" id="2"]\n'})
        self.assertEqual(r.get("res://main.tscn"), [(3, "error", "bad-path")])

    def test_file_access_missing(self):
        r = run_project({"a.gd": "extends Node\nfunc f() -> void:\n\tvar f := FileAccess.open(\"res://data/x.json\", FileAccess.READ)\n\tprint(f)\n"})
        self.assertIn((3, "warning", "bad-path"), r.get("res://a.gd", []))

    def test_dup_class_name_project(self):
        r = run_project({"a.gd": "class_name Dup\nextends Node\n", "b.gd": "class_name Dup\nextends Node\n"})
        flagged = [k for k, v in r.items() if any(c == "class-name-clash" for l, s, c in v)]
        self.assertEqual(flagged, ["res://b.gd"])

    def test_files_subset_skips_project_checks(self):
        pg = 'config_version=5\n[application]\nrun/main_scene="res://main.tscn"\n'
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "project.godot"), "w") as f:
                f.write(pg)
            with open(os.path.join(d, "a.gd"), "w") as f:
                f.write("extends Node\n")
            res = gdcheck.check_project(d, [os.path.join(d, "a.gd")])
            self.assertNotIn("res://project.godot", res)


if __name__ == "__main__":
    unittest.main()
