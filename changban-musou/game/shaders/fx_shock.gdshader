shader_type spatial;
render_mode unshaded, blend_mix, cull_back, depth_draw_never, shadows_disabled, fog_disabled;
// Refractive shock wave. A sphere that bends the screen behind its rim.
uniform sampler2D screen_tex : hint_screen_texture, repeat_disable, filter_linear;
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float strength = 0.05;
uniform vec3 tint : source_color = vec3(1.4, 0.9, 0.55);
varying vec3 wpos;
varying float hy;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	hy = (wpos.y - MODEL_MATRIX[3].y) / max(length(MODEL_MATRIX[0].xyz), 0.01);
}

void fragment() {
	vec3 n = normalize(NORMAL);
	vec3 v = normalize(VIEW);
	float f = 1.0 - abs(dot(n, v));
	float band = 1.0 - smoothstep(0.06, 0.4, hy);
	float rim = smoothstep(0.35, 0.98, f) * band;
	float thin = pow(rim, 3.0);
	float nz = texture(noise, wpos.xz * 0.35 + wpos.y * 0.2 + vec2(t * 0.6, 0.0)).r;
	float env = pow(1.0 - t, 1.3) * smoothstep(0.0, 0.06, t);
	vec2 off = n.xy * (thin * 0.9 + rim * 0.1) * strength * env * (0.6 + nz * 0.8);
	vec3 scr = texture(screen_tex, SCREEN_UV + off).rgb;
	float glow = thin * thin * env * 0.3;
	ALBEDO = scr + tint * glow;
	ALPHA = clamp(rim * 1.4, 0.0, 1.0) * smoothstep(0.0, 0.03, env);
}
