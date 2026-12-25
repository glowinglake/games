shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
#include "res://shaders/fx_han.gdshaderinc"
// Glowing projectile heads (additive): wave 1, fireball 2, bolt 4, orb 5, talisman 6, blade 7, ice 8, petals 10, spear 13, boomerang 14.
// The kind is a uniform, so all of them share one pipeline. Colors are 0..1, the glow is `intensity`.
#include "res://shaders/fx_proj_head.gdshaderinc"

// ---- fireball: a hot ball with ragged flames that stream back along the flight
vec3 k_fireball(vec2 p) {
	float k;
	vec2 q = to_flight(p, k);
	float stretch = 1.0 + 2.6 * k;
	vec2 s = vec2(q.x < 0.0 ? q.x / stretch : q.x, q.y);
	float d = length(s);
	float n1 = nz(q * vec2(0.8, 1.2) + vec2(age * 1.6, seed));
	float n2 = nz(q * vec2(2.0, 2.8) + vec2(age * 3.4 + 0.3, seed * 1.7));
	float turb = n1 * 0.6 + n2 * 0.4;
	float rf = 0.3 * (0.75 + 1.15 * turb);
	float heat = clamp(1.0 - d / rf, 0.0, 1.0);
	vec3 c = mix(col_a * 0.45, col_a * 1.9, smoothstep(0.0, 0.5, heat));
	c = mix(c, col_b * 2.3, smoothstep(0.55, 0.95, heat));
	float body = smoothstep(0.0, 0.2, heat);
	float halo = exp(-d * d * 7.0) * 0.55;
	return c * body + col_a * halo;
}

// ---- wave: a slender crescent of energy with streaks, a bright rim and long trailing horns
vec3 k_wave(vec2 p) {
	float outer = length(vec2((p.x + 0.1) / 0.84, p.y / 0.98));
	float inner = length(vec2((p.x + 0.52) / 1.0, p.y / 0.96));
	float m_out = smoothstep(1.0, 0.92, outer);
	float m_in = smoothstep(0.94, 1.0, inner);
	float shape = m_out * m_in;
	float rim = smoothstep(0.7, 0.98, outer) * shape;
	float band_in = m_out * smoothstep(0.94, 1.0, inner) * (1.0 - smoothstep(1.0, 1.14, inner));
	float st = nz(vec2(p.x * 0.7 - age * 2.2, p.y * 7.0 + seed));
	float st2 = nz(vec2(p.x * 1.1 - age * 3.4, p.y * 15.0 + 3.0));
	float body = shape * (0.25 + 0.9 * st + 0.5 * st2);
	// streaks that run back from the horns
	float hy = abs(p.y);
	float hl = nz(vec2(p.x * 0.45 - age * 3.0, p.y * 12.0 + 7.0));
	float tail = smoothstep(0.35, 0.9, hy) * smoothstep(0.15, -0.9, p.x) * (1.0 - smoothstep(0.9, 1.0, hy)) * hl * hl * (1.0 - m_in * m_out * 0.0);
	float lead = exp(-pow((p.x - 0.68 + p.y * p.y * 0.5) * 9.0, 2.0)) * m_in * m_out;
	vec3 c = col_a * (body * 1.1 + band_in * 0.7) + col_b * (rim * rim * 1.3 + lead * 0.8);
	c += col_a * tail * 0.9;
	c += col_a * exp(-pow(max(outer - 1.0, 0.0) * 6.0, 2.0)) * 0.12 * (1.0 - m_out);
	return c;
}

// ---- bolt: a jagged streak of lightning with a hot head
vec3 k_bolt(vec2 p) {
	float jit = floor(age * 22.0);
	float x = (p.x + 1.0) * 5.0;
	float i = floor(x);
	float f = fract(x);
	float j0 = h11(i + jit * 7.13) * 2.0 - 1.0;
	float j1 = h11(i + 1.0 + jit * 7.13) * 2.0 - 1.0;
	float yc = mix(j0, j1, f) * 0.34 * smoothstep(-1.0, -0.6, p.x);
	float dy = (p.y - yc) * ext.y;
	float core = exp(-pow(dy / 0.028, 2.0));
	float glow = exp(-pow(dy / 0.17, 2.0)) * 0.45;
	// a forked side arc
	float x2 = (p.x + 1.0) * 9.0;
	float i2 = floor(x2);
	float y2 = mix(h11(i2 + jit * 3.1 + 40.0), h11(i2 + 1.0 + jit * 3.1 + 40.0), fract(x2)) * 2.0 - 1.0;
	float dy2 = (p.y - (yc * 0.6 + y2 * 0.22 + 0.2 * sin(jit))) * ext.y;
	float arc2 = exp(-pow(dy2 / 0.018, 2.0)) * smoothstep(-0.2, 0.2, p.x) * smoothstep(0.85, 0.3, p.x) * 0.8;
	float tailf = smoothstep(-1.0, -0.15, p.x);
	float hd = length(vec2((p.x - 0.62) * ext.x, p.y * ext.y));
	float head = exp(-pow(hd / 0.2, 2.0)) * 1.6 + exp(-pow(hd / 0.07, 2.0)) * 2.0;
	float fl = 0.8 + 0.2 * sin(age * 120.0);
	vec3 c = col_a * glow * tailf + mix(col_a, col_b, 0.85) * (core * 2.2 * tailf + arc2) + col_b * head;
	return c * fl;
}

// ---- orb: a glowing sphere with two tilted rings turning around it
vec3 k_orb(vec2 p) {
	float r = length(p);
	float body = smoothstep(0.38, 0.26, r);
	float core = exp(-pow(r / 0.2, 2.0));
	float n = nz(rot2(p, age * 2.0) * 1.8 + seed);
	vec3 c = col_a * body * (0.85 + 0.7 * n) + col_b * core * 3.0 + col_a * exp(-r * r * 6.0) * 0.5;
	for (int i = 0; i < 3; i++) {
		float fi = float(i);
		float a = age * (2.8 + 1.3 * fi) + fi * 2.1 + seed;
		vec2 pr = rot2(p, a);
		float sq = 2.6 + fi * 0.9;
		float rr = length(vec2(pr.x, pr.y * sq));
		float rad = 0.6 + fi * 0.06;
		float ring = exp(-pow((rr - rad) * 24.0, 2.0));
		float front = 0.62 + 0.38 * sin(atan(pr.y * sq, pr.x) + a);
		c += mix(col_a, col_b, 0.55) * ring * front * 1.5;
	}
	return c;
}

// ---- talisman: a paper charm with a glowing glyph, tumbling around its long axis
float glyph(vec2 g) {
	return fxglyph(g * 1.15, seed * 0.37 + 3.0);     // a real character (fx_han.gdshaderinc)
}
vec3 k_talisman(vec2 p) {
	float fc = cos(age * 11.0 + seed * 2.0);
	float w = max(abs(fc), 0.12);
	vec2 g = vec2(p.x / 0.84, p.y / (0.7 * w));
	float box = max(abs(g.x), abs(g.y * 1.0));
	float paper = smoothstep(1.0, 0.95, box);
	float border = smoothstep(0.82, 0.9, box) * paper;
	float gd = glyph(vec2(g.x, g.y * (fc < 0.0 ? -1.0 : 1.0)) * 1.0);
	float stroke = exp(-pow(gd / 0.05, 2.0)) * paper;
	float soft = exp(-pow(gd / 0.16, 2.0)) * paper;
	float back = fc < 0.0 ? 0.55 : 1.0;
	vec3 pcol = col_b * (0.17 + 0.05 * nz(g * 0.3 + seed));
	vec3 ink = mix(col_a, vec3(1.0, 0.4, 0.12), 0.5) * 3.4;
	vec3 c = pcol * paper * back;
	c = c + col_a * 1.1 * border;
	c += ink * stroke * back + col_a * soft * 0.35 * back;
	float halo = exp(-pow(length(max(abs(g) - vec2(1.0), vec2(0.0))) * 4.0, 2.0)) * (1.0 - paper) * (0.3 + 0.7 * w);
	c += col_a * halo * 0.4;
	float sparkle = pow(nz(p * 4.0 + vec2(age * 1.5, seed)), 7.0) * paper;
	return c + col_b * sparkle * 1.5;
}

// ---- blade: two curved blades spin around a hub, with a fading motion arc
vec3 k_blade(vec2 p) {
	float r = length(p);
	float th = atan(p.y, p.x);
	float a = age * 20.0 + seed;
	float rr = clamp((r - 0.16) / 0.66, 0.0, 1.0);
	float inside = step(0.16, r) * step(r, 0.82);
	vec3 c = vec3(0.0);
	for (int i = 0; i < 2; i++) {
		float rel = th - a - float(i) * 3.14159265 + 0.95 * rr;
		rel = mod(rel + 3.14159265, 6.2831853) - 3.14159265;
		float aw = mix(0.6, 0.015, pow(rr, 0.8));
		float body = smoothstep(0.0, -0.035, rel) * smoothstep(-aw - 0.03, -aw + 0.05, rel) * inside;
		float edge = exp(-pow(rel / 0.028, 2.0)) * inside * step(rel, 0.02) * (1.0 - rr * 0.3);
		float arc = exp(min(rel, 0.0) * 1.4) * step(rel, 0.0) * smoothstep(0.34, 0.6, r) * (1.0 - smoothstep(0.7, 0.86, r));
		c += col_a * (body * 0.8 + arc * 0.75) + col_b * (body * 0.5 + edge * 2.6);
	}
	float hub = smoothstep(0.17, 0.1, r);
	c += col_a * hub * 1.0 + col_b * exp(-pow(r / 0.07, 2.0)) * 1.5;
	c += col_a * exp(-pow((r - 0.84) * 14.0, 2.0)) * 0.1;
	return c;
}

// ---- ice: a faceted crystal that points along the flight, with frost glints
vec3 k_ice(vec2 p) {
	float x = p.x * ext.x;
	float y = p.y * ext.y;
	float hwm = 0.15;
	float xt = 0.66;
	float xb = -0.5;
	float hw = hwm;
	if (x > 0.16) {
		hw = hwm * (xt - x) / (xt - 0.16);
	} else if (x < xb + 0.1) {
		hw = hwm * (0.5 + 5.0 * (x - xb));
	}
	hw = max(hw, 0.0);
	float ay = abs(y);
	float inside = smoothstep(hw + 0.01, hw - 0.01, ay) * step(xb, x) * step(x, xt);
	float yy = y / max(hw, 0.001);
	float band = yy > 0.34 ? 1.0 : (yy < -0.34 ? 0.34 : 0.68);
	float seam = x < -0.2 ? 0.86 : (x < 0.16 ? 1.0 : 1.12);
	float lum = band * seam;
	float s1 = exp(-pow((yy - 0.34) * hw / 0.012, 2.0));
	float s2 = exp(-pow((yy + 0.34) * hw / 0.012, 2.0));
	float s3 = exp(-pow((x - 0.16) / 0.012, 2.0)) + exp(-pow((x + 0.2) / 0.012, 2.0)) * 0.7;
	float edge = smoothstep(hw - 0.025, hw, ay);
	vec3 c = mix(col_a * 1.0, col_b * 1.0, lum * lum * 0.6) * lum * 1.05;
	c += col_b * (s1 + s2 + s3 * 0.8) * 0.7;
	c += col_b * edge * 0.9;
	c *= inside;
	float gl = pow(nz(vec2(x * 2.6 - age * 0.5, y * 6.0 + seed)), 10.0) * inside;
	c += col_b * gl * 5.0;
	float halo = exp(-pow(max(ay - hw, 0.0) / 0.1, 2.0)) * exp(-pow((x - 0.05) / 0.8, 2.0)) * 0.3;
	float tail = exp(-pow(y / 0.04, 2.0)) * smoothstep(xb - 0.02, -1.0, x) * step(x, xb) * 0.6;
	return c + col_a * (halo + tail);
}

// ---- petals: eight petals tumble around a pink glow
vec3 k_petals(vec2 p) {
	vec3 c = col_a * exp(-dot(p, p) * 7.0) * 0.5;
	for (int i = 0; i < 8; i++) {
		float fi = float(i);
		float ph = h11(fi + 1.0) * 6.2831853;
		float w = (0.8 + h11(fi + 9.0) * 1.1) * (h11(fi + 17.0) > 0.5 ? 1.0 : -1.0);
		float orb = ph + age * w * 2.2;
		float rad = 0.16 + 0.38 * h11(fi + 5.0);
		vec2 ctr = vec2(cos(orb), sin(orb)) * rad * vec2(1.0, 0.8);
		float ang = h11(fi + 23.0) * 6.2831853 + age * (2.0 + h11(fi + 31.0) * 4.0) * w;
		float flipc = 0.25 + 0.75 * abs(cos(age * (3.0 + h11(fi + 41.0) * 3.0) + fi));
		vec2 lp = rot2(p - ctr, ang);
		lp.y /= flipc;
		lp *= 4.2;
		float u = lp.x * 0.5 + 0.5;
		float hw = 0.5 * pow(max(sin(clamp(u, 0.0, 1.0) * 3.14159265), 0.0), 0.7) * (0.55 + 0.45 * u);
		float notch = smoothstep(0.88, 1.0, u) * smoothstep(0.0, 0.14, abs(lp.y));
		float in_p = smoothstep(hw + 0.07, hw - 0.04, abs(lp.y)) * step(0.0, u) * step(u, 1.0) * (1.0 - notch * 0.5);
		vec3 pc = mix(col_a * 1.1, col_b * 1.0, smoothstep(0.1, 1.0, u) * 0.7 + 0.2 * abs(lp.y));
		c += pc * in_p * (0.75 + 0.3 * flipc);
	}
	return c;
}

// ---- spear: a long thrown spear with a steel head, a red tassel and a speed streak
vec3 k_spear(vec2 p) {
	float m = p.x * ext.x;
	float w = p.y * ext.y;
	float aw = abs(w);
	vec3 c = vec3(0.0);
	float shaft = smoothstep(0.034, 0.024, aw) * step(-1.25, m) * step(m, 1.0);
	c += vec3(0.75, 0.42, 0.16) * shaft * (0.7 + 0.5 * smoothstep(0.015, 0.0, aw));
	float hu = (m - 0.96) / 0.5;
	float hw = 0.105 * pow(sin(clamp(hu, 0.0, 1.0) * 3.14159265), 0.9) * (1.0 - hu * 0.1);
	float head = smoothstep(hw + 0.008, hw - 0.008, aw) * step(0.0, hu) * step(hu, 1.0);
	float rid = exp(-pow(w / 0.012, 2.0));
	c += col_b * 1.7 * head * (0.5 + 0.9 * rid + 0.5 * smoothstep(0.0, 0.06, hw - aw));
	c += col_b * exp(-pow((m - 1.5) / 0.05, 2.0)) * exp(-pow(w / 0.025, 2.0)) * 2.5;
	float tas = length(vec2((m - 0.9) / 0.11, (w + 0.012 * sin(age * 40.0 + m * 30.0)) / (0.08 + 0.03 * sin(age * 30.0 + m * 9.0))));
	c += vec3(1.0, 0.16, 0.08) * smoothstep(1.0, 0.4, tas) * 1.7;
	float streak = exp(-pow(w / 0.025, 2.0)) * smoothstep(-1.2, -1.9, m) * 0.0 + exp(-pow(w / 0.03, 2.0)) * smoothstep(-0.9, -1.9, m) * 0.8 * step(m, -1.0) + exp(-pow(w / 0.13, 2.0)) * smoothstep(0.4, -1.9, m) * 0.22;
	streak *= 0.7 + 0.3 * nz(vec2(m * 2.0 + age * 5.0, seed));
	return c + col_a * streak;
}

// ---- boomerang: a big angled blade that spins, with three ghosts of itself
float arm(vec2 p, vec2 a, vec2 b, float r0, float r1) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	float rad = mix(r0, r1, h);
	return (length(pa - ba * h) - rad) / rad;
}
// Negative inside. u gives the position along the blade (0 elbow, 1 tip) for shading.
float boom_d(vec2 p, out float u) {
	vec2 e = vec2(-0.3, 0.0);
	vec2 t1 = e + vec2(cos(0.95), sin(0.95)) * 0.98;
	vec2 t2 = e + vec2(cos(-0.95), sin(-0.95)) * 0.98;
	float d1 = arm(p, e, t1, 0.13, 0.05);
	float d2 = arm(p, e, t2, 0.13, 0.05);
	u = clamp(length(p - e) / 1.0, 0.0, 1.0);
	return min(d1, d2);
}
vec3 k_boomerang(vec2 p) {
	vec3 c = vec3(0.0);
	float a0 = age * 12.0 + seed;
	for (int i = 0; i < 4; i++) {
		float fi = float(i);
		vec2 pr = rot2(p, a0 - fi * 0.4);
		float u;
		float d = boom_d(pr, u);
		float s = smoothstep(0.03, -0.03, d);
		float k = i == 0 ? 1.0 : 0.42 / (fi * fi * 0.7 + 0.6);
		float rim = smoothstep(-0.45, 0.0, d);
		vec3 body = mix(col_a * 0.8, col_b * 1.1, rim * 0.85);
		body += col_a * 0.5 * (1.0 - u);
		c += body * s * k;
	}
	c += col_a * exp(-pow((length(p) - 0.66) * 8.0, 2.0)) * 0.1;
	return c;
}

void fragment() {
	vec2 p = vq;
	vec3 c = vec3(0.0);
	if (kind == 1) {
		c = k_wave(p);
	} else if (kind == 2) {
		c = k_fireball(p);
	} else if (kind == 4) {
		c = k_bolt(p);
	} else if (kind == 5) {
		c = k_orb(p);
	} else if (kind == 6) {
		c = k_talisman(p);
	} else if (kind == 7) {
		c = k_blade(p);
	} else if (kind == 8) {
		c = k_ice(p);
	} else if (kind == 10) {
		c = k_petals(p);
	} else if (kind == 13) {
		c = k_spear(p);
	} else {
		c = k_boomerang(p);
	}
	ALBEDO = c * intensity * fade * vcam;
	ALPHA = 1.0;
}
