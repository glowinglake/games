"""Tests of gdtypes.py (Python port of the type logic of Godot 4.8's GDScript analyzer).

Expected values come from: the Godot sources in tools/check/data/src_ref (variant.cpp tables are re-parsed here as an oracle,
variant_op.cpp registrations, gdscript_analyzer.cpp reading), the class reference XML through gdapi, and the Godot docs.
Run: python3 -m unittest discover -s tools/check/tests -p 'test_gdtypes.py'
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.dirname(HERE)
sys.path.insert(0, CHECK)

import gdapi  # noqa: E402
import gdtypes as gt  # noqa: E402
from gdtypes import (ARRAY, BOOL, DICTIONARY, FLOAT, INT, NOCONST, NULL, STRING, STRING_NAME, VARIANT, VOID,  # noqa: E402
                     WEAK, T)

API = gdapi.load()
SRC = os.path.join(CHECK, "data", "src_ref")

V = {n: gt.builtin(n) for n in gt.BUILTIN_NAMES}
CLS = {n: gt.native(n) for n in ("Node", "Node3D", "Node2D", "Sprite3D", "MeshInstance3D", "Object", "RefCounted", "Resource",
                                 "Control", "Input", "AudioStreamPlayer", "Camera3D")}


def weak(t):
    return t.with_(hard=False)


class FakeClass:
    """Stand-in for gdclass.ClassInfo."""

    def __init__(self, name, native_base="RefCounted", base=None):
        self.name = name
        self.display_name = name
        self.native_base = native_base
        self.base = base

    def is_subclass_of(self, other):
        c = self
        while c is not None:
            if c is other:
                return True
            c = c.base
        return False


# ---- oracle: parse Variant::can_convert(_strict) from variant.cpp -------------------------------------------------
_TYPENAMES = {"NIL": "Nil", "BOOL": "bool", "INT": "int", "FLOAT": "float", "STRING": "String", "STRING_NAME": "StringName",
              "NODE_PATH": "NodePath", "OBJECT": "Object", "RID": "RID"}
for _n in gt.BUILTIN_NAMES:
    _TYPENAMES[re.sub(r"(\d)(ARRAY)$", r"\1_\2", re.sub(r"(?<=[a-z])(?=[A-Z])", "_", _n).upper())] = _n


def _parse_convert(fn_name):
    with open(os.path.join(SRC, "core__variant__variant.cpp")) as fh:
        src = fh.read()
    start = src.index("bool Variant::%s(" % fn_name)
    end = src.index("\n}\n", start)
    body = src[start:end]
    table = {}
    for m in re.finditer(r"case (\w+): \{\s*static const Type (valid|invalid)\[\] = \{(.*?)\};", body, re.S):
        tgt, kind, lst = m.group(1), m.group(2), m.group(3)
        items = [x.strip() for x in lst.replace("\n", " ").split(",") if x.strip() and not x.strip().startswith("//")]
        items = [x for x in items if x != "NIL"]
        table[_TYPENAMES[tgt]] = (kind, {_TYPENAMES[i] for i in items})
    return table


def _oracle_convert(table, f, t):
    if f == t or t == "Nil":
        return True
    if f == "Nil":
        return t == "Object"
    ent = table.get(t)
    if ent is None:
        return False
    kind, items = ent
    if kind == "valid":
        return f in items
    return f not in items


ALL_VT = ["Nil", "Object"] + sorted(gt.BUILTIN_NAMES)


class TestConversionTables(unittest.TestCase):
    def test_can_convert_strict_matches_variant_cpp(self):
        table = _parse_convert("can_convert_strict")
        self.assertGreater(len(table), 25)
        bad = [(f, t) for f in ALL_VT for t in ALL_VT if gt.can_convert_strict(f, t) != _oracle_convert(table, f, t)]
        self.assertEqual(bad, [])

    def test_can_convert_matches_variant_cpp(self):
        table = _parse_convert("can_convert")
        bad = [(f, t) for f in ALL_VT for t in ALL_VT if gt.can_convert(f, t) != _oracle_convert(table, f, t)]
        self.assertEqual(bad, [])

    def test_notable_conversions(self):
        self.assertTrue(gt.can_convert_strict("int", "float"))
        self.assertTrue(gt.can_convert_strict("float", "int"))
        self.assertTrue(gt.can_convert_strict("bool", "int"))
        self.assertFalse(gt.can_convert_strict("String", "int"))   # STRING is commented out in the table
        self.assertTrue(gt.can_convert("String", "int"))           # but allowed by the non-strict one
        self.assertTrue(gt.can_convert_strict("StringName", "String"))
        self.assertTrue(gt.can_convert_strict("Vector2i", "Vector2"))
        self.assertFalse(gt.can_convert_strict("Vector2", "Vector3"))
        self.assertTrue(gt.can_convert_strict("String", "Color"))
        self.assertTrue(gt.can_convert_strict("Array", "PackedInt32Array"))
        self.assertFalse(gt.can_convert_strict("Nil", "int"))
        self.assertTrue(gt.can_convert_strict("Nil", "Object"))
        self.assertTrue(gt.can_convert_strict("int", "Nil"))


class TestCompatibility(unittest.TestCase):
    def test_builtin_matrix_is_can_convert_strict(self):
        table = _parse_convert("can_convert_strict")
        for f in gt.BUILTIN_NAMES:
            for t in gt.BUILTIN_NAMES:
                exp = _oracle_convert(table, f, t)
                self.assertEqual(gt.is_compatible(V[t], V[f]), exp, (f, t))
                self.assertEqual(gt.is_compatible(V[t], V[f], implicit=False), f == t, (f, t, "explicit"))

    def test_variant_and_null(self):
        self.assertTrue(gt.is_compatible(VARIANT, INT))
        self.assertTrue(gt.is_compatible(INT, VARIANT))
        self.assertTrue(gt.is_compatible(INT, WEAK))
        self.assertTrue(gt.is_compatible(CLS["Node"], NULL))
        self.assertFalse(gt.is_compatible(INT, NULL))
        self.assertFalse(gt.is_compatible(STRING, NULL))
        self.assertTrue(gt.is_compatible(NULL, INT))   # target NIL accepts everything (used for the reverse downcast test)

    def test_native_inheritance(self):
        self.assertTrue(gt.is_compatible(CLS["Node"], CLS["Node3D"]))
        self.assertTrue(gt.is_compatible(CLS["Node3D"], CLS["MeshInstance3D"]))
        self.assertFalse(gt.is_compatible(CLS["Node3D"], CLS["Node"]))      # no implicit downcast
        self.assertFalse(gt.is_compatible(CLS["Node3D"], CLS["Node2D"]))
        self.assertTrue(gt.is_compatible(CLS["Object"], CLS["Node"]))
        self.assertFalse(gt.is_compatible(CLS["Node"], CLS["Resource"]))
        self.assertFalse(gt.is_compatible(INT, CLS["Node"]))
        self.assertFalse(gt.is_compatible(CLS["Node"], INT))

    def test_script_classes(self):
        base = FakeClass("Base", "Node3D")
        derived = FakeClass("Derived", "Node3D", base)
        other = FakeClass("Other", "Node")
        tb, td, to = gt.script(base), gt.script(derived), gt.script(other)
        self.assertTrue(gt.is_compatible(tb, td))
        self.assertFalse(gt.is_compatible(td, tb))
        self.assertFalse(gt.is_compatible(tb, to))
        self.assertTrue(gt.is_compatible(CLS["Node3D"], td))     # a script class is its native ancestors
        self.assertTrue(gt.is_compatible(CLS["Node"], td))
        self.assertFalse(gt.is_compatible(CLS["Node3D"], to))
        self.assertFalse(gt.is_compatible(td, CLS["Node3D"]))    # native cannot be a subtype of a script class
        self.assertTrue(gt.is_compatible(tb, NULL))

    def test_enums(self):
        e = gt.EnumInfo("Phase", {"IDLE": 0, "RUN": 1})
        te = gt.enum_(e)
        self.assertTrue(gt.is_compatible(te, INT))
        self.assertTrue(gt.is_compatible(INT, te))
        self.assertTrue(gt.is_compatible(FLOAT, te))   # enum value is an integer: int -> float conversion
        e2 = gt.EnumInfo("Other", {"A": 0})
        self.assertFalse(gt.is_compatible(te, gt.enum_(e2)))
        self.assertTrue(gt.is_compatible(te, te))
        self.assertFalse(gt.is_compatible(te, STRING))

    def test_typed_collections(self):
        ai, af, au = gt.array_of(INT), gt.array_of(FLOAT), ARRAY
        self.assertTrue(gt.is_compatible(au, ai))
        self.assertTrue(gt.is_compatible(ai, au))                 # accepted by the analyzer (unsafe)
        self.assertTrue(gt.is_compatible(ai, ai))
        self.assertFalse(gt.is_compatible(ai, af))
        self.assertFalse(gt.is_compatible(gt.array_of(CLS["Node"]), gt.array_of(CLS["Node3D"])))
        self.assertTrue(gt.is_compatible(gt.array_of(CLS["Node"]), gt.array_of(CLS["Node"])))
        self.assertTrue(gt.is_compatible(gt.array_of(INT), gt.array_of(INT.with_(hard=False))))
        self.assertFalse(gt.is_compatible_strict_collections(ai, au))
        self.assertTrue(gt.is_compatible_strict_collections(au, ai))
        d1, d2 = gt.dict_of(STRING, INT), gt.dict_of(STRING, FLOAT)
        self.assertFalse(gt.is_compatible(d1, d2))
        self.assertTrue(gt.is_compatible(d1, DICTIONARY))
        self.assertTrue(gt.is_compatible(DICTIONARY, d1))
        self.assertTrue(gt.is_compatible(gt.dict_of(STRING, VARIANT), d1))
        self.assertTrue(gt.is_compatible(gt.array_of(INT), gt.builtin("PackedInt32Array")))

    def test_packed_and_conversions(self):
        self.assertTrue(gt.is_compatible(V["PackedInt32Array"], ARRAY))
        self.assertTrue(gt.is_compatible(ARRAY, V["PackedStringArray"]))
        self.assertFalse(gt.is_compatible(V["PackedInt32Array"], V["PackedFloat32Array"]))
        self.assertTrue(gt.is_compatible(STRING_NAME, STRING))
        self.assertTrue(gt.is_compatible(V["NodePath"], STRING))


class TestCheckAssign(unittest.TestCase):
    def test_basic_verdicts(self):
        self.assertEqual(gt.check_assign(FLOAT, INT)[0], "ok")
        self.assertEqual(gt.check_assign(INT, FLOAT)[0], "narrowing")
        self.assertEqual(gt.check_assign(INT, FLOAT, 1.5)[0], "narrowing")
        self.assertEqual(gt.check_assign(INT, INT)[0], "ok")
        self.assertEqual(gt.check_assign(VARIANT, STRING)[0], "ok")
        self.assertEqual(gt.check_assign(INT, WEAK)[0], "unsafe")
        self.assertEqual(gt.check_assign(INT, VARIANT)[0], "unsafe")
        self.assertEqual(gt.check_assign(INT, weak(STRING))[0], "unsafe")
        self.assertEqual(gt.check_assign(weak(INT), STRING)[0], "ok")      # untyped target: never an error

    def test_mismatch_messages(self):
        v, d = gt.check_assign(INT, STRING)
        self.assertEqual((v, d), ("mismatch", ("String", "int", "generic")))
        v, d = gt.check_assign(INT, STRING, "x")
        self.assertEqual((v, d), ("mismatch", ("String", "int", "const")))
        v, d = gt.check_assign(INT, NULL, None)
        self.assertEqual((v, d), ("mismatch", ("null", "int", "const")))
        self.assertEqual(gt.check_assign(V["Vector3"], V["Vector2"])[0], "mismatch")
        self.assertEqual(gt.check_assign(CLS["Node"], INT)[0], "mismatch")
        self.assertEqual(gt.check_assign(STRING, CLS["Node"])[0], "mismatch")

    def test_objects(self):
        self.assertEqual(gt.check_assign(CLS["Node"], CLS["Node3D"])[0], "ok")
        self.assertEqual(gt.check_assign(CLS["Sprite3D"], CLS["Node"])[0], "downcast")        # var n: Sprite3D = get_node("x")
        self.assertEqual(gt.check_assign(CLS["Sprite3D"], CLS["Node"], allow_downcast=False)[0], "mismatch")
        self.assertEqual(gt.check_assign(CLS["Node3D"], CLS["Node2D"])[0], "mismatch")
        self.assertEqual(gt.check_assign(CLS["Node"], NULL, None)[0], "ok")
        self.assertEqual(gt.check_assign(CLS["Node"], NULL)[0], "ok")
        self.assertEqual(gt.check_assign(CLS["Node3D"], CLS["Node"], call_arg=True)[0], "downcast")
        self.assertEqual(gt.check_assign(CLS["Node3D"], CLS["Resource"], call_arg=True)[0], "mismatch")

    def test_collections(self):
        self.assertEqual(gt.check_assign(gt.array_of(INT), ARRAY)[0], "unsafe-array")
        self.assertEqual(gt.check_assign(gt.array_of(INT), gt.array_of(INT))[0], "ok")
        self.assertEqual(gt.check_assign(gt.array_of(INT), gt.array_of(FLOAT))[0], "downcast" if False else "mismatch")
        self.assertEqual(gt.check_assign(ARRAY, gt.array_of(INT))[0], "ok")
        self.assertEqual(gt.check_assign(gt.dict_of(STRING, INT), DICTIONARY)[0], "unsafe-array")
        self.assertEqual(gt.check_assign(gt.array_of(STRING), WEAK)[0], "unsafe")

    def test_enums(self):
        te = gt.enum_(gt.EnumInfo("Phase", {"IDLE": 0, "RUN": 1}))
        self.assertEqual(gt.check_assign(te, INT)[0], "int-as-enum")
        self.assertEqual(gt.check_assign(te, INT, 1), ("int-as-enum", None))
        self.assertEqual(gt.check_assign(te, INT, 7), ("int-as-enum", "no-match"))
        self.assertEqual(gt.check_assign(INT, te)[0], "ok")
        self.assertEqual(gt.check_assign(te, te)[0], "ok")
        self.assertEqual(gt.check_assign(te, STRING)[0], "mismatch")
        te2 = gt.enum_(gt.EnumInfo("Other", {"A": 0}))
        self.assertEqual(gt.check_assign(te, te2)[0], "mismatch")

    def test_call_args(self):
        self.assertEqual(gt.check_assign(INT, FLOAT, call_arg=True)[0], "narrowing")
        self.assertEqual(gt.check_assign(FLOAT, INT, call_arg=True)[0], "ok")
        self.assertEqual(gt.check_assign(STRING, INT, call_arg=True)[0], "mismatch")
        self.assertEqual(gt.check_assign(STRING_NAME, STRING, call_arg=True)[0], "ok")
        self.assertEqual(gt.check_assign(INT, STRING, "a", call_arg=True)[0], "mismatch")
        self.assertEqual(gt.check_assign(INT, weak(STRING), call_arg=True)[0], "unsafe")


class TestCasts(unittest.TestCase):
    def test_casts(self):
        self.assertEqual(gt.check_cast(INT, FLOAT), "ok")
        self.assertEqual(gt.check_cast(STRING, INT), "ok")            # Variant::can_convert(String -> int) is true
        self.assertEqual(gt.check_cast(V["Vector2"], V["Vector3"]), "invalid")
        self.assertEqual(gt.check_cast(CLS["Node"], CLS["Sprite3D"]), "ok")
        self.assertEqual(gt.check_cast(CLS["Sprite3D"], CLS["Node"]), "ok")
        self.assertEqual(gt.check_cast(CLS["Node2D"], CLS["Node3D"]), "invalid")
        self.assertEqual(gt.check_cast(WEAK, CLS["Node"]), "unsafe")
        self.assertEqual(gt.check_cast(VARIANT, INT), "unsafe")
        self.assertEqual(gt.check_cast(INT, VARIANT), "ok")
        self.assertEqual(gt.check_cast(INT, gt.enum_(gt.EnumInfo("E", {"A": 0}))), "unsafe")
        self.assertEqual(gt.check_cast(gt.enum_(gt.EnumInfo("E", {"A": 0})), INT), "ok")
        self.assertEqual(gt.check_cast(CLS["Node"], INT), "invalid")
        self.assertEqual(gt.check_cast(NULL, CLS["Node"]), "invalid")      # reduce_cast has no null special case
        self.assertEqual(gt.check_cast(DICTIONARY, gt.script(FakeClass("Foo"))), "invalid")
        e = gt.enum_(gt.EnumInfo("E", {"A": 0}))
        self.assertEqual(gt.check_cast(e, e), "unsafe")                    # builtin_type INT -> ENUM cast branch comes first
        self.assertEqual(gt.check_cast(e, STRING), "invalid")              # ENUM kind with a BUILTIN cast other than int: no branch applies
        self.assertEqual(gt.check_cast(e, FLOAT), "invalid")

    def test_type_test(self):
        self.assertEqual(gt.check_type_test(CLS["Node"], CLS["Sprite3D"]), "ok")
        self.assertEqual(gt.check_type_test(CLS["Node2D"], CLS["Node3D"]), "impossible")
        self.assertEqual(gt.check_type_test(WEAK, CLS["Node3D"]), "ok")
        self.assertEqual(gt.check_type_test(INT, STRING), "impossible")
        self.assertEqual(gt.check_type_test(INT, FLOAT), "ok")

    def test_ternary(self):
        self.assertEqual(gt.ternary_type(INT, INT), (INT, False))
        t, inc = gt.ternary_type(INT, STRING)
        self.assertTrue(inc and t.kind == "variant")
        t, inc = gt.ternary_type(CLS["Node3D"], CLS["Node"])
        self.assertEqual((t.name, inc), ("Node", False))
        t, inc = gt.ternary_type(INT, WEAK)
        self.assertEqual((t.kind, inc), ("variant", False))
        t, inc = gt.ternary_type(INT, NULL)
        # is_type_compatible(null, int): a NIL target accepts everything, so Godot reports no incompatibility
        self.assertEqual((t.kind, inc), ("null", False))


class TestOperators(unittest.TestCase):
    def test_xml_rows(self):
        """Every operator row of the class reference gives its documented result type for hard operands."""
        n = 0
        for b in API.builtins.values():
            for o in b.operators:
                if o.name == "[]" or o.left == "Variant" or o.right == "Variant":
                    continue
                if o.name.startswith("unary") or o.name == "~":
                    r = gt.unary_op({"unary-": "-", "unary+": "+"}.get(o.name, o.name), V[o.left])
                else:
                    r = gt.binary_op(o.name, V[o.left], V[o.right])
                n += 1
                self.assertIsNotNone(r, (o.left, o.name, o.right))
                self.assertEqual((r.kind, r.name), ("builtin", o.ret), (o.left, o.name, o.right))
        self.assertGreater(n, 250)

    def test_registered_ops_against_cpp(self):
        with open(os.path.join(SRC, "core__variant__variant_op.cpp")) as fh:
            src = fh.read()
        body = src[src.index("void Variant::_register_variant_operators"):]
        regs = re.findall(r"register_op<.+?>\(Variant::(OP_\w+),\s*Variant::(\w+),\s*Variant::(\w+)\)", body)
        self.assertGreater(len(regs), 600)
        opn = {"OP_ADD": "+", "OP_SUBTRACT": "-", "OP_MULTIPLY": "*", "OP_DIVIDE": "/", "OP_MODULE": "%", "OP_POWER": "**",
               "OP_EQUAL": "==", "OP_NOT_EQUAL": "!=", "OP_LESS": "<", "OP_GREATER": ">", "OP_LESS_EQUAL": "<=",
               "OP_GREATER_EQUAL": ">=", "OP_SHIFT_LEFT": "<<", "OP_SHIFT_RIGHT": ">>", "OP_BIT_AND": "&", "OP_BIT_OR": "|",
               "OP_BIT_XOR": "^"}
        for op, l, r in regs:
            if op not in opn:
                continue
            ln, rn = _TYPENAMES[l], _TYPENAMES[r]
            if ln in ("Nil", "Object") or rn in ("Nil", "Object"):
                continue
            res = gt.binary_op(opn[op], V[ln], V[rn])
            self.assertIsNotNone(res, (ln, op, rn))

    def test_arithmetic(self):
        T_ = V
        self.assertEqual(gt.binary_op("+", INT, INT), INT)
        self.assertEqual(gt.binary_op("+", INT, FLOAT), FLOAT)
        self.assertEqual(gt.binary_op("/", INT, INT), INT)
        self.assertEqual(gt.binary_op("/", FLOAT, INT), FLOAT)
        self.assertEqual(gt.binary_op("%", INT, INT), INT)
        self.assertIsNone(gt.binary_op("%", FLOAT, FLOAT))          # no float modulo operator
        self.assertEqual(gt.binary_op("**", INT, INT), INT)
        self.assertEqual(gt.binary_op("**", INT, FLOAT), FLOAT)
        self.assertEqual(gt.binary_op("<<", INT, INT), INT)
        self.assertIsNone(gt.binary_op("<<", FLOAT, INT))
        self.assertEqual(gt.binary_op("&", INT, INT), INT)
        self.assertIsNone(gt.binary_op("&", BOOL, BOOL))
        self.assertEqual(gt.binary_op("+", STRING, STRING), STRING)
        self.assertEqual(gt.binary_op("+", STRING, STRING_NAME), STRING)
        self.assertIsNone(gt.binary_op("+", STRING, INT))
        self.assertIsNone(gt.binary_op("+", INT, STRING))
        self.assertIsNone(gt.binary_op("+", BOOL, INT))
        self.assertIsNone(gt.binary_op("-", STRING, STRING))
        self.assertEqual(gt.binary_op("*", T_["Vector2"], FLOAT), T_["Vector2"])
        self.assertEqual(gt.binary_op("*", T_["Vector2"], INT), T_["Vector2"])
        self.assertEqual(gt.binary_op("*", FLOAT, T_["Vector2"]), T_["Vector2"])
        self.assertEqual(gt.binary_op("*", T_["Vector2i"], FLOAT), T_["Vector2"])
        self.assertEqual(gt.binary_op("/", T_["Vector2i"], INT), T_["Vector2i"])
        self.assertEqual(gt.binary_op("+", T_["Vector3"], T_["Vector3"]), T_["Vector3"])
        self.assertIsNone(gt.binary_op("+", T_["Vector3"], T_["Vector2"]))
        self.assertIsNone(gt.binary_op("*", T_["Vector2"], T_["Vector3"]))
        self.assertEqual(gt.binary_op("*", T_["Basis"], T_["Vector3"]), T_["Vector3"])
        self.assertEqual(gt.binary_op("*", T_["Transform3D"], T_["Vector3"]), T_["Vector3"])
        self.assertEqual(gt.binary_op("*", T_["Transform3D"], T_["Transform3D"]), T_["Transform3D"])
        self.assertEqual(gt.binary_op("*", T_["Quaternion"], T_["Vector3"]), T_["Vector3"])
        self.assertEqual(gt.binary_op("*", T_["Color"], FLOAT), T_["Color"])
        self.assertEqual(gt.binary_op("*", INT, T_["Color"]), T_["Color"])
        self.assertEqual(gt.binary_op("+", T_["Color"], T_["Color"]), T_["Color"])
        self.assertEqual(gt.binary_op("+", ARRAY, ARRAY), ARRAY)
        self.assertEqual(gt.binary_op("+", V["PackedInt32Array"], V["PackedInt32Array"]), V["PackedInt32Array"])
        self.assertEqual(gt.binary_op("%", STRING, INT), STRING)
        self.assertEqual(gt.binary_op("%", STRING, gt.array_of(INT)), STRING)
        self.assertEqual(gt.binary_op("%", STRING, CLS["Node"]), STRING)

    def test_comparison_logic(self):
        self.assertEqual(gt.binary_op("==", INT, INT), BOOL)
        self.assertEqual(gt.binary_op("==", INT, FLOAT), BOOL)
        self.assertEqual(gt.binary_op("<", INT, FLOAT), BOOL)
        self.assertEqual(gt.binary_op("==", STRING, STRING_NAME), BOOL)
        self.assertEqual(gt.binary_op("==", CLS["Node"], CLS["Node3D"]), BOOL)
        self.assertEqual(gt.binary_op("==", CLS["Node"], NULL), BOOL)
        self.assertEqual(gt.binary_op("!=", INT, NULL), BOOL)            # `== null` always works
        self.assertIsNone(gt.binary_op("==", INT, STRING))
        self.assertIsNone(gt.binary_op("==", V["Vector2"], V["Vector3"]))
        self.assertIsNone(gt.binary_op("<", STRING, INT))
        self.assertEqual(gt.binary_op("<", STRING, STRING), BOOL)
        self.assertEqual(gt.binary_op("<", V["Vector2"], V["Vector2"]), BOOL)
        self.assertIsNone(gt.binary_op("<", CLS["Node"], CLS["Node"]))
        self.assertEqual(gt.binary_op("and", INT, STRING), BOOL)
        self.assertEqual(gt.binary_op("or", WEAK, NULL), BOOL)
        self.assertEqual(gt.binary_op("in", INT, ARRAY), BOOL)
        self.assertEqual(gt.binary_op("in", STRING, DICTIONARY), BOOL)
        self.assertEqual(gt.binary_op("in", STRING, STRING), BOOL)
        self.assertEqual(gt.binary_op("in", CLS["Node"], ARRAY), BOOL)
        self.assertIsNone(gt.binary_op("in", INT, INT))
        self.assertEqual(gt.binary_op("==", gt.enum_(gt.EnumInfo("E", {"A": 0})), INT), BOOL)

    def test_weak_operands(self):
        self.assertEqual(gt.binary_op("+", WEAK, STRING).kind, "variant")
        self.assertEqual(gt.binary_op("+", INT, VARIANT).kind, "variant")
        self.assertEqual(gt.binary_op("*", STRING, weak(INT)).kind, "variant")   # invalid but one operand is weak: no error
        r = gt.binary_op("+", weak(INT), weak(INT))
        self.assertEqual((r.kind, r.name, r.hard), ("builtin", "int", False))
        r = gt.binary_op("+", INT, FLOAT)
        self.assertTrue(r.hard)

    def test_typed_array_concat(self):
        r = gt.binary_op("+", gt.array_of(INT), gt.array_of(INT))
        self.assertEqual(r, gt.array_of(INT))
        r = gt.binary_op("+", gt.array_of(INT), gt.array_of(FLOAT))
        self.assertEqual((r.name, r.args), ("Array", ()))

    def test_unary(self):
        self.assertEqual(gt.unary_op("-", INT), INT)
        self.assertEqual(gt.unary_op("-", FLOAT), FLOAT)
        self.assertEqual(gt.unary_op("-", V["Vector2"]), V["Vector2"])
        self.assertEqual(gt.unary_op("+", INT), INT)
        self.assertEqual(gt.unary_op("~", INT), INT)
        self.assertIsNone(gt.unary_op("~", FLOAT))
        self.assertIsNone(gt.unary_op("-", STRING))
        self.assertIsNone(gt.unary_op("-", BOOL))
        self.assertEqual(gt.unary_op("not", STRING), BOOL)
        self.assertEqual(gt.unary_op("not", CLS["Node"]), BOOL)
        self.assertEqual(gt.unary_op("not", INT), BOOL)
        self.assertEqual(gt.unary_op("!", INT), BOOL)
        self.assertEqual(gt.unary_op("-", WEAK).kind, "variant")
        self.assertEqual(gt.unary_op("-", gt.enum_(gt.EnumInfo("E", {"A": 0}))), INT)
        self.assertEqual(gt.unary_op("-", V["Quaternion"]), V["Quaternion"])

    def test_enum_arithmetic(self):
        e = gt.enum_(gt.EnumInfo("E", {"A": 0, "B": 1}))
        self.assertEqual(gt.binary_op("+", e, INT), INT)
        self.assertEqual(gt.binary_op("|", e, e), INT)
        self.assertEqual(gt.binary_op("<<", INT, e), INT)

    def test_all_op_names(self):
        for op in ("+", "-", "*", "/", "%", "**", "<<", ">>", "&", "|", "^", "==", "!=", "<", "<=", ">", ">=", "in", "xor", "not",
                   "unary-", "unary+", "~"):
            self.assertIn(op, gt.operator_names())


class TestIndexMemberIterate(unittest.TestCase):
    def test_index_arrays(self):
        self.assertEqual(gt.index_type(gt.array_of(INT), INT), (INT, None))
        self.assertEqual(gt.index_type(gt.array_of(CLS["Node"]), INT), (CLS["Node"], None))
        self.assertEqual(gt.index_type(ARRAY, INT)[0].kind, "variant")
        self.assertFalse(gt.index_type(ARRAY, INT)[0].hard)
        self.assertEqual(gt.index_type(V["PackedVector2Array"], INT), (V["Vector2"], None))
        self.assertEqual(gt.index_type(V["PackedInt32Array"], INT), (INT, None))
        self.assertEqual(gt.index_type(V["PackedByteArray"], INT), (INT, None))
        self.assertEqual(gt.index_type(V["PackedFloat32Array"], INT), (FLOAT, None))
        self.assertEqual(gt.index_type(V["PackedStringArray"], INT), (STRING, None))
        self.assertEqual(gt.index_type(V["PackedColorArray"], INT), (V["Color"], None))
        self.assertEqual(gt.index_type(STRING, INT), (STRING, None))
        t, err = gt.index_type(ARRAY, STRING)
        self.assertEqual(err, 'Invalid index type "String" for a base of type "Array".')
        t, err = gt.index_type(gt.array_of(INT), V["Vector2"])
        self.assertEqual(err, 'Invalid index type "Vector2" for a base of type "Array[int]".')
        self.assertEqual(gt.index_type(ARRAY, FLOAT)[1], None)

    def test_index_vectors_and_matrices(self):
        self.assertEqual(gt.index_type(V["Vector2"], INT), (FLOAT, None))
        self.assertEqual(gt.index_type(V["Vector3"], INT), (FLOAT, None))
        self.assertEqual(gt.index_type(V["Vector2"], STRING), (FLOAT, None))
        self.assertEqual(gt.index_type(V["Vector3i"], INT), (INT, None))
        self.assertEqual(gt.index_type(V["Basis"], INT), (V["Vector3"], None))
        self.assertEqual(gt.index_type(V["Transform2D"], INT), (V["Vector2"], None))
        self.assertEqual(gt.index_type(V["Rect2"], STRING)[0], V["Vector2"])
        self.assertEqual(gt.index_type(V["Rect2i"], STRING)[0], V["Vector2i"])
        self.assertEqual(gt.index_type(V["AABB"], STRING)[0], V["Vector3"])
        self.assertEqual(gt.index_type(V["Quaternion"], INT)[0], FLOAT)
        self.assertEqual(gt.index_type(V["Transform3D"], INT)[0].kind, "variant")
        self.assertEqual(gt.index_type(V["Color"], INT)[0].kind, "variant")
        self.assertIsNotNone(gt.index_type(V["Rect2"], INT)[1])          # Rect2 wants a String
        self.assertIsNotNone(gt.index_type(V["Color"], FLOAT)[1])        # Color wants String or int

    def test_index_dictionary(self):
        self.assertEqual(gt.index_type(DICTIONARY, STRING)[0].kind, "variant")
        d = gt.dict_of(STRING, INT)
        self.assertEqual(gt.index_type(d, STRING), (INT, None))
        self.assertEqual(gt.index_type(d, STRING_NAME), (INT, None))
        t, err = gt.index_type(d, INT)
        self.assertEqual(err, 'Invalid index type "int" for a base of type "Dictionary[String, int]".')
        self.assertIsNone(gt.index_type(gt.dict_of(FLOAT, INT), INT)[1])      # ints are valid indices for float keys
        self.assertIsNotNone(gt.index_type(gt.dict_of(INT, INT), FLOAT)[1])   # but not the other way round
        self.assertIsNone(gt.index_type(gt.dict_of(CLS["Node"], INT), NULL)[1])
        self.assertIsNone(gt.index_type(gt.dict_of(CLS["Node"], INT), CLS["Node3D"])[1])
        self.assertIsNotNone(gt.index_type(gt.dict_of(CLS["Node3D"], INT), CLS["Node"])[1])
        self.assertIsNone(gt.index_type(DICTIONARY, V["Vector2"])[1])

    def test_index_errors(self):
        for bt in (INT, FLOAT, BOOL, V["Callable"], V["Signal"], V["RID"], STRING_NAME, V["NodePath"]):
            t, err = gt.index_type(bt, INT)
            self.assertEqual(err, 'Cannot use subscript operator on a base of type "%s".' % bt.name)
        self.assertEqual(gt.index_type(WEAK, INT), (WEAK, None))
        self.assertEqual(gt.index_type(VARIANT, INT), (WEAK, None))
        t, err = gt.index_type(CLS["Node"], INT)
        self.assertEqual(err, 'Only "String" or "StringName" can be used as index for type "Node", but received "int".')
        self.assertIsNone(gt.index_type(CLS["Node"], STRING)[1])
        self.assertIsNone(gt.index_type(ARRAY, WEAK)[1])
        self.assertEqual(gt.index_type(NULL, INT)[1], 'Cannot use subscript operator on a base of type "null".')

    def test_index_hardness(self):
        t, _ = gt.index_type(weak(gt.array_of(INT)), INT)
        self.assertEqual((t.name, t.hard), ("int", False))
        t, _ = gt.index_type(gt.array_of(INT), INT)
        self.assertTrue(t.hard)

    def test_member_type_builtin(self):
        self.assertEqual(gt.member_type(V["Vector2"], "x"), FLOAT)
        self.assertEqual(gt.member_type(V["Vector2i"], "y"), INT)
        self.assertEqual(gt.member_type(V["Vector3"], "z"), FLOAT)
        self.assertEqual(gt.member_type(V["Color"], "r"), FLOAT)
        self.assertEqual(gt.member_type(V["Color"], "r8"), INT)
        self.assertEqual(gt.member_type(V["Transform3D"], "origin"), V["Vector3"])
        self.assertEqual(gt.member_type(V["Transform3D"], "basis"), V["Basis"])
        self.assertEqual(gt.member_type(V["Rect2"], "size"), V["Vector2"])
        self.assertEqual(gt.member_type(V["AABB"], "position"), V["Vector3"])
        self.assertEqual(gt.member_type(V["Plane"], "normal"), V["Vector3"])
        self.assertEqual(gt.member_type(V["Quaternion"], "w"), FLOAT)
        self.assertIsNone(gt.member_type(V["Vector2"], "z"))
        self.assertIsNone(gt.member_type(V["Vector2"], "lenght"))
        self.assertIsNone(gt.member_type(V["Color"], "q"))
        self.assertIsNone(gt.member_type(INT, "x"))
        self.assertIsNone(gt.member_type(NULL, "x"))
        self.assertEqual(gt.member_type(WEAK, "x"), WEAK)
        m = gt.member_type(V["Vector2"], "length")
        self.assertEqual((m.kind, m.name), ("builtin", "Callable"))
        self.assertEqual(gt.callable_sig(m).ret, FLOAT)
        self.assertEqual(gt.callable_return_type(m), FLOAT)

    def test_member_type_dictionary(self):
        self.assertEqual(gt.member_type(DICTIONARY, "anything").kind, "variant")
        self.assertEqual(gt.member_type(gt.dict_of(STRING, INT), "hp"), INT)
        self.assertEqual(gt.member_type(gt.dict_of(STRING_NAME, VARIANT), "hp").kind, "variant")
        self.assertIsNone(gt.member_type(gt.dict_of(INT, INT), "hp"))

    def test_member_type_meta(self):
        v2 = V["Vector2"].as_meta()
        z = gt.member_type(v2, "ZERO")
        self.assertEqual((z.kind, z.name, z.meta), ("builtin", "Vector2", False))
        self.assertTrue(z.is_const)
        ax = gt.member_type(V["Vector3"].as_meta(), "AXIS_X")
        self.assertEqual((ax.kind, ax.name, ax.const), ("enum", "Vector3.Axis", 0))
        en = gt.member_type(V["Vector3"].as_meta(), "Axis")
        self.assertEqual((en.kind, en.name, en.meta), ("enum", "Vector3.Axis", True))
        self.assertEqual(gt.member_type(V["Color"].as_meta(), "RED").name, "Color")
        self.assertIsNone(gt.member_type(v2, "NOPE"))
        inf = gt.member_type(V["Vector2"].as_meta(), "INF")
        self.assertEqual(inf.name, "Vector2")

    def test_member_type_enum_meta(self):
        e = gt.EnumInfo("Phase", {"IDLE": 0, "RUN": 1})
        te = gt.enum_(e).as_meta()
        v = gt.member_type(te, "RUN")
        self.assertEqual((v.kind, v.meta, v.const), ("enum", False, 1))
        self.assertIsNone(gt.member_type(te, "FLY"))
        self.assertIsNone(gt.member_type(gt.enum_(e), "RUN"))

    def test_member_type_native(self):
        self.assertEqual(gt.member_type(CLS["Node3D"], "global_position"), V["Vector3"])
        self.assertEqual(gt.member_type(CLS["MeshInstance3D"], "position"), V["Vector3"])
        self.assertEqual(gt.member_type(CLS["Node"], "name"), STRING_NAME)
        s = gt.member_type(CLS["Node3D"], "visibility_changed")
        self.assertEqual((s.kind, s.name), ("builtin", "Signal"))
        c = gt.member_type(CLS["Node3D"], "look_at")
        self.assertEqual((c.kind, c.name), ("builtin", "Callable"))
        self.assertIsNone(gt.member_type(CLS["Node3D"], "no_such_member"))
        pm = gt.member_type(CLS["Node"].as_meta(), "PROCESS_MODE_ALWAYS")
        self.assertEqual((pm.name, pm.const), ("Node.ProcessMode", 3))
        self.assertEqual(gt.member_type(CLS["Node"].as_meta(), "ProcessMode").meta, True)
        self.assertIsNotNone(gt.member_type(CLS["Input"].as_meta(), "is_action_pressed"))
        tb = gt.script(FakeClass("A", "Node3D"))
        self.assertEqual(gt.member_type(tb, "global_position"), V["Vector3"])

    def test_iterate(self):
        self.assertEqual(gt.iterate_type(INT), INT)
        self.assertEqual(gt.iterate_type(FLOAT), FLOAT)
        self.assertEqual(gt.iterate_type(STRING), STRING)
        self.assertEqual(gt.iterate_type(V["Vector2i"]), INT)
        self.assertEqual(gt.iterate_type(V["Vector3i"]), INT)
        self.assertEqual(gt.iterate_type(V["Vector2"]), FLOAT)
        self.assertEqual(gt.iterate_type(gt.array_of(CLS["Node"])), CLS["Node"])
        self.assertEqual(gt.iterate_type(gt.dict_of(STRING, INT)), STRING)
        self.assertEqual(gt.iterate_type(V["PackedVector2Array"]), V["Vector2"])
        self.assertEqual(gt.iterate_type(V["PackedByteArray"]), INT)
        self.assertEqual(gt.iterate_type(V["PackedStringArray"]), STRING)
        self.assertEqual(gt.iterate_type(V["PackedFloat32Array"]), FLOAT)
        self.assertEqual(gt.iterate_type(V["PackedColorArray"]), V["Color"])
        self.assertEqual(gt.iterate_type(ARRAY).kind, "variant")
        self.assertEqual(gt.iterate_type(DICTIONARY).kind, "variant")
        self.assertEqual(gt.iterate_type(WEAK).kind, "variant")
        self.assertEqual(gt.iterate_type(CLS["Node"]).kind, "variant")
        self.assertIsNone(gt.iterate_type(BOOL))
        self.assertIsNone(gt.iterate_type(V["Color"]))
        self.assertIsNone(gt.iterate_type(V["Callable"]))
        self.assertIsNone(gt.iterate_type(NULL))
        self.assertIsNone(gt.iterate_type(V["Vector4"]))
        self.assertEqual(gt.iterate_type(weak(V["Color"])).kind, "variant")      # weak: allowed
        t = gt.iterate_type(weak(INT))
        self.assertEqual((t.name, t.hard), ("int", False))


class TestEngineApi(unittest.TestCase):
    def test_from_api_type(self):
        self.assertEqual(gt.from_api_type("int"), INT)
        self.assertEqual(gt.from_api_type("void"), VOID)
        self.assertEqual(gt.from_api_type("Variant"), VARIANT)
        self.assertEqual(gt.from_api_type("Node"), CLS["Node"])
        self.assertEqual(gt.from_api_type("Array[Node]"), gt.array_of(CLS["Node"]))
        self.assertEqual(gt.from_api_type("Node[]"), gt.array_of(CLS["Node"]))
        self.assertEqual(gt.from_api_type("int[]"), gt.array_of(INT))
        self.assertEqual(gt.from_api_type("Array[Variant]"), ARRAY)
        self.assertEqual(gt.from_api_type("Array"), ARRAY)
        self.assertEqual(gt.from_api_type("Dictionary[StringName, Variant]").args[0], STRING_NAME)
        self.assertEqual(gt.from_api_type("const uint8_t*").kind, "variant")
        self.assertEqual(gt.from_api_type("AudioFrame*").kind, "variant")
        self.assertEqual(gt.from_api_type("NoSuchTypeAnywhere").kind, "variant")
        e = gt.from_api_type("int", "Node.ProcessMode")
        self.assertEqual((e.kind, e.name), ("enum", "Node.ProcessMode"))
        self.assertEqual(e.info.values["PROCESS_MODE_ALWAYS"], 3)
        self.assertEqual(gt.from_api_type("int", "Key").name, "Key")
        self.assertEqual(gt.from_api_type("int", "Node.ProcessThreadMessages"), INT)     # bitfield -> plain int
        self.assertTrue(gt.from_api_type("Node").hard)

    def test_native_members(self):
        k, t, owner = gt.native_member("Node3D", "global_position")
        self.assertEqual((k, t, owner), ("property", V["Vector3"], "Node3D"))
        k, s, owner = gt.native_member("MeshInstance3D", "look_at")
        self.assertEqual((k, owner), ("method", "Node3D"))
        self.assertEqual([p.name for p in s.params], ["target", "up", "use_model_front"])
        self.assertEqual(s.min_args, 1)
        self.assertEqual(s.ret, VOID)
        self.assertFalse(s.static)
        k, s, _ = gt.native_member("Node", "get_child")
        self.assertEqual((s.params[0].type, s.ret, s.min_args, s.max_args), (INT, CLS["Node"], 1, 2))
        k, s, _ = gt.native_member("Node", "get_children")
        self.assertEqual(s.ret, gt.array_of(CLS["Node"]))
        k, s, _ = gt.native_member("Object", "connect")
        self.assertEqual((s.min_args, s.max_args, s.ret.name, s.static), (2, 3, "Error", False))
        self.assertEqual(s.params[0].type, STRING_NAME)
        self.assertEqual(s.params[1].type, V["Callable"])
        k, s, _ = gt.native_member("Object", "get")
        self.assertEqual(s.ret, VARIANT)
        k, s, owner = gt.native_member("Node3D", "visibility_changed")
        self.assertEqual((k, owner), ("signal", "Node3D"))
        k, s, _ = gt.native_member("Node", "child_entered_tree")
        self.assertEqual([p.type for p in s.params], [CLS["Node"]])
        k, c, owner = gt.native_member("Node", "PROCESS_MODE_ALWAYS")
        self.assertEqual((k, c.name, c.const, owner), ("constant", "Node.ProcessMode", 3, "Node"))
        k, c, _ = gt.native_member("Node3D", "NOTIFICATION_TRANSFORM_CHANGED")
        self.assertEqual((c.name, c.const), ("int", 2000))
        k, c, _ = gt.native_member("Node", "ProcessMode")
        self.assertEqual((k, c.kind, c.meta), ("enum", "enum", True))
        self.assertIsNone(gt.native_member("Node3D", "set_position2"))
        self.assertIsNone(gt.native_member("NoSuchClass", "x"))
        info = gt.native_property_info("Node3D", "global_position")
        self.assertFalse(info.readonly)
        self.assertTrue(gt.native_property_info("Node", "owner") is not None)

    def test_property_accessors(self):
        # the class reference omits plain getters/setters; gdapi synthesises them (callable in GDScript)
        k, s, _ = gt.native_member("Node3D", "get_position")
        self.assertEqual(s.ret, V["Vector3"])
        k, s, _ = gt.native_member("Node3D", "set_position")
        self.assertEqual(s.ret, VOID)
        self.assertEqual(len(s.params), 1)

    def test_static_and_singletons(self):
        self.assertEqual(gt.singleton_type("Input"), CLS["Input"])
        self.assertIsNone(gt.singleton_type("Node"))
        s = gt.static_native_method("Input", "is_action_pressed")
        self.assertIsNotNone(s)
        self.assertEqual(s.ret, BOOL)
        self.assertIsNone(gt.static_native_method("Node", "add_child"))
        self.assertIsNotNone(gt.static_native_method("Node", "print_orphan_nodes"))     # a real static method
        self.assertIn("singleton", gt.native_new_check("Input"))
        abstract = [n for n, c in API.classes.items() if c.instantiable is False and c.kind == "class"]
        self.assertTrue(abstract)
        self.assertIn("abstract", gt.native_new_check(abstract[0]))
        self.assertIsNone(gt.native_new_check("Node3D"))
        self.assertIsNone(gt.native_new_check("RefCounted"))
        self.assertIsNone(gt.native_new_check("NotAClass"))
        self.assertEqual(gt.constructor_for_native("Node3D").ret, CLS["Node3D"])

    def test_virtuals(self):
        v = gt.native_virtuals("Node3D")
        self.assertIn("_ready", v)
        self.assertIn("_process", v)
        self.assertIn("_physics_process", v)
        self.assertIn("_input", v)
        self.assertEqual([p.type for p in v["_process"].params], [FLOAT])
        self.assertEqual([p.name for p in v["_process"].params], ["delta"])
        self.assertTrue(v["_ready"].virtual)
        self.assertEqual(v["_ready"].ret, VOID)
        self.assertEqual(v["_input"].params[0].type.name, "InputEvent")
        self.assertNotIn("_draw", v)         # CanvasItem only
        self.assertIn("_draw", gt.native_virtuals("Control"))

    def test_property_type(self):
        self.assertEqual(gt.property_type(V["Vector2"], "x"), FLOAT)
        self.assertEqual(gt.property_type(CLS["Node3D"], "position"), V["Vector3"])
        self.assertIsNone(gt.property_type(CLS["Node3D"], "look_at"))
        self.assertEqual(gt.property_type(gt.script(FakeClass("Q", "Node2D")), "position"), V["Vector2"])

    def test_global_constants(self):
        pi = gt.global_constant("PI")
        self.assertEqual((pi.name, pi.const), ("float", 3.14159265358979))
        self.assertEqual(gt.global_constant("TAU").name, "float")
        self.assertEqual(gt.global_constant("INF").const, float("inf"))
        nan = gt.global_constant("NAN").const
        self.assertNotEqual(nan, nan)
        k = gt.global_constant("KEY_ESCAPE")
        self.assertEqual((k.kind, k.name, k.const), ("enum", "Key", 4194305))
        self.assertEqual(gt.global_constant("OK").const, 0)
        self.assertEqual(gt.global_constant("TYPE_INT").name, "Variant.Type")
        e = gt.global_constant("Key")
        self.assertEqual((e.kind, e.meta), ("enum", True))
        self.assertEqual(gt.global_constant("Input"), CLS["Input"])
        self.assertIsNone(gt.global_constant("Banana"))
        self.assertEqual(gt.global_constant("MOUSE_BUTTON_LEFT").name, "MouseButton")

    def test_utility_functions(self):
        s = gt.utility_function("clampf")
        self.assertEqual((s.ret, [p.type for p in s.params]), (FLOAT, [FLOAT] * 3))
        self.assertEqual(gt.utility_function("clampi").ret, INT)
        s = gt.utility_function("clamp")
        self.assertEqual(s.ret, VARIANT)                    # hard Variant: `:= clamp(...)` is INFERENCE_ON_VARIANT
        self.assertTrue(s.ret.hard)
        self.assertEqual(gt.utility_function("lerp").ret, VARIANT)
        self.assertEqual(gt.utility_function("lerpf").ret, FLOAT)
        self.assertEqual(gt.utility_function("abs").ret, VARIANT)
        self.assertEqual(gt.utility_function("absf").ret, FLOAT)
        for n in ("min", "max"):
            s = gt.utility_function(n)
            self.assertEqual((s.vararg, s.min_args, s.ret), (True, 2, VARIANT))
        self.assertEqual(gt.utility_function("minf").ret, FLOAT)
        s = gt.utility_function("print")
        self.assertEqual((s.vararg, s.min_args, s.ret), (True, 0, VOID))
        s = gt.utility_function("range")
        self.assertEqual((s.vararg, s.min_args, s.ret), (True, 1, ARRAY))
        self.assertEqual(gt.utility_function("load").ret, gt.native("Resource"))
        self.assertEqual(gt.utility_function("len").ret, INT)
        self.assertEqual(gt.utility_function("char").ret, STRING)
        self.assertEqual(gt.utility_function("Color8").ret, V["Color"])
        self.assertEqual(gt.utility_function("is_instance_of").ret, BOOL)
        self.assertEqual(gt.utility_function("randf").ret, FLOAT)
        self.assertEqual(gt.utility_function("randi_range").ret, INT)
        self.assertEqual(gt.utility_function("str").ret, STRING)
        self.assertEqual(gt.utility_function("sqrt").params[0].type, FLOAT)
        self.assertEqual(gt.utility_function("floori").ret, INT)
        self.assertEqual(gt.utility_function("snapped").ret, VARIANT)
        self.assertEqual(gt.utility_function("fmod").ret, FLOAT)
        self.assertEqual(gt.utility_function("posmod").ret, VARIANT if API.globals.functions["posmod"].ret == "Variant" else gt.from_api_type(API.globals.functions["posmod"].ret))
        self.assertEqual(gt.utility_function("push_error").ret, VOID)
        self.assertIsNone(gt.utility_function("not_a_function"))
        self.assertIsNone(gt.utility_function("print_error_typo"))

    def test_utility_constness(self):
        for n in ("sin", "clamp", "lerp", "min", "abs", "floori", "Color8", "len", "char", "ord", "convert"):
            self.assertTrue(gt.utility_function_is_constant(n), n)
        for n in ("randf", "print", "load", "range", "push_error", "str", "inst_to_dict", "get_stack"):
            self.assertFalse(gt.utility_function_is_constant(n), n)

    def test_builtin_methods(self):
        s = gt.builtin_method(V["Vector2"], "length")
        self.assertEqual((s.ret, s.min_args, s.is_const), (FLOAT, 0, True))
        s = gt.builtin_method(V["Vector2"], "lerp")
        self.assertEqual((s.ret, [p.type for p in s.params]), (V["Vector2"], [V["Vector2"], FLOAT]))
        s = gt.builtin_method(ARRAY, "push_back")
        self.assertEqual(s.ret, VOID)
        s = gt.builtin_method(gt.array_of(INT), "pop_back")
        self.assertEqual(s.ret, VARIANT)                # no special casing in the engine
        s = gt.builtin_method(gt.array_of(INT), "duplicate")
        self.assertEqual(s.ret, gt.array_of(INT))       # deliberate refinement
        s = gt.builtin_method(ARRAY, "duplicate")
        self.assertEqual(s.ret, ARRAY)
        self.assertEqual(gt.builtin_method(ARRAY, "size").ret, INT)
        self.assertEqual(gt.builtin_method(STRING, "begins_with").ret, BOOL)
        self.assertEqual(gt.builtin_method(STRING, "split").ret, V["PackedStringArray"])
        self.assertEqual(gt.builtin_method(DICTIONARY, "keys").ret, ARRAY)
        self.assertEqual(gt.builtin_method(DICTIONARY, "get").ret, VARIANT)
        self.assertTrue(gt.builtin_method(V["Vector2"].as_meta(), "from_angle").static)
        self.assertTrue(gt.builtin_method(V["Color"].as_meta(), "from_hsv").static)
        self.assertIsNone(gt.builtin_method(V["Vector2"], "lenght"))
        self.assertIsNone(gt.builtin_method(ARRAY, "push"))
        self.assertIsNotNone(gt.builtin_method(gt.enum_(gt.EnumInfo("E", {"A": 0})).as_meta(), "keys"))
        self.assertEqual(gt.builtin_method(V["Transform3D"], "looking_at").ret, V["Transform3D"])
        self.assertEqual(gt.builtin_method(V["Callable"], "call").ret, VARIANT)
        self.assertTrue(gt.builtin_method(V["Callable"], "call").vararg)
        self.assertEqual(gt.builtin_method(V["Signal"], "connect").ret, INT)

    def test_constructors(self):
        cs = gt.constructor_sigs(V["Vector2"])
        shapes = sorted(len(c.params) for c in cs)
        self.assertEqual(shapes, [0, 1, 1, 2])
        self.assertTrue(all(c.ret == V["Vector2"] for c in cs))
        two = [c for c in cs if len(c.params) == 2][0]
        self.assertEqual([p.type for p in two.params], [FLOAT, FLOAT])
        self.assertTrue(any(len(c.params) == 1 and c.params[0].type == V["Vector2i"] for c in cs))
        col = gt.constructor_sigs(V["Color"])
        self.assertIn(1, [len(c.params) for c in col])
        self.assertTrue(any(c.params and c.params[0].type == STRING for c in col))
        self.assertEqual(gt.constructor_sigs(INT)[0].ret, INT)
        self.assertEqual(gt.constructor_sigs(CLS["Node"]), [])

    def test_callable_and_signal_types(self):
        s = gt.native_member("Node", "add_child")[1]
        c = gt.callable_type(s)
        self.assertEqual(gt.callable_sig(c), s)
        self.assertEqual(c, V["Callable"])      # equality ignores the Sig
        self.assertEqual(gt.callable_sig(V["Callable"]), None)
        sg = gt.signal_type(gt.native_member("Node", "ready")[1])
        self.assertEqual(sg, V["Signal"])


class TestLiterals(unittest.TestCase):
    def test_type_from_value(self):
        self.assertEqual(gt.type_from_value(1).const, 1)
        self.assertEqual(gt.type_from_value(True).name, "bool")
        self.assertEqual(gt.type_from_value(1.5).name, "float")
        self.assertEqual(gt.type_from_value("a").name, "String")
        self.assertEqual(gt.type_from_value(None).kind, "null")
        self.assertTrue(gt.type_from_value(None).is_const)
        self.assertFalse(INT.is_const)

    def test_array_literal(self):
        t, errs = gt.array_literal_type(None, [INT, INT])
        self.assertEqual((t, errs), (ARRAY, []))
        t, errs = gt.array_literal_type(gt.array_of(INT), [INT, INT])
        self.assertEqual((t, errs), (gt.array_of(INT), []))
        t, errs = gt.array_literal_type(gt.array_of(FLOAT), [INT, FLOAT], [1, 2.0])
        self.assertEqual(errs, [])
        t, errs = gt.array_literal_type(gt.array_of(INT), [INT, STRING], [1, "a"])
        self.assertEqual(t, ARRAY)
        self.assertEqual(errs, [(1, 'Cannot include a value of type "String" as "int".')])
        t, errs = gt.array_literal_type(gt.array_of(INT), [INT, STRING])       # not constant: generic message
        self.assertEqual(errs[0][1], 'Cannot have an element of type "String" in an array of type "Array[int]".')
        t, errs = gt.array_literal_type(gt.array_of(CLS["Node3D"]), [CLS["Node"]])
        self.assertEqual((t, errs), (gt.array_of(CLS["Node3D"]), []))          # supertype element: unsafe, accepted
        t, errs = gt.array_literal_type(gt.array_of(CLS["Node3D"]), [WEAK, INT.with_(hard=False)])
        self.assertEqual(errs, [])
        t, errs = gt.array_literal_type(gt.array_of(CLS["Node3D"]), [CLS["Resource"]])
        self.assertEqual(len(errs), 1)
        t, errs = gt.array_literal_type(gt.array_of(STRING), [STRING_NAME, STRING])
        self.assertEqual(errs, [])

    def test_dict_literal(self):
        t, errs = gt.dict_literal_type(None, [STRING], [INT])
        self.assertEqual(t, DICTIONARY)
        t, errs = gt.dict_literal_type(gt.dict_of(STRING, INT), [STRING, STRING], [INT, INT])
        self.assertEqual((t, errs), (gt.dict_of(STRING, INT), []))
        t, errs = gt.dict_literal_type(gt.dict_of(STRING, INT), [STRING], [STRING], ["a"], ["b"])
        self.assertEqual(errs, [(0, 'Cannot include a value of type "String" as "int".')])
        t, errs = gt.dict_literal_type(gt.dict_of(STRING, INT), [INT], [INT], [1], [2])
        self.assertEqual(len(errs), 1)
        t, errs = gt.dict_literal_type(gt.dict_of(STRING, CLS["Node3D"]), [STRING], [CLS["Resource"]])
        self.assertEqual(errs[0][1], 'Cannot have a value of type "Resource" in a dictionary of type "Dictionary[String, Node3D]".')


class TestNamesAndResources(unittest.TestCase):
    def test_meta_types(self):
        m = gt.meta_type_of_name("Vector2")
        self.assertEqual((m.kind, m.name, m.meta), ("builtin", "Vector2", True))
        self.assertEqual(gt.meta_type_of_name("int").name, "int")
        m = gt.meta_type_of_name("Node3D")
        self.assertEqual((m.kind, m.meta), ("native", True))
        self.assertEqual(gt.meta_type_of_name("Variant").kind, "variant")
        self.assertIsNone(gt.meta_type_of_name("Banana"))
        self.assertTrue(gt.class_exists("Node"))
        self.assertFalse(gt.class_exists("Vector2"))
        self.assertFalse(gt.class_exists("Variant"))
        self.assertTrue(gt.is_builtin_name("Array"))

    def test_resource_classes(self):
        self.assertEqual(gt.resource_class_for_path("res://a/b.tscn"), "PackedScene")
        self.assertEqual(gt.resource_class_for_path("x.PNG"), "CompressedTexture2D")
        self.assertEqual(gt.resource_class_for_path("x.gdshader"), "Shader")
        self.assertIsNone(gt.resource_class_for_path("x.unknown"))
        t = gt.resource_type_for_path("res://a.wav")
        self.assertEqual((t.name, t.hard, t.is_const), ("AudioStreamWAV", True, True))
        self.assertEqual(gt.resource_type_for_path("res://noext").name, "Resource")
        # every mapped class exists in the engine API
        for ext, cn in gt._RESOURCE_CLASS_BY_EXT.items():
            self.assertTrue(gt.class_exists(cn), (ext, cn))


class TestCrashMatrix(unittest.TestCase):
    def test_all_functions_on_a_type_zoo(self):
        base = FakeClass("Base", "Node3D")
        zoo = [INT, FLOAT, BOOL, STRING, NULL, VOID, VARIANT, WEAK, weak(INT), ARRAY, gt.array_of(INT), gt.array_of(CLS["Node"]),
               DICTIONARY, gt.dict_of(STRING, INT), gt.dict_of(CLS["Node"], VARIANT), CLS["Node"], CLS["Node"].as_meta(),
               gt.script(base), gt.script(base).as_meta(), gt.enum_(gt.EnumInfo("E", {"A": 0})),
               gt.enum_(gt.EnumInfo("E", {"A": 0})).as_meta(), V["Vector2"].as_meta(), INT.as_meta(), V["Callable"], V["Signal"]]
        zoo += [V[n] for n in sorted(gt.BUILTIN_NAMES)]
        ops = ["+", "-", "*", "/", "%", "**", "<<", ">>", "&", "|", "^", "==", "!=", "<", "<=", ">", ">=", "and", "or", "in"]
        for a in zoo:
            for u in ("-", "+", "~", "not"):
                gt.unary_op(u, a)
            gt.iterate_type(a)
            gt.member_type(a, "x")
            gt.member_type(a, "length")
            gt.builtin_method(a, "size")
            gt.constructor_sigs(a)
            gt.type_name(a)
            for b in zoo:
                gt.is_compatible(a, b)
                gt.is_compatible(a, b, implicit=False)
                gt.is_compatible_strict_collections(a, b)
                gt.check_assign(a, b)
                gt.check_assign(a, b, 1)
                gt.check_assign(a, b, None, call_arg=True)
                gt.check_cast(a, b)
                gt.check_type_test(a, b)
                gt.ternary_type(a, b)
                gt.index_type(a, b)
                for op in ops:
                    gt.binary_op(op, a, b)
        for a in zoo:
            gt.array_literal_type(a, zoo[:6])
            gt.dict_literal_type(a, zoo[:4], zoo[2:6])


class TestInference(unittest.TestCase):
    def test_infer_decl(self):
        t, p = gt.infer_decl(INT, infer=True)
        self.assertEqual((t, t.hard, p), (INT, True, None))
        t, p = gt.infer_decl(gt.utility_function("lerp").ret, infer=True)        # var x := lerp(a, b, t)
        self.assertEqual((t.kind, p), ("variant", "variant"))
        t, p = gt.infer_decl(gt.builtin_method(gt.array_of(INT), "pop_back").ret, infer=True)
        self.assertEqual(p, "variant")
        t, p = gt.infer_decl(WEAK, infer=True)
        self.assertEqual(p, "unset")
        t, p = gt.infer_decl(weak(INT), infer=True)                              # var y = 5 ; var x := y
        self.assertEqual(p, "unset")
        t, p = gt.infer_decl(NULL, infer=True)
        self.assertEqual((t.kind, p), ("variant", "null"))
        t, p = gt.infer_decl(INT, infer=False)                                    # var x = 5: known but weak
        self.assertEqual((t, t.hard, p), (INT, False, None))
        t, p = gt.infer_decl(NULL, infer=False)
        self.assertEqual((t.kind, t.hard, p), ("variant", False, None))
        t, p = gt.infer_decl(INT.with_const(5), is_const=True)
        self.assertEqual((t.name, t.hard, t.const, p), ("int", True, 5, None))
        t, p = gt.infer_decl(NULL.with_const(None), is_const=True)
        self.assertEqual((t.kind, p), ("null", None))
        t, p = gt.infer_decl(CLS["Node"], infer=True)
        self.assertEqual((t.name, t.hard, p), ("Node", True, None))
        t, p = gt.infer_decl(gt.native_member("Node", "get_child")[1].ret, infer=True)
        self.assertEqual((t.name, p), ("Node", None))
        t, p = gt.infer_decl(gt.native_member("Object", "get")[1].ret, infer=True)
        self.assertEqual(p, "variant")


class TestDeclarationHelpers(unittest.TestCase):
    def test_native_conflicts(self):
        self.assertTrue(gt.native_member_conflict("Node3D", "position"))        # property
        self.assertTrue(gt.native_member_conflict("Node", "ready"))             # signal
        self.assertTrue(gt.native_member_conflict("Node", "NOTIFICATION_READY"))  # integer constant
        self.assertTrue(gt.native_member_conflict("Node", "script"))
        self.assertFalse(gt.native_member_conflict("Node", "my_var"))
        self.assertFalse(gt.native_member_conflict("Node", "add_child"))       # methods are handled by the override rules

    def test_native_override_owner(self):
        self.assertEqual(gt.native_method_override_owner("Node3D", "look_at"), "Node3D")
        self.assertEqual(gt.native_method_override_owner("Node3D", "add_child"), "Node")
        self.assertIsNone(gt.native_method_override_owner("Node3D", "_ready"))
        self.assertIsNone(gt.native_method_override_owner("Node3D", "my_method"))

    def test_signature_text_and_override(self):
        proc = gt.native_virtuals("Node")["_process"]
        self.assertEqual(gt.signature_text(proc), "_process(float) -> void")
        ok, txt = gt.override_check(proc, [FLOAT], VOID)
        self.assertTrue(ok)
        ok, txt = gt.override_check(proc, [FLOAT], None)             # return type not declared: inherited
        self.assertTrue(ok)
        ok, txt = gt.override_check(proc, [], VOID)                  # missing parameter: min 0 <= 1 but max 1 > 0
        self.assertFalse(ok)
        ok, txt = gt.override_check(proc, [INT], VOID)               # int is not a supertype of float... but float -> int converts
        self.assertTrue(ok)
        ok, txt = gt.override_check(proc, [STRING], VOID)
        self.assertFalse(ok)
        ok, txt = gt.override_check(proc, [FLOAT], INT)               # engine quirk: is_type_compatible(void, int) is true (NIL target)
        self.assertTrue(ok)
        ok, txt = gt.override_check(proc, [FLOAT], VOID, cur_static=True)
        self.assertFalse(ok)
        self.assertEqual(txt, "_process(float) -> void")
        ok, _ = gt.override_check(proc, [FLOAT, FLOAT], VOID, cur_default_count=1)   # extra optional parameter is fine
        self.assertTrue(ok)
        ok, _ = gt.override_check(proc, [WEAK], None)
        self.assertTrue(ok)
        inp = gt.native_virtuals("Node")["_input"]
        self.assertEqual(gt.signature_text(inp), "_input(InputEvent) -> void")
        ok, _ = gt.override_check(inp, [gt.native("InputEventKey")], VOID)           # narrowing the parameter type is rejected
        self.assertFalse(ok)
        ok, _ = gt.override_check(inp, [gt.native("Object")], VOID)                  # widening is fine
        self.assertTrue(ok)
        # hard Variant parameters cannot be narrowed
        sg = gt.Sig("f", [gt.Param("a", VARIANT)], VARIANT)
        self.assertFalse(gt.override_check(sg, [INT], VARIANT)[0])
        self.assertTrue(gt.override_check(sg, [WEAK], VARIANT)[0])
        self.assertTrue(gt.override_check(sg, [WEAK], INT)[0])                       # covariant return: is_compatible(Variant, int)
        self.assertFalse(gt.override_check(gt.Sig('h', [], INT), [], VARIANT)[0])    # explicit Variant cannot widen a hard int return
        self.assertEqual(gt.signature_text(sg), "f(Variant) -> Variant")
        sd = gt.Sig("g", [gt.Param("a", INT), gt.Param("b", STRING, True)], VOID, vararg=True)
        self.assertEqual(gt.signature_text(sd), "g(int, String = <default>, ...) -> void")


class TestTypeObject(unittest.TestCase):
    def test_names(self):
        self.assertEqual(gt.type_name(INT), "int")
        self.assertEqual(gt.type_name(gt.array_of(INT)), "Array[int]")
        self.assertEqual(gt.type_name(gt.dict_of(STRING, gt.array_of(INT))), "Dictionary[String, Array[int]]")
        self.assertEqual(gt.type_name(VARIANT), "Variant")
        self.assertEqual(gt.type_name(CLS["Node3D"]), "Node3D")

    def test_equality_and_flags(self):
        self.assertEqual(INT, T("builtin", "int", hard=False))
        self.assertNotEqual(INT, FLOAT)
        self.assertNotEqual(gt.array_of(INT), ARRAY)
        self.assertTrue(INT.known)
        self.assertFalse(weak(INT).known)
        self.assertFalse(WEAK.known)
        self.assertFalse(VARIANT.known)
        self.assertTrue(INT.is_numeric)
        self.assertTrue(CLS["Node"].is_object)
        self.assertFalse(CLS["Node"].as_meta().is_object)
        self.assertTrue(INT.as_meta().meta)
        self.assertEqual(INT.with_const(3).const, 3)
        self.assertIs(INT.with_const(3).as_value().const, NOCONST)


class TestWholeApiWalk(unittest.TestCase):
    def test_every_type_and_member(self):
        n_types = n_enums = n_members = 0
        bad = []
        for cn, c in list(API.classes.items()) + list(API.builtins.items()):
            for m in c.methods.values():
                for ts, en in [(m.ret, m.ret_enum_full)] + [(a.type, a.enum_full) for a in m.args]:
                    t = gt.from_api_type(ts, en)
                    n_types += 1
                    if en and getattr(t, "kind", "") != "enum" and not _is_bitfield(en):
                        bad.append((cn, m.name, ts, en))
                    n_enums += 1 if en else 0
                s = gt.sig_from_method(m, cn)
                self.assertEqual(len(s.params), len(m.args))
            for p in c.members.values():
                t = gt.from_api_type(p.type, p.enum_full)
                n_types += 1
                if p.enum_full and t.kind != "enum" and not _is_bitfield(p.enum_full):
                    bad.append((cn, p.name, p.type, p.enum_full))
            for sg in c.signals.values():
                for a in sg.args:
                    gt.from_api_type(a.type, a.enum_full)
            for k in c.constants.values():
                gt._const_from_api(k)
            for e in c.enums.values():
                self.assertIsNotNone(API.resolve_enum(e.full_name))
        self.assertEqual(bad, [])
        self.assertGreater(n_types, 20000)

    def test_native_member_for_every_class_member(self):
        missing = []
        for cn, c in API.classes.items():
            for name in list(c.methods) + list(c.members) + list(c.signals) + list(c.constants) + list(c.enums):
                if gt.native_member(cn, name) is None:
                    missing.append((cn, name))
        self.assertEqual(missing, [])

    def test_every_class_instantiable_check_runs(self):
        for cn in API.classes:
            gt.native_new_check(cn)
            gt.native_virtuals(cn)

    def test_global_names(self):
        for name in list(API.globals.functions) + list(API.gdscript.functions):
            self.assertIsNotNone(gt.utility_function(name), name)
            gt.utility_function_is_constant(name)
        for name in list(API.globals.constants) + list(API.globals.singletons) + list(API.globals.enums):
            self.assertIsNotNone(gt.global_constant(name), name)

    def test_every_builtin_type(self):
        for bn in gt.BUILTIN_NAMES:
            t = V[bn]
            gt.constructor_sigs(t)
            gt.member_type(t, "x")
            gt.member_type(t.as_meta(), "ZERO")
            gt.iterate_type(t)
            gt.index_type(t, INT)
            gt.unary_op("-", t)
            for other in gt.BUILTIN_NAMES:
                gt.binary_op("+", t, V[other])
                gt.is_compatible(t, V[other])


def _is_bitfield(enum_full):
    e = API.resolve_enum(enum_full)
    return e is not None and e.bitfield


if __name__ == "__main__":
    unittest.main()
