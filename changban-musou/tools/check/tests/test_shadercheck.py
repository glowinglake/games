#!/usr/bin/env python3
"""Tests of tools/check/shadercheck.py (run: python3 tools/check/tests/test_shadercheck.py).

 * every file of corpus_shader/broken must give exactly one error, at the line of its `// EXPECT: error <tag>` marker, with that tag;
 * every file of corpus_shader/ok must be clean;
 * every shader that really ran in the engine (game/shaders and the backups) must have zero errors;
 * unit tests of the preprocessor, the tables and the script parameter check.
"""
import glob
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK = os.path.dirname(HERE)
PROJECT = os.path.dirname(os.path.dirname(CHECK))   # .../changban-musou
sys.path.insert(0, CHECK)
import shadercheck as sc  # noqa: E402

CORPUS = os.path.join(CHECK, "corpus_shader")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
EXPECT_RE = re.compile(r"EXPECT:\s*(error|warning)\s+([\w-]+)")


def expectations(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f.read().split("\n"), 1):
            m = EXPECT_RE.search(line)
            if m:
                out.append((i, m.group(1), m.group(2)))
    return out


class TestCorpus(unittest.TestCase):
    def test_broken_files_are_found(self):
        files = sorted(glob.glob(os.path.join(CORPUS, "broken", "*.gdshader")))
        self.assertGreaterEqual(len(files), 50)
        for f in files:
            with self.subTest(os.path.basename(f)):
                exp = expectations(f)
                self.assertEqual(len(exp), 1, "one EXPECT marker per file")
                diags = sc.check_file(f, CORPUS)
                errs = [d for d in diags if d.severity == "error"]
                self.assertEqual(len(errs), 1, [str(d) for d in diags])
                d = errs[0]
                self.assertEqual(os.path.abspath(f), d.path)
                self.assertEqual(exp[0][0], d.line, str(d))
                self.assertEqual(exp[0][2], d.code, str(d))

    def test_ok_files_are_clean(self):
        files = sorted(glob.glob(os.path.join(CORPUS, "ok", "*.gdshader")))
        self.assertGreaterEqual(len(files), 25)
        for f in files:
            with self.subTest(os.path.basename(f)):
                diags = sc.check_file(f, CORPUS)
                self.assertEqual([], [str(d) for d in diags])

    def test_every_tag_is_covered(self):
        tags = {expectations(f)[0][2] for f in glob.glob(os.path.join(CORPUS, "broken", "*.gdshader"))}
        for must in ("undefined-identifier", "wrong-stage", "type-mismatch", "operator-types", "function-args", "syntax",
                     "render-mode", "hint", "return", "varying", "preprocessor", "global-uniform", "array", "member",
                     "stage-restricted", "redefinition", "discard", "assign-uniform", "assign-readonly", "const-expr"):
            self.assertIn(must, tags)


class TestRealShaders(unittest.TestCase):
    """These shaders ran in the real engine, so every error here is a bug of the checker."""

    def _check_dir(self, rel):
        d = os.path.join(PROJECT, rel)
        if not os.path.isdir(d):
            self.skipTest(rel + " not found")
        diags, results = sc.check_project_shaders(d)
        self.assertGreater(len(results), 5)
        errs = [str(x) for x in diags if x.severity == "error"]
        self.assertEqual([], errs)

    def test_game_shaders(self):
        self._check_dir("game/shaders")

    def test_backup_good_user_ok(self):
        self._check_dir("backups/good-user-ok/shaders")

    def test_backup_good_2229(self):
        self._check_dir("backups/good-2229/shaders")


class TestMutations(unittest.TestCase):
    """Insert `int _mut = 1.0;` as the first statement of every function of every real shader (and include) and check that
    the checker reports exactly that line. This proves that every function body is really parsed and typed."""

    FUNC_RE = re.compile(r"^[A-Za-z_][\w\s,\[\]\(\)]*\)\s*\{\s*$")

    def test_every_function_is_checked(self):
        import shutil
        src = os.path.join(PROJECT, "game", "shaders")
        if not os.path.isdir(src):
            self.skipTest("game/shaders not found")
        tmp = tempfile.mkdtemp()
        self.addCleanup(lambda: shutil.rmtree(tmp, ignore_errors=True))
        dst = os.path.join(tmp, "shaders")
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.uid"))
        shutil.copy(os.path.join(PROJECT, "game", "project.godot"), os.path.join(tmp, "project.godot"))
        count = 0
        for fn in sorted(os.listdir(dst)):
            if not fn.endswith((".gdshader", ".gdshaderinc")):
                continue
            path = os.path.join(dst, fn)
            with open(path, encoding="utf-8") as f:
                lines = f.read().split("\n")
            for i, line in enumerate(lines):
                if not self.FUNC_RE.match(line) or line.startswith(("if", "for", "while", "switch", "else", "struct")):
                    continue
                mutated = lines[:i + 1] + ["\tint _mut = 1.0;"] + lines[i + 1:]
                write(path, "\n".join(mutated))
                count += 1
                try:
                    if fn.endswith(".gdshader"):
                        targets = [path]
                    else:   # an include is checked through the shaders that include it
                        targets = [os.path.join(dst, o) for o in sorted(os.listdir(dst))
                                   if o.endswith(".gdshader") and ('"' + fn + '"') in read(os.path.join(dst, o)).replace("res://shaders/", "")]
                    diags = []
                    for t in targets:
                        diags.extend(sc.analyze(t, tmp).diags)
                finally:
                    write(path, "\n".join(lines))
                errs = []
                for d in diags:   # an include seen by two shaders is one finding
                    if d.severity == "error" and (d.path, d.line, d.code) not in {(e.path, e.line, e.code) for e in errs}:
                        errs.append(d)
                with self.subTest("%s:%d" % (fn, i + 1)):
                    self.assertEqual([(os.path.realpath(path), i + 2, "type-mismatch")], [(os.path.realpath(d.path), d.line, d.code) for d in errs], [str(d) for d in errs])
        self.assertGreater(count, 20)


class TestTables(unittest.TestCase):
    def test_builtin_variables(self):
        sp = sc.load_function_infos("spatial")
        self.assertEqual((sc.T_VEC3, False), sp["fragment"].built_ins["ALBEDO"])
        self.assertEqual((sc.T_VEC2, True), sp["fragment"].built_ins["UV"])      # read only in fragment
        self.assertEqual((sc.T_VEC2, False), sp["vertex"].built_ins["UV"])       # writable in vertex
        self.assertNotIn("ALBEDO", sp["vertex"].built_ins)
        self.assertEqual((sc.T_FLOAT, True), sp["global"].built_ins["TIME"])
        self.assertIn("PI", sp["constants"].built_ins)
        self.assertIn("LIGHT", sp["light"].built_ins)
        ci = sc.load_function_infos("canvas_item")
        self.assertIn("TEXTURE", ci["fragment"].built_ins)
        self.assertIn("texture_sdf", ci["fragment"].stage_functions)
        pa = sc.load_function_infos("particles")
        self.assertIn("emit_subparticle", pa["process"].stage_functions)
        self.assertTrue(sp["fragment"].can_discard and not sp["vertex"].can_discard)

    def test_function_table(self):
        self.assertGreater(len(sc.API["builtin_funcs"]), 700)
        self.assertIn("textureLod", sc.BUILTINS)
        self.assertIn("dFdx", sc.FRAG_ONLY)
        self.assertEqual({"modf": [1]}.get("modf"), sc.OUT_ARGS["modf"])
        self.assertIn("array", [d[2] for d in sc.BUILTINS["length"]])

    def test_render_modes(self):
        names = {m[0] for m in sc.API["modes"]["spatial"]["modes"]}
        for n in ("blend", "cull", "unshaded", "depth_draw", "diffuse", "specular", "skip_vertex_transform"):
            self.assertIn(n, names)
        self.assertEqual(["blend", "mix", "add", "sub", "mul", "disabled", "premul_alpha"][0], sc.API["modes"]["canvas_item"]["modes"][1][0])

    def test_keywords_are_not_identifiers(self):
        for kw in ("source_color", "hint_range", "flat", "smooth", "instance", "global", "default", "discard", "samplerCube"):
            self.assertIn(kw, sc.KEYWORDS)


class TestTokenizer(unittest.TestCase):
    def toks(self, s):
        return [(t.type, t.text) for t in sc.tokenize([s])][:-1]

    def test_numbers(self):
        self.assertEqual([("INT_CONST", "10"), ("UINT_CONST", "10"), ("FLOAT_CONST", "1.5"), ("FLOAT_CONST", ".5"), ("FLOAT_CONST", "1e3"), ("UINT_CONST", "0xff")],
                         self.toks("10 10u 1.5f .5 1e3 0xFFu"))
        for bad in ("1abc", "1e", "0xZZ", "1.5.5f2", "3f", "09x"):
            t = sc.tokenize([bad])
            self.assertIn("error", [x.type for x in t], bad)

    def test_operators(self):
        self.assertEqual(["<<=", ">>", "&&", "||", "!=", "++", "--", "+=", "%="], [t for t, _ in self.toks("<<= >> && || != ++ -- += %=")])


class TestPreprocessor(unittest.TestCase):
    def run_pp(self, files, main="main.gdshader"):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "project.godot"), "config_version=5\n")
            for name, text in files.items():
                p = os.path.join(d, name)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                write(p, text)
            return sc.analyze(os.path.join(d, main), d).diags

    def test_function_macro_and_if(self):
        src = """shader_type spatial;
#define MUL(a, b) ((a) * (b))
#define N 2
#if N == 2 && !defined(NOPE)
void fragment() { ALBEDO = vec3(MUL(1.0, 2.0)); }
#else
void fragment() { ALBEDO = vec3(undefined_here); }
#endif
"""
        self.assertEqual([], self.run_pp({"main.gdshader": src}))

    def test_builtin_defines(self):
        src = """shader_type spatial;
#if CURRENT_RENDERER == RENDERER_FORWARD_PLUS
void fragment() { ALBEDO = vec3(1.0); }
#else
void fragment() { ALBEDO = vec3(nope); }
#endif
"""
        self.assertEqual([], self.run_pp({"main.gdshader": src}))

    def test_macro_arg_count(self):
        d = self.run_pp({"main.gdshader": "shader_type spatial;\n#define F(a, b) a\nvoid fragment() { float x = F(1.0); }\n"})
        self.assertEqual("preprocessor", d[0].code)
        self.assertIn("argument count", d[0].msg)

    def test_include_error_is_reported_in_the_include(self):
        d = self.run_pp({"main.gdshader": "shader_type spatial;\n#include \"a.gdshaderinc\"\nvoid fragment() { ALBEDO = vec3(f()); }\n",
                         "a.gdshaderinc": "float f() {\n\treturn vec2(1.0);\n}\n"})
        self.assertEqual(1, len(d))
        self.assertTrue(d[0].path.endswith("a.gdshaderinc"))
        self.assertEqual(2, d[0].line)

    def test_cyclic_include(self):
        d = self.run_pp({"main.gdshader": "shader_type spatial;\n#include \"a.gdshaderinc\"\n",
                         "a.gdshaderinc": "#include \"b.gdshaderinc\"\n", "b.gdshaderinc": "#include \"a.gdshaderinc\"\n"})
        self.assertEqual("preprocessor", d[0].code)
        self.assertIn("Cyclic", d[0].msg)

    def test_undef_builtin(self):
        d = self.run_pp({"main.gdshader": "shader_type spatial;\n#undef CURRENT_RENDERER\n"})
        self.assertIn("built-in define", d[0].msg)

    def test_endif_without_if(self):
        d = self.run_pp({"main.gdshader": "shader_type spatial;\n#endif\n"})
        self.assertIn("Unmatched 'endif'", d[0].msg)


class TestFuzz(unittest.TestCase):
    """Random token damage must never crash the checker."""

    def test_no_crash(self):
        import random
        rnd = random.Random(7)
        files = sorted(glob.glob(os.path.join(CORPUS, "ok", "*.gdshader")))
        tok_re = re.compile(r"\s+|[A-Za-z_]\w*|\d[\w.]*|.")
        for it in range(400):
            f = rnd.choice(files)
            with open(f, encoding="utf-8") as fh:
                toks = tok_re.findall(fh.read())
            k = rnd.randrange(len(toks))
            pool = [t for t in toks if not t.isspace()]
            op = rnd.choice(("del", "dup", "repl", "ins"))
            if op == "del":
                del toks[k]
            elif op == "dup":
                toks.insert(k, toks[k])
            elif op == "repl":
                toks[k] = rnd.choice(pool)
            else:
                toks.insert(k, rnd.choice(pool))
            res = sc.analyze(f, CORPUS, text="".join(toks), recover=bool(it % 2))
            self.assertNotIn("internal", [d.code for d in res.diags], (f, op, k))


class TestRecovery(unittest.TestCase):
    def test_all_errors_reports_every_broken_function(self):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "project.godot"), "config_version=5\n")
            p = os.path.join(d, "t.gdshader")
            write(p, "shader_type spatial;\nfloat a() {\n\treturn vec2(1.0);\n}\nfloat b() {\n\tfloat x = 1;\n\treturn x;\n}\nvoid fragment() {\n\tALBEDO = vec3(a() + b() + nope);\n}\n")
            self.assertEqual([3], [x.line for x in sc.check_file(p, d)])
            self.assertEqual([3, 6, 10], [x.line for x in sc.check_file(p, d, all_errors=True)])


class TestSemantics(unittest.TestCase):
    """Small facts about the engine's rules that the corpus does not pin down."""

    def check(self, body, header="shader_type spatial;\n"):
        with tempfile.TemporaryDirectory() as d:
            write(os.path.join(d, "project.godot"), "config_version=5\n")
            p = os.path.join(d, "t.gdshader")
            write(p, header + body)
            return sc.analyze(p, d).diags

    def test_float_int_mixing_rules(self):
        self.assertEqual([], self.check("void fragment() { float a = 2.0 * 3.0; vec3 v = vec3(1.0) * 2.0; int i = 2 * 3; ALBEDO = v * a * float(i); }"))
        self.assertTrue(self.check("void fragment() { float a = 2.0 + 1; }"))          # no implicit conversion in operators
        self.assertTrue(self.check("void fragment() { int a = 1.0; }"))
        self.assertTrue(self.check("void fragment() { vec3 v = vec3(1.0) * 2; }"))
        self.assertEqual([], self.check("void fragment() { ALBEDO = vec3(clamp(0.5, 0, 1)); }"))   # constants convert in calls
        self.assertTrue(self.check("void fragment() { int i = 1; ALBEDO = vec3(sin(i)); }"))      # variables do not

    def test_vec3_from_vec4_is_not_a_constructor(self):
        self.assertTrue(self.check("void fragment() { vec4 c = vec4(1.0); vec3 v = vec3(c); }"))
        self.assertEqual([], self.check("void fragment() { vec4 c = vec4(1.0); vec3 v = c.rgb; ALBEDO = v; }"))

    def test_helper_functions_see_no_stage_builtins(self):
        self.assertTrue(self.check("float f() { return UV.x; } void fragment() { ALBEDO = vec3(f()); }"))
        self.assertEqual([], self.check("float f() { return TIME + PI; } void fragment() { ALBEDO = vec3(f()); }"))

    def test_builtin_constants_cannot_be_redefined(self):
        d = self.check("const float PI = 3.0; void fragment() { }")
        self.assertEqual("redefinition", d[0].code)

    def test_uniform_default_must_be_constant(self):
        self.assertEqual([], self.check("uniform vec3 c = vec3(1, 0.5, -1); void fragment() { ALBEDO = c; }"))
        self.assertTrue(self.check("uniform float k = 1.0 + 2.0; void fragment() { }"))

    def test_return_in_main_function(self):
        self.assertTrue(self.check("void fragment() { return; }"))

    def test_error_line_is_the_next_token_for_a_missing_semicolon(self):
        d = self.check("void fragment() {\n\tfloat a = 1.0\n\n\tfloat b = 2.0;\n}\n")
        self.assertEqual(1, len(d))
        self.assertEqual(2 + 1 + 2, d[0].line)  # header line + 'void' line + blank -> the 'float b' line

    def test_function_must_be_defined_before_use(self):
        d = self.check("void fragment() { ALBEDO = vec3(f()); }\nfloat f() { return 1.0; }\n")
        self.assertEqual("function-args", d[0].code)

    def test_sampler_arguments_must_agree(self):
        base = "uniform sampler2D a : filter_nearest;\nuniform sampler2D b : filter_linear;\nvec4 get(sampler2D s) { return texture(s, vec2(0.5)); }\n"
        self.assertEqual([], self.check(base + "void fragment() { ALBEDO = get(a).rgb + get(a).rgb; }"))
        d = self.check(base + "void fragment() { ALBEDO = get(a).rgb + get(b).rgb; }")
        self.assertEqual("function-args", d[0].code)
        self.assertIn("differ in either filter", d[0].msg)

    def test_only_first_error_like_the_engine(self):
        d = self.check("void fragment() { float a = 1; float b = 2; }")
        self.assertEqual(1, len(d))


class TestScripts(unittest.TestCase):
    def make_project(self, shaders, scripts):
        d = tempfile.mkdtemp()
        write(os.path.join(d, "project.godot"),
              "config_version=5\n[shader_globals]\nwind={\n\"type\": \"vec4\",\n\"value\": Vector4(0, 0, 0, 0)\n}\n")
        for name, text in {**shaders, **scripts}.items():
            p = os.path.join(d, name)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            write(p, text)
        self.addCleanup(lambda: __import__("shutil").rmtree(d, ignore_errors=True))
        return d

    SH = {"shaders/a.gdshader": "shader_type spatial;\nuniform float glow = 1.0;\nuniform vec3 tint : source_color;\ninstance uniform float amount;\nvoid fragment() { ALBEDO = tint * glow; }\n",
          "shaders/b.gdshader": "shader_type spatial;\nuniform float other = 1.0;\nvoid fragment() { ALBEDO = vec3(other); }\n"}

    def test_unknown_parameter_is_an_error(self):
        d = self.make_project(self.SH, {"s.gd": "func f():\n\tvar m := ShaderMaterial.new()\n\tm.shader = load(\"res://shaders/a.gdshader\")\n\tm.set_shader_parameter(\"glwo\", 1.0)\n"})
        diags = sc.check_project(d)
        self.assertEqual(["unknown-uniform"], [x.code for x in diags])
        self.assertEqual(4, diags[0].line)

    def test_parameter_of_another_shader_is_a_warning(self):
        d = self.make_project(self.SH, {"s.gd": "func f():\n\tvar m := ShaderMaterial.new()\n\tm.shader = load(\"res://shaders/a.gdshader\")\n\tm.set_shader_parameter(\"other\", 1.0)\n"})
        diags = sc.check_project(d)
        self.assertEqual([("warning", "uniform-in-other-shader")], [(x.severity, x.code) for x in diags])

    def test_literal_type_mismatch(self):
        d = self.make_project(self.SH, {"s.gd": "func f(m: ShaderMaterial):\n\tm.shader = load(\"res://shaders/a.gdshader\")\n\tm.set_shader_parameter(\"glow\", Color(1, 0, 0))\n\tm.set_shader_parameter(\"tint\", Color.RED)\n\tm.set_shader_parameter(\"glow\", 2)\n"})
        diags = sc.check_project(d)
        self.assertEqual([("error", "uniform-type", 3)], [(x.severity, x.code, x.line) for x in diags])

    def test_instance_uniform_rules(self):
        d = self.make_project(self.SH, {"s.gd": "func f(n: Node3D, m: ShaderMaterial):\n\tm.shader = load(\"res://shaders/a.gdshader\")\n\tn.set_instance_shader_parameter(\"amount\", 1.0)\n\tn.set_instance_shader_parameter(\"glow\", 1.0)\n"})
        diags = sc.check_project(d)
        self.assertEqual([("error", "instance-uniform", 4)], [(x.severity, x.code, x.line) for x in diags])

    def test_unresolved_shader_variable_makes_the_set_wide(self):
        d = self.make_project(self.SH, {"s.gd": "const A = \"res://shaders/a.gdshader\"\nfunc f(path: String):\n\tvar m := ShaderMaterial.new()\n\tm.shader = load(path)\n\tm.set_shader_parameter(\"glow\", 1.0)\n\tm.set_shader_parameter(\"other\", 1.0)\n"})
        # script names a.gdshader only; 'other' exists in b: ambiguous -> warning, not an error
        diags = sc.check_project(d)
        self.assertEqual(["warning"], [x.severity for x in diags])

    def test_uniforms_of_a_broken_shader_are_still_known(self):
        sh = dict(self.SH)
        sh["shaders/c.gdshader"] = "shader_type spatial;\nuniform float early;\nvoid fragment() { float x = 1; }\nuniform float late_one;\n"
        d = self.make_project(sh, {"s.gd": "func f(m: ShaderMaterial):\n\tm.shader = load(\"res://shaders/c.gdshader\")\n\tm.set_shader_parameter(\"early\", 1.0)\n\tm.set_shader_parameter(\"late_one\", 1.0)\n"})
        diags = [x for x in sc.check_project(d) if x.path.endswith(".gd")]
        self.assertEqual([], [str(x) for x in diags])

    def test_property_style_names(self):
        d = self.make_project(self.SH, {"s.gd": "func f(m: ShaderMaterial):\n\tm.set(\"shader_parameter/glow\", 1.0)\n\tm.set(\"shader_parameter/nope\", 1.0)\n"})
        diags = sc.check_project(d)
        self.assertEqual([("error", "unknown-uniform", 3)], [(x.severity, x.code, x.line) for x in diags])

    def test_global_parameters(self):
        d = self.make_project(self.SH, {"s.gd": "func f():\n\tRenderingServer.global_shader_parameter_set(\"wind\", Vector4())\n\tRenderingServer.global_shader_parameter_set(\"windd\", Vector4())\n"})
        diags = sc.check_project(d)
        self.assertEqual([("error", "global-uniform", 3)], [(x.severity, x.code, x.line) for x in diags])


if __name__ == "__main__":
    unittest.main(verbosity=1)
