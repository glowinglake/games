shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Wind-up warning on the ground, drawn by FxProps (t = 0..1 life, the CPU scales the plane: it tightens or grows).
// mode 0 light: thin ring. 1 heavy: ring with inward ticks. 2 unblockable: double ring and ticks, red.
// 3 musou: a purple circle with turning rune rings that grows.
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.9, 0.6);
uniform vec3 col_b : source_color = vec3(1.0, 0.5, 0.15);

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float an = atan(p.y, p.x);
	float env = smoothstep(0.0, 0.12, t) * (1.0 - smoothstep(0.9, 1.0, t));
	float heat = 0.35 + 0.65 * t;
	float edge = 1.0 - smoothstep(0.93, 1.0, r);
	float v = 0.0;
	vec3 c = col_b;
	if (mode < 3) {
		float w = (mode == 0) ? 0.05 : 0.07;
		float ring = smoothstep(w, 0.0, abs(r - 0.9));
		float k = (mode == 0) ? 0.0 : 8.0;
		float seg = abs(fract(an / 6.2831853 * 8.0 + 0.5) - 0.5);
		float taper = (0.9 - r) / 0.28;
		float tick = step(0.5, k) * smoothstep(0.06 + 0.04 * (1.0 - taper), 0.02, seg * (0.4 + 0.6 * r)) * step(0.0, taper) * step(taper, 1.0);
		float ring2 = (mode == 2) ? smoothstep(0.035, 0.0, abs(r - 0.7)) * 0.8 : 0.0;
		float disc = smoothstep(0.9, 0.0, r) * 0.1 * heat;
		float glow = smoothstep(0.2, 0.0, abs(r - 0.9)) * 0.3;
		v = (ring + tick * 0.85 + ring2 + disc + glow) * edge;
		c = mix(col_b, col_a, clamp(ring * 0.4 + tick * 0.5 + t * 0.4, 0.0, 1.0));
	} else {
		float rot = age * 0.9;
		float r1 = smoothstep(0.045, 0.0, abs(r - 0.92));
		float r2 = smoothstep(0.03, 0.0, abs(r - 0.7)) * (0.4 + 0.6 * step(0.5, fract((an + rot) / 6.2831853 * 18.0)));
		float r3 = smoothstep(0.03, 0.0, abs(r - 0.46)) * (0.4 + 0.6 * step(0.5, fract((an - rot * 1.4) / 6.2831853 * 10.0)));
		float star = pow(abs(cos((an + rot * 0.5) * 3.0)), 40.0) * smoothstep(0.92, 0.2, r) * 0.5;
		float runes = smoothstep(0.93, 0.97, sin((an + rot) * 24.0)) * smoothstep(0.09, 0.04, abs(r - 0.81));
		float disc = smoothstep(0.92, 0.0, r) * (0.12 + 0.25 * t);
		v = (r1 + r2 + r3 + star + runes + disc) * edge;
		c = mix(col_b, col_a, clamp(r1 * 0.5 + r3 * 0.5 + t * 0.3, 0.0, 1.0));
	}
	ALBEDO = c * v * env * heat * intensity;
	ALPHA = 1.0;
}
