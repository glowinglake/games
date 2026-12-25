shader_type spatial;
// Leaf, needle, bamboo and willow cards of the flora kit. One luminance card (R=G=B) is coloured by mixing tint_dark and one of three light
// colours picked per tree from its position (a maple crown is red, orange or gold). Alpha scissor only, back light for a translucent look at low sun.
// Vertex colour: R = leaf weight (0 at the branch .. 1 at the free end), G = card random, B = crown shade (0 inside .. 1 outside), A = snow cap weight.
// Per tree variation comes from the origin of the instance, so a MultiMesh of 400 trees has 400 different trees.
render_mode cull_disabled, diffuse_burley;
#include "world_tree.gdshaderinc"

uniform sampler2D card : source_color, filter_linear_mipmap, repeat_disable;
uniform vec3 tint_dark : source_color = vec3(0.03, 0.09, 0.02);
uniform vec3 light_a : source_color = vec3(0.30, 0.42, 0.10);
uniform vec3 light_b : source_color = vec3(0.24, 0.38, 0.12);
uniform vec3 light_c : source_color = vec3(0.34, 0.44, 0.14);
uniform float jitter = 0.16;
uniform float transmit = 0.5;
uniform float shade_amount = 0.6;
uniform float alpha_cut = 0.5;
uniform float wind_amp = 1.0;
uniform float snow = 0.0;
uniform float up_bias = 0.2;

varying vec3 v_light;
varying float v_bright;
varying float v_shade;
varying float v_cap;
varying float v_rnd;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float inst = tree_hash(root.xz * 0.37 + 3.1);
	float inst2 = tree_hash(root.zx * 0.53 + 7.7);
	v_light = inst < 0.34 ? light_a : (inst < 0.67 ? light_b : light_c);
	v_bright = 1.0 + (inst2 - 0.5) * 2.0 * jitter;
	v_shade = COLOR.b;
	v_cap = COLOR.a;
	v_rnd = COLOR.g;
	float h = VERTEX.y * length(MODEL_MATRIX[1].xyz);
	vec3 dw = tree_wind(root, max(h, 0.0), COLOR.r, inst2 + COLOR.g * 0.3, wind_amp);
	VERTEX += inverse(mat3(MODEL_MATRIX)) * dw;
}

void fragment() {
	vec4 t = texture(card, UV);
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = alpha_cut;
	vec3 c = mix(tint_dark, v_light, clamp(t.r * 1.15, 0.0, 1.0));
	c *= mix(1.0 - shade_amount, 1.0, v_shade) * v_bright * mix(0.9, 1.1, v_rnd);
	float cap = v_cap * snow * (FRONT_FACING ? 1.0 : 0.15);
	c = mix(c, vec3(0.88, 0.91, 0.97) * (0.78 + 0.22 * t.r), cap * 0.85 * smoothstep(0.1, 0.5, t.r + 0.35));
	ALBEDO = c;
	ROUGHNESS = 0.85;
	SPECULAR = 0.15;
	AO = mix(0.4, 1.0, v_shade);
	AO_LIGHT_AFFECT = 0.7;
	BACKLIGHT = c * transmit;
	vec3 n = FRONT_FACING ? NORMAL : -NORMAL;
	vec3 up_v = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	NORMAL = normalize(mix(n, up_v, up_bias));
}
