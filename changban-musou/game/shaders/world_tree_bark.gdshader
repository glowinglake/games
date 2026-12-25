shader_type spatial;
// Trunks, branches and bamboo canes of the flora kit. Albedo from a trim texture (1 UV unit = 1 m) or a flat colour; wind lean from the global wind_field.
// Vertex colour: R = unused, G = random, B = ember weight (glowing cracks of burnt trees), A = ambient occlusion (dark at the roots and in forks).
// stem_mode 1 = bamboo: dark node bands every node_len metres along UV.y and a soft sheen.
render_mode diffuse_burley;
#include "world_tree.gdshaderinc"

uniform sampler2D bark : source_color, filter_linear_mipmap, repeat_enable;
uniform vec3 tint : source_color = vec3(1.0);
uniform float tex_mix = 1.0;
uniform float gain = 1.0;
uniform float stem_mode = 0.0;
uniform float node_len = 0.55;
uniform float wind_amp = 1.0;
uniform float ember = 0.0;
uniform vec3 ember_col : source_color = vec3(1.0, 0.34, 0.06);
uniform float snow = 0.0;

varying float v_ao;
varying float v_rnd;
varying float v_ember;
varying float v_up;
varying float v_ph;

void vertex() {
	vec3 root = MODEL_MATRIX[3].xyz;
	float inst2 = tree_hash(root.zx * 0.53 + 7.7);
	v_ph = inst2;
	v_ao = COLOR.a;
	v_rnd = COLOR.g;
	v_ember = COLOR.b;
	v_up = normalize(mat3(MODEL_MATRIX) * NORMAL).y;
	float h = VERTEX.y * length(MODEL_MATRIX[1].xyz);
	vec3 dw = tree_wind(root, max(h, 0.0), 0.0, inst2, wind_amp);
	VERTEX += inverse(mat3(MODEL_MATRIX)) * dw;
}

void fragment() {
	vec3 tex = texture(bark, UV).rgb;
	vec3 c = mix(vec3(0.5), tex, tex_mix) * tint * gain * mix(0.85, 1.15, v_rnd);
	if (stem_mode > 0.5) {
		float f = fract(UV.y / node_len);
		float d = min(f, 1.0 - f) * node_len;
		float node = 1.0 - smoothstep(0.0, 0.03, d);
		float streak = 0.92 + 0.08 * tree_hash(vec2(floor(UV.x * 7.0), floor(UV.y / node_len)));
		c = tint * streak * mix(1.0, 0.5, node);
		ROUGHNESS = 0.55;
	} else {
		ROUGHNESS = 0.9;
	}
	c = mix(c, vec3(0.88, 0.91, 0.97), snow * smoothstep(0.5, 0.85, v_up));
	ALBEDO = c;
	SPECULAR = 0.2;
	AO = mix(0.35, 1.0, v_ao);
	AO_LIGHT_AFFECT = 0.8;
	float crack = smoothstep(0.58, 0.82, tree_hash(floor(UV * vec2(5.0, 3.0))) * 0.6 + tex.r * 0.7);
	float flick = 0.75 + 0.25 * sin(TIME * 3.7 + v_ph * 40.0 + UV.y * 5.0);
	EMISSION = ember_col * ember * v_ember * crack * flick * 2.0;
}
