shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Projectile heads with a solid body (alpha blend): tornado 3, water 9, meteor 12.
// col_a is the body, col_b the highlight and col_c the dark side (rock, dust, deep water).
#include "res://shaders/fx_proj_head.gdshaderinc"
uniform vec3 col_c : source_color = vec3(0.08, 0.06, 0.05);

// ---- tornado: an upright funnel, narrow at the foot, with spiral bands and dust at the ground
vec4 k_tornado(vec2 p) {
	float h = p.y * 0.5 + 0.5;
	float rad = mix(0.12, 0.92, pow(h, 1.2));
	rad *= 1.0 + 0.06 * sin(h * 8.0 + age * 5.0 + seed);
	float ax = p.x / max(rad, 0.01);
	float inside = step(abs(ax), 1.0);
	float ang = asin(clamp(ax, -1.0, 1.0));
	float ph = ang * 1.6 + h * 10.0 - age * 12.0;
	float band = 0.5 + 0.5 * sin(ph);
	float n = nz(vec2(ang * 0.8 + age * 1.4, h * 2.2 + seed));
	float dens = (0.3 + 0.7 * band) * (0.45 + 0.9 * n);
	float edge = smoothstep(1.0, 0.65, abs(ax));
	float env = smoothstep(0.0, 0.08, h) * (1.0 - 0.95 * smoothstep(0.62, 1.0, h));
	float a = inside * edge * dens * env * 0.85;
	vec3 c = mix(col_c, col_a, 0.4 + 0.6 * band) + col_b * pow(abs(ax), 3.0) * 0.5 * band;
	// the dust skirt at the ground
	float foot = exp(-pow(h / 0.09, 2.0)) * exp(-pow(p.x / 0.95, 2.0));
	float fn = nz(vec2(p.x * 1.6 + age * 0.8, h * 3.0 + seed + 3.0));
	vec3 dust = mix(col_c * 1.8, col_a * 0.7, 0.3);
	float fa = foot * (0.4 + 0.7 * fn) * 0.7;
	// flying bits in the funnel
	float bits = pow(nz(vec2(ang * 1.2 - age * 3.2, h * 6.0 + seed)), 11.0) * inside * 2.2 * env;
	c = mix(c, dust, clamp(fa / max(fa + a, 0.001), 0.0, 1.0));
	a = clamp(a + fa * (1.0 - a), 0.0, 1.0);
	c += col_b * bits;
	return vec4(c, a);
}

// ---- water: a rolling blob with a wobbling skin, a highlight and drops around it
vec4 k_water(vec2 p) {
	float th = atan(p.y, p.x);
	float wob = 1.0 + 0.09 * sin(th * 3.0 + age * 9.0) + 0.05 * sin(th * 5.0 - age * 13.0 + 1.3);
	float r = length(p) / wob;
	float R = 0.46;
	float body = smoothstep(R, R - 0.03, r);
	vec3 nrm = vec3(p / R, sqrt(max(1.0 - dot(p, p) / (R * R), 0.0)));
	float fres = pow(1.0 - nrm.z, 1.8);
	vec2 rp = rot2(p, age * 3.5);
	float cau = nz(rp * 1.7 + vec2(age * 0.25, seed));
	float cau2 = nz(rot2(p, -age * 2.1) * 3.1 + vec2(0.0, age * 0.3));
	float lines = pow(1.0 - abs(2.0 * cau - 1.0), 5.0);
	vec3 c = mix(col_a * 0.85, col_c, fres * 0.8);
	c += col_b * (lines * 0.5 + cau2 * 0.12);
	float spec = exp(-pow(length(p - vec2(-0.14, 0.17)) / 0.075, 2.0));
	float spec2 = exp(-pow(length(p - vec2(0.17, -0.2)) / 0.05, 2.0)) * 0.5;
	c += vec3(1.0) * (spec * 1.6 + spec2);
	c += col_b * smoothstep(0.55, 1.0, fres) * 0.5;
	float a = body * mix(0.62, 0.95, fres);
	// drops flying around the blob
	for (int i = 0; i < 5; i++) {
		float fi = float(i);
		float ang = h11(fi + 2.0) * 6.2831853 + age * (2.2 + h11(fi + 6.0) * 2.0);
		float orad = 0.62 + 0.12 * sin(age * 4.0 + fi * 2.0);
		vec2 dc = vec2(cos(ang), sin(ang)) * orad;
		float dr = 0.045 + 0.03 * h11(fi + 10.0);
		float dd = length(p - dc) / dr;
		float dm = smoothstep(1.0, 0.7, dd);
		c = mix(c, mix(col_a, col_b, 0.55) * 1.2, dm * (1.0 - a));
		a = max(a, dm * 0.85);
	}
	return vec4(c, a);
}

// ---- meteor: a lumpy dark rock with glowing cracks inside a ragged fire that streams back
vec4 k_meteor(vec2 p) {
	float k;
	vec2 q = to_flight(p, k);
	float stretch = 1.0 + 2.6 * k;
	vec2 s = vec2(q.x < 0.0 ? q.x / stretch : q.x, q.y);
	float d = length(s);
	float n1 = nz(q * vec2(0.8, 1.2) + vec2(age * 1.5, seed));
	float n2 = nz(q * vec2(2.0, 2.8) + vec2(age * 3.2 + 0.3, seed * 1.7));
	float turb = n1 * 0.6 + n2 * 0.4;
	float rf = 0.34 * (0.7 + 1.2 * turb);
	float heat = clamp(1.0 - d / rf, 0.0, 1.0);
	vec3 fire = mix(col_a * 0.7, col_a * 1.7, smoothstep(0.0, 0.5, heat));
	fire = mix(fire, col_b * 2.2, smoothstep(0.55, 0.95, heat));
	float fa = smoothstep(0.0, 0.3, heat) * 0.92;
	// the rock: a lumpy sphere lit from the front, with a hot rim and a few cracks
	float th = atan(q.y, q.x);
	float lump = nz(vec2(cos(th), sin(th)) * 0.45 + seed);
	float R = 0.31 * (0.85 + 0.3 * lump);
	float rr = length(q);
	float rock = smoothstep(R, R - 0.018, rr);
	vec3 nrm = vec3(q / R, sqrt(max(1.0 - dot(q, q) / (R * R), 0.0)));
	float lit = clamp(dot(nrm, normalize(vec3(0.7, 0.35, 0.65))), 0.0, 1.0);
	float tex = nz(q * 4.5 + seed);
	float cr = 1.0 - abs(2.0 * nz(q * 2.4 + vec2(seed * 3.0, 1.7)) - 1.0);
	float cracks = smoothstep(0.9, 0.98, cr) * (1.0 - lit * 0.5);
	vec3 rc = col_c * (0.35 + 1.5 * lit) * (0.7 + 0.6 * tex);
	rc += col_a * 1.6 * cracks;
	rc += col_a * 1.3 * pow(1.0 - nrm.z, 2.5);
	vec3 c = mix(fire, rc, rock);
	float a = max(fa, rock);
	return vec4(c, a);
}

void fragment() {
	vec2 p = vq;
	vec4 r = vec4(0.0);
	if (kind == 3) {
		r = k_tornado(p);
	} else if (kind == 9) {
		r = k_water(p);
	} else {
		r = k_meteor(p);
	}
	ALBEDO = r.rgb * intensity;
	ALPHA = clamp(r.a * fade * vcam, 0.0, 1.0);
}
