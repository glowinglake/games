shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// A patch on the ground that stays for a while (a PlaneMesh of 2 x 2 m, scaled by the CPU). t goes 0 to 1 over its life.
// Modes: 0 fire, 1 frost, 2 poison, 3 holy, 4 dark, 5 water. Colors above 1 glow (alpha blend, so they do not add up).
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform float radius = 3.0;     // metres, so the cells keep their size
uniform vec3 col_a : source_color = vec3(1.0, 0.9, 0.5);    // hot, bright
uniform vec3 col_b : source_color = vec3(1.0, 0.4, 0.08);   // body
uniform vec3 col_c : source_color = vec3(0.1, 0.03, 0.02);  // dark ground

float nz(vec2 p) {
	return textureLod(noise, p, 0.5).r;     // fixed LOD: the angle coordinate jumps at the seam, which would pick a wrong mip level
}
float h21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7)) + seed) * 43758.5453);
}
vec2 hash2(vec2 p) {
	p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)));
	return fract(sin(p) * 43758.5453);
}
// x = distance to the cell border, y = a random number of the nearest cell
vec2 voro(vec2 x) {
	vec2 n = floor(x);
	vec2 f = fract(x);
	float d1 = 8.0;
	float d2 = 8.0;
	float id = 0.0;
	for (int j = -1; j <= 1; j++) {
		for (int i = -1; i <= 1; i++) {
			vec2 g = vec2(float(i), float(j));
			vec2 o = hash2(n + g + seed);
			vec2 r = g + o - f;
			float d = dot(r, r);
			if (d < d1) {
				d2 = d1;
				d1 = d;
				id = o.x;
			} else if (d < d2) {
				d2 = d;
			}
		}
	}
	return vec2(sqrt(d2) - sqrt(d1), id);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float sp_ = 1.0 - pow(1.0 - clamp(t / 0.1, 0.0, 1.0), 3.0);     // the patch spreads out at the start
	vec2 pg = p / max(sp_, 0.05);
	float r = length(pg);
	float ang = atan(pg.y, pg.x);
	float an = ang * 0.15915494 + 0.5;
	vec2 pm = pg * radius;                                         // metres
	float n1 = nz(pg * 0.9 + seed);
	float n2 = nz(pg * 2.3 + seed * 1.7);
	float ragged = (n1 - 0.5) * 0.18 + (n2 - 0.5) * 0.06;
	float edge = 1.0 - smoothstep(0.8, 1.0, r + ragged);
	float life = smoothstep(0.0, 0.05, t) * (1.0 - smoothstep(0.85, 1.0, t));
	vec3 c = col_c;
	float a = 0.0;
	if (mode == 0) {
		// Fire: scorched ground, cells of lava that glow and flicker, embers.
		vec2 v = voro(pm * 0.75 + vec2(0.0, 0.0));
		float crk = 1.0 - smoothstep(0.0, 0.16, v.x);
		float fl = 0.7 + 0.3 * sin(age * 5.0 + v.y * 40.0) * sin(age * 2.3 + v.y * 17.0);
		float ember = pow(nz(pm * 0.35 + age * 0.15), 6.0) * 5.0;
		float glow = clamp(crk * fl + ember * 0.4, 0.0, 1.0) * smoothstep(1.0, 0.5, r);
		a = (0.55 + 0.4 * crk) * edge;
		c = mix(col_c, mix(col_b, col_a, clamp(crk * crk + ember * 0.3, 0.0, 1.0)) * 2.2, glow);
	} else if (mode == 1) {
		// Frost: crystals of ice with bright edges and sparkles.
		vec2 v = voro(pm * 0.9);
		float edge_l = 1.0 - smoothstep(0.0, 0.07, v.x);
		float sparkle = pow(nz(pm * 0.9 + floor(age * 2.0) * 0.37), 14.0) * 12.0;
		float shade = 0.35 + 0.65 * v.y;
		a = (0.7 + 0.2 * v.y) * edge;
		c = mix(col_c, col_b, shade);
		c = mix(c, col_a, clamp(edge_l * 0.9 + sparkle * 0.7, 0.0, 1.0));
		c *= 1.0 + sparkle * 0.5;
	} else if (mode == 2) {
		// Poison: a green puddle that swirls. Bubbles grow and pop.
		float sw = nz(vec2(an * 2.0 + r * 1.2 - age * 0.12, r * 1.0 + age * 0.08 + seed));
		vec2 gc = pm / 0.8;
		vec2 cid = floor(gc);
		vec2 lp = fract(gc) - 0.5;
		vec2 jit = (hash2(cid) - 0.5) * 0.4;
		float ph = fract(age * 0.35 + h21(cid));
		float rb = ph * 0.38;
		float d = length(lp - jit);
		float ringb = exp(-pow((d - rb) / 0.035, 2.0)) * (1.0 - ph) * step(0.35, h21(cid + 3.0));
		float fill = smoothstep(rb, rb - 0.05, d) * (1.0 - ph) * 0.35 * step(0.35, h21(cid + 3.0));
		float rim_l = exp(-pow((r - 0.9) / 0.07, 2.0));
		a = (0.72 + 0.2 * sw) * edge;
		c = mix(col_c, col_b, clamp(sw * 1.3, 0.0, 1.0));
		c = mix(c, col_a, clamp(ringb + fill + rim_l * 0.5, 0.0, 1.0));
	} else if (mode == 3) {
		// Holy: rings, turning rays, ticks, a warm center.
		float breathe = 0.85 + 0.15 * sin(age * 3.0);
		float ring1 = exp(-pow((r - 0.9) / 0.03, 2.0));
		float ring2 = exp(-pow((r - 0.62) / 0.022, 2.0)) * 0.8;
		float ring3 = exp(-pow((r - 0.34) / 0.018, 2.0)) * 0.7;
		float rays = pow(abs(sin(ang * 8.0 - age * 0.5)), 8.0) * smoothstep(0.95, 0.05, r) * 0.45;
		float ticks = smoothstep(0.9, 0.96, sin(ang * 36.0 + age * 1.2)) * (1.0 - smoothstep(0.0, 0.035, abs(r - 0.76)));
		float ctr = exp(-r * r * 6.0) * 0.7;
		float body = smoothstep(1.0, 0.0, r) * 0.28;
		float v = (ring1 + ring2 + ring3 + rays + ticks * 0.8 + ctr) * breathe;
		a = clamp(v * 0.9 + body, 0.0, 0.92) * edge;
		c = mix(col_b, col_a, clamp(v * 0.8, 0.0, 1.0)) * (1.2 + v);
	} else if (mode == 4) {
		// Dark: a vortex of black with violet arms and a glowing rim.
		float arms = 0.5 + 0.5 * sin(an * 18.8496 + r * 7.0 - age * 1.4);
		float n = nz(vec2(an * 3.0 + r * 0.5 - age * 0.1, r * 1.5 + age * 0.12 + seed));
		float vein = pow(1.0 - clamp(abs(n - 0.5) * 6.0, 0.0, 1.0), 3.0) * smoothstep(0.1, 0.5, r);
		float rim_l = exp(-pow((r - 0.9) / 0.06, 2.0));
		a = (0.85 - 0.2 * (1.0 - r) * (1.0 - arms)) * edge;
		c = mix(col_c, col_b, clamp(arms * 0.35 * smoothstep(0.0, 0.8, r) + vein * 0.9, 0.0, 1.0));
		c = mix(c, col_a * 1.8, clamp(rim_l * 0.9 + vein * 0.3 * arms, 0.0, 1.0));
	} else {
		// Water: a clear pool with ripples that spread out.
		float rip = pow(0.5 + 0.5 * sin((r * 5.0 - age * 1.1) * 6.2831853), 6.0) * (1.0 - r);
		float rip2 = pow(0.5 + 0.5 * sin((r * 9.0 - age * 1.7 + n1) * 6.2831853), 10.0) * (1.0 - r) * 0.7;
		float shine = pow(nz(pg * 3.0 + age * 0.1), 5.0) * 3.0;
		float foam = exp(-pow((r - 0.93) / 0.05, 2.0)) * (0.4 + 0.6 * n2);
		a = (0.5 + 0.12 * n1 + (rip + rip2) * 0.25 + foam * 0.4) * edge;
		c = mix(col_c, col_b, clamp(0.45 + n1 * 0.5 + (rip + rip2) * 0.4, 0.0, 1.0));
		c = mix(c, col_a, clamp(rip * 0.6 + rip2 * 0.5 + shine * 0.3 + foam, 0.0, 1.0));
	}
	ALBEDO = c * intensity;
	ALPHA = clamp(a, 0.0, 1.0) * life * (1.0 - smoothstep(0.96, 1.0, r));
}
