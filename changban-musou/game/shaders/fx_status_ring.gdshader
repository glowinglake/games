shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Status rings on a flat plane (size 2, scaled to the ring radius). Lies on the ground or at head height.
// mode 0 slow: blue swirl. 1 weak: grey cracked halo. 2 guard break: broken orange ring with cracks. 3 stun: golden halo.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float fade = 1.0;
uniform float intensity = 1.0;
uniform float age = 0.0;        // seconds since the start
uniform vec3 col_a : source_color = vec3(0.8, 0.95, 1.0);
uniform vec3 col_b : source_color = vec3(0.25, 0.6, 1.0);
uniform vec3 col_c : source_color = vec3(0.05, 0.15, 0.4);

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float an = atan(p.y, p.x);
	float edge = 1.0 - smoothstep(0.9, 1.0, r);
	vec3 c = col_b;
	float a = 0.0;
	if (mode == 0) {
		float sw = an + TIME * 1.5 - r * 5.5;
		float arms = pow(0.5 + 0.5 * cos(sw * 3.0), 3.0);
		float ring = smoothstep(0.06, 0.0, abs(r - 0.86));
		float ring2 = smoothstep(0.04, 0.0, abs(r - 0.58)) * 0.6;
		float disc = smoothstep(0.9, 0.1, r) * 0.12;
		float armv = arms * smoothstep(0.15, 0.8, r) * (1.0 - smoothstep(0.82, 0.95, r));
		a = clamp(ring + ring2 + disc + armv * 0.8, 0.0, 1.0) * edge;
		c = mix(col_b, col_a, clamp(ring * 0.7 + armv * 0.6, 0.0, 1.0));
	} else if (mode == 1) {
		float n = texture(noise, vec2(an * 0.6 + TIME * 0.03, 0.31)).r;
		float n2 = texture(noise, vec2(an * 2.3 + 0.2, r * 1.5)).r;
		float body = smoothstep(0.13, 0.04, abs(r - 0.82));
		float gaps = smoothstep(0.47, 0.53, n) * smoothstep(0.30, 0.36, n2 + 0.1);
		a = clamp(body * gaps * (0.7 + 0.3 * n2), 0.0, 1.0);
		c = mix(col_c, col_b, 0.4 + 0.6 * smoothstep(0.1, 0.0, abs(r - 0.82)));
		c = mix(c, col_a, smoothstep(0.02, 0.0, abs(r - 0.86)) * 0.5);
	} else if (mode == 2) {
		float k = 1.0 - exp(-age * 9.0);
		float rr = mix(0.3, 0.82, k);
		float n = texture(noise, vec2(an * 0.9, r * 0.8)).r;
		float n2 = texture(noise, vec2(an * 3.0 + 0.4, r * 2.0 + 0.2)).r;
		float ring = smoothstep(0.075, 0.015, abs(r - rr));
		float gaps = smoothstep(0.38, 0.5, n + n2 * 0.25);
		float rad = pow(abs(sin(an * 6.5 + n * 4.0)), 24.0) * smoothstep(0.1, 0.35, r) * (1.0 - smoothstep(rr, rr + 0.1, r));
		float hot = exp(-age * 2.6);
		a = clamp(ring * gaps + rad * 0.8 + smoothstep(rr, 0.0, r) * 0.1 * hot, 0.0, 1.0) * edge;
		c = mix(col_b, col_a, clamp(hot * 0.9 + rad * 0.5, 0.0, 1.0));
	} else {
		float ring = smoothstep(0.1, 0.0, abs(r - 0.82));
		float tk = smoothstep(0.93, 0.98, sin(an * 14.0 + TIME * 3.0)) * smoothstep(0.14, 0.04, abs(r - 0.82));
		float glow = smoothstep(0.3, 0.0, abs(r - 0.82)) * 0.18;
		a = clamp(ring * 0.85 + tk + glow, 0.0, 1.0) * edge;
		c = mix(col_b, col_a, clamp(ring * 0.5 + tk, 0.0, 1.0));
	}
	ALBEDO = c * intensity;
	ALPHA = clamp(a * fade, 0.0, 1.0);
}
