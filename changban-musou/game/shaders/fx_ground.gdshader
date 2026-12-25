shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Flat glowing pieces on the ground (a PlaneMesh of 2 x 2 m, scaled by the CPU). t goes 0 to 1.
// Modes: 0 shock ring (the edge of the plane is the front of the wave), 1 pulse (three thin rings that run outward),
//        2 flare (a soft glow disc with turning rays, for the foot of pillars and strikes).
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform float thick = 0.17;    // ring: width of the front as a fraction of the radius
uniform vec3 col_a : source_color = vec3(1.0, 0.95, 0.8);   // hot front
uniform vec3 col_b : source_color = vec3(1.0, 0.55, 0.2);   // body

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float ang = atan(p.y, p.x);
	float an = ang * 0.15915494 + 0.5;    // 0..1 around, seamless for the noise
	float a = 0.0;
	vec3 c = col_b;
	if (mode == 0) {
		float n = textureLod(noise, vec2(an * 3.0, r * 0.6 - t * 0.5 + seed), 0.5).r;
		float front = smoothstep(1.0 - thick, 0.955, r) * (1.0 - smoothstep(0.955, 1.0, r));
		float wash = smoothstep(0.2, 0.9, r) * (1.0 - smoothstep(0.9, 0.97, r)) * 0.2;
		float rag = 0.4 + 1.0 * n;
		float env = pow(1.0 - t, 1.6) * smoothstep(0.0, 0.03, t);
		a = (front * front * 1.5 + front * 0.35 + wash) * rag * env;
		c = mix(col_b, col_a, clamp(front * front * 1.5, 0.0, 1.0));
	} else if (mode == 1) {
		float ring = 0.0;
		for (int i = 0; i < 3; i++) {
			float ph = clamp((t * 1.35 - float(i) * 0.2) / 0.6, 0.0, 1.0);
			float rr = (1.0 - pow(1.0 - ph, 2.2)) * 0.96;
			float d = (r - rr) / 0.04;
			ring += exp(-d * d) * (1.0 - ph) * smoothstep(0.0, 0.06, ph);
		}
		float n = textureLod(noise, vec2(an * 3.0 + seed, r * 0.8 - age * 0.3), 0.5).r;
		float core = exp(-r * r * 7.0) * pow(1.0 - t, 2.0) * 0.5;
		a = (ring * (0.7 + 0.6 * n) + core) * (1.0 - smoothstep(0.93, 1.0, r));
		c = mix(col_b, col_a, clamp(ring * 0.8 + core, 0.0, 1.0));
	} else {
		float glow = exp(-r * r * 5.0);
		float rays = pow(abs(sin(ang * 6.0 + age * 0.7 + seed)), 5.0) * smoothstep(1.0, 0.1, r) * 0.55;
		float rim = (1.0 - smoothstep(0.0, 0.05, abs(r - 0.82))) * 0.6;
		float env = smoothstep(0.0, 0.12, t) * (1.0 - smoothstep(0.65, 1.0, t));
		a = (glow * 0.9 + rays + rim) * env * (1.0 - smoothstep(0.9, 1.0, r));
		c = mix(col_b, col_a, clamp(glow * 1.2, 0.0, 1.0));
	}
	ALBEDO = c * a * intensity;
	ALPHA = 1.0;
}
