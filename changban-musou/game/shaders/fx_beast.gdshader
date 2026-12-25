shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Spirit beast sprites drawn as signed distance fields: heads, a wing, silhouettes, a moon, claw slashes, a ring.
// A camera facing quad. Local sprite space is -1..1, +x is the facing direction, +y is up.
// kind: 0 dragon head, 1 tiger head (front), 2 phoenix head, 3 wolf, 4 crane, 5 serpent head, 6 phoenix wing,
//       7 moon, 8 claws, 9 ring, 10 orb
// `face` mirrors the sprite (-1 faces left), `tilt` rotates it (radians, flap angle for wings),
// `phase` animates the shape (flap, pose, reveal, ring radius), `open` opens the mouth.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int kind = 0;
uniform vec3 col_a : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 col_b : source_color = vec3(1.0, 0.7, 0.3);
uniform vec3 col_c : source_color = vec3(1.0, 0.35, 0.08);
uniform float intensity = 1.0;
uniform float fade = 1.0;
uniform float face = 1.0;
uniform float tilt = 0.0;
uniform float phase = 0.0;
uniform float open = 0.0;
uniform float seed = 0.0;
uniform float t = 0.0;
uniform float age = 0.0;
varying vec2 lp;
varying float cam_fade;

void vertex() {
	vec3 center = MODEL_MATRIX[3].xyz;
	float sx = length(MODEL_MATRIX[0].xyz);
	float sy = length(MODEL_MATRIX[1].xyz);
	vec3 fw = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), fw));
	vec3 up = cross(fw, side);
	vec2 q = vec2(UV.x * 2.0 - 1.0, 1.0 - UV.y * 2.0);
	lp = q;
	float a = tilt * face;
	vec2 m = vec2(q.x * face, q.y);
	vec2 r = vec2(cos(a) * m.x - sin(a) * m.y, sin(a) * m.x + cos(a) * m.y);
	vec3 wp = center + (side * r.x * sx + up * r.y * sy) * 0.5;
	cam_fade = smoothstep(1.2, 4.0, distance(center, CAMERA_POSITION_WORLD));
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

// ---- 2D shapes
vec2 rot(vec2 p, float a) {
	float c = cos(a);
	float s = sin(a);
	return vec2(c * p.x - s * p.y, s * p.x + c * p.y);
}
float sd_ell(vec2 p, vec2 c, vec2 r) {
	vec2 q = p - c;
	float k0 = length(q / r);
	float k1 = length(q / (r * r));
	return k0 * (k0 - 1.0) / max(k1, 0.0001);
}
float sd_cap(vec2 p, vec2 a, vec2 b, float ra, float rb) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / max(dot(ba, ba), 0.00001), 0.0, 1.0);
	return length(pa - ba * h) - mix(ra, rb, h);
}
float sd_tri(vec2 p, vec2 a, vec2 b, vec2 c) {
	vec2 e0 = b - a;
	vec2 e1 = c - b;
	vec2 e2 = a - c;
	vec2 v0 = p - a;
	vec2 v1 = p - b;
	vec2 v2 = p - c;
	vec2 pq0 = v0 - e0 * clamp(dot(v0, e0) / dot(e0, e0), 0.0, 1.0);
	vec2 pq1 = v1 - e1 * clamp(dot(v1, e1) / dot(e1, e1), 0.0, 1.0);
	vec2 pq2 = v2 - e2 * clamp(dot(v2, e2) / dot(e2, e2), 0.0, 1.0);
	float s = sign(e0.x * e2.y - e0.y * e2.x);
	vec2 d = min(min(vec2(dot(pq0, pq0), s * (v0.x * e0.y - v0.y * e0.x)),
			vec2(dot(pq1, pq1), s * (v1.x * e1.y - v1.y * e1.x))),
			vec2(dot(pq2, pq2), s * (v2.x * e2.y - v2.y * e2.x)));
	return -sqrt(d.x) * sign(d.y);
}
float smin(float a, float b, float k) {
	float h = max(k - abs(a - b), 0.0) / k;
	return min(a, b) - h * h * k * 0.25;
}
// A smooth tapered curve: quadratic bezier a-b-c, radius ra at a and rc at c.
float sd_bez(vec2 p, vec2 a, vec2 b, vec2 c, float ra, float rc) {
	float d = 1000.0;
	vec2 prev = a;
	for (int i = 1; i <= 8; i++) {
		float u = float(i) / 8.0;
		vec2 q = mix(mix(a, b, u), mix(b, c, u), u);
		d = min(d, sd_cap(p, prev, q, mix(ra, rc, float(i - 1) / 8.0), mix(ra, rc, u)));
		prev = q;
	}
	return d;
}
// Cubic bezier a-b-c-d.
float sd_cub(vec2 p, vec2 a, vec2 b, vec2 c, vec2 e, float ra, float re) {
	float d = 1000.0;
	vec2 prev = a;
	for (int i = 1; i <= 10; i++) {
		float u = float(i) / 10.0;
		vec2 ab = mix(a, b, u);
		vec2 bc = mix(b, c, u);
		vec2 ce = mix(c, e, u);
		vec2 q = mix(mix(ab, bc, u), mix(bc, ce, u), u);
		d = min(d, sd_cap(p, prev, q, mix(ra, re, float(i - 1) / 10.0), mix(ra, re, u)));
		prev = q;
	}
	return d;
}
float mk(float d, float w) {
	return smoothstep(w, -w * 0.3, d);
}

// Every kind returns (distance, hot detail 0..1, cut-out 0..1, heat 0..1).

vec4 k_dragon(vec2 p) {
	float wv = sin(age * 4.0) * 0.03;
	float skull = sd_ell(p, vec2(-0.2, 0.06), vec2(0.34, 0.3));
	float up_j = sd_cub(p, vec2(-0.08, 0.15), vec2(0.22, 0.17), vec2(0.5, 0.1), vec2(0.8, 0.2), 0.2, 0.08);
	float nose = length(p - vec2(0.82, 0.24)) - 0.095;
	float brow = sd_bez(p, vec2(-0.02, 0.28), vec2(0.2, 0.37), vec2(0.5, 0.27), 0.075, 0.03);
	vec2 hj = vec2(-0.1, -0.08);
	vec2 pj = rot(p - hj, open * 0.62) + hj;
	float jaw = sd_cub(pj, vec2(-0.12, -0.12), vec2(0.18, -0.3), vec2(0.5, -0.27), vec2(0.74, -0.12), 0.13, 0.04);
	float head = smin(smin(skull, up_j, 0.1), smin(nose, brow, 0.06), 0.06);
	float d = smin(head, jaw, 0.03);
	// antlers sweep back
	float h1 = sd_cub(p, vec2(-0.26, 0.3), vec2(-0.34, 0.62), vec2(-0.62, 0.5), vec2(-0.9, 0.74), 0.075, 0.01);
	float h2 = sd_bez(p, vec2(-0.45, 0.52), vec2(-0.5, 0.78), vec2(-0.66, 0.9), 0.04, 0.006);
	float h3 = sd_bez(p, vec2(-0.1, 0.34), vec2(-0.1, 0.56), vec2(-0.28, 0.72), 0.05, 0.006);
	d = min(d, min(h1, min(h2, h3)));
	// flame mane streams back from the neck
	for (int i = 0; i < 3; i++) {
		float fi = float(i);
		float w2 = sin(age * 5.0 + fi * 2.0) * 0.05;
		float m = sd_cub(p, vec2(-0.4, 0.1 - fi * 0.14), vec2(-0.6, 0.18 - fi * 0.16 + w2), vec2(-0.78, -0.02 - fi * 0.2 - w2), vec2(-1.0, 0.02 - fi * 0.3 + w2 * 2.0), 0.09, 0.004);
		d = min(d, m);
	}
	// whiskers and beard flow back
	float w1 = sd_cub(p, vec2(0.58, 0.02), vec2(0.5, -0.4 + wv), vec2(0.0, -0.5 - wv), vec2(-0.5, -0.72 + wv), 0.018, 0.004);
	float w2b = sd_cub(p, vec2(0.7, 0.1), vec2(0.8, -0.35 - wv), vec2(0.35, -0.8), vec2(-0.2, -0.92 - wv), 0.016, 0.004);
	float beard = sd_bez(p, vec2(0.3, -0.26), vec2(0.28, -0.5), vec2(0.1, -0.62), 0.03, 0.004);
	d = min(d, min(w1, min(w2b, beard)) + 0.004);
	float whisk = mk(min(w1, min(w2b, beard)), 0.012);
	// fangs
	float f1 = sd_tri(p, vec2(0.52, 0.0), vec2(0.6, 0.0), vec2(0.58, -0.17));
	float f2 = sd_tri(p, vec2(0.34, 0.01), vec2(0.4, 0.01), vec2(0.38, -0.12));
	vec2 pl = pj;
	float f3 = sd_tri(pl, vec2(0.5, -0.14), vec2(0.56, -0.14), vec2(0.54, -0.01));
	float fang = mk(min(f1, min(f2, f3)), 0.01);
	// mouth line, eye, nostril
	float mline = mk(abs(p.y - (0.02 - (p.x - 0.2) * 0.12)) - 0.006, 0.01) * step(0.0, p.x) * step(p.x, 0.74) * (1.0 - open);
	float eye = mk(length((p - vec2(0.16, 0.15)) * vec2(1.0, 1.4)) - 0.055, 0.03);
	float slit = mk(abs(p.x - 0.16 - (p.y - 0.15) * 0.1) - 0.012, 0.01) * step(abs(p.y - 0.15), 0.06);
	float nos = mk(length(p - vec2(0.86, 0.27)) - 0.022, 0.02);
	float hot = max(max(eye * (1.0 - slit * 0.85), nos * 0.7), max(fang * 0.95, whisk * 0.85));
	float cut = mline * 0.6;
	float heat = clamp(0.55 + p.x * 0.4 - p.y * 0.15, 0.0, 1.0);
	return vec4(d, hot, cut, heat);
}

vec4 k_tiger(vec2 p) {
	float ax = abs(p.x);
	vec2 q = vec2(ax, p.y);
	float skull = sd_ell(q, vec2(0.0, 0.02), vec2(0.62, 0.5));
	float cheek = sd_ell(q, vec2(0.42, -0.2), vec2(0.34, 0.26));
	float ear = length(q - vec2(0.5, 0.46)) - 0.18;
	float d = smin(smin(skull, cheek, 0.12), ear, 0.05);
	float fur = sd_ell(q, vec2(0.0, -0.18), vec2(0.8, 0.6));
	float furn = (texture(noise, vec2(atan(p.y + 0.18, p.x) * 0.8 + seed, age * 0.2)).r - 0.5) * 0.12;
	d = min(d, fur + 0.06 + furn);
	float mo = 0.05 + open * 0.22;
	float mouth = sd_ell(q, vec2(0.0, -0.32 - mo * 0.4), vec2(0.3 + open * 0.05, mo));
	float upf = sd_tri(q, vec2(0.12, -0.3), vec2(0.2, -0.3), vec2(0.15, -0.3 - 0.18 - open * 0.1));
	float lof = sd_tri(q, vec2(0.1, -0.33 - mo * 1.6), vec2(0.18, -0.33 - mo * 1.6), vec2(0.14, -0.33 - mo * 1.6 + 0.13));
	float tongue = sd_ell(q, vec2(0.0, -0.33 - mo * 1.3), vec2(0.15, mo * 0.5));
	float nose = sd_tri(q, vec2(-0.1, -0.06), vec2(0.1, -0.06), vec2(0.0, -0.17));
	float eye = smoothstep(0.1, 0.05, length((q - vec2(0.27, 0.14)) * vec2(1.0, 1.9)));
	float st = 0.0;
	st = max(st, mk(sd_cap(q, vec2(0.04, 0.5), vec2(0.04, 0.24), 0.028, 0.006), 0.03));
	st = max(st, mk(sd_cap(q, vec2(0.18, 0.46), vec2(0.14, 0.27), 0.024, 0.006), 0.03));
	st = max(st, mk(sd_cap(q, vec2(0.62, 0.0), vec2(0.45, 0.04), 0.03, 0.006), 0.03));
	st = max(st, mk(sd_cap(q, vec2(0.66, -0.1), vec2(0.5, -0.08), 0.03, 0.006), 0.03));
	st = max(st, mk(sd_cap(q, vec2(0.62, -0.2), vec2(0.48, -0.15), 0.028, 0.006), 0.03));
	float brow = mk(sd_cap(q, vec2(0.12, 0.27), vec2(0.42, 0.2), 0.018, 0.03), 0.03);
	float whisk = mk(sd_bez(q, vec2(0.3, -0.22), vec2(0.75, -0.14), vec2(0.98, -0.3), 0.01, 0.003), 0.012);
	float earin = mk(length(q - vec2(0.5, 0.46)) - 0.09, 0.02);
	float hot = max(eye, max(step(upf, 0.0) * 0.9, max(step(lof, 0.0) * 0.8, whisk * 0.7)));
	float cut = max(smoothstep(0.02, -0.01, mouth) * 0.95, max(st * 0.85, max(brow * 0.8, earin * 0.6)));
	hot = max(hot, smoothstep(0.02, -0.01, nose) * 0.8);
	hot = max(hot, smoothstep(0.02, -0.01, tongue) * smoothstep(0.02, -0.01, mouth) * 0.5);
	float heat = clamp(0.4 + p.y * 0.4, 0.0, 1.0);
	return vec4(d, hot, cut, heat);
}

vec4 k_phoenix_head(vec2 p) {
	float head = length((p - vec2(0.0, 0.06)) * vec2(1.0, 1.08)) - 0.23;
	float neck = sd_cub(p, vec2(-0.04, -0.02), vec2(-0.26, -0.18), vec2(-0.28, -0.5), vec2(-0.6, -0.8), 0.15, 0.03);
	float beak = sd_bez(p, vec2(0.15, 0.1), vec2(0.5, 0.15), vec2(0.5, -0.1), 0.1, 0.008);
	float beak2 = sd_bez(p, vec2(0.14, -0.03), vec2(0.34, -0.03), vec2(0.4, -0.08), 0.06, 0.006);
	float d = smin(head, neck, 0.12);
	d = min(d, min(beak, beak2));
	// crest: three plumes that curl back
	float c1 = sd_cub(p, vec2(-0.08, 0.24), vec2(-0.12, 0.62), vec2(-0.5, 0.78), vec2(-0.92, 0.5), 0.06, 0.004);
	float c2 = sd_cub(p, vec2(0.0, 0.26), vec2(0.02, 0.72), vec2(-0.3, 0.96), vec2(-0.78, 0.9), 0.055, 0.004);
	float c3 = sd_cub(p, vec2(-0.14, 0.2), vec2(-0.32, 0.42), vec2(-0.62, 0.36), vec2(-0.96, 0.14), 0.055, 0.004);
	float tf1 = length(p - vec2(-0.92, 0.5)) - 0.05;
	float tf2 = length(p - vec2(-0.78, 0.9)) - 0.05;
	float tf3 = length(p - vec2(-0.96, 0.14)) - 0.05;
	d = min(d, min(min(c1, min(c2, c3)), min(tf1, min(tf2, tf3))));
	// cheek plume and neck feathers
	d = min(d, sd_bez(p, vec2(-0.1, -0.05), vec2(-0.4, -0.02), vec2(-0.7, -0.12), 0.07, 0.005));
	d = min(d, sd_bez(p, vec2(-0.22, -0.2), vec2(-0.5, -0.2), vec2(-0.78, -0.36), 0.06, 0.004));
	d = min(d, sd_bez(p, vec2(-0.27, -0.38), vec2(-0.55, -0.4), vec2(-0.86, -0.58), 0.05, 0.004));
	float eye = mk(length(p - vec2(0.07, 0.1)) - 0.04, 0.03);
	float line = mk(abs(p.y + 0.0 - (p.x - 0.15) * 0.0) - 0.006, 0.01) * step(0.16, p.x) * step(p.x, 0.36);
	float hot = max(eye, 0.0);
	float cut = line * 0.8;
	float heat = clamp(0.8 + p.x * 0.3 - length(p) * 0.2, 0.0, 1.0);
	return vec4(d, hot, cut, heat);
}

vec4 k_wolf(vec2 p) {
	// pose 0 howling on the ground, 1 leaping
	float k = clamp(phase, 0.0, 1.0);
	vec2 hip = mix(vec2(-0.32, -0.1), vec2(-0.5, 0.0), k);
	vec2 sho = mix(vec2(0.14, -0.05), vec2(0.34, 0.08), k);
	vec2 nec = mix(vec2(0.3, 0.3), vec2(0.58, 0.2), k);
	float torso = sd_cap(p, hip, sho, 0.15, 0.19);
	float chest = sd_ell(p, sho + vec2(0.02, -0.04), vec2(0.2, 0.2));
	float neck = sd_cap(p, sho + vec2(0.04, 0.05), nec, 0.14, 0.095);
	float ang = mix(1.2, 0.2, k);
	vec2 sd = vec2(cos(ang), sin(ang));
	vec2 pd = vec2(-sd.y, sd.x);
	vec2 hc = nec + sd * 0.05;
	float skull = length(p - hc) - 0.115;
	float sn = sd_cap(p, hc, hc + sd * 0.3, 0.085, 0.04);
	float jaw = sd_cap(p, hc - pd * 0.03, hc + sd * 0.25 - pd * (0.04 + open * 0.08), 0.05, 0.022);
	float ear = sd_tri(p, hc - sd * 0.0 + pd * 0.08, hc - sd * 0.12 + pd * 0.2, hc - sd * 0.2 + pd * 0.03);
	float ear2 = sd_tri(p, hc + pd * 0.0 - pd * 0.07, hc - sd * 0.16 - pd * 0.14, hc - sd * 0.22 - pd * 0.0);
	float d = smin(smin(torso, chest, 0.1), neck, 0.1);
	d = smin(d, skull, 0.06);
	d = min(d, min(min(sn, jaw), min(ear, ear2)));
	vec2 fl1 = mix(sho + vec2(0.04, -0.46), sho + vec2(0.42, -0.2), k);
	vec2 fl2 = mix(sho + vec2(-0.1, -0.44), sho + vec2(0.3, -0.34), k);
	vec2 hl1 = mix(hip + vec2(-0.1, -0.42), hip + vec2(-0.46, -0.2), k);
	vec2 hl2 = mix(hip + vec2(0.06, -0.4), hip + vec2(-0.32, -0.34), k);
	d = min(d, sd_cap(p, sho + vec2(0.03, -0.1), fl1, 0.07, 0.03));
	d = min(d, sd_cap(p, sho + vec2(-0.05, -0.1), fl2, 0.065, 0.028));
	d = min(d, sd_cap(p, hip + vec2(-0.02, -0.05), hl1, 0.095, 0.03));
	d = min(d, sd_cap(p, hip + vec2(0.05, -0.05), hl2, 0.085, 0.028));
	vec2 t0 = hip + vec2(-0.08, 0.02);
	vec2 t1 = mix(t0 + vec2(-0.22, -0.2), t0 + vec2(-0.3, 0.05), k);
	vec2 t2 = mix(t0 + vec2(-0.32, -0.36), t0 + vec2(-0.6, 0.02), k);
	d = min(d, sd_bez(p, t0, t1, t2, 0.075, 0.015));
	float eye = mk(length(p - (hc + sd * 0.1 + pd * 0.04)) - 0.022, 0.02);
	float heat = clamp(0.5 + p.y * 0.4, 0.0, 1.0);
	return vec4(d, eye, 0.0, heat);
}

vec4 k_crane(vec2 p) {
	// a crane in flight, seen from the side. phase = wing flap, -1 down .. 1 up
	float fl = clamp(phase, -1.0, 1.0);
	float body = sd_cap(p, vec2(-0.26, -0.03), vec2(0.18, 0.0), 0.06, 0.088);
	float tailf = sd_tri(p, vec2(-0.24, -0.0), vec2(-0.24, -0.08), vec2(-0.56, -0.13));
	vec2 n3 = vec2(0.76, 0.1);
	float neck = sd_cub(p, vec2(0.14, 0.02), vec2(0.4, 0.0), vec2(0.5, 0.2), n3, 0.05, 0.024);
	float head = length(p - n3) - 0.036;
	float beak = sd_cap(p, n3, n3 + vec2(0.22, -0.035), 0.02, 0.004);
	float d = smin(smin(body, neck, 0.04), head, 0.03);
	d = min(d, min(beak, tailf));
	float lg1 = sd_bez(p, vec2(-0.24, -0.06), vec2(-0.6, -0.1), vec2(-0.98, -0.2), 0.014, 0.005);
	float lg2 = sd_bez(p, vec2(-0.22, -0.04), vec2(-0.6, -0.04), vec2(-0.96, -0.08), 0.012, 0.005);
	d = min(d, min(lg1, lg2));
	// two wings turn about the shoulder; the far one moves less and is dimmer
	vec2 sh = vec2(-0.04, 0.05);
	float wing = 1000.0;
	for (int w = 0; w < 2; w++) {
		float fw = float(w);
		float a = mix(-0.9, 1.45, (fl * (1.0 - fw * 0.25) + 1.0) * 0.5) + fw * 0.12;
		vec2 q = rot(p - sh, -a);
		float sc = 1.0 - fw * 0.22;
		float s = clamp(sin(a) * 3.0, -1.0, 1.0);
		float arm = sd_bez(q, vec2(0.0, 0.0), vec2(0.3 * sc, 0.06 * s), vec2(0.62 * sc, 0.0), 0.05, 0.024);
		float wf = arm;
		for (int i = 0; i < 11; i++) {
			float fi = float(i);
			float u = fi / 10.0;
			vec2 s0 = vec2(0.1 + u * 0.52, 0.0) * sc;
			float an = s * mix(1.75, 1.05, u);
			vec2 dv = vec2(cos(an), sin(an));
			float ln = (0.3 + 0.32 * sin(u * 2.2 + 0.25)) * sc;
			wf = min(wf, sd_cap(q, s0, s0 + dv * ln, 0.055, 0.007));
		}
		wing = min(wing, wf + fw * 0.012);
	}
	d = min(d, wing);
	float eye = mk(length(p - n3 - vec2(0.01, 0.008)) - 0.011, 0.01);
	float cap = mk(length(p - n3 - vec2(-0.015, 0.03)) - 0.02, 0.015);
	float hot = max(eye, cap * 0.0);
	float heat = clamp(0.55 + p.y * 0.8, 0.0, 1.0);
	return vec4(d, hot, 0.0, heat);
}

vec4 k_serpent(vec2 p) {
	vec2 hj = vec2(-0.12, -0.02);
	vec2 pj = rot(p - hj, open * 0.55) + hj;
	float cheek = length((p - vec2(-0.12, 0.02)) * vec2(1.0, 1.1)) - 0.27;
	float up_j = sd_bez(p, vec2(-0.1, 0.12), vec2(0.32, 0.2), vec2(0.72, 0.02), 0.2, 0.065);
	float low = sd_bez(pj, vec2(-0.1, -0.1), vec2(0.28, -0.22), vec2(0.64, -0.06), 0.14, 0.045);
	float neck = sd_cub(p, vec2(-0.1, 0.0), vec2(-0.45, -0.08), vec2(-0.55, -0.45), vec2(-0.95, -0.7), 0.2, 0.12);
	float d = smin(smin(cheek, up_j, 0.1), low, 0.04);
	d = smin(d, neck, 0.12);
	// brow ridge, fangs, tongue
	d = min(d, sd_bez(p, vec2(-0.1, 0.24), vec2(0.15, 0.3), vec2(0.4, 0.2), 0.06, 0.02));
	float fang = sd_tri(p, vec2(0.44, -0.02), vec2(0.52, -0.03), vec2(0.5, -0.2 - open * 0.1));
	float fangl = sd_tri(pj, vec2(0.38, -0.1), vec2(0.44, -0.1), vec2(0.42, 0.02));
	float tg = sd_cub(p, vec2(0.7, -0.07 - open * 0.04), vec2(0.86, -0.1 - open * 0.04), vec2(0.96, -0.04), vec2(1.02, 0.0), 0.014, 0.006);
	float tg1 = sd_bez(p, vec2(1.0, 0.0), vec2(1.06, 0.03), vec2(1.1, 0.1), 0.01, 0.004);
	float tg2 = sd_bez(p, vec2(1.0, 0.0), vec2(1.07, -0.03), vec2(1.12, -0.1), 0.01, 0.004);
	float eye = mk(length((p - vec2(0.08, 0.1)) * vec2(1.0, 1.3)) - 0.06, 0.03);
	float slit = mk(abs(p.x - 0.08) - 0.011, 0.01) * step(abs(p.y - 0.1), 0.065);
	float line = mk(abs(p.y + 0.0 - (p.x - 0.1) * 0.06) - 0.006, 0.01) * step(0.05, p.x) * step(p.x, 0.68) * (1.0 - open);
	float hot = max(eye * (1.0 - slit * 0.9), max(max(step(fang, 0.0), step(fangl, 0.0)) * 0.9, mk(min(tg, min(tg1, tg2)), 0.012)));
	d = min(d, min(min(tg, min(tg1, tg2)), min(fang, fangl)));
	float cut = line * 0.7;
	float heat = clamp(0.55 + p.x * 0.4, 0.0, 1.0);
	return vec4(d, hot, cut, heat);
}

vec4 k_pwing(vec2 p) {
	// a phoenix wing: root at (0,0). The arm rises up and out. Long feathers fan out from it in two layers
	// (short coverts near the arm, long flight feathers behind), each with a tip that curls back.
	vec2 q = p * 1.95;           // the wing spans about 2.4 q units: it must stay inside the sprite (-1..1)
	vec2 a0 = vec2(0.0, 0.0);
	vec2 a1 = vec2(0.22, 0.38);
	vec2 a2 = vec2(0.72, 0.5);
	float d = sd_bez(q, a0, a1, a2, 0.08, 0.03);
	float hot = 0.0;
	float heat = 0.0;
	// coverts: 10 short, wide feathers
	for (int i = 0; i < 10; i++) {
		float fi = float(i);
		float u = (fi + 0.5) / 10.0;
		vec2 s0 = mix(mix(a0, a1, u), mix(a1, a2, u), u);
		float jit = sin(fi * 12.9898 + 1.7) * 0.5;
		float an = mix(-2.1, -0.5, pow(u, 0.9)) + jit * 0.08;
		float ln = (0.3 + 0.22 * u) * (1.0 + jit * 0.15);
		vec2 dv = vec2(cos(an), sin(an));
		float fd = sd_cap(q, s0, s0 + dv * ln, 0.085, 0.055);
		float cl = clamp(dot(q - s0, dv) / ln, 0.0, 1.0);
		hot = max(hot, mk(sd_cap(q, s0, s0 + dv * ln * 0.85, 0.006, 0.003), 0.01) * 0.5);
		if (fd < d) {
			heat = cl * 0.6;
		}
		d = min(d, fd);
	}
	// flight feathers: 12, longest at the outer end of the arm, tips curl back
	for (int i = 0; i < 12; i++) {
		float fi = float(i);
		float u = (fi + 0.5) / 12.0;
		vec2 s0 = mix(mix(a0, a1, u), mix(a1, a2, u), u);
		float jit = sin(fi * 7.31 + 0.4) * 0.5;
		float an = mix(-2.3, -0.2, pow(u, 0.85)) + jit * 0.07 + sin(age * 3.0 + fi) * 0.02;
		float ln = (0.4 + 0.8 * pow(u, 0.75)) * (1.0 + jit * 0.12);
		vec2 dv = vec2(cos(an), sin(an));
		vec2 m = s0 + dv * ln * 0.64;
		float an2 = an + 0.35 + 0.15 * u;
		vec2 e = m + vec2(cos(an2), sin(an2)) * ln * 0.36;
		float fd = min(sd_cap(q, s0, m, 0.075, 0.052), sd_cap(q, m, e, 0.052, 0.008));
		float cl = clamp(dot(q - s0, dv) / ln, 0.0, 1.0);
		float vein = min(mk(sd_cap(q, s0, m, 0.006, 0.004), 0.011), mk(sd_cap(q, m, e, 0.004, 0.002), 0.011));
		hot = max(hot, vein * 0.7);
		if (fd < d) {
			heat = cl;
		}
		d = min(d, fd);
	}
	return vec4(d / 1.95, hot, 0.0, 1.0 - heat);
}

vec4 k_moon(vec2 p) {
	float o = length(p) - 0.62;
	float i = length(p - vec2(0.22, 0.1)) - 0.55;
	float d = max(o, -i);
	return vec4(d, 0.0, 0.0, 0.6);
}

vec4 k_claws(vec2 p) {
	// three slashes, revealed along their length by `phase`
	float d = 1000.0;
	for (int i = -1; i < 2; i++) {
		float fi = float(i);
		vec2 o = vec2(fi * 0.36, -fi * 0.05);
		vec2 a = vec2(-0.6, 0.95) + o;
		vec2 b = vec2(-0.05, 0.1) + o + vec2(0.18, 0.0);
		vec2 e = vec2(0.5, -0.95) + o;
		float ph = clamp(phase * 1.3 - (fi + 1.0) * 0.1, 0.0, 1.0);
		float s = sd_bez(p, a, b, e, 0.0, 0.0);
		// thick in the middle, pointed at both ends
		float along = clamp(dot(p - a, e - a) / dot(e - a, e - a), 0.0, 1.0);
		float wdt = 0.085 * sin(along * 3.14159);
		s = s - wdt;
		s = max(s, (along - ph) * 1.5);
		d = min(d, s);
	}
	return vec4(d, 0.4, 0.0, 0.8);
}

vec4 k_ring(vec2 p) {
	float r = length(p);
	float rr = mix(0.12, 0.95, 1.0 - pow(1.0 - clamp(phase, 0.0, 1.0), 2.0));
	float w = mix(0.06, 0.012, clamp(phase, 0.0, 1.0));
	float d = abs(r - rr) - w;
	return vec4(d, 0.0, 0.0, 0.5);
}

vec4 k_orb(vec2 p) {
	float r = length(p);
	return vec4(r - 0.35, exp(-r * r * 22.0), 0.0, 0.5);
}

void fragment() {
	vec2 p = lp;
	vec4 s = vec4(1.0, 0.0, 0.0, 0.0);
	if (kind == 0) {
		s = k_dragon(p);
	} else if (kind == 1) {
		s = k_tiger(p);
	} else if (kind == 2) {
		s = k_phoenix_head(p);
	} else if (kind == 3) {
		s = k_wolf(p);
	} else if (kind == 4) {
		s = k_crane(p);
	} else if (kind == 5) {
		s = k_serpent(p);
	} else if (kind == 6) {
		s = k_pwing(p);
	} else if (kind == 7) {
		s = k_moon(p);
	} else if (kind == 8) {
		s = k_claws(p);
	} else if (kind == 9) {
		s = k_ring(p);
	} else {
		s = k_orb(p);
	}
	float d = s.x;
	float body = smoothstep(0.012, -0.012, d);
	float q = clamp(-d / 0.1, 0.0, 1.0);
	float rim = pow(1.0 - q, 2.0) * body;
	float line = smoothstep(0.035, 0.0, abs(d));
	float edge = smoothstep(1.0, 0.8, max(abs(p.x), abs(p.y)));      // the glow must not be cut by the border of the quad
	float halo = exp(-max(d, 0.0) * 9.0) * 0.22 * edge;
	float fl = texture(noise, p * 0.5 + vec2(age * 0.25, seed)).r;
	float fl2 = texture(noise, p * 1.3 + vec2(-age * 0.4, seed * 2.0 + 0.3)).r;
	vec3 fillc = mix(col_c, col_b, s.w);
	vec3 c = fillc * body * (0.16 + 0.36 * fl + 0.14 * q) * (1.0 - s.z);
	c += mix(fillc, col_a, 0.3) * rim * 1.05 * (1.0 - s.z * 0.8);
	c += col_a * line * 0.4 * (1.0 - s.z * 0.8);
	c += col_c * halo * (0.5 + fl2);
	float hm = kind == 10 ? 1.0 : smoothstep(0.04, -0.01, d);
	c += col_a * s.y * hm * (0.5 + 0.5 * body) * 1.5;
	if (kind == 7) {
		c = mix(col_b, col_a, smoothstep(0.0, 0.25, -d)) * body * 0.85 + col_c * halo * 1.6;
	}
	ALBEDO = c * intensity * fade * cam_fade;
	ALPHA = 1.0;
}
