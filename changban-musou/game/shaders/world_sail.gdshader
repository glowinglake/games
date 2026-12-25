shader_type spatial;
// Siege kit cloth: junk sails, army pennants and hanging banners. One shader, three weight modes.
// mode 0 = sail: flutter weight comes from the vertex colour alpha (0 at the mast and the yard, 1 at the free corner).
// mode 1 = flag flying sideways (mesh UV.x runs from the pole 0 to the free edge 1, UV.y from the top 0 to the bottom 1).
// mode 2 = banner hanging from a cross bar (the free edges are the lower and outer ones).
render_mode cull_disabled, diffuse_burley;

uniform vec3 tint : source_color = vec3(0.74, 0.64, 0.46);
uniform vec3 border_col : source_color = vec3(0.78, 0.6, 0.24);
uniform sampler2D albedo_tex : source_color, repeat_enable, filter_linear_mipmap;
uniform float use_tex = 0.0;
uniform float cloth_mode = 0.0;
uniform float flag_shape = 0.0;   // flags: 0 rectangle, 1 swallow tail at the free edge, 2 pennant, 3 swallow tail at the bottom
uniform float emblem = 0.0;  // flags: 1 draws a round emblem and a border
uniform float amp = 0.16;
uniform float speed = 1.8;
uniform float seed = 0.0;
uniform float gust = 1.0;
uniform float burn = 0.0;    // 0 intact, 1 burnt through: soot, holes and glowing edges

varying float v_w;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash12(i), hash12(i + vec2(1.0, 0.0)), f.x), mix(hash12(i + vec2(0.0, 1.0)), hash12(i + vec2(1.0, 1.0)), f.x), f.y);
}

void vertex() {
	float w = COLOR.a;
	if (cloth_mode > 0.5 && cloth_mode < 1.5) {
		w = UV.x * (0.3 + 0.7 * UV.x);
	} else if (cloth_mode > 1.5) {
		w = clamp(0.3 * UV.x + 0.9 * UV.y, 0.0, 1.0);
		w = w * w;
	}
	v_w = w;
	float t = TIME * speed;
	float ph = VERTEX.x * 0.9 + VERTEX.z * 0.7 - VERTEX.y * 0.6 + seed;
	float g = gust * (0.8 + 0.2 * sin(TIME * 0.4 + seed));
	float d = (sin(t - ph * 1.7) + 0.35 * sin(t * 2.3 - ph * 3.1 + seed * 1.7)) * amp * w * g;
	VERTEX += NORMAL * d;
}

void fragment() {
	vec2 uv = UV;
	vec3 col = tint;
	float mott = vnoise(uv * (cloth_mode > 0.5 ? vec2(5.0, 9.0) : vec2(1.3, 0.9)) + seed);
	if (cloth_mode > 0.5) {
		// cut the flag outline
		if (flag_shape > 0.5 && flag_shape < 1.5 && uv.x > 1.0 - 0.28 * (1.0 - abs(2.0 * uv.y - 1.0))) {
			discard;
		}
		if (flag_shape > 1.5 && flag_shape < 2.5 && abs(uv.y - 0.5) > 0.5 * (1.0 - uv.x)) {
			discard;
		}
		if (flag_shape > 2.5 && uv.y > 1.0 - 0.2 * (1.0 - abs(2.0 * uv.x - 1.0))) {
			discard;
		}
		float weave = 0.93 + 0.07 * sin(uv.x * 160.0) * sin(uv.y * 220.0);
		col = tint * weave * mix(0.8, 1.12, mott);
		if (emblem > 0.5) {
			float edge = min(min(uv.x, 1.0 - uv.x), min(uv.y, 1.0 - uv.y));
			float border = 1.0 - smoothstep(0.035, 0.05, edge);
			vec2 c = (cloth_mode > 1.5) ? vec2(0.5, 0.36) : vec2(0.45, 0.5);
			vec2 q = (uv - c) * vec2(1.0, (cloth_mode > 1.5) ? 2.6 : 1.4);
			float disc = 1.0 - smoothstep(0.17, 0.2, length(q));
			col = mix(col, border_col * mix(0.8, 1.1, mott), clamp(max(border * 0.8, disc * 0.9), 0.0, 1.0));
		}
	} else {
		vec3 base = tint;
		if (use_tex > 0.5) {
			base = texture(albedo_tex, uv * 0.35).rgb;
		}
		float weave = 0.95 + 0.05 * sin(uv.x * 90.0) * sin(uv.y * 40.0);
		float soil = 1.0 - 0.35 * smoothstep(0.4, 1.0, vnoise(uv * vec2(0.6, 1.4) + seed * 2.0));
		col = base * COLOR.rgb * weave * mix(0.82, 1.12, mott) * soil;
	}
	// fire: soot, holes and glowing edges
	float emit = 0.0;
	if (burn > 0.001) {
		float n = 0.7 * vnoise(uv * 2.1 + seed * 3.1) + 0.3 * vnoise(uv * 7.0 + 11.0);
		float hole = burn * 0.62;
		if (n < hole) {
			discard;
		}
		float rim = 1.0 - smoothstep(hole, hole + 0.07, n);
		float soot = smoothstep(hole + 0.05, hole + 0.4 + burn * 0.3, n);
		col = mix(vec3(0.02, 0.018, 0.016), col, soot);
		emit = rim * burn * 2.2;
	}
	ALBEDO = col;
	ROUGHNESS = 0.95;
	BACKLIGHT = col * 0.45;
	EMISSION = vec3(2.4, 0.8, 0.15) * emit;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
