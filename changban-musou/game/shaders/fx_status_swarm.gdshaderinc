// Status sprite swarm. Shared by fx_status_swarm.gdshader (additive) and fx_status_swarm_mix.gdshader (alpha).
// The mesh holds up to 24 camera facing quads (FxState builds it). One quad is one sprite: star, Z, cross, flame, bubble, shard...
// Motion and shape come from the sprite index, `style` and TIME. No particles and no per frame CPU work.
// Mesh data per quad: VERTEX.xy = corner (+-0.5), UV = corner 0..1, UV2 = (random a, random b), COLOR = (random c, random d, index / 255).
const int SW_N = 24;
const float SW_TAU = 6.2831853;
uniform int style = 0;          // 0 stun, 1 sleep, 2 regen, 3 atk_up, 4 weak, 5 fear, 6 slow, 7 poison, 8 burn, 9 shock, 10 mist, 11 shatter
uniform int count = 6;          // sprites in use
uniform float seed = 0.0;
uniform float fade = 1.0;       // 0..1 fade in and out
uniform float burst_age = 0.0;  // seconds since the start, for style 11
uniform float intensity = 1.0;
uniform vec3 col_a : source_color = vec3(1.0, 0.95, 0.6);   // hot core
uniform vec3 col_b : source_color = vec3(1.0, 0.55, 0.15);  // body
uniform vec3 col_c : source_color = vec3(0.5, 0.1, 0.0);    // edge or dark
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
varying vec4 v_a;    // x = index, y = alpha, z = life 0..1, w = random
varying vec2 v_uv;   // glyph space -1..1

float sw_h1(float x) {
	return fract(sin(x * 12.9898 + 4.1414) * 43758.5453);
}

// Life 0..1 of a looping sprite. ci gets the loop number, so each loop can pick a new place.
float sw_cyc(float period, float ph, float tt, out float ci) {
	float x = tt / period + ph;
	ci = floor(x);
	return x - ci;
}

// Pose of sprite idx in model space (metres, feet at the origin, head near 1.8).
// c center, sz edge in metres, asx width factor, ang roll, al alpha, u life.
void sw_pose(int idx, vec4 r, float tt, out vec3 c, out float sz, out float asx, out float ang, out float al, out float u) {
	c = vec3(0.0);
	sz = 0.2;
	asx = 1.0;
	ang = 0.0;
	al = 1.0;
	u = 0.0;
	float fi = float(idx);
	float fc = float(max(count, 1));
	float ci = 0.0;
	if (style == 0) {
		// Stun: stars circle the head.
		float a = SW_TAU * fi / fc + tt * 3.6;
		c = vec3(cos(a) * 0.44, 1.95 + 0.05 * sin(tt * 5.0 + fi * 1.7), sin(a) * 0.44);
		sz = 0.36 * (0.9 + 0.1 * sin(tt * 9.0 + fi * 2.0));
		ang = tt * 2.0 + fi;
		u = r.x;
	} else if (style == 1) {
		// Sleep: Z letters drift up and away from the head.
		float u0 = sw_cyc(3.2, fi / fc, tt, ci);
		float rr = sw_h1(r.x * 31.0 + ci * 3.7);
		c = vec3(0.14 + 0.55 * u0 + 0.06 * sin(u0 * 8.0 + fi), 1.80 + 1.0 * u0, 0.12 * sin(fi * 2.3));
		sz = (0.17 + 0.30 * u0) * (0.85 + 0.3 * rr);
		ang = 0.25 * sin(u0 * 5.0 + fi) - 0.1;
		al = smoothstep(0.0, 0.12, u0) * (1.0 - smoothstep(0.6, 1.0, u0));
		u = u0;
	} else if (style == 2) {
		// Regen: crosses and sparkles rise from the body.
		float u0 = sw_cyc(1.9, fi / fc + 0.13 * r.y, tt, ci);
		float a = SW_TAU * sw_h1(r.x * 17.0 + ci * 1.7);
		float rad = 0.26 + 0.34 * sw_h1(r.y * 9.0 + ci * 2.3);
		c = vec3(cos(a) * rad, 0.15 + 1.55 * u0, sin(a) * rad);
		sz = (idx % 2 == 0) ? 0.24 : 0.14;
		al = smoothstep(0.0, 0.15, u0) * (1.0 - smoothstep(0.55, 1.0, u0));
		u = u0;
	} else if (style == 3) {
		// Attack up: red streaks and chevrons shoot up.
		float u0 = sw_cyc(0.85, fi / fc + r.y, tt, ci);
		float a = SW_TAU * sw_h1(r.x * 23.0 + ci * 1.3);
		float rad = 0.24 + 0.4 * sw_h1(r.y * 5.0 + ci * 2.9);
		float spd = 0.7 + 0.6 * sw_h1(r.z * 7.0 + ci);
		if (idx % 3 == 0) {
			c = vec3(cos(a) * rad, 0.2 + 1.7 * u0 * spd, sin(a) * rad);
			sz = 0.30;
		} else {
			c = vec3(cos(a) * rad, 0.2 + 2.0 * u0 * spd, sin(a) * rad);
			sz = 0.52 * (1.0 - 0.3 * u0);
			asx = 0.26;
		}
		al = smoothstep(0.0, 0.08, u0) * (1.0 - u0);
		u = u0;
	} else if (style == 4) {
		// Weak: grey arrows sink down.
		float u0 = sw_cyc(2.1, fi / fc, tt, ci);
		float a = SW_TAU * sw_h1(r.x * 13.0 + ci * 1.9);
		c = vec3(cos(a) * 0.44, 2.05 - 1.85 * u0, sin(a) * 0.44);
		sz = 0.30;
		al = sin(3.14159 * u0);
		u = u0;
	} else if (style == 5) {
		// Fear: a purple eye above the head and dark wisps that curl up.
		if (idx == 0) {
			c = vec3(0.0, 2.32 + 0.06 * sin(tt * 2.0), 0.0);
			sz = 0.66 * (0.94 + 0.06 * sin(tt * 3.0));
			u = smoothstep(0.93, 0.985, sin(tt * 0.9 + 1.0));
		} else {
			float u0 = sw_cyc(2.6, fi / fc + 0.2 * r.y, tt, ci);
			float a = SW_TAU * sw_h1(r.x * 13.0 + ci * 1.9) + u0 * 1.8;
			float rad = 0.3 + 0.28 * sw_h1(r.y * 7.0 + ci * 0.7);
			c = vec3(cos(a) * rad, 0.1 + 1.9 * u0, sin(a) * rad);
			sz = 0.5 + 0.5 * u0;
			ang = a;
			al = smoothstep(0.0, 0.2, u0) * (1.0 - u0) * 0.95;
			u = u0;
		}
	} else if (style == 6) {
		// Slow: drops fall and speed up.
		float u0 = sw_cyc(1.15, fi / fc + 0.3 * r.y, tt, ci);
		float a = SW_TAU * sw_h1(r.x * 11.0 + ci * 1.1);
		float rad = 0.15 + 0.42 * sw_h1(r.y * 5.0 + ci * 0.9);
		c = vec3(cos(a) * rad, 1.95 - 1.8 * u0 * u0, sin(a) * rad);
		sz = 0.25;
		asx = 0.72;
		al = smoothstep(0.0, 0.12, u0) * (1.0 - smoothstep(0.88, 1.0, u0));
		u = u0;
	} else if (style == 7) {
		// Poison: bubbles rise and pop, green mist sinks.
		float a = SW_TAU * sw_h1(r.x * 19.0 + fi);
		if (idx % 3 == 2) {
			float u0 = sw_cyc(2.8, fi / fc, tt, ci);
			a = SW_TAU * sw_h1(r.x * 19.0 + ci * 1.3);
			float rad = 0.2 + 0.3 * u0;
			c = vec3(cos(a) * rad, 1.35 - 1.15 * u0, sin(a) * rad);
			sz = 0.5 + 0.45 * u0;
			ang = r.x * 6.0;
			al = 0.55 * sin(3.14159 * u0);
			u = u0;
		} else {
			float u0 = sw_cyc(2.0, fi / fc + 0.2 * r.y, tt, ci);
			a = SW_TAU * sw_h1(r.x * 19.0 + ci * 1.3);
			float rad = 0.2 + 0.32 * sw_h1(r.y * 9.0 + ci * 0.7);
			c = vec3(cos(a) * rad + 0.06 * sin(u0 * 9.0 + fi), 0.1 + 1.85 * u0, sin(a) * rad);
			sz = (0.12 + 0.16 * r.z) * (0.6 + 0.6 * u0) * (1.0 + 0.5 * smoothstep(0.88, 1.0, u0));
			al = smoothstep(0.0, 0.08, u0) * (1.0 - smoothstep(0.9, 1.0, u0));
			u = u0;
		}
	} else if (style == 8) {
		// Burn: flame tongues lick up the body, embers fly.
		float a = SW_TAU * sw_h1(r.x * 21.0 + fi);
		if (idx % 2 == 0) {
			float u0 = sw_cyc(0.85, fi / fc + 0.17 * r.y, tt, ci);
			a = SW_TAU * sw_h1(r.x * 21.0 + ci * 1.3);
			float rad = 0.18 + 0.22 * sw_h1(r.y * 7.0 + ci * 0.7);
			float y0 = 0.12 + 1.25 * sw_h1(r.z * 11.0 + ci * 2.1);
			sz = 0.95 * (1.0 - 0.4 * u0) * (0.75 + 0.5 * r.z);
			asx = 0.62;
			c = vec3(cos(a) * rad, y0 + 0.5 * sz + 0.35 * u0, sin(a) * rad);
			al = smoothstep(0.0, 0.12, u0) * (1.0 - smoothstep(0.55, 1.0, u0));
			u = u0;
		} else {
			float u0 = sw_cyc(1.35, fi / fc + 0.21 * r.y, tt, ci);
			a = SW_TAU * sw_h1(r.x * 21.0 + ci * 1.3);
			float rad = 0.22 + 0.36 * sw_h1(r.y * 7.0 + ci * 0.7);
			c = vec3(cos(a) * rad + 0.14 * sin(u0 * 7.0 + fi), 0.2 + 2.0 * u0, sin(a) * rad + 0.14 * cos(u0 * 6.0 + fi));
			sz = 0.075 * (1.0 - 0.5 * u0);
			al = (1.0 - u0) * (0.6 + 0.4 * sin(tt * 25.0 + fi * 7.0));
			u = u0;
		}
	} else if (style == 9) {
		// Shock: short blue-white flashes on the body.
		float u0 = sw_cyc(0.3 + 0.22 * r.x, r.y, tt, ci);
		float a = SW_TAU * sw_h1(r.x * 5.0 + ci * 1.7);
		float yy = 0.2 + 1.6 * sw_h1(r.y * 3.0 + ci * 2.9);
		float rad = 0.32 + 0.16 * sw_h1(r.z * 7.0 + ci * 0.3);
		c = vec3(cos(a) * rad, yy, sin(a) * rad);
		sz = 0.36 * (0.6 + 0.8 * sw_h1(r.z * 3.0 + ci * 1.1));
		ang = SW_TAU * sw_h1(r.w * 5.0 + ci);
		al = (u0 < 0.45) ? (1.0 - u0 * 2.0) : 0.0;
		u = u0;
	} else if (style == 10) {
		// Mist: low cold puffs spread out over the ground.
		float u0 = sw_cyc(3.4, fi / fc, tt, ci);
		float a = SW_TAU * sw_h1(r.x * 29.0 + ci * 1.7);
		float rad = 0.12 + 0.8 * u0;
		c = vec3(cos(a) * rad, 0.14 + 0.28 * sw_h1(r.y * 3.0 + ci) + 0.12 * (1.0 - u0), sin(a) * rad);
		sz = 0.6 + 0.8 * u0;
		ang = r.x * 6.0 + u0;
		al = 0.42 * sin(3.14159 * u0);
		u = u0;
	} else {
		// Shatter: gold shards fly out once (burst_age) and fall.
		float ba = burst_age;
		float a = SW_TAU * sw_h1(r.x * 9.0 + 1.0);
		vec3 d = normalize(vec3(cos(a), 0.15 + 0.9 * r.y, sin(a)));
		float spd = 2.2 + 2.6 * r.z;
		c = vec3(0.0, 1.15, 0.0) + d * spd * (1.0 - exp(-ba * 3.0)) / 3.0 - vec3(0.0, 3.2 * ba * ba, 0.0);
		sz = 0.12 + 0.14 * r.z;
		ang = ba * (4.0 + 8.0 * r.w) + r.x * 6.0;
		al = 1.0 - smoothstep(0.3, 0.85, ba);
		u = ba;
	}
}

void vertex() {
	int idx = int(COLOR.b * 255.0 + 0.5);
	vec4 r = vec4(UV2.x, UV2.y, COLOR.r, COLOR.g);
	float tt = TIME + seed;
	vec3 c;
	float sz;
	float asx;
	float ang;
	float al;
	float u;
	sw_pose(idx, r, tt, c, sz, asx, ang, al, u);
	float ms = length(MODEL_MATRIX[0].xyz);
	vec3 wc = (MODEL_MATRIX * vec4(c, 1.0)).xyz;
	vec3 f = normalize(CAMERA_POSITION_WORLD - wc);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), f));
	vec3 up = cross(f, side);
	float ca = cos(ang);
	float sa = sin(ang);
	vec2 q = vec2(VERTEX.x * asx, VERTEX.y);
	q = vec2(ca * q.x - sa * q.y, sa * q.x + ca * q.y);
	vec3 wp = wc + (side * q.x + up * q.y) * sz * ms;
	v_a = vec4(float(idx), al, u, r.w);
	v_uv = UV * 2.0 - 1.0;
	if (idx >= count || al <= 0.002 || fade <= 0.001) {
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

float sw_seg(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return length(pa - ba * h);
}

// Signed distance to a five point star with its tip up (after Inigo Quilez). r outer radius, rf inner radius ratio.
float sw_star5(vec2 p, float r, float rf) {
	vec2 k1 = vec2(0.809016994375, -0.587785252292);
	vec2 k2 = vec2(-0.809016994375, -0.587785252292);
	p.x = abs(p.x);
	p -= 2.0 * max(dot(k1, p), 0.0) * k1;
	p -= 2.0 * max(dot(k2, p), 0.0) * k2;
	p.x = abs(p.x);
	p.y -= r;
	vec2 ba = rf * vec2(-k1.y, k1.x) - vec2(0.0, 1.0);
	float h = clamp(dot(p, ba) / dot(ba, ba), 0.0, r);
	return length(p - ba * h) * sign(p.y * ba.x - p.x * ba.y);
}

float sw_puff(vec2 p, float rn) {
	float r = length(p);
	float n = texture(noise, p * 0.4 + 0.5 + vec2(rn * 7.0, rn * 3.0 + TIME * 0.04)).r;
	return smoothstep(1.0, 0.1, r + (n - 0.5) * 0.7);
}

// Shape and color of one sprite. Returns rgb (HDR) and coverage.
vec4 sw_glyph(int idx, vec2 p, float al, float u, float rn) {
	vec3 c = col_b;
	float a = 0.0;
	float r = length(p);
	if (style == 0) {
		// a soft ember: a bright core in a round glow
		float core = exp(-r * r * 9.0);
		float s = smoothstep(0.62, 0.4, r);
		c = mix(col_b, col_a, clamp(core * 1.3, 0.0, 1.0));
		a = s * (0.55 + 0.45 * core) + exp(-r * r * 3.0) * 0.2;
	} else if (style == 1) {
		vec2 q = p * 1.15;
		float d = min(min(sw_seg(q, vec2(-0.5, 0.55), vec2(0.5, 0.55)), sw_seg(q, vec2(0.5, 0.55), vec2(-0.5, -0.55))), sw_seg(q, vec2(-0.5, -0.55), vec2(0.5, -0.55)));
		float line = smoothstep(0.17, 0.09, d);
		c = mix(col_b, col_a, smoothstep(0.14, 0.0, d));
		a = line + exp(-d * d * 28.0) * 0.4;
	} else if (style == 2) {
		if (idx % 2 == 0) {
			float d = min(sw_seg(p, vec2(-0.6, 0.0), vec2(0.6, 0.0)), sw_seg(p, vec2(0.0, -0.6), vec2(0.0, 0.6)));
			float line = smoothstep(0.24, 0.15, d);
			c = mix(col_b, col_a, smoothstep(0.16, 0.0, d));
			a = line + exp(-d * d * 14.0) * 0.4;
		} else {
			float s = exp(-abs(p.x) * 11.0) * exp(-abs(p.y) * 2.2) + exp(-abs(p.y) * 11.0) * exp(-abs(p.x) * 2.2);
			a = s * smoothstep(1.0, 0.3, r) + exp(-r * r * 20.0);
			c = mix(col_b, col_a, clamp(exp(-r * r * 12.0), 0.0, 1.0));
		}
	} else if (style == 3) {
		if (idx % 3 == 0) {
			float d1 = sw_seg(p, vec2(-0.6, -0.35), vec2(0.0, 0.3));
			float d2 = sw_seg(p, vec2(0.0, 0.3), vec2(0.6, -0.35));
			float d3 = sw_seg(p, vec2(-0.6, -0.8), vec2(0.0, -0.15));
			float d4 = sw_seg(p, vec2(0.0, -0.15), vec2(0.6, -0.8));
			float d = min(min(d1, d2), min(d3, d4));
			a = smoothstep(0.17, 0.08, d) + exp(-d * d * 30.0) * 0.3;
			c = mix(col_b, col_a, smoothstep(0.1, 0.0, d));
		} else {
			float w = 0.55 * pow(max(1.0 - abs(p.y), 0.0), 1.7);
			a = smoothstep(0.08, 0.0, abs(p.x) - w) * smoothstep(1.0, 0.7, abs(p.y));
			c = mix(col_b, col_a, smoothstep(-0.2, 0.9, p.y) * 0.8 + exp(-p.x * p.x * 20.0) * 0.3);
		}
	} else if (style == 4) {
		float d1 = sw_seg(p, vec2(-0.6, 0.15), vec2(0.0, -0.45));
		float d2 = sw_seg(p, vec2(0.0, -0.45), vec2(0.6, 0.15));
		float d3 = sw_seg(p, vec2(0.0, 0.7), vec2(0.0, -0.4));
		float d = min(min(d1, d2), d3);
		float line = smoothstep(0.17, 0.11, d);
		float edge = smoothstep(0.26, 0.15, d);
		c = mix(col_c, col_b, line);
		a = edge;
	} else if (style == 5) {
		if (idx == 0) {
			vec2 q = p * vec2(1.0, 1.5);
			float lens = 0.48 * sqrt(max(1.0 - q.x * q.x / 0.9, 0.0)) * (1.0 - u);
			float dl = abs(q.y) - lens;
			float inside = smoothstep(0.03, -0.03, dl) * step(abs(q.x), 0.97);
			float iris = smoothstep(0.30, 0.26, length(q * vec2(1.0, 1.0)));
			float slit = smoothstep(1.0, 0.8, length(vec2(q.x / 0.075, q.y / 0.34)));
			float outline = smoothstep(0.07, 0.02, abs(dl)) * step(abs(q.x), 0.97);
			float glow = exp(-max(dl, 0.0) * 5.0) * smoothstep(1.2, 0.2, abs(q.x)) * 0.5;
			vec3 ec = mix(col_c, col_b, iris);
			ec = mix(ec, col_a * 1.1, outline);
			ec = mix(ec, vec3(0.0), slit * iris);
			c = mix(col_b, ec, inside + outline);
			a = clamp(inside + outline + glow, 0.0, 1.0);
		} else {
			vec2 q = p;
			q.x += sin(q.y * 3.0 + rn * 6.0 + TIME * 1.3) * 0.3;
			float n = texture(noise, p * 0.5 + 0.5 + vec2(rn * 3.0, TIME * 0.08)).r;
			float w = smoothstep(0.55, 0.0, abs(q.x)) * smoothstep(1.0, 0.0, abs(q.y));
			a = clamp(w * (0.7 + n * 0.9), 0.0, 1.0);
			c = mix(col_b, col_a, n * 0.55 + smoothstep(0.5, 1.0, a) * 0.2);
		}
	} else if (style == 6) {
		float w = 0.5 * pow(clamp(smoothstep(1.0, -0.35, p.y), 0.0, 1.0), 1.1);
		float yb = p.y + 0.35;
		float wc = sqrt(max(0.25 - yb * yb, 0.0));
		float wd = (p.y > -0.35) ? w : wc;
		a = smoothstep(wd + 0.05, wd - 0.05, abs(p.x)) * step(p.y, 0.98);
		float hl = smoothstep(0.35, 0.0, length(p - vec2(-0.14, -0.2)));
		c = mix(col_b, col_a, hl + 0.2 * smoothstep(-0.5, 1.0, p.y));
	} else if (style == 7) {
		if (idx % 3 == 2) {
			a = sw_puff(p, rn) * 0.9;
			c = mix(col_c, col_b, smoothstep(0.1, 0.8, a));
		} else {
			float ring = smoothstep(0.1, 0.0, abs(r - 0.8));
			float fill = smoothstep(0.84, 0.0, r) * 0.2;
			float hl = smoothstep(0.24, 0.0, length(p - vec2(-0.33, 0.33)));
			a = clamp(ring + fill + hl, 0.0, 1.0);
			c = mix(col_b, col_a, clamp(ring * 0.6 + hl, 0.0, 1.0));
		}
	} else if (style == 8) {
		if (idx % 2 == 0) {
			vec2 q = vec2(p.x, p.y * 0.5 + 0.5);
			float t2 = TIME * (1.4 + rn);
			float n = texture(noise, vec2(q.x * 0.35 + rn * 5.0, q.y * 0.5 - t2 * 0.55)).r;
			float wob = (n - 0.5) * 0.9 * q.y;
			float wd = 0.66 * pow(max(1.0 - q.y, 0.0), 0.65) + 0.02;
			float x = (q.x + wob) / wd;
			float body = smoothstep(1.0, 0.5, abs(x)) * smoothstep(0.0, 0.1, q.y) * smoothstep(1.0, 0.8, q.y);
			float heat = clamp(1.0 - abs(x) * 0.75 - q.y * 0.5 + n * 0.3, 0.0, 1.0);
			c = mix(col_c, col_b, smoothstep(0.05, 0.4, heat));
			c = mix(c, col_a, smoothstep(0.62, 1.0, heat));
			a = body;
		} else {
			float s = exp(-r * r * 6.0);
			c = mix(col_b, col_a, s);
			a = smoothstep(1.0, 0.1, r);
		}
	} else if (style == 9) {
		float core = exp(-r * r * 24.0);
		float rays = exp(-abs(p.x) * 16.0) * exp(-abs(p.y) * 2.4) + exp(-abs(p.y) * 16.0) * exp(-abs(p.x) * 2.4);
		a = clamp(core * 1.2 + rays * smoothstep(1.0, 0.2, r), 0.0, 1.0);
		c = mix(col_b, col_a, clamp(core * 1.6, 0.0, 1.0));
	} else if (style == 10) {
		a = sw_puff(p, rn) * 0.9;
		c = mix(col_c, col_b, smoothstep(0.1, 0.9, a));
	} else {
		float d = max(abs(p.x) * 0.866 + p.y * 0.5, -p.y) - 0.5;
		float inner = smoothstep(0.0, -0.22, d);
		a = smoothstep(0.06, -0.04, d);
		c = mix(col_a, col_b, inner * 0.7 + 0.3 * rn);
	}
	return vec4(c, clamp(a, 0.0, 1.0));
}
