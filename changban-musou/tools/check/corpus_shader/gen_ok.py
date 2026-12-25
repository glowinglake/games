"""Regenerates the files of this corpus (python3 -I tools/check/corpus_shader/gen_ok.py). Edit the sources here, then run it."""
import os
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ok")
OK = {}
def ok(name, src):
    OK[name] = src
H = "shader_type spatial;\n"

ok("spatial_material_hints", H + """render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
group_uniforms surface;
uniform vec4 albedo : source_color = vec4(1.0);
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform float roughness_v : hint_range(0.0, 1.0, 0.01) = 0.5;
uniform int mode : hint_enum("A", "B", "C") = 1;
group_uniforms;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap;
void fragment() {
	vec4 t = texture(albedo_tex, UV) * albedo;
	ALBEDO = t.rgb;
	ALPHA = t.a;
	ROUGHNESS = roughness_v + float(mode) * 0.0;
	NORMAL_MAP = texture(normal_tex, UV).rgb;
}
""")
ok("constant_conversions", H + """uniform float scale = 1;
uniform vec3 axis = vec3(1, 0, 0);
float twice(float x) {
	return x * 2.0;
}
void fragment() {
	float a = max(1, 2.0);
	vec2 v = vec2(1, 2);
	float p = pow(2.0, 3);
	vec3 m = mix(vec3(0.0), vec3(1.0), 1);
	float t = twice(2);
	ALBEDO = vec3(a, p, m.x) * scale + axis * float(v.x) + vec3(t);
}
""")
ok("matrix_math", H + """void vertex() {
	mat3 m = MODEL_NORMAL_MATRIX;
	vec3 n = m * NORMAL;
	vec3 n2 = NORMAL * m;
	mat4 mv = MODELVIEW_MATRIX;
	vec4 p = mv * vec4(VERTEX, 1.0);
	mat2 r = mat2(vec2(1.0, 0.0), vec2(0.0, 1.0));
	vec2 q = r * vec2(1.0);
	mv[3].xyz += n * 0.0 + n2 * 0.0;
	VERTEX += p.xyz * 0.0 + vec3(q, 0.0);
}
""")
ok("integers_and_bools", H + """void fragment() {
	uint u = 5u;
	int i = int(u);
	float f = float(i);
	bool b = f > 2.0 && i < 7 || !(u == 5u);
	ivec2 iv = ivec2(1, 2) * 2;
	i += iv.x;
	i = i << 2;
	i = i % 3;
	u = u | 1u;
	vec3 c = b ? vec3(1.0) : vec3(0.0);
	ALBEDO = c * f;
}
""")
ok("arrays", H + """const float KS[3] = float[3](1.0, 2.0, 3.0);
const vec3 DIRS[2] = { vec3(1.0, 0.0, 0.0), vec3(0.0, 1.0, 0.0) };
uniform vec4 cols[4] : source_color;
void fragment() {
	float a[3] = float[3](1.0, 2.0, 3.0);
	float b[] = { 4.0, 5.0 };
	a[1] += b[0];
	float s = 0.0;
	for (int i = 0; i < a.length(); i++) {
		s += a[i] * KS[i];
	}
	vec4 c = cols[2];
	ALBEDO = vec3(s) + DIRS[1] + c.rgb;
}
""")
ok("structs", H + """struct Light {
	vec3 dir;
	float power;
};
struct Pair {
	Light a;
	Light b;
};
Light make(vec3 d) {
	return Light(d, 2.0);
}
void fragment() {
	Light l = make(vec3(0.0, 1.0, 0.0));
	Pair p = Pair(l, Light(vec3(1.0), 1.0));
	ALBEDO = l.dir * p.b.power + p.a.dir;
}
""")
ok("switch_case", H + """const int K = 2;
void fragment() {
	int i = int(UV.x * 3.0);
	float v = 0.0;
	switch (i) {
		case 0:
			v = 1.0;
			break;
		case K:
			v = 2.0;
			break;
		default:
			v = 3.0;
			break;
	}
	ALBEDO = vec3(v);
}
""")
ok("loops", H + """void fragment() {
	float s = 0.0;
	for (int i = 0; i < 4; i++) {
		if (i == 2) {
			continue;
		}
		s += float(i);
	}
	int n = 0;
	while (n < 3) {
		n++;
		if (n > 10) break;
	}
	do {
		s += 1.0;
		n--;
	} while (n > 0);
	for (int a = 0, b = 10; a < b; a += 3, b--) {
		s += 1.0;
	}
	ALBEDO = vec3(s);
}
""")
ok("overloads_and_out_params", H + """float f(float a) {
	return a * 2.0;
}
float f(vec2 a) {
	return a.x + a.y;
}
void split(vec3 v, out float x, inout float y, const float z) {
	x = v.x;
	y += v.y + z;
}
vec3 tint(in vec3 c, float k) {
	return c * k;
}
void fragment() {
	float x;
	float y = 1.0;
	split(vec3(1.0, 2.0, 3.0), x, y, 0.5);
	ALBEDO = tint(vec3(f(1.0), f(vec2(1.0, 2.0)), x + y), 0.5);
}
""")
ok("preprocessor_macros", H + """#define SQUARE(x) ((x) * (x))
#define STEPS 4
#define USE_TINT
#ifdef USE_TINT
uniform vec3 tint : source_color = vec3(1.0);
#else
uniform vec3 tint2;
#endif
#if STEPS > 2 && defined(USE_TINT)
const float EXTRA = 1.0;
#elif STEPS > 1
const float EXTRA = 2.0;
#else
const float EXTRA = 3.0;
#endif
#ifndef MISSING
#define LOCAL_SCALE 0.5
#endif
void fragment() {
	float s = 0.0;
	for (int i = 0; i < STEPS; i++) {
		s += SQUARE(float(i));
	}
	ALBEDO = tint * (s + EXTRA) * LOCAL_SCALE;
}
#undef USE_TINT
""")
ok("include_relative", H + """#include "inc/helper.gdshaderinc"
#include "res://ok/inc/helper.gdshaderinc"
#include "inc/helper2.gdshaderinc"
void fragment() {
	ALBEDO = vec3(luma(vec3(1.0)) * HELPER_K * double_luma(vec3(0.5)));
}
""")
ok("global_uniforms", H + """global uniform vec4 wind_field;
global uniform float fog_amount;
void vertex() {
	VERTEX.xz += wind_field.xz * 0.01 * fog_amount;
}
void fragment() {
	ALBEDO = vec3(fog_amount);
}
""")
ok("canvas_item_full", "shader_type canvas_item;\n" + """render_mode blend_add, unshaded;
uniform vec4 tint : source_color = vec4(1.0);
uniform float speed = 1.0;
varying vec2 local_pos;
void vertex() {
	local_pos = VERTEX;
	VERTEX += vec2(sin(TIME * speed), 0.0);
}
void fragment() {
	vec4 c = texture(TEXTURE, UV) * tint * COLOR;
	COLOR = vec4(c.rgb, c.a * smoothstep(0.0, 1.0, UV.x) + local_pos.x * 0.0);
}
void light() {
	LIGHT = vec4(LIGHT_COLOR.rgb * COLOR.rgb, LIGHT_COLOR.a);
}
""")
ok("particles_basic", "shader_type particles;\n" + """uniform float spread = 1.0;
void start() {
	VELOCITY = vec3(0.0, 1.0, 0.0) * spread;
	COLOR = vec4(1.0);
	TRANSFORM[3].xyz = vec3(0.0);
}
void process() {
	VELOCITY.y -= 9.8 * DELTA;
	if (LIFETIME > 2.0) {
		ACTIVE = false;
	}
}
""")
ok("sky_basic", "shader_type sky;\n" + """uniform vec3 top : source_color = vec3(0.1, 0.2, 0.5);
void sky() {
	float h = clamp(EYEDIR.y, 0.0, 1.0);
	COLOR = mix(vec3(1.0), top, h);
}
""")
ok("fog_basic", "shader_type fog;\n" + """uniform float dens = 0.5;
void fog() {
	DENSITY = dens * clamp(1.0 - WORLD_POSITION.y * 0.1, 0.0, 1.0);
	ALBEDO = vec3(0.8, 0.9, 1.0);
}
""")
ok("instance_uniforms", H + """instance uniform vec4 tint : source_color;
instance uniform float amount : hint_range(0, 1) = 0.0;
void fragment() {
	ALBEDO = tint.rgb * amount;
}
""")
ok("swizzles", H + """void fragment() {
	vec4 c = vec4(1.0, 0.5, 0.25, 1.0);
	c.rgb *= 0.5;
	c.xy = c.yx;
	c.a = c.w * 0.5;
	vec3 s = c.zyx + c.stp;
	vec2 uv = UV.st;
	vec4 d = c.rrgg;
	ALBEDO = s + uv.xyx + d.xyz;
}
""")
ok("texture_functions", H + """uniform sampler2D tex : source_color, repeat_disable, filter_nearest;
uniform sampler2D depth_tex : hint_depth_texture;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform samplerCube env : source_color;
uniform sampler3D vol;
void fragment() {
	vec4 a = texture(tex, UV);
	vec4 b = textureLod(tex, UV, 2.0);
	ivec2 sz = textureSize(tex, 0);
	vec4 c = texelFetch(tex, ivec2(UV * vec2(sz)), 0);
	float d = texture(depth_tex, SCREEN_UV).r;
	vec3 s = texture(screen_tex, SCREEN_UV).rgb;
	vec3 e = texture(env, NORMAL).rgb;
	float v = texture(vol, vec3(UV, 0.5)).r;
	float w = fwidth(UV.x) + dFdx(UV.y) + dFdy(UV.y);
	ALBEDO = a.rgb + b.rgb + c.rgb + vec3(d) + s + e + vec3(v + w);
}
""")
ok("discard_in_fragment", H + """void fragment() {
	if (UV.x > 0.5) {
		discard;
	}
	ALBEDO = vec3(1.0);
}
""")
ok("light_function", H + """void light() {
	DIFFUSE_LIGHT += ATTENUATION * LIGHT_COLOR * clamp(dot(NORMAL, LIGHT), 0.0, 1.0);
}
""")
ok("global_constant_expressions", H + """const float K = 2.0 * 3.0;
const vec3 AXIS = vec3(1.0, 0.0, 0.0);
const int N = 3;
const float ARR[3] = float[3](1.0, 2.0, 3.0);
void fragment() {
	ALBEDO = AXIS * K + vec3(ARR[N - 1]);
}
""")
ok("render_modes_many", H + """render_mode blend_add, depth_draw_never, depth_test_disabled, cull_disabled, unshaded, shadows_disabled, ambient_light_disabled, fog_disabled, vertex_lighting, world_vertex_coords;
void fragment() {
	ALBEDO = vec3(1.0);
}
""")
ok("vertex_builtins", H + """render_mode skip_vertex_transform;
varying vec3 world_n;
void vertex() {
	VERTEX = (MODELVIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	NORMAL = normalize(MODELVIEW_NORMAL_MATRIX * NORMAL);
	world_n = MODEL_NORMAL_MATRIX * NORMAL;
	UV = UV * 2.0;
	COLOR = vec4(1.0);
	POINT_SIZE = 4.0;
}
void fragment() {
	ALBEDO = world_n * 0.5 + 0.5;
}
""")
ok("precision_qualifiers", H + """uniform lowp float k = 1.0;
void fragment() {
	highp vec3 x = vec3(1.0);
	mediump float y = 0.5;
	lowp float z = k;
	ALBEDO = x * y * z;
}
""")
ok("nested_ternary", H + """void fragment() {
	float v = UV.x > 0.5 ? (UV.y > 0.5 ? 1.0 : 2.0) : 3.0;
	ALBEDO = vec3(v);
}
""")
ok("sampler_parameter", H + """uniform sampler2D tex;
vec4 sample_it(sampler2D s, vec2 uv) {
	return texture(s, uv);
}
void fragment() {
	ALBEDO = sample_it(tex, UV).rgb;
}
""")
ok("compound_assignments", H + """void fragment() {
	vec3 v = vec3(1.0);
	v *= 2.0;
	v += vec3(1.0);
	v /= 2.0;
	v -= 0.5;
	int i = 0;
	i++;
	++i;
	i--;
	float f = float(i);
	f *= 2.0;
	ALBEDO = v * f;
}
""")
ok("comments_and_spacing", """/* header
   comment */
shader_type /* inline */ spatial; // trailing
void fragment() {
	/* multi
	line */
	ALBEDO = vec3(1.0 /* inline */ ); // x
}
""")
ok("number_literals", H + """void fragment() {
	uint a = 0xFFu;
	int b = 0x10;
	float c = 1e3;
	float d = .5;
	float e = 1.0f;
	float f = 1.5e-2;
	uint g = 100u;
	ALBEDO = vec3(float(a) * 0.001, float(b) * 0.01, c * 0.001) + vec3(d, e, f) + vec3(float(g) * 0.001);
}
""")
ok("varying_stages", H + """varying flat int idx;
varying smooth vec3 sv;
varying vec4 fv;
void vertex() {
	idx = VERTEX_ID;
	sv = VERTEX;
}
void fragment() {
	fv = vec4(float(idx) * 0.01, sv.xy, 1.0);
	ALBEDO = sv;
}
void light() {
	DIFFUSE_LIGHT += fv.rgb * 0.0;
}
""")
ok("uniform_types", H + """uniform bool flag = true;
uniform ivec2 iv = ivec2(1, 2);
uniform uvec3 uv3;
uniform mat4 xform;
uniform vec2 v2 = vec2(0.5);
uniform bvec3 bv;
uniform sampler2DArray layers : source_color;
uniform isampler2D ids;
void fragment() {
	vec4 t = texture(layers, vec3(UV, 0.0));
	ALBEDO = t.rgb * float(flag) * float(iv.x) * (xform * vec4(1.0)).x + vec3(v2, 0.0) + vec3(float(uv3.x)) + vec3(float(texelFetch(ids, ivec2(0), 0).r));
}
""")
ok("user_function_const_conversion", H + """float k(float x) {
	return x;
}
void fragment() {
	float v = k(2);
	ALBEDO = vec3(v);
}
""")
ok("vertex_calls_helper", H + """float wobble(float t, vec3 p) {
	return sin(t + p.x) * cos(TIME);
}
void vertex() {
	VERTEX.y += wobble(1.0, VERTEX);
}
void fragment() {
	ALBEDO = vec3(1.0);
}
""")

INC = {
"helper.gdshaderinc": """float luma(vec3 c) {
	return dot(c, vec3(0.299, 0.587, 0.114));
}
const float HELPER_K = 2.0;
""",
"helper2.gdshaderinc": """#include "helper.gdshaderinc"
float double_luma(vec3 c) {
	return luma(c) * 2.0;
}
""",
}
for n, s in OK.items():
    with open(os.path.join(ROOT, n + ".gdshader"), "w") as f:
        f.write(s)
for n, s in INC.items():
    with open(os.path.join(ROOT, "inc", n), "w") as f:
        f.write(s)
print(len(OK), "ok files")

# ---- second batch (appended) ----
OK2 = {}
OK2["docs_first_spatial_shader"] = """shader_type spatial;
uniform float height_scale = 0.5;
uniform sampler2D noise;
varying vec2 tex_position;
void vertex() {
	vec2 pos = VERTEX.xz / 2.0 + 0.5;
	float height = texture(noise, pos).x;
	VERTEX.y += height * height_scale;
	tex_position = VERTEX.xz / 2.0 + 0.5;
}
void fragment() {
	float height = texture(noise, tex_position).x;
	ALBEDO.xyz = vec3(0.3, 0.1, 0.5) + height;
}
"""
OK2["docs_dissolve_canvas_item"] = """shader_type canvas_item;
uniform sampler2D dissolve_texture : source_color;
uniform float dissolve_value : hint_range(0, 1);
uniform float burn_size : hint_range(0, 2);
uniform vec4 burn_color : source_color;
void fragment() {
	vec4 main_texture = texture(TEXTURE, UV);
	vec4 noise_texture = texture(dissolve_texture, UV);
	main_texture.a *= floor(dissolve_value + min(1, noise_texture.x));
	float burn_size_step = burn_size * step(0.001, dissolve_value) * step(dissolve_value, 0.999);
	float threshold = smoothstep(noise_texture.x - burn_size_step, noise_texture.x, dissolve_value);
	vec4 border = burn_color * floor(dissolve_value + min(1, noise_texture.x));
	border *= 1.0 - threshold;
	COLOR = mix(main_texture, border, threshold);
}
"""
OK2["hash_noise_functions"] = """shader_type spatial;
float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}
float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash(i);
	float b = hash(i + vec2(1.0, 0.0));
	float c = hash(i + vec2(0.0, 1.0));
	float d = hash(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}
mat2 rot(float a) {
	float s = sin(a);
	float c = cos(a);
	return mat2(vec2(c, -s), vec2(s, c));
}
void fragment() {
	vec2 p = rot(TIME * 0.1) * UV * 8.0;
	ALBEDO = vec3(vnoise(p));
}
"""
OK2["normal_from_derivatives"] = """shader_type spatial;
void fragment() {
	vec3 n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	bool inside = all(lessThan(UV, vec2(1.0)));
	bvec2 b2 = greaterThan(UV, vec2(0.5));
	ALBEDO = n * 0.5 + 0.5;
	if (inside && any(b2)) {
		ALBEDO = pow(ALBEDO, vec3(2.2));
	}
}
"""
OK2["const_vec_array"] = """shader_type spatial;
const vec2 OFFS[4] = vec2[4](vec2(1.0, 0.0), vec2(-1.0, 0.0), vec2(0.0, 1.0), vec2(0.0, -1.0));
void fragment() {
	vec3 acc = vec3(0.0);
	float w[4];
	for (int i = 0; i < 4; i++) {
		w[i] = float(i) * 0.25;
		acc += vec3(OFFS[i], 0.0) * w[i];
	}
	w[2] += 1.0;
	ALBEDO = acc + vec3(w[2]);
}
"""
OK2["sampler_helper_same_settings"] = """shader_type spatial;
uniform sampler2D a : filter_nearest, repeat_enable;
uniform sampler2D b : filter_nearest, repeat_enable;
vec4 fetch(sampler2D s, vec2 uv) {
	return texture(s, uv);
}
vec4 twice(sampler2D s, vec2 uv) {
	return fetch(s, uv) + fetch(s, uv + 0.1);
}
void fragment() {
	ALBEDO = fetch(a, UV).rgb + twice(b, UV).rgb;
}
"""
OK2["spatial_vertex_full"] = """shader_type spatial;
render_mode cull_disabled, depth_draw_always;
uniform float amplitude = 0.2;
uniform vec3 wind_dir = vec3(1.0, 0.0, 0.0);
void vertex() {
	float sway = sin(TIME + VERTEX.y) * amplitude * clamp(VERTEX.y, 0.0, 1.0);
	vec3 world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	VERTEX += (inverse(MODEL_MATRIX) * vec4(wind_dir * sway, 0.0)).xyz;
	NORMAL = normalize(NORMAL + vec3(0.0, sway * 0.0, 0.0) + world_pos * 0.0);
	TANGENT = normalize(TANGENT);
	BINORMAL = cross(NORMAL, TANGENT);
	UV2 = UV;
}
void fragment() {
	ALBEDO = vec3(0.2, 0.6, 0.2);
	ROUGHNESS = 0.9;
	SPECULAR = 0.1;
	METALLIC = 0.0;
	RIM = 0.2;
	AO = 1.0;
	EMISSION = vec3(0.0);
	NORMAL = normalize(NORMAL);
	ALPHA_SCISSOR_THRESHOLD = 0.5;
}
"""
OK2["particles_with_emit"] = "shader_type particles;\n" + """uniform float life_boost = 1.0;
void start() {
	if (RESTART_POSITION) {
		TRANSFORM = EMISSION_TRANSFORM;
	}
	VELOCITY = vec3(0.0, 2.0, 0.0);
	CUSTOM = vec4(0.0);
}
void process() {
	CUSTOM.y += DELTA / LIFETIME * life_boost;
	COLOR = vec4(1.0 - CUSTOM.y);
	if (CUSTOM.y > 1.0) {
		ACTIVE = false;
	}
	if (COLLIDED) {
		VELOCITY = reflect(VELOCITY, COLLISION_NORMAL);
	}
}
"""
OK2["canvas_item_screen_and_sdf"] = "shader_type canvas_item;\n" + """uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform float strength : hint_range(0.0, 0.1) = 0.01;
void fragment() {
	vec2 offset = vec2(sin(TIME + UV.y * 10.0), 0.0) * strength;
	vec4 scr = textureLod(screen_tex, SCREEN_UV + offset, 0.0);
	COLOR = vec4(scr.rgb, 1.0) * COLOR;
}
"""
OK2["struct_array_param_and_return"] = """shader_type spatial;
struct Hit {
	float t;
	vec3 n;
};
Hit make_hit(float t) {
	Hit h;
	h.t = t;
	h.n = vec3(0.0, 1.0, 0.0);
	return h;
}
float sum_arr(float a[3]) {
	return a[0] + a[1] + a[2];
}
void fragment() {
	Hit h = make_hit(0.5);
	float arr[3] = float[3](h.t, 1.0, 2.0);
	ALBEDO = h.n * sum_arr(arr);
}
"""
OK2["bit_ops_and_shifts"] = """shader_type spatial;
void fragment() {
	uint x = 0xF0F0u;
	uint y = (x >> 4u) & 0xFFu;
	y ^= x;
	y = ~y;
	int a = 5;
	a <<= 2;
	a |= 1;
	a &= 0xFF;
	uvec2 uv2 = uvec2(1u, 2u) % uvec2(2u);
	ALBEDO = vec3(float(y & 1u), float(a), float(uv2.x));
}
"""
for n, s in OK2.items():
    shader_src = s if s.startswith("shader_type") else "shader_type spatial;\n" + s
    with open(os.path.join(ROOT, n + ".gdshader"), "w") as f:
        f.write(shader_src)
print(len(OK2), "more ok files")
