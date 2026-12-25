shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// A soft dark blob on the ground (a PlaneMesh of 2 x 2 m, scaled by the CPU). Used as a leap shadow.
// t goes 0 to 1 over the life. The blob fades with (1 - t)^fade_pow, so it is gone at the end.
uniform float t = 0.0;
uniform float age = 0.0;
uniform float alpha = 0.55;
uniform float fade_pow = 1.2;
uniform float aspect = 1.0;      // above 1: wider along x
uniform float seed = 0.0;
uniform vec3 col : source_color = vec3(0.05, 0.04, 0.03);

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	p.x /= max(aspect, 0.2);
	float r = length(p);
	float core = smoothstep(1.0, 0.25, r);
	// A slightly uneven edge, so it does not look like a perfect disc.
	float wob = 1.0 + 0.06 * sin(atan(p.y, p.x) * 5.0 + seed);
	core *= smoothstep(1.02, 0.7, r * wob);
	float k = pow(clamp(1.0 - t, 0.0, 1.0), fade_pow) * smoothstep(0.0, 0.06, t + 0.02);
	ALBEDO = col;
	ALPHA = clamp(core * alpha * k, 0.0, 1.0);
}
