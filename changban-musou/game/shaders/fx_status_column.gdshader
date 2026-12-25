shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Rising rings on an open tube around the fighter. UV.x around, UV.y 0 at the feet to 1 at the top.
// mode 0 attack up: sharp red rings rush up with a bright leading edge. 1 regen: soft green waves and slow lines.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float fade = 1.0;
uniform float intensity = 1.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.85, 0.5);
uniform vec3 col_b : source_color = vec3(1.0, 0.25, 0.08);
varying float vh;

void vertex() {
	vh = UV.y;
	VERTEX.xz *= 1.0 + 0.18 * UV.y;
}

void fragment() {
	float y = vh;
	float x = UV.x;
	float rim = pow(1.0 - abs(dot(normalize(NORMAL), normalize(VIEW))), 1.4);
	float side = 0.25 + 0.75 * rim;
	float envv = smoothstep(0.0, 0.1, y) * (1.0 - smoothstep(0.55, 1.0, y));
	vec3 c = col_b;
	float v = 0.0;
	if (mode == 0) {
		float ph = fract(y * 1.8 - TIME * 1.35);
		float ringm = exp(-ph * 11.0) * smoothstep(0.0, 0.015, ph);
		float ph2 = fract(y * 1.1 - TIME * 0.8 + 0.4);
		float ring2 = exp(-ph2 * 16.0) * smoothstep(0.0, 0.01, ph2) * 0.6;
		float n = texture(noise, vec2(x * 4.0, y * 0.6 - TIME * 1.1)).r;
		float streak = pow(n, 3.0) * 1.2;
		v = (ringm + ring2) * (0.7 + 0.5 * n) + streak * 0.35;
		c = mix(col_b, col_a, clamp(ringm * 0.8, 0.0, 1.0));
	} else {
		float ph = fract(y * 1.3 - TIME * 0.55);
		float wave = smoothstep(0.0, 0.5, ph) * smoothstep(1.0, 0.5, ph);
		float n = texture(noise, vec2(x * 5.0, y * 0.5 - TIME * 0.4)).r;
		float lines = pow(n, 4.0) * 1.4;
		v = wave * 0.5 * (0.5 + 0.8 * n) + lines * 0.35;
		c = mix(col_b, col_a, clamp(wave * 0.4 + lines * 0.5, 0.0, 1.0));
	}
	ALBEDO = c * v * side * envv * intensity * fade;
	ALPHA = 1.0;
}
