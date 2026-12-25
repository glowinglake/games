// Column effects. Shared by fx_pillar.gdshader (additive) and fx_pillar_mix.gdshader (alpha blend).
// The mesh is a tube of radius 1 and height 1: UV.x runs around (seamless), UV.y is 0 at the bottom and 1 at the top.
// The CPU scales it (radius, height, radius). `dims` gives the same two numbers in metres for the patterns.
// Modes: 0 fire, 1 light, 2 lightning, 3 water, 4 wind, 5 ice, 6 dark, 7 poison, 8 earth, 9 gold.
// Additive ones: 0 1 2 4 9. Alpha ones: 3 5 6 7 8.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec2 dims = vec2(1.2, 9.0);
uniform vec3 col_a : source_color = vec3(1.0, 0.95, 0.75);   // hot core
uniform vec3 col_b : source_color = vec3(1.0, 0.5, 0.12);    // body
uniform vec3 col_c : source_color = vec3(0.55, 0.08, 0.02);  // edge, dark part
varying float cfade;

float nz(vec2 p) {
	return texture(noise, p).r;
}
float h11(float n) {
	return fract(sin(n * 127.1 + seed * 3.7) * 43758.5453);
}
float h21(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7)) + seed * 3.7) * 43758.5453);
}

void vertex() {
	float v = UV.y;
	float r = 1.0;
	float sway = 0.0;
	if (mode == 0) {
		r = mix(1.0, 0.5, v) * (1.0 + 0.12 * sin(v * 9.0 - age * 7.0 + seed));
		sway = sin(age * 5.0 + v * 4.0 + seed) * 0.1 * v;
	} else if (mode == 1) {
		r = 1.0 + pow(1.0 - v, 8.0) * 0.9;
	} else if (mode == 2) {
		r = 0.85 + 0.15 * sin(v * 5.0 + seed);
	} else if (mode == 3) {
		r = mix(1.15, 0.8, v) + 0.12 * sin(v * 3.1416) + 0.2 * smoothstep(0.82, 1.0, v);
	} else if (mode == 4) {
		r = mix(0.45, 1.0, pow(v, 0.8));
		sway = sin(age * 3.0 + v * 3.0 + seed) * 0.06 * v;
	} else if (mode == 5) {
		float fa = fract(UV.x * 6.0) - 0.5;
		r = 0.866 / cos(fa * 1.0472) * mix(1.0, 0.04, smoothstep(0.62, 1.0, v)) * (1.0 + pow(1.0 - v, 6.0) * 0.5);
	} else if (mode == 6) {
		float w = nz(vec2(UV.x * 3.0 + seed, v * 0.6 - age * 0.3));
		r = (0.55 + 0.45 * v) * (0.8 + 0.5 * w);
		sway = sin(age * 2.0 + v * 3.0) * 0.12 * v;
	} else if (mode == 7) {
		r = 0.9 + 0.12 * sin(v * 7.0 - age * 2.0) + 0.1 * v;
	} else if (mode == 8) {
		float w = nz(vec2(UV.x * 4.0 + seed, v * 0.8 - age * 0.2));
		r = mix(1.2, 0.65, pow(v, 0.7)) * (0.85 + 0.3 * w);
	} else {
		r = 0.9 * (1.0 - 0.35 * smoothstep(0.7, 1.0, v)) + 0.4 * pow(1.0 - v, 10.0);
	}
	r *= 1.0 - 0.5 * smoothstep(0.7, 1.0, t);
	VERTEX.xz *= r;
	VERTEX.x += sway;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	cfade = smoothstep(0.7, 3.2, distance(wp, CAMERA_POSITION_WORLD));
}

// Returns rgb (HDR, not yet multiplied by the alpha) and the coverage in a.
vec4 pillar_color(vec2 uv, vec3 nrm, vec3 view) {
	float u = uv.x;
	float v = uv.y;
	float fac = clamp(abs(dot(normalize(nrm), normalize(view))), 0.0, 1.0);
	float rim = 1.0 - fac;
	float g = 1.0 - pow(1.0 - clamp(t / 0.22, 0.0, 1.0), 3.0);
	float front = 1.0 - smoothstep(g * 1.15 - 0.15, g * 1.15, v);
	float life = 1.0 - smoothstep(0.7, 1.0, t);
	float low = 0.55 + 0.45 * smoothstep(0.0, 0.04, v);
	vec3 c = col_b;
	float a = 0.0;
	if (mode == 0) {
		// Fire: tongues that grow narrower and rarer toward the top.
		float n1 = nz(vec2(u * 5.0 + seed, v * 0.9 - age * 1.0));
		float n2 = nz(vec2(u * 11.0 + 0.37, v * 1.8 - age * 1.8 + seed));
		float d = n1 * 0.65 + n2 * 0.5 + 0.2 + fac * 0.12;
		a = smoothstep(0.25 + v * 0.8, 0.5 + v * 0.8, d);
		float h = clamp(d - 0.25 - v * 0.8, 0.0, 1.0);
		c = mix(col_c, col_b, smoothstep(0.0, 0.3, h));
		c = mix(c, col_a, smoothstep(0.5, 0.95, h + pow(fac, 3.0) * 0.3 * (1.0 - v)));
		a *= 0.55 + 0.4 * fac;
	} else if (mode == 1) {
		// Light: a bright core and soft rays that slide slowly.
		float ray = smoothstep(0.3, 0.85, nz(vec2(u * 9.0 + age * 0.15 + seed, v * 0.1 + age * 0.05)));
		float ray2 = smoothstep(0.35, 0.8, nz(vec2(u * 5.0 - age * 0.1, v * 0.07 + 0.4)));
		float core = pow(fac, 3.0);
		float top = 1.0 - smoothstep(0.45, 1.0, v);
		a = (core * 0.35 + (ray * 0.6 + ray2 * 0.4) * (0.1 + fac * 0.5)) * top;
		a *= 1.0 + pow(1.0 - v, 5.0) * 1.0;
		c = mix(col_b, col_a, clamp(core * 1.2, 0.0, 1.0));
	} else if (mode == 2) {
		// Lightning: five forks around the tube. The shapes change 16 times a second.
		float tq = floor(age * 16.0) * 0.173;
		float mu = dims.x * 6.2831853;
		float kc = (mu * mu) / 0.0121;
		float kh = (mu * mu) / 0.16;
		float line = 0.0;
		float halo = 0.0;
		for (int i = 0; i < 5; i++) {
			float fi = float(i);
			float cu = fract(fi / 5.0 + seed * 0.1 + h11(fi + tq) * 0.06);
			float jag = (nz(vec2(v * 0.7 + fi * 3.1, fi * 0.37 + tq)) - 0.5) * 0.2 + (nz(vec2(v * 2.4 + fi, tq * 2.0)) - 0.5) * 0.05;
			float du = abs(u - cu - jag);
			du = min(du, 1.0 - du);
			line += exp(-du * du * kc);
			halo += exp(-du * du * kh);
		}
		float fl = 0.6 + 0.4 * h11(floor(age * 30.0));
		float top = 1.0 - smoothstep(0.7, 1.0, v);
		a = clamp(line * 1.4 + halo * 0.2 + pow(fac, 3.0) * 0.16 * fl, 0.0, 1.0) * fl * top;
		c = mix(col_b, col_a, clamp(line * 1.2, 0.0, 1.0));
		c = mix(c, col_c, 0.35 * (1.0 - fac) * (1.0 - line));
	} else if (mode == 3) {
		// Water: a geyser. Streaks race upward, foam at the base and the top.
		float s1 = nz(vec2(u * 7.0 + seed, v * 0.35 - age * 1.3));
		float s2 = nz(vec2(u * 13.0 + 0.3, v * 0.75 - age * 2.2));
		float hl = smoothstep(0.55, 0.9, s1 * 0.6 + s2 * 0.6 + rim * 0.2);
		float foam = smoothstep(0.7, 0.95, nz(vec2(u * 9.0, v * 2.5 - age * 0.8)) + (1.0 - smoothstep(0.0, 0.15, v)) * 0.5 + smoothstep(0.85, 1.0, v) * 0.45);
		float top = 1.0 - smoothstep(0.78, 1.0, v + (s2 - 0.5) * 0.3);
		a = (0.34 + 0.22 * fac + hl * 0.22 + foam * 0.38) * top;
		c = mix(col_c, col_b, clamp(s1 * 1.2 + fac * 0.3, 0.0, 1.0));
		c = mix(c, col_a, clamp(hl * 0.55 + foam * 0.85, 0.0, 1.0));
	} else if (mode == 4) {
		// Wind: spirals of thin lines that rise and turn.
		float ph = u * 5.0 + v * 1.6 - age * 1.1 + seed;
		float ph2 = u * 8.0 + v * 2.6 - age * 1.8;
		float l1 = pow(0.5 + 0.5 * sin(ph * 6.2831853), 12.0);
		float l2 = pow(0.5 + 0.5 * sin(ph2 * 6.2831853), 16.0);
		float m1 = 0.25 + 1.0 * nz(vec2(u * 3.0, v * 0.7 - age * 0.9 + seed));
		float body = 0.08 + pow(rim, 2.0) * 0.3;
		a = (l1 * 0.8 + l2 * 0.55 + body) * m1;
		a *= smoothstep(0.0, 0.1, v) * (1.0 - smoothstep(0.75, 1.0, v));
		c = mix(col_b, col_a, clamp(l1 + l2 * 0.6, 0.0, 1.0));
	} else if (mode == 5) {
		// Ice: six flat sides made of stacked shards, bright edges and glitter.
		float fa = floor(u * 6.0);
		float fs = h11(fa);
		float fu = fract(u * 6.0);
		float tier = fract(v * 3.0 + fs * 1.7);
		float shade = (0.08 + 0.92 * fs + (fu - 0.5) * (fs - 0.5) * 1.2) * (0.5 + 0.5 * tier);
		float edge = 1.0 - smoothstep(0.0, 0.04, min(fu, 1.0 - fu));
		float tl = 1.0 - smoothstep(0.0, 0.04, tier);
		float gl = pow(nz(vec2(u * 17.0, v * 24.0 + floor(age * 3.0) * 0.37)), 14.0) * 9.0;
		float inner = 0.5 + 0.5 * nz(vec2(u * 6.0 + seed, v * 1.2));
		a = (0.75 + 0.2 * inner) * (1.0 - smoothstep(0.93, 1.0, v));
		c = mix(col_c, col_b, clamp(pow(shade, 1.3) * (0.7 + 0.6 * inner), 0.0, 1.0));
		c = mix(c, col_c, (1.0 - v) * 0.3 * (1.0 - edge));
		c = mix(c, col_a, clamp(edge * 0.9 + tl * 0.7 + gl, 0.0, 1.0));
	} else if (mode == 6) {
		// Dark: black smoke with a red edge and red veins.
		float n = nz(vec2(u * 3.0 + seed, v * 0.5 - age * 0.45));
		float n2 = nz(vec2(u * 6.0 + 0.5, v * 1.0 - age * 0.9));
		float dens = smoothstep(0.22, 0.75, n * 0.65 + n2 * 0.55 + fac * 0.25);
		float vein = pow(1.0 - clamp(abs(n2 - 0.5) * 7.0, 0.0, 1.0), 3.0) * (1.0 - v * 0.5);
		float edge = pow(rim, 2.2);
		a = dens * 0.93 * (1.0 - smoothstep(0.8, 1.0, v + (n - 0.5) * 0.3));
		c = mix(col_c, col_b, clamp(edge * 0.9 + vein * 0.9, 0.0, 1.0));
		c = mix(c, col_a, clamp(vein * edge * 1.3, 0.0, 1.0));
	} else if (mode == 7) {
		// Poison: green liquid air with bubbles that rise and pop.
		float body = 0.28 + 0.22 * nz(vec2(u * 4.0 + seed, v * 0.6 - age * 0.4)) + rim * 0.2;
		float bub = 0.0;
		float bubrim = 0.0;
		for (int k = 0; k < 2; k++) {
			float fk = float(k);
			vec2 gg = vec2(u * (8.0 + fk * 5.0), v * (10.0 + fk * 6.0) - age * (1.3 + fk * 0.8));
			vec2 cid = vec2(mod(floor(gg.x), 8.0 + fk * 5.0), floor(gg.y));
			vec2 lp = fract(gg) - 0.5;
			float h1 = h21(cid + fk * 9.0);
			float h2 = h21(cid + 17.0 + fk * 9.0);
			float rb = 0.14 + 0.14 * h1;
			float d = length(lp - (vec2(h1, h2) - 0.5) * 0.35);
			bub += smoothstep(rb, rb - 0.05, d) * step(0.35, h2) * 0.35;
			bubrim += (smoothstep(rb, rb - 0.03, d) - smoothstep(rb - 0.04, rb - 0.1, d)) * step(0.35, h2);
		}
		float top = 1.0 - smoothstep(0.78, 1.0, v + (nz(vec2(u * 6.0, age * 0.2)) - 0.5) * 0.3);
		a = clamp(body + bub + bubrim * 0.5, 0.0, 1.0) * top;
		c = mix(col_c, col_b, clamp(body * 1.4, 0.0, 1.0));
		c = mix(c, col_a, clamp(bubrim * 0.9 + bub * 0.4, 0.0, 1.0));
	} else if (mode == 8) {
		// Earth: a column of dust with rocks flying up in it.
		float n = nz(vec2(u * 4.0 + seed, v * 0.5 - age * 0.7));
		float n2 = nz(vec2(u * 9.0 + 0.2, v * 1.1 - age * 1.4));
		float dust = smoothstep(0.25, 0.8, n * 0.6 + n2 * 0.5 + fac * 0.2);
		vec2 gg = vec2(u * 6.0, v * 6.0 - age * 2.0);
		vec2 cid = vec2(mod(floor(gg.x), 6.0), floor(gg.y));
		vec2 lp = fract(gg) - 0.5;
		float h1 = h21(cid);
		float h2 = h21(cid + 5.0);
		vec2 rp = lp - (vec2(h1, h2) - 0.5) * 0.25;
		float ang = atan(rp.y, rp.x);
		float rr = 0.3 + 0.09 * h1 + 0.03 * sin(ang * 3.0 + h2 * 9.0) + 0.015 * sin(ang * 7.0 + h1 * 9.0);
		float rock = smoothstep(rr, rr - 0.05, length(rp)) * step(0.2, h2);
		float lite = clamp(0.5 + rp.y * 1.6 + 0.3 * sin(ang * 5.0 + h1 * 6.0), 0.0, 1.0);
		a = max(dust * 0.6 * (1.0 - smoothstep(0.7, 1.0, v)), rock * 0.98 * (1.0 - smoothstep(0.85, 1.0, v)));
		c = mix(col_c, col_b, clamp(dust * 0.8 + 0.3 * (n2 - 0.4) + fac * 0.15, 0.0, 1.0));
		c = mix(c, mix(col_c * 0.5, mix(col_b, col_a, 0.6), lite * lite), rock);
	} else {
		// Gold: a warm column with a bright core and glitter that twinkles.
		float rays = pow(nz(vec2(u * 8.0 + seed, v * 0.12 + age * 0.08)), 2.0) * 2.0;
		float core = pow(fac, 2.2);
		vec2 gg = vec2(u * 14.0, v * 22.0 - age * 2.5);
		vec2 cid = vec2(mod(floor(gg.x), 14.0), floor(gg.y));
		vec2 lp = fract(gg) - 0.5 - (vec2(h21(cid), h21(cid + 3.0)) - 0.5) * 0.5;
		float tw = pow(max(sin(age * 6.0 + h21(cid + 7.0) * 30.0), 0.0), 3.0) * step(0.45, h21(cid + 1.0));
		float star = exp(-dot(lp, lp) * 60.0) + exp(-abs(lp.x) * 40.0 - abs(lp.y) * 5.0) * 0.6 + exp(-abs(lp.y) * 40.0 - abs(lp.x) * 5.0) * 0.6;
		float top = 1.0 - smoothstep(0.55, 1.0, v);
		a = (core * 0.4 + rays * (0.1 + fac * 0.3)) * top + star * tw * 1.6 * (1.0 - smoothstep(0.85, 1.0, v));
		a *= 1.0 + pow(1.0 - v, 6.0);
		c = mix(col_b, col_a, clamp(core * 0.5 + star * tw, 0.0, 1.0));
	}
	a *= front * life * low * cfade;
	return vec4(c * intensity, clamp(a, 0.0, 1.0));
}
