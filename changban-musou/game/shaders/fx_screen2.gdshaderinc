// Full screen effect patterns. Shared by fx_screen2.gdshader. Returns premultiplied alpha: result = rgb + screen * (1 - a).
// So rgb > 0 with a = 0 adds light, and rgb = col * a with a > 0 mixes the screen toward col.
float s2_hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

float s2_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = s2_hash(i);
	float b = s2_hash(i + vec2(1.0, 0.0));
	float c = s2_hash(i + vec2(0.0, 1.0));
	float d = s2_hash(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float s2_fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		v += a * s2_noise(p);
		p = p * 2.03 + vec2(1.7, 9.2);
		a *= 0.5;
	}
	return v;
}

// mode 0 flash, 1 vignette, 2 tint, 3 speed lines, 4 ink border, 5 pulse. tn is 0..1 over the life.
vec4 s2_color(int md, vec2 uv, float asp, float tn, float inten, vec3 cc, float tm) {
	vec2 p = uv * 2.0 - 1.0;
	p.x *= asp;
	float r = length(p);
	float a = 0.0;
	float add = 0.0;
	if (md == 0) {
		float env = pow(1.0 - tn, 2.0) * smoothstep(0.0, 0.03, tn);
		a = clamp(env * inten * (0.20 + 0.18 * smoothstep(1.8, 0.0, r)), 0.0, 0.42);
	} else if (md == 1) {
		float vig = smoothstep(0.7, 2.0, r);
		float env = smoothstep(0.0, 0.18, tn) * (1.0 - smoothstep(0.55, 1.0, tn));
		a = clamp(vig * env * inten * 0.8, 0.0, 1.0);
	} else if (md == 2) {
		float env = smoothstep(0.0, 0.15, tn) * (1.0 - smoothstep(0.6, 1.0, tn));
		a = clamp(env * inten * 0.35, 0.0, 1.0);
	} else if (md == 3) {
		float an = atan(p.y, p.x);
		float cells = 96.0;
		float ac = an / 6.2831853 * cells;
		float cid = floor(ac);
		float fr = fract(ac);
		float fl = floor(tm * 24.0);
		float rnd = s2_hash(vec2(cid, fl));
		float rnd2 = s2_hash(vec2(cid * 1.7, 3.0));
		float wd = 0.1 + 0.32 * rnd;
		float line = smoothstep(wd, 0.0, abs(fr - 0.5)) * step(0.42, rnd);
		float rad = smoothstep(0.8 + 0.5 * rnd2, 2.2, r);
		float env = smoothstep(0.0, 0.08, tn) * (1.0 - smoothstep(0.7, 1.0, tn));
		float l = line * rad * env * inten;
		a = clamp(l * 0.75, 0.0, 1.0);
		add = l * 0.25;
	} else if (md == 4) {
		vec2 e = vec2(asp - abs(p.x), 1.0 - abs(p.y));
		float d = min(e.x, e.y);
		float n = s2_fbm(p * 2.2 + vec2(2.0, 3.0));
		float br = s2_noise(p * vec2(30.0, 30.0) + vec2(5.0, 0.0));
		float grow = smoothstep(0.0, 0.3, tn) * (1.0 - smoothstep(0.72, 1.0, tn));
		float w = grow * 0.36 * inten;
		float edge = w * (0.4 + 1.1 * n);
		float ink = 1.0 - smoothstep(edge - 0.05, edge, d + (br - 0.5) * 0.06);
		a = clamp(ink * 0.94, 0.0, 1.0);
	} else {
		float rr = r;
		float rad = tn * 2.3;
		float ring = smoothstep(0.13, 0.0, abs(rr - rad)) * (1.0 - tn);
		float ring2 = smoothstep(0.08, 0.0, abs(rr - (rad - 0.28))) * (1.0 - tn) * 0.6;
		float glow = exp(-rr * rr * 3.0) * pow(1.0 - tn, 3.0) * 0.22;
		float v = (ring + ring2 + glow) * inten;
		a = clamp(v * 0.25, 0.0, 0.85);
		add = v * 0.42;
	}
	return vec4(cc * (a + add), a);
}
