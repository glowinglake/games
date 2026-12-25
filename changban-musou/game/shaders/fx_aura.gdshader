shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Musou aura. A tube with rising flame streaks. Brighter at the rim, so the hero stays readable.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float intensity = 0.0;
uniform float speed = 1.2;
uniform float scale_u = 3.0;
uniform vec3 inner_col : source_color = vec3(2.6, 1.7, 0.6);
uniform vec3 outer_col : source_color = vec3(2.4, 0.55, 0.1);
uniform float phase = 0.0;
varying float vh;

void vertex() {
	vh = UV.y;
	float w = texture(noise, vec2(UV.x * 2.0 + phase, UV.y * 0.5 - TIME * 0.35)).r;
	float taper = mix(1.0, 0.55, smoothstep(0.0, 1.0, UV.y));
	VERTEX.xz *= taper * (0.92 + 0.22 * w);
}

void fragment() {
		vec2 uv = vec2(UV.x * scale_u + phase, vh * 0.7 - TIME * speed);
	float n1 = texture(noise, uv).r;
	float n2 = texture(noise, uv * vec2(2.3, 1.7) + vec2(0.37, TIME * speed * 0.6)).r;
	float streak = pow(clamp(n1 * 0.7 + n2 * 0.6 - 0.1, 0.0, 1.0), 3.0) * 2.2;
	float rim = pow(1.0 - abs(dot(normalize(NORMAL), normalize(VIEW))), 2.0);
	float vmask = smoothstep(0.0, 0.12, vh) * (1.0 - smoothstep(0.35, 1.0, vh));
	float a = streak * (0.015 + rim * 0.9) * vmask * intensity;
	vec3 c = mix(outer_col, inner_col, smoothstep(0.5, 0.0, vh) * streak);
	ALBEDO = c * a * 0.72;
	ALPHA = 1.0;
}
