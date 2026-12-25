#!/usr/bin/env python3
"""Tests of tools/check/gdapi.py against the real Godot 4.8-stable class reference (data/api.json).

Run:  python3 tools/check/tests/test_gdapi.py        (or: python3 -m unittest discover -s tools/check/tests)
No Godot binary is involved; the XML under data/xml_src is only parsed as text.
"""
import json
import os
import subprocess
import sys
import time
import unittest
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.dirname(HERE)
sys.path.insert(0, CHECK)
import gdapi  # noqa: E402

XML_DIR = os.path.join(CHECK, "data", "xml_src")

# types that exist only in GDExtension-facing (native pointer) methods; they cannot be named in GDScript
NATIVE_POINTER_TYPES_OK = lambda t: t.rstrip().endswith("*")  # noqa: E731


class TestGdapi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = gdapi.load()

    # ---- basics ------------------------------------------------------------------------------
    def test_version(self):
        self.assertEqual(self.api.version, "4.8-stable")
        self.assertEqual(self.api.commit, "6b1d9928daae3867beddb1110a99468b4b09cf34")

    def test_counts(self):
        a = self.api
        self.assertTrue(1000 <= len(a.classes) <= 1100, len(a.classes))
        self.assertEqual(len(a.builtins), 38)
        n_doc = sum(1 for c in a.classes.values() for m in c.methods.values() if not m.synthetic)
        n_all = sum(len(c.methods) for c in a.classes.values())
        self.assertTrue(9000 <= n_doc <= 11000, n_doc)        # documented in the XML
        self.assertTrue(n_all > n_doc, (n_all, n_doc))        # + plain property accessors the XML hides
        self.assertEqual(len(a.globals.singletons), 42)
        self.assertEqual(len(a.gdscript.annotations), 36)
        self.assertNotIn("@GlobalScope", a.classes)
        self.assertNotIn("@GDScript", a.classes)
        self.assertNotIn("@GlobalScope", a.builtins)
        for k in ("Object", "Node", "Resource", "Input", "OS", "GDScript", "JSON", "RegEx"):
            self.assertIn(k, a.classes, k)

    def test_builtin_names(self):
        want = ("bool int float String StringName NodePath Vector2 Vector2i Vector3 Vector3i Vector4 Vector4i Rect2 "
                "Rect2i AABB Plane Quaternion Basis Transform2D Transform3D Projection Color Array Dictionary "
                "Callable Signal RID PackedByteArray PackedInt32Array PackedInt64Array PackedFloat32Array "
                "PackedFloat64Array PackedStringArray PackedVector2Array PackedVector3Array PackedColorArray "
                "PackedVector4Array Variant").split()
        for n in want:
            self.assertIn(n, self.api.builtins, n)
            self.assertEqual(self.api.builtins[n].kind, "builtin")
            self.assertIs(self.api.cls(n), self.api.builtins[n])
        self.assertEqual(sorted(self.api.builtins), sorted(want))

    def test_fast_load(self):
        gdapi._API = None
        t = time.perf_counter()
        gdapi.load()
        dt = time.perf_counter() - t
        self.assertLess(dt, 0.5, dt)
        t = time.perf_counter()
        r = subprocess.run([sys.executable, "-I", "-c",
                            "import sys; sys.path.insert(0, %r); import gdapi; a = gdapi.load(); print(len(a.classes))" % CHECK],
                           capture_output=True, text=True, timeout=60)
        dt2 = time.perf_counter() - t
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertLess(dt2, 0.5, dt2)  # whole fresh interpreter incl. import
        gdapi._API = None
        type(self).api = gdapi.load()

    def test_json_is_source_of_truth(self):
        with open(gdapi.JSON_PATH, encoding="utf-8") as f:
            d = json.load(f)
        for k in ("format", "version", "commit", "classes", "builtins", "globals", "gdscript"):
            self.assertIn(k, d)
        self.assertEqual(len(d["classes"]), len(self.api.classes))

    # ---- class lookups -----------------------------------------------------------------------
    def test_node3d(self):
        n3 = self.api.cls("Node3D")
        self.assertEqual(n3.kind, "class")
        self.assertEqual(n3.parent, "Node")
        self.assertIn("look_at", n3.methods)
        m = n3.methods["look_at"]
        self.assertEqual([a.name for a in m.args], ["target", "up", "use_model_front"])
        self.assertEqual(m.args[1].default, "Vector3(0, 1, 0)")
        self.assertEqual(m.ret, "void")
        self.assertEqual(n3.members["global_position"].type, "Vector3")
        self.assertIn("visibility_changed", n3.signals)
        self.assertEqual(n3.signals["visibility_changed"].args, [])
        self.assertTrue(n3.brief)

    def test_inheritance_chain(self):
        self.assertEqual(self.api.ancestors("MeshInstance3D"),
                         ["MeshInstance3D", "GeometryInstance3D", "VisualInstance3D", "Node3D", "Node", "Object"])
        self.assertEqual(self.api.parent("Node3D"), "Node")
        self.assertIsNone(self.api.parent("Object"))
        self.assertIsNone(self.api.parent("Nope"))
        self.assertEqual(self.api.ancestors("Nope"), [])
        self.assertEqual(self.api.ancestors("Vector2"), ["Vector2"])
        self.assertTrue(self.api.is_subclass("MeshInstance3D", "Node"))
        self.assertTrue(self.api.is_subclass("Node", "Node"))
        self.assertFalse(self.api.is_subclass("Node", "Node3D"))
        self.assertTrue(self.api.is_subclass("Node3D", "Object"))

    def test_every_parent_exists(self):
        for c in self.api.classes.values():
            if c.parent is not None:
                self.assertIn(c.parent, self.api.classes, "%s -> %s" % (c.name, c.parent))
            if c.name != "Object":
                self.assertEqual(self.api.ancestors(c.name)[-1], "Object", c.name)
        for c in self.api.builtins.values():
            self.assertIsNone(c.parent)

    def test_find_member(self):
        f = self.api.find_member
        kind, obj, owner = f("MeshInstance3D", "look_at")
        self.assertEqual((kind, owner), ("method", "Node3D"))
        self.assertIs(obj, self.api.cls("Node3D").methods["look_at"])
        kind, obj, owner = f("MeshInstance3D", "global_position")
        self.assertEqual((kind, owner, obj.type), ("property", "Node3D", "Vector3"))
        kind, obj, owner = f("MeshInstance3D", "ready")
        self.assertEqual((kind, owner), ("signal", "Node"))
        kind, obj, owner = f("Node3D", "NOTIFICATION_READY")
        self.assertEqual((kind, owner), ("constant", "Node"))
        kind, obj, owner = f("Sprite3D", "ProcessMode")
        self.assertEqual((kind, owner), ("enum", "Node"))
        kind, obj, owner = f("Button", "font_color")
        self.assertEqual(kind, "theme_item")
        kind, obj, owner = f("AcceptDialog", "exclusive")
        self.assertEqual((kind, owner, obj.overrides), ("property", "AcceptDialog", "Window"))
        self.assertIsNone(f("Node3D", "no_such_member"))
        self.assertIsNone(f("NoSuchClass", "x"))
        kind, obj, owner = f("Vector2", "length")
        self.assertEqual((kind, owner), ("method", "Vector2"))
        self.assertEqual(f("Vector2", "x")[0], "property")
        self.assertEqual(f("Vector2", "ZERO")[0], "constant")

    def test_object_connect_not_static(self):
        m = self.api.cls("Object").methods["connect"]
        self.assertFalse(m.static)
        self.assertFalse(m.virtual)
        self.assertEqual([a.name for a in m.args], ["signal", "callable", "flags"])
        self.assertEqual(m.ret_enum_full, "Error")
        self.assertEqual(m.args[2].default, "0")
        # a real static method
        self.assertTrue(self.api.cls("Vector2").methods["from_angle"].static)
        self.assertTrue(self.api.cls("Time").methods["get_ticks_msec"].static is False)  # singleton method, not static
        self.assertTrue(self.api.cls("Object").methods["call"].vararg)
        self.assertTrue(self.api.cls("Object").methods["get"].const)

    def test_virtuals(self):
        a = self.api
        n = a.cls("Node").methods
        for name in ("_ready", "_process", "_physics_process", "_input", "_unhandled_input", "_enter_tree", "_exit_tree"):
            self.assertTrue(n[name].virtual, name)
        self.assertEqual(gdapi.signature(n["_process"]), "virtual _process(delta: float) -> void")
        self.assertEqual([x.type for x in n["_input"].args], ["InputEvent"])
        self.assertTrue(a.cls("CanvasItem").methods["_draw"].virtual)
        self.assertTrue(a.cls("Object").methods["_get_property_list"].virtual)
        self.assertEqual(a.cls("Object").methods["_get_property_list"].ret, "Dictionary[]")
        self.assertTrue(a.cls("Object").methods["_init"].virtual)
        self.assertTrue(a.cls("Control").methods["_gui_input"].virtual)
        v = a.virtuals("Node3D")
        self.assertEqual(v["_ready"][1], "Node")
        self.assertIn("_notification", v)
        self.assertNotIn("_draw", v)
        self.assertIn("_draw", a.virtuals("Sprite2D"))
        self.assertFalse(n["add_child"].virtual)

    # ---- builtins ----------------------------------------------------------------------------
    def test_vector2(self):
        v = self.api.builtins["Vector2"]
        self.assertEqual(v.kind, "builtin")
        self.assertIn("length", v.methods)
        self.assertEqual(v.methods["length"].ret, "float")
        self.assertTrue(v.methods["length"].const)
        sig = [[(a.name, a.type) for a in c.args] for c in v.constructors]
        self.assertIn([], sig)
        self.assertIn([("from", "Vector2")], sig)
        self.assertIn([("from", "Vector2i")], sig)  # Vector2i copy
        self.assertIn([("x", "float"), ("y", "float")], sig)
        z = v.constants["ZERO"]
        self.assertEqual((z.value, z.type), ("Vector2(0, 0)", "Vector2"))
        self.assertEqual(v.constants["AXIS_X"].value, 0)
        self.assertEqual(v.constants["AXIS_X"].enum_full, "Vector2.Axis")
        mul = [o for o in v.operators if o.name == "*"]
        self.assertTrue(any(o.right == "float" and o.ret == "Vector2" and o.left == "Vector2" for o in mul))
        self.assertTrue(any(o.right == "Vector2" for o in mul))
        self.assertTrue(any(o.name == "unary-" and o.right is None for o in v.operators))
        self.assertEqual(v.members["x"].type, "float")
        self.assertFalse(v.members["x"].readonly)
        self.assertEqual(v.indexing_return_type, "float")
        self.assertFalse(v.is_keyed)

    def test_array_and_dictionary(self):
        arr = self.api.builtins["Array"]
        self.assertIn("push_back", arr.methods)
        self.assertEqual(arr.methods["push_back"].args[0].type, "Variant")
        self.assertEqual(arr.methods["push_back"].ret, "void")
        self.assertEqual(arr.indexing_return_type, "Variant")
        self.assertFalse(arr.is_keyed)
        self.assertTrue(any(o.name == "[]" and o.right == "int" for o in arr.operators))
        d = self.api.builtins["Dictionary"]
        self.assertTrue(d.is_keyed)
        self.assertEqual(d.indexing_return_type, "Variant")
        self.assertEqual(self.api.builtins["String"].indexing_return_type, "String")
        self.assertEqual(self.api.builtins["PackedByteArray"].indexing_return_type, "int")

    def test_color(self):
        c = self.api.builtins["Color"]
        self.assertIn("lerp", c.methods)
        m = c.methods["lerp"]
        self.assertEqual([(a.name, a.type) for a in m.args], [("to", "Color"), ("weight", "float")])
        self.assertEqual(m.ret, "Color")
        self.assertEqual(c.constants["RED"].type, "Color")
        self.assertTrue(c.methods["from_hsv"].static)

    # ---- globals -----------------------------------------------------------------------------
    def test_global_functions(self):
        g = self.api.globals
        f = g.functions["clampf"]
        self.assertEqual(f.ret, "float")
        self.assertEqual([(a.name, a.type) for a in f.args], [("value", "float"), ("min", "float"), ("max", "float")])
        for n in ("abs", "clamp", "lerp", "print", "randf", "randi", "randi_range", "sin", "sqrt", "move_toward",
                  "lerp_angle", "wrapf", "fmod", "push_error", "str", "maxf", "minf", "is_instance_valid", "snappedf"):
            self.assertIn(n, g.functions, n)
        self.assertTrue(g.functions["print"].vararg)
        self.assertEqual(g.functions["lerp"].ret, "Variant")
        self.assertNotIn("preload", g.functions)

    def test_global_constants_and_enums(self):
        g = self.api.globals
        k = g.constants["KEY_ESCAPE"]
        self.assertEqual((k.value, k.enum, k.enum_full, k.type), (4194305, "Key", "Key", "int"))
        self.assertEqual(g.enums["Key"].values["KEY_ESCAPE"], 4194305)
        self.assertFalse(g.enums["Key"].bitfield)
        self.assertEqual(g.constants["OK"].enum_full, "Error")
        self.assertIn("ERR_FILE_NOT_FOUND", g.constants)
        self.assertEqual(g.constants["TYPE_INT"].enum_full, "Variant.Type")
        self.assertEqual(g.enums["Variant.Type"].values["TYPE_INT"], 2)
        self.assertTrue(g.enums["KeyModifierMask"].bitfield)
        # PI, TAU, INF, NAN live in @GDScript.xml; they are merged into globals.constants
        for n in ("PI", "TAU", "INF", "NAN"):
            self.assertIn(n, g.constants, n)
            self.assertIn(n, self.api.gdscript.constants, n)
            self.assertEqual(g.constants[n].owner, "@GDScript")
            self.assertEqual(g.constants[n].type, "float")
        self.assertAlmostEqual(g.constants["PI"].value, 3.14159265358979)
        self.assertEqual(g.constants["INF"].value, "inf")
        self.assertEqual(g.constants["KEY_ESCAPE"].owner, "@GlobalScope")
        self.assertEqual(g.enums["Side"].values["SIDE_LEFT"], 0)
        self.assertIn("MOUSE_BUTTON_LEFT", g.enums["MouseButton"].values)

    def test_singletons(self):
        a = self.api
        self.assertEqual(a.globals.singletons["Input"], "Input")
        self.assertEqual(a.globals.singletons["OS"], "OS")
        for name, cn in a.globals.singletons.items():
            self.assertIn(cn, a.classes, name)
            self.assertEqual(a.classes[cn].kind, "singleton", name)
        m = a.cls("Input").methods["is_action_pressed"]
        self.assertEqual(m.ret, "bool")
        self.assertEqual(m.args[0].type, "StringName")
        self.assertEqual(a.find_global("Input")[0], "singleton")
        self.assertEqual(a.find_global("lerp")[0], "function")
        self.assertEqual(a.find_global("load")[0], "gdscript_function")
        self.assertEqual(a.find_global("PI")[0], "constant")
        self.assertEqual(a.find_global("Key")[0], "enum")
        self.assertEqual(a.find_global("Node3D")[0], "class")
        self.assertEqual(a.find_global("Vector2")[0], "builtin")
        self.assertIsNone(a.find_global("zzz"))

    def test_gdscript_scope(self):
        gd = self.api.gdscript
        for n in ("Color8", "assert", "char", "convert", "len", "load", "ord", "preload", "print_debug", "range",
                  "type_exists", "is_instance_of", "inst_to_dict", "dict_to_inst", "get_stack", "print_stack"):
            self.assertIn(n, gd.functions, n)
        self.assertEqual(len(gd.functions), 16)
        self.assertTrue(gd.functions["range"].vararg)
        self.assertEqual(gd.functions["load"].ret, "Resource")
        self.assertEqual(gd.functions["len"].args[0].type, "Variant")

    def test_annotations(self):
        an = self.api.gdscript.annotations
        for n in ("@export", "@onready", "@export_range", "@warning_ignore", "@rpc", "@tool", "@icon", "@export_enum",
                  "@export_group", "@export_file", "@export_flags", "@export_node_path", "@abstract",
                  "@export_tool_button", "@static_unload", "@export_multiline", "@export_color_no_alpha"):
            self.assertIn(n, an, n)
        r = an["@export_range"]
        self.assertEqual([(a.name, a.type, a.default) for a in r.args],
                         [("min", "float", None), ("max", "float", None), ("step", "float", "1.0"),
                          ("extra_hints", "String", '""')])
        self.assertTrue(r.vararg)
        self.assertEqual(r.qualifiers, "vararg")
        self.assertEqual(an["@export"].args, [])
        self.assertFalse(an["@export"].vararg)
        self.assertEqual([a.name for a in an["@rpc"].args], ["mode", "sync", "transfer_mode", "transfer_channel"])
        self.assertEqual(an["@export_custom"].args[0].enum_full, "PropertyHint")
        self.assertTrue(an["@export_enum"].vararg)
        self.assertTrue(an["@warning_ignore"].vararg)

    # ---- types and enums ---------------------------------------------------------------------
    def test_split_type(self):
        s = gdapi.split_type
        self.assertEqual(s("Array[Node]"), ("Array", ["Node"]))
        self.assertEqual(s("Node[]"), ("Array", ["Node"]))
        self.assertEqual(s("int[]"), ("Array", ["int"]))
        self.assertEqual(s("Dictionary[StringName, Variant]"), ("Dictionary", ["StringName", "Variant"]))
        self.assertEqual(s("Dictionary[String, Array[int]]"), ("Dictionary", ["String", "Array[int]"]))
        self.assertEqual(s("Array[Array[int]]"), ("Array", ["Array[int]"]))
        self.assertEqual(s("Node"), ("Node", []))
        self.assertEqual(s("Variant"), ("Variant", []))
        self.assertEqual(s("const uint8_t*"), ("const uint8_t*", []))
        self.assertEqual(gdapi.norm_type("Node[]"), "Array[Node]")
        self.assertEqual(gdapi.norm_type("Dictionary[StringName, Variant]"), "Dictionary[StringName, Variant]")
        self.assertEqual(self.api.cls("Node").methods["get_children"].ret, "Node[]")

    def test_enum_resolution_nested_and_local(self):
        a = self.api
        e1 = a.resolve_enum("Node.ProcessMode")
        self.assertIsNotNone(e1)
        self.assertIs(e1, a.resolve_enum("ProcessMode", "Node"))
        self.assertIs(e1, a.resolve_enum("ProcessMode", "Sprite3D"))  # ancestor context
        self.assertIsNone(a.resolve_enum("ProcessMode"))               # relative name without context
        self.assertEqual(e1.values["PROCESS_MODE_INHERIT"], 0)
        self.assertEqual(e1.values["PROCESS_MODE_ALWAYS"], 3)
        self.assertEqual(e1.full_name, "Node.ProcessMode")
        self.assertIs(e1, a.cls("Node").enums["ProcessMode"])
        self.assertIs(a.resolve_enum("Key"), a.globals.enums["Key"])
        self.assertIs(a.resolve_enum("Variant.Type"), a.globals.enums["Variant.Type"])
        self.assertIsNone(a.resolve_enum("Node.NoSuchEnum"))
        self.assertIsNone(a.resolve_enum(""))
        self.assertIsNone(a.resolve_enum(None))
        m = a.cls("Node").methods["add_child"]
        self.assertEqual((m.args[2].type, m.args[2].enum), ("int", "Node.InternalMode"))
        self.assertIs(a.resolve_enum(m.args[2].enum, "Node"), a.cls("Node").enums["InternalMode"])
        # XML spellings: constants use the class-local name ('ProcessMode'), parameters the full one
        k = a.cls("Node").constants["PROCESS_MODE_ALWAYS"]
        self.assertEqual((k.enum, k.enum_full, k.value), ("ProcessMode", "Node.ProcessMode", 3))
        self.assertIs(a.resolve_enum(k.enum, "Node"), e1)
        # global enum spelled without dot in a class element
        self.assertEqual(a.cls("Object").methods["connect"].ret_enum, "Error")
        self.assertIs(a.resolve_enum("Error", "Object"), a.globals.enums["Error"])
        self.assertTrue(a.resolve_enum("Object.ConnectFlags").bitfield)
        self.assertTrue(a.resolve_enum("Node.ProcessThreadMessages").bitfield)

    def test_all_enum_strings_resolve(self):
        refs = list(gdapi._all_enum_refs(self.api))
        self.assertGreater(len(refs), 7000)
        bad = []
        for where, owner, raw, full in refs:
            e = self.api.resolve_enum(raw, owner)
            if e is None or full is None or self.api.resolve_enum(full) is not e:
                bad.append((where, raw, full))
        self.assertEqual(bad, [], "%d unresolvable enum references, first: %r" % (len(bad), bad[:5]))

    def test_every_type_is_known_except_native_pointers(self):
        unknown = {}
        for where, t in gdapi._all_type_refs(self.api):
            if not self.api.type_known(t):
                unknown.setdefault(t, where)
        odd = {t: w for t, w in unknown.items() if not NATIVE_POINTER_TYPES_OK(t)}
        self.assertEqual(odd, {})
        # the pointer types occur only in GDExtension-only classes (virtual / extension classes)
        for t, w in unknown.items():
            cn = w.split(".")[0]
            self.assertTrue(cn.endswith("Extension") or cn in ("AudioEffectInstance", "MovieWriter",
                            "GDExtensionManager", "OpenXRAPIExtension", "ScriptLanguageExtension"), (t, w))

    # ---- flags -------------------------------------------------------------------------------
    def test_instantiable(self):
        a = self.api
        for n in ("Object", "Node", "Node3D", "Resource", "RefCounted", "Control", "Timer", "Shader", "RegEx",
                  "JSON", "Image", "MeshInstance3D", "GDScript", "HTTPRequest", "ArrayMesh", "StandardMaterial3D"):
            self.assertIs(a.cls(n).instantiable, True, n)
        for n in ("CanvasItem", "FileAccess", "Viewport", "Script", "Input", "OS", "Engine", "RenderingServer",
                  "XRInterface", "CollisionObject3D", "PhysicsBody3D", "EditorPlugin", "EditorInterface"):
            self.assertIs(a.cls(n).instantiable, False, n)
        self.assertIn("virtual", a.cls("Texture2D").class_flags)
        self.assertIs(a.cls("Texture2D").instantiable, True)  # registered with GDREGISTER_VIRTUAL_CLASS: has a creator
        self.assertIn("abstract", a.cls("CanvasItem").class_flags)
        self.assertIn("singleton", a.cls("Input").class_flags)
        self.assertIn("editor", a.cls("EditorPlugin").class_flags)
        self.assertIn("custom_instance", a.cls("Crypto").class_flags)
        self.assertEqual(a.cls("EditorPlugin").api_type, "editor")
        self.assertEqual(a.cls("Node").api_type, "core")
        self.assertIsNone(a.cls("Vector2").instantiable)
        none = [c.name for c in a.classes.values() if c.instantiable is None]
        self.assertEqual(none, [])
        # every singleton and every editor-API class is False
        for c in a.classes.values():
            if c.kind == "singleton" or c.api_type == "editor":
                self.assertIs(c.instantiable, False, c.name)

    def test_deprecated_and_experimental(self):
        a = self.api
        dep = [m for c in a.classes.values() for m in c.methods.values() if m.deprecated]
        self.assertGreater(len(dep), 100)
        for m in dep[:50]:
            self.assertIsInstance(m.deprecated, str)
            self.assertTrue(m.deprecated)
        self.assertGreater(sum(1 for c in a.classes.values() if c.experimental), 10)
        self.assertIsNone(a.cls("Node").deprecated)

    def test_properties_readonly_and_defaults(self):
        a = self.api
        self.assertEqual(a.cls("Node3D").members["position"].default, "Vector3(0, 0, 0)")
        self.assertEqual(a.cls("Node3D").members["position"].setter, "set_position")
        self.assertEqual(a.cls("Node3D").members["position"].getter, "get_position")
        self.assertFalse(a.cls("Node3D").members["position"].readonly)
        ro = [m.name for c in a.classes.values() for m in c.members.values() if m.readonly]
        self.assertGreater(len(ro), 100)
        self.assertTrue(a.cls("Node").members["name"].type in ("StringName",))
        self.assertEqual(a.cls("Node").members["process_mode"].enum, "Node.ProcessMode")
        self.assertEqual(a.cls("Node").members["process_mode"].enum_full, "Node.ProcessMode")
        self.assertEqual(a.cls("Node").methods["add_child"].args[2].enum_full, "Node.InternalMode")

    def test_property_accessors_are_synthesised(self):
        a = self.api
        # DocTools hides plain setters/getters; they must still be found (callable in GDScript)
        k, m, owner = a.find_member("Sprite3D", "set_position")
        self.assertEqual((k, owner, m.synthetic, m.ret), ("method", "Node3D", True, "void"))
        self.assertEqual([(x.name, x.type) for x in m.args], [("position", "Vector3")])
        k, m, owner = a.find_member("Sprite3D", "get_position")
        self.assertEqual((m.ret, m.const, m.args), ("Vector3", True, []))
        k, m, owner = a.find_member("Control", "is_visible")
        self.assertEqual((owner, m.ret), ("CanvasItem", "bool"))
        k, m, owner = a.find_member("Node", "get_process_mode")
        self.assertEqual((m.ret, m.ret_enum, m.ret_enum_full), ("int", "Node.ProcessMode", "Node.ProcessMode"))
        k, m, owner = a.find_member("Node", "set_process_mode")
        self.assertEqual((m.args[0].enum_full, m.args[0].type), ("Node.ProcessMode", "int"))
        # parametric accessors stay as the XML lists them (not synthetic)
        self.assertFalse(a.cls("Window").methods["set_flag"].synthetic)
        self.assertEqual(len(a.cls("Window").methods["set_flag"].args), 2)
        # accessors of an ancestor's property are not duplicated in the subclass that overrides the property
        self.assertNotIn("set_exclusive", a.cls("AcceptDialog").methods)
        self.assertIn("set_exclusive", a.cls("Window").methods)
        # no accessor on builtins (Vector2.x has no setter name)
        self.assertFalse(any(m.synthetic for c in a.builtins.values() for m in c.methods.values()))
        # every non-override property accessor name resolves somewhere along the chain
        miss = []
        for c in a.classes.values():
            for mem in c.members.values():
                if mem.overrides:
                    continue
                for nm in (mem.setter, mem.getter):
                    if nm and a.find_member(c.name, nm) is None:
                        miss.append((c.name, mem.name, nm))
        self.assertEqual(miss, [])

    # ---- counts cross-checked against the raw XML --------------------------------------------
    @unittest.skipUnless(os.path.isdir(XML_DIR), "xml_src missing")
    def test_counts_match_raw_xml(self):
        tot = {"method": 0, "member": 0, "signal": 0, "constant": 0, "theme_item": 0, "constructor": 0,
               "operator": 0, "annotation": 0}
        for fn in os.listdir(XML_DIR):
            root = ET.parse(os.path.join(XML_DIR, fn)).getroot()
            for k in tot:
                tot[k] += len(root.findall(".//%s" % k))
        a = self.api
        allc = list(a.classes.values()) + list(a.builtins.values())
        n_doc = sum(1 for c in allc for m in c.methods.values() if not m.synthetic)
        self.assertEqual(tot["method"], n_doc + len(a.globals.functions) + len(a.gdscript.functions))
        self.assertEqual(tot["member"], sum(len(c.members) for c in allc) + len(a.globals.singletons))
        self.assertEqual(tot["signal"], sum(len(c.signals) for c in allc))
        n_const_global = len([k for k in a.globals.constants.values() if k.owner == "@GlobalScope"])
        self.assertEqual(tot["constant"], sum(len(c.constants) for c in allc) + n_const_global + len(a.gdscript.constants))
        self.assertEqual(tot["theme_item"], sum(len(c.theme_items) for c in allc))
        self.assertEqual(tot["constructor"], sum(len(c.constructors) for c in allc))
        self.assertEqual(tot["operator"], sum(len(c.operators) for c in allc))
        self.assertEqual(tot["annotation"], len(a.gdscript.annotations))
        self.assertEqual(len(os.listdir(XML_DIR)), len(allc) + 2)

    def test_stats_file_in_sync(self):
        path = gdapi.STATS_PATH
        self.assertTrue(os.path.exists(path))
        with open(path, encoding="utf-8") as f:
            txt = f.read()
        self.assertEqual(txt, gdapi.stats_text(self.api))
        self.assertIn("classes (api.classes)", txt)

    def test_describe_cli_functions(self):
        out = gdapi.describe(self.api, "Node3D")
        self.assertIn("func look_at(", out)
        self.assertIn("inherited from Node:", out)
        self.assertIn("var global_position: Vector3", out)
        self.assertIn("signal visibility_changed()", out)
        self.assertIn("lerp", gdapi.describe_global(self.api, "lerp"))
        self.assertIn("unknown", gdapi.describe(self.api, "Nope"))
        r = subprocess.run([sys.executable, "-I", os.path.join(CHECK, "gdapi.py"), "describe-global", "lerp"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("func lerp(from: Variant, to: Variant, weight: Variant) -> Variant", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
