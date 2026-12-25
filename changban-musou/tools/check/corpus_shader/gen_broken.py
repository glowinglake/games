"""Regenerates the files of this corpus (python3 -I tools/check/corpus_shader/gen_broken.py). Edit the sources here, then run it."""
import os, sys
ROOT = os.path.dirname(os.path.abspath(__file__))
B = {}
def broken(name, src, strip_final_newline=False):
    B[name] = (src, strip_final_newline)

H = "shader_type spatial;\n"

broken("undefined_identifier", H + """void fragment() {
	ALBEDO = vec3(missing_value); // EXPECT: error undefined-identifier
}
""")
broken("albedo_in_vertex", H + """void vertex() {
	ALBEDO = vec3(1.0); // EXPECT: error wrong-stage
}
""")
broken("builtin_in_helper", H + """float helper() {
	return UV.x; // EXPECT: error wrong-stage
}
void fragment() {
	ALBEDO = vec3(helper());
}
""")
broken("float_init_from_int", H + """void fragment() {
	float x = 1; // EXPECT: error type-mismatch
	ALBEDO = vec3(x);
}
""")
broken("vec3_from_vec4", H + """void fragment() {
	vec3 a = vec4(1.0); // EXPECT: error type-mismatch
	ALBEDO = a;
}
""")
broken("float_times_int", H + """void fragment() {
	float x = 2.0;
	float y = x * 2; // EXPECT: error operator-types
	ALBEDO = vec3(y);
}
""")
broken("mix_too_few_args", H + """void fragment() {
	vec3 r = mix(vec3(0.0), vec3(1.0)); // EXPECT: error function-args
	ALBEDO = r;
}
""")
broken("dot_mismatch", H + """void fragment() {
	float d = dot(vec3(1.0), vec2(1.0)); // EXPECT: error function-args
	ALBEDO = vec3(d);
}
""")
broken("missing_semicolon", H + """void fragment() {
	float x = 1.0
	float y = 2.0; // EXPECT: error syntax
	ALBEDO = vec3(x + y);
}
""")
broken("unknown_render_mode", H + """render_mode flurb; // EXPECT: error render-mode
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("render_mode_conflict", H + """render_mode blend_add, blend_mix; // EXPECT: error render-mode
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("duplicate_render_mode", H + """render_mode unshaded, cull_disabled, unshaded; // EXPECT: error render-mode
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("undeclared_varying", H + """void vertex() {
	COLOR = vec4(1.0);
}
void fragment() {
	ALBEDO = vec3(v_color); // EXPECT: error undefined-identifier
}
""")
broken("dfdx_in_vertex", H + """void vertex() {
	float d = dFdx(VERTEX.x); // EXPECT: error stage-restricted
	VERTEX.y += d;
}
""")
broken("range_hint_on_vec3", H + """uniform vec3 c : hint_range(0, 1); // EXPECT: error hint
void fragment() {
	ALBEDO = c;
}
""")
broken("source_color_on_float", H + """uniform float k : source_color; // EXPECT: error hint
void fragment() {
	ALBEDO = vec3(k);
}
""")
broken("assign_to_uniform", H + """uniform float k = 1.0;
void fragment() {
	k = 2.0; // EXPECT: error assign-uniform
	ALBEDO = vec3(k);
}
""")
broken("missing_return", H + """float f(float a) {
	a += 1.0;
} // EXPECT: error return
void fragment() {
	ALBEDO = vec3(f(1.0));
}
""")
broken("discard_in_vertex", H + """void vertex() {
	discard; // EXPECT: error discard
}
""")
broken("vec3_w_member", H + """void fragment() {
	vec3 v = vec3(1.0);
	float w = v.w; // EXPECT: error member
	ALBEDO = vec3(w);
}
""")
broken("texture_non_sampler", H + """void fragment() {
	vec4 c = texture(vec2(1.0), UV); // EXPECT: error function-args
	ALBEDO = c.rgb;
}
""")
broken("redeclared_local", H + """void fragment() {
	float a = 1.0;
	float a = 2.0; // EXPECT: error redefinition
	ALBEDO = vec3(a);
}
""")
broken("uniform_function_clash", H + """uniform float foo;
float foo() { // EXPECT: error redefinition
	return 1.0;
}
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("varying_reassigned_in_fragment", H + """varying float v;
void vertex() {
	v = 1.0;
}
void fragment() {
	v = 2.0; // EXPECT: error varying
	ALBEDO = vec3(v);
}
""")
broken("int_varying_not_flat", H + """varying int idx; // EXPECT: error varying
void vertex() {
	idx = 3;
}
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("break_outside_loop", H + """void fragment() {
	break; // EXPECT: error loop-control
}
""")
broken("return_in_fragment", H + """void fragment() {
	return; // EXPECT: error return
}
""")
broken("return_wrong_type", H + """float f() {
	return vec2(1.0); // EXPECT: error return
}
void fragment() {
	ALBEDO = vec3(f());
}
""")
broken("void_returns_value", H + """void f() {
	return 1.0; // EXPECT: error return
}
void fragment() {
	f();
}
""")
broken("too_few_args_user_function", H + """float add(float a, float b) {
	return a + b;
}
void fragment() {
	float r = add(1.0); // EXPECT: error function-args
	ALBEDO = vec3(r);
}
""")
broken("wrong_arg_type_user_function", H + """float f(float a, vec3 b) {
	return a + b.x;
}
void fragment() {
	float r = f(1.0, vec2(1.0)); // EXPECT: error function-args
	ALBEDO = vec3(r);
}
""")
broken("recursion", H + """float f(float x) {
	return f(x); // EXPECT: error recursion
}
void fragment() {
	ALBEDO = vec3(f(1.0));
}
""")
broken("main_function_with_args", H + """void fragment(float x) { // EXPECT: error main-function
	ALBEDO = vec3(1.0);
}
""")
broken("main_function_returns_float", H + """float fragment() { // EXPECT: error main-function
	return 1.0;
}
""")
broken("const_without_initializer", H + """void fragment() {
	const float k; // EXPECT: error const-expr
	ALBEDO = vec3(k);
}
""")
broken("assign_to_local_const", H + """void fragment() {
	const float c = 1.0;
	c = 2.0; // EXPECT: error assign-readonly
	ALBEDO = vec3(c);
}
""")
broken("assign_to_read_only_builtin", H + """void fragment() {
	UV = vec2(0.0); // EXPECT: error assign-readonly
	ALBEDO = vec3(1.0);
}
""")
broken("mixed_swizzle_sets", H + """void fragment() {
	vec2 p = UV.xr; // EXPECT: error member
	ALBEDO = vec3(p, 0.0);
}
""")
broken("missing_shader_type", """void fragment() { // EXPECT: error shader-type
	ALBEDO = vec3(1.0);
}
""")
broken("invalid_shader_type", """shader_type foo; // EXPECT: error shader-type
void fragment() {
}
""")
broken("include_missing", H + """#include "res://nope_does_not_exist.gdshaderinc" // EXPECT: error preprocessor
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("unmatched_ifdef", H + """#ifdef SOMETHING
void fragment() {
	ALBEDO = vec3(1.0);
} // EXPECT: error preprocessor""", True)
broken("error_directive", H + """#error custom failure text // EXPECT: error preprocessor
void fragment() {
}
""")
broken("global_uniform_missing", H + """global uniform float nope_not_defined; // EXPECT: error global-uniform
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("global_uniform_wrong_type", H + """global uniform vec3 wind_field; // EXPECT: error global-uniform
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("constant_index_out_of_range", H + """void fragment() {
	float a[3];
	float b = a[3]; // EXPECT: error array
	ALBEDO = vec3(b);
}
""")
broken("array_size_mismatch", H + """void fragment() {
	float a[2] = float[2](1.0, 2.0, 3.0); // EXPECT: error array
	ALBEDO = vec3(a[0]);
}
""")
broken("struct_missing_member", H + """struct S {
	float a;
};
void fragment() {
	S s = S(1.0);
	float b = s.nope; // EXPECT: error member
	ALBEDO = vec3(b);
}
""")
broken("lowp_bool", H + """void fragment() {
	lowp bool b = true; // EXPECT: error precision
	ALBEDO = vec3(1.0);
}
""")
broken("constant_division_by_zero", H + """void fragment() {
	const int a = 1 / 0; // EXPECT: error division-by-zero
	ALBEDO = vec3(float(a));
}
""")
broken("modf_constant_out_argument", H + """void fragment() {
	float f = modf(1.5, 2.0); // EXPECT: error function-args
	ALBEDO = vec3(f);
}
""")
broken("range_hint_on_sampler", H + """uniform sampler2D t : hint_range(0.0, 1.0); // EXPECT: error hint
void fragment() {
	ALBEDO = texture(t, UV).rgb;
}
""")
broken("two_filter_modes", H + """uniform sampler2D t : filter_nearest, filter_linear; // EXPECT: error hint
void fragment() {
	ALBEDO = texture(t, UV).rgb;
}
""")
broken("normal_hint_on_vec3", H + """uniform vec3 n : hint_normal; // EXPECT: error hint
void fragment() {
	ALBEDO = n;
}
""")
broken("bad_number_literal", H + """void fragment() {
	float x = 1abc; // EXPECT: error syntax
	ALBEDO = vec3(x);
}
""")
broken("and_float_bool", H + """void fragment() {
	bool b = 1.0 && true; // EXPECT: error operator-types
	ALBEDO = vec3(1.0);
}
""")
broken("if_float_condition", H + """void fragment() {
	if (1.0) { // EXPECT: error condition
		ALBEDO = vec3(1.0);
	}
}
""")
broken("albedo_in_canvas_item", "shader_type canvas_item;\n" + """void fragment() {
	ALBEDO = vec3(1.0); // EXPECT: error undefined-identifier
}
""")
broken("varying_in_particles", "shader_type particles;\n" + """varying float v; // EXPECT: error varying
void process() {
}
""")
broken("discard_in_particles", "shader_type particles;\n" + """void process() {
	discard; // EXPECT: error discard
}
""")
broken("dfdx_in_particles", "shader_type particles;\n" + """void process() {
	float d = dFdx(1.0); // EXPECT: error stage-restricted
}
""")
broken("uniform_default_not_constant", H + """uniform float k = 1.0 + 2.0; // EXPECT: error const-expr
void fragment() {
	ALBEDO = vec3(k);
}
""")
broken("instance_sampler", H + """instance uniform sampler2D t; // EXPECT: error hint
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("duplicate_case_label", H + """void fragment() {
	int i = 1;
	switch (i) {
		case 1:
			ALBEDO = vec3(1.0);
			break;
		case 1: // EXPECT: error syntax
			ALBEDO = vec3(0.0);
			break;
	}
}
""")
broken("mat3_times_vec2", H + """void fragment() {
	vec3 r = mat3(1.0) * vec2(1.0); // EXPECT: error operator-types
	ALBEDO = r;
}
""")
broken("for_condition_not_bool", H + """void fragment() {
	float s = 0.0;
	for (int i = 0; i; i++) { // EXPECT: error condition
		s += 1.0;
	}
	ALBEDO = vec3(s);
}
""")
broken("not_on_float", H + """void fragment() {
	bool b = !1.0; // EXPECT: error operator-types
	ALBEDO = vec3(1.0);
}
""")
broken("ternary_type_mismatch", H + """void fragment() {
	vec3 r = true ? vec3(1.0) : vec4(1.0); // EXPECT: error operator-types
	ALBEDO = r;
}
""")
broken("missing_closing_brace", H + """void fragment() {
	ALBEDO = vec3(1.0); // EXPECT: error syntax""", True)
broken("unknown_type_name", H + """void fragment() {
	foo x = 1.0; // EXPECT: error undefined-identifier
	ALBEDO = vec3(1.0);
}
""")
broken("vec3_from_two_vec2", H + """void fragment() {
	vec3 v = vec3(vec2(1.0), vec2(2.0)); // EXPECT: error function-args
	ALBEDO = v;
}
""")
broken("swizzle_assign_duplicates", H + """void fragment() {
	vec2 v = vec2(0.0);
	v.xx = vec2(1.0); // EXPECT: error assign-readonly
	ALBEDO = vec3(v, 0.0);
}
""")
broken("duplicate_uniform", H + """uniform float u;
uniform vec3 u; // EXPECT: error redefinition
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("shader_type_twice", H + """shader_type spatial; // EXPECT: error shader-type
void fragment() {
}
""")
broken("hint_enum_on_float", H + """uniform float e : hint_enum("a", "b"); // EXPECT: error hint
void fragment() {
	ALBEDO = vec3(e);
}
""")
broken("constant_passed_to_inout", H + """void bump(inout float x) {
	x += 1.0;
}
void fragment() {
	bump(1.0); // EXPECT: error function-args
	ALBEDO = vec3(1.0);
}
""")
broken("sampler_local_variable", H + """void fragment() {
	sampler2D s; // EXPECT: error syntax
	ALBEDO = vec3(1.0);
}
""")
broken("matrix_index_out_of_range", H + """void fragment() {
	mat2 m = mat2(1.0);
	float f = m[2].x; // EXPECT: error array
	ALBEDO = vec3(f);
}
""")
broken("negative_int_to_uint", H + """void fragment() {
	uint u = -1; // EXPECT: error type-mismatch
	ALBEDO = vec3(1.0);
}
""")
broken("shift_float", H + """void fragment() {
	float s = 1.0 << 2; // EXPECT: error operator-types
	ALBEDO = vec3(s);
}
""")
broken("if_without_parenthesis", H + """void fragment() {
	if 1.0 > 0.0 { // EXPECT: error syntax
		ALBEDO = vec3(1.0);
	}
}
""")
broken("position_in_fragment", H + """void fragment() {
	POSITION = vec4(1.0); // EXPECT: error wrong-stage
}
""")
broken("light_builtin_in_fragment", H + """void fragment() {
	ALBEDO = LIGHT; // EXPECT: error wrong-stage
}
""")
broken("modulo_on_float", H + """void fragment() {
	float m = 5.0 % 2.0; // EXPECT: error operator-types
	ALBEDO = vec3(m);
}
""")


broken("function_used_before_definition", H + """void fragment() {
	ALBEDO = vec3(later()); // EXPECT: error function-args
}
float later() {
	return 1.0;
}
""")
broken("sampler_filter_mismatch", H + """uniform sampler2D a : filter_nearest;
uniform sampler2D b : filter_linear;
vec4 get(sampler2D s) {
	return texture(s, vec2(0.5));
}
void fragment() {
	ALBEDO = get(a).rgb + get(b).rgb; // EXPECT: error function-args
}
""")
broken("sampler_in_struct", H + """struct S {
	sampler2D t; // EXPECT: error struct
};
void fragment() {
}
""")
broken("function_returns_sampler", H + """uniform sampler2D t;
sampler2D pick() { // EXPECT: error syntax
	return t;
}
void fragment() {
}
""")
broken("variable_shadows_called_function", H + """void fragment() {
	float length = 1.0;
	float l = length(vec3(1.0)); // EXPECT: error syntax
	ALBEDO = vec3(l);
}
""")
broken("uniform_array_default", H + """uniform float a[2] = float[2](1.0, 2.0); // EXPECT: error array
void fragment() {
	ALBEDO = vec3(a[0]);
}
""")
broken("uniform_array_range_hint", H + """uniform float a[2] : hint_range(0.0, 1.0); // EXPECT: error hint
void fragment() {
	ALBEDO = vec3(a[0]);
}
""")
broken("instance_uniform_in_sky", "shader_type sky;\n" + """instance uniform float x; // EXPECT: error hint
void sky() {
	COLOR = vec3(1.0);
}
""")
broken("builtin_with_five_args", H + """void fragment() {
	float c = clamp(1.0, 2.0, 3.0, 4.0, 5.0); // EXPECT: error function-args
	ALBEDO = vec3(c);
}
""")
broken("invalid_stencil_mode", H + """stencil_mode flurb; // EXPECT: error render-mode
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("float_array_index", H + """void fragment() {
	float a[2];
	float b = a[1.0]; // EXPECT: error array
	ALBEDO = vec3(b);
}
""")
broken("index_a_float", H + """void fragment() {
	float f = 1.0;
	float g = f[0]; // EXPECT: error array
	ALBEDO = vec3(g);
}
""")
broken("continue_in_switch", H + """void fragment() {
	int i = 0;
	switch (i) {
		case 0:
			continue; // EXPECT: error loop-control
	}
}
""")
broken("empty_struct", H + """struct S {
}; // EXPECT: error struct
void fragment() {
}
""")
broken("nested_struct", H + """struct A {
	struct B { // EXPECT: error struct
		float x;
	};
};
void fragment() {
}
""")
broken("flat_bool_varying", H + """varying flat bool b; // EXPECT: error varying
void fragment() {
}
""")
broken("sampler_varying", H + """varying sampler2D s; // EXPECT: error varying
void fragment() {
}
""")
broken("global_non_const_variable", H + """float g = 1.0; // EXPECT: error const-expr
void fragment() {
	ALBEDO = vec3(g);
}
""")
broken("return_without_value", H + """float f() {
	return; // EXPECT: error return
}
void fragment() {
	ALBEDO = vec3(f());
}
""")
broken("void_parameter", H + """void f(void x) { // EXPECT: error function-args
}
void fragment() {
}
""")
broken("const_out_parameter", H + """void f(const out float x) { // EXPECT: error function-args
}
void fragment() {
}
""")
broken("assign_vec2_to_float_member", H + """void fragment() {
	vec3 v = vec3(0.0);
	v.x = vec2(1.0); // EXPECT: error operator-types
	ALBEDO = v;
}
""")
broken("increment_bool", H + """void fragment() {
	bool b = true;
	b++; // EXPECT: error operator-types
	ALBEDO = vec3(1.0);
}
""")
broken("light_function_builtin_in_vertex", H + """void vertex() {
	float a = ATTENUATION; // EXPECT: error wrong-stage
}
""")
broken("uv_missing_in_particles", "shader_type particles;\n" + """void process() {
	vec2 p = UV; // EXPECT: error undefined-identifier
}
""")


broken("godot3_hint_color", H + """uniform vec4 col : hint_color; // EXPECT: error hint
void fragment() {
	ALBEDO = col.rgb;
}
""")
broken("write_color_in_spatial_fragment", H + """void fragment() {
	COLOR.rgb *= 0.5; // EXPECT: error assign-readonly
	ALBEDO = vec3(1.0);
}
""")
broken("hlsl_saturate", H + """void fragment() {
	float x = 0.5;
	float y = saturate(x); // EXPECT: error function-args
	ALBEDO = vec3(y);
}
""")
broken("const_from_uniform", H + """uniform float k = 1.0;
void fragment() {
	const float c = k; // EXPECT: error const-expr
	ALBEDO = vec3(c);
}
""")
broken("int_from_time", H + """void fragment() {
	int i = TIME; // EXPECT: error type-mismatch
	ALBEDO = vec3(float(i));
}
""")
broken("atan2_does_not_exist", H + """void fragment() {
	float a = atan2(1.0, 2.0); // EXPECT: error function-args
	ALBEDO = vec3(a);
}
""")


broken("unterminated_block_comment", H + """/* EXPECT: error preprocessor
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
broken("stray_comment_end", H + """void fragment() {
	ALBEDO = vec3(1.0); */ // EXPECT: error preprocessor
}
""")

for name, (src, strip) in B.items():
    if strip:
        src = src.rstrip("\n")
    with open(os.path.join(ROOT, "broken", name + ".gdshader"), "w") as f:
        f.write(src)
print(len(B), "broken files")
