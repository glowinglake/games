"""Table driven tests of the body analyzer (gdanalyze.py). Run: python3 tools/check/tests/test_gdanalyze.py

OK snippets must give no error; BAD snippets must give an error with the listed code on the marked line (`#!` marker).
The expectations come from the Godot 4.8 analyzer source (tools/check/data/src_ref) and from the corpus (tools/check/corpus).
"""
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gdcheck  # noqa: E402

HEAD = "extends Node3D\n"


def run(src):
    return gdcheck.check_source(src, "<snippet>")


def errors(src):
    return [d for d in run(src) if d.severity == "error"]


OK = {
    "typed_arrays": """
var a: Array[int] = [1, 2, 3]
var b: Array[String] = []
func f() -> int:
	for x in a:
		return x
	return 0
""",
    "inner_class_static": """
class Inner:
	enum Kind { A, B = 5, C }
	static func make() -> Inner:
		return Inner.new()
	var k: Kind = Kind.B
func f() -> void:
	var i := Inner.make()
	print(i.k, Inner.Kind.C)
""",
    "lambda_capture_and_signal": """
signal done(n: int)
func f() -> void:
	var total := 0
	done.connect(func(n: int) -> void: print(n))
	done.emit(3)
""",
    "match_all_patterns": """
func f(x: Variant) -> int:
	match x:
		1, 2:
			return 1
		[var a, ..]:
			return a
		{"k": var v}:
			return v
		var other when other == 5:
			return 5
		_:
			return 0
""",
    "ternary_and_cast": """
func f(n: Node) -> Node3D:
	var m := n as Node3D
	return m if m != null else null
""",
    "await_signal_and_timer": """
func f() -> void:
	await get_tree().create_timer(0.5).timeout
	var x = await get_tree().process_frame
	print(x)
""",
    "dictionary_dot_and_get": """
func f(d: Dictionary) -> float:
	var v: float = d.speed
	return v + d.get("a", 1.0)
""",
    "unknown_variant_is_silent": """
func f(x, y) -> void:
	var z = x.foo(y).bar
	z.baz()
	print(z + 1)
""",
    "static_var_and_func": """
static var counter := 0
static func bump() -> int:
	counter += 1
	return counter
""",
    "enum_arith_const": """
enum Phase { IDLE, RUN }
const N := Phase.RUN + 1
const SHIFT := 1 << 3
const ARR := [1, 2, N]
func f() -> int:
	return ARR[2] + SHIFT
""",
    "export_onready": """
@export var speed := 3.0
@export_range(0, 10) var hp := 5
@onready var cam: Camera3D = $Camera3D
@onready var label := $Label as Label
""",
    "super_and_init": """
class Base:
	func _init(a: int = 0) -> void:
		pass
	func go() -> void:
		pass
class Child extends Base:
	func _init() -> void:
		super(3)
	func go() -> void:
		super.go()
func f() -> void:
	Child.new().go()
""",
    "global_enum_types": """
func f(k: Key, m: Node.ProcessMode, e: Error) -> bool:
	return k == KEY_ESCAPE and m == PROCESS_MODE_ALWAYS and e == OK
""",
    "vector_math": """
func f(a: Vector3, b: Vector3) -> float:
	var d := (a - b).normalized() * 2.0 + Vector3.UP
	var t := Transform3D(Basis.IDENTITY, d)
	return t.origin.dot(a) + a.x
""",
    "packed_and_loops": """
func f() -> int:
	var p := PackedFloat32Array([1.0, 2.0])
	var s := 0.0
	for v in p:
		s += v
	for i in range(3):
		s += i
	for i in 3:
		s += i
	return int(s)
""",
    "callable_calls": """
func f(cb: Callable) -> Variant:
	var g := cb.bind(1)
	return g.call(2)
""",
    "string_format": """
func f(n: int) -> String:
	return "%d/%s" % [n, "a"] + str(n)
""",
    "typed_dictionary": """
var d: Dictionary[String, int] = {"a": 1}
func f() -> int:
	d["b"] = 2
	return d["a"]
""",
    "setget": """
var hp := 10:
	set(v):
		hp = clampi(v, 0, 100)
	get:
		return hp
""",
    "get_node_typed": """
func f() -> void:
	var n: Node3D = get_node("A")
	var m := get_node_or_null("B") as Node3D
	if m:
		print(n.position + m.position)
""",
}

BAD = {
    "undefined": ("func f() -> void:\n\tprint(nope)  #!undefined-identifier\n", "undefined-identifier"),
    "unknown_func": ("func f() -> void:\n\tnope()  #!unknown-function\n", "unknown-function"),
    "arg_count": ("func g(a: int) -> void:\n\tpass\nfunc f() -> void:\n\tg(1, 2)  #!arg-count\n", "arg-count"),
    "arg_type": ("func g(a: int) -> void:\n\tpass\nfunc f() -> void:\n\tg(\"x\")  #!arg-type\n", "arg-type"),
    "assign_type": ("func f() -> void:\n\tvar x: int = \"a\"  #!assign-type\n\tprint(x)\n", "assign-type"),
    "return_type": ("func f() -> int:\n\treturn \"a\"  #!return-type\n", "return-type"),
    "missing_return": ("func f(x: int) -> int:  #!missing-return\n\tif x > 0:\n\t\treturn 1\n", "missing-return"),
    "infer_variant": ("func f() -> void:\n\tvar x := get_meta(\"a\")  #!infer-variant\n\tprint(x)\n", "infer-variant"),
    "unknown_builtin_method": ("func f(v: Vector3) -> void:\n\tv.lenght()  #!unknown-member\n", "unknown-member"),
    "unknown_vector_member": ("func f(v: Vector2) -> float:\n\treturn v.z  #!unknown-member\n", "unknown-member"),
    "const_assign": ("const A := 1\nfunc f() -> void:\n\tA = 2  #!const-assign\n", "const-assign"),
    "const_expr": ("func g() -> int:\n\treturn 1\nconst A := g()  #!const-expr\n", "const-expr"),
    "static_instance": ("var x := 1\nstatic func f() -> int:\n\treturn x  #!static-instance\n", "static-instance"),
    "void_value": ("func g() -> void:\n\tpass\nfunc f() -> void:\n\tvar a = g()  #!void-value-use\n\tprint(a)\n", "void-value-use"),
    "void_return": ("func f() -> void:\n\treturn 1  #!void-return-value\n", "void-return-value"),
    "operator": ("func f() -> void:\n\tvar a := Vector2() * Vector3()  #!operator\n\tprint(a)\n", "operator"),
    "bad_preload": ("const A := preload(\"res://nope_x.gd\")  #!bad-path\n", "bad-path"),
    "signal_emit_arity": ("signal s(a: int)\nfunc f() -> void:\n\ts.emit(1, 2)  #!signal-arity\n", "signal-arity"),
    "signal_connect_arity": ("signal s(a: int)\nfunc cb() -> void:\n\tpass\nfunc f() -> void:\n\ts.connect(cb)  #!signal-arity\n", "signal-arity"),
    "dup_local": ("func f() -> void:\n\tvar a := 1\n\tvar a := 2  #!dup-decl\n\tprint(a)\n", "dup-decl"),
    "typed_array_elem": ("var a: Array[int] = [\"x\"]  #!typed-array\n", "typed-array"),
    "cast_invalid": ("func f(v: Vector2) -> void:\n\tvar n := v as Node  #!cast\n\tprint(n)\n", "cast"),
    "self_free": ("func f() -> void:\n\tself.free()  #!self-free\n", "self-free"),
    "enum_member": ("enum E { A }\nfunc f() -> void:\n\tprint(E.B)  #!enum-misuse\n", "enum-misuse"),
    "not_callable": ("var cb := Callable()\nfunc f() -> void:\n\tcb()  #!not-callable\n", "not-callable"),
    "unknown_native_prop": ("func f(c: Camera3D) -> void:\n\tprint(c.fovv)  #!unknown-member\n", "unknown-member"),
    "native_arg_count": ("func f(n: Node) -> void:\n\tn.add_child()  #!arg-count\n", "arg-count"),
    "abstract_singleton_new": ("func f() -> void:\n\tvar i := Input.new()  #!abstract-new\n\tprint(i)\n", "abstract-new"),
}


class TestOk(unittest.TestCase):
    pass


def _mk_ok(name, body):
    def t(self):
        errs = errors(HEAD + body)
        self.assertEqual([], [(d.line, d.code, d.msg) for d in errs])
    return t


def _mk_bad(name, src, code):
    def t(self):
        lines = src.split("\n")
        want = [i + 1 for i, l in enumerate(lines) if "#!" in l]
        self.assertTrue(want, "snippet has no #! marker")
        clean = "\n".join(re.sub(r"\s*#!\S+", "", l) for l in lines)
        errs = errors(clean)
        hits = [d for d in errs if d.code == code and d.line in want]
        self.assertTrue(hits, "expected %s on line %s, got %s" % (code, want, [(d.line, d.code, d.msg) for d in errs]))
    return t


for _n, _b in OK.items():
    setattr(TestOk, "test_" + _n, _mk_ok(_n, _b))
for _n, (_s, _c) in BAD.items():
    setattr(TestOk, "test_bad_" + _n, _mk_bad(_n, _s, _c))


class TestPhilosophy(unittest.TestCase):
    def test_weak_types_are_silent(self):
        src = HEAD + "func f(a, b):\n\tvar c = a + b\n\tc.x = 1\n\treturn c.y()\n"
        self.assertEqual([], errors(src))

    def test_duck_typing_is_silent_when_declared_somewhere(self):
        src = HEAD + "var some_custom_member := 0\nfunc custom_call() -> void:\n\tpass\nfunc f(n: Node) -> void:\n\tn.some_custom_member = 1\n\tn.custom_call()\n"
        self.assertEqual([], errors(src))

    def test_member_declared_nowhere_is_an_error(self):
        src = HEAD + "func f(n: Node) -> void:\n\tn.zzz_nowhere_member = 1\n\tn.zzz_nowhere_call()\n"
        self.assertEqual(["unknown-member", "unknown-member"], [d.code for d in errors(src)])

    def test_annotations_set(self):
        import gdclass
        from gdanalyze import get_analyzer
        proj = gdclass.Project(os.getcwd())
        sc = proj.add_source("<t>", HEAD + "func f() -> int:\n\tvar x := 1 + 2\n\treturn x\n")
        get_analyzer(proj)
        diags = []
        gdcheck.check_script(proj, sc)
        fn = [m for m in sc.tree.members if getattr(m, "name", None) == "f"][0]
        init = fn.body[0].init
        self.assertEqual("int", init.t.name)
        self.assertEqual(3, init.cv)


if __name__ == "__main__":
    unittest.main(verbosity=1)
