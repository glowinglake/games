// Look of one stroke: shared by the crescent, arc and cut shaders (fx_slash_wave*.gdshader).
// style: 0 energy 1 flame 2 ice 3 lightning 4 wind 5 ink 6 dark 7 light 8 petals
uniform int style = 0;
uniform float seed = 0.0;
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;

float sn(vec2 uv) {
	return texture(noise, uv).r;
}

float sh1(float n) {
	return fract(sin(n * 127.1 + 311.7 + seed) * 43758.5453);
}

float sh2(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7)) + seed) * 43758.5453);
}

// Zigzag: random values joined by straight lines.
float szz(float x, float k) {
	float i = floor(x);
	return mix(sh1(i + k * 17.0), sh1(i + 1.0 + k * 17.0), fract(x));
}

float ssparkle(vec2 q) {
	return exp(-abs(q.x) * 22.0) * exp(-abs(q.y) * 3.5) + exp(-abs(q.y) * 22.0) * exp(-abs(q.x) * 3.5);
}

// x: along the stroke, in stroke widths (grows toward the head). b: across, -1..1, 0 in the middle. t: life 0..1.
// Returns (mask, body, hot, dark): mask cuts the shape, body and hot scale the two colors, dark darkens the screen behind.
vec4 stroke_style(float x, float b, float t) {
	float ab = abs(b);
	float m = 1.0;
	float body = 1.0;
	float hot = 0.0;
	float dk = 0.0;
	if (style == 0) {
		// Energy: streaks that run along the stroke.
		float s1 = sn(vec2(x * 0.45 - t * 1.4, b * 1.1 + 0.3));
		float s2 = sn(vec2(x * 0.8 - t * 2.2 + 0.4, b * 2.4 + 3.0));
		body = 0.3 + 1.9 * s1 * s2;
		hot = (1.0 - ab) * 0.3;
	} else if (style == 1) {
		// Flame: tongues lick out of the stroke, bright in the middle, red at the tips.
		float s1 = sn(vec2(x * 0.3 + 0.2 * sin(t * 14.0), ab * 0.9 - t * 2.6));
		float s2 = sn(vec2(x * 0.8 + 0.4, ab * 1.6 - t * 5.0 + 0.7));
		float h = s1 * 0.65 + s2 * 0.35;
		float lim = h * 1.35 - 0.1;
		m = 1.0 - smoothstep(lim - 0.2, lim + 0.04, ab);
		body = 0.55 + 0.9 * h;
		hot = pow(1.0 - ab, 2.0) * (0.5 + 0.7 * s2);
	} else if (style == 2) {
		// Ice: crystal spikes on the edge, facets inside with bright edges and a glint.
		vec2 g = vec2(x * 1.3 + b * 0.8, b * 1.8 - x * 0.5);
		vec2 id = floor(g);
		vec2 fr = fract(g);
		float tri = step(1.0, fr.x + fr.y);
		float hs = sh2(id + tri * 3.7);
		float ed = min(min(fr.x, fr.y), abs(fr.x + fr.y - 1.0));
		float el = 1.0 - smoothstep(0.0, 0.09, ed);
		float spike = 1.0 - abs(fract(x * 0.7) - 0.5) * 2.0;
		float sl = 0.3 + 0.7 * sh1(floor(x * 0.7) + 2.0);
		m = step(ab, 0.35 + 0.65 * sl * spike);
		body = 0.25 + 0.75 * hs * hs;
		hot = el * 0.9 + ssparkle(fract(vec2(x * 0.5, b * 0.7)) - 0.5) * step(0.7, sh1(floor(x * 0.5) + 6.0)) * 0.8;
	} else if (style == 3) {
		// Lightning: two jagged strands with a halo. They blink fast.
		float fq = floor(t * 26.0);
		float z1 = (szz(x * 0.8 + fq * 0.37, 1.0) - 0.5) * 1.3 + (szz(x * 2.4 + fq * 0.7, 2.0) - 0.5) * 0.5;
		float z2 = (szz(x * 0.7 + 7.0 - fq * 0.3, 3.0) - 0.5) * 1.3 + (szz(x * 2.1 + 3.0 + fq * 0.5, 4.0) - 0.5) * 0.5;
		float d1 = abs(b - z1);
		float d2 = abs(b - z2);
		float f1 = step(0.2, sh1(fq + 3.3));
		float f2 = step(0.3, sh1(fq * 1.7 + 8.1));
		float core = exp(-d1 * d1 * 130.0) * f1 + exp(-d2 * d2 * 130.0) * f2 * 0.8;
		float halo = exp(-d1 * d1 * 9.0) * f1 + exp(-d2 * d2 * 9.0) * f2 * 0.7;
		m = 1.0 - smoothstep(0.85, 1.0, ab);
		body = halo * 0.5;
		hot = core * 1.6;
	} else if (style == 4) {
		// Wind: thin streak lines with dashes.
		float lane = floor(b * 3.0 + 3.0);
		float lf = fract(b * 3.0 + 3.0);
		float lh = sh1(lane + 1.0);
		float dash = smoothstep(0.3, 0.55, sn(vec2(x * 0.3 - t * 2.5 + lh * 8.0, lane * 0.19)));
		float ln = 1.0 - smoothstep(0.08, 0.2 + 0.15 * lh, abs(lf - 0.5));
		body = ln * dash * 1.2;
		hot = ln * dash * dash * 0.5;
	} else if (style == 5) {
		// Ink: dry brush bristles. The lanes run out with time. Dark.
		float lane = floor(b * 5.0 + 5.0);
		float lf = fract(b * 5.0 + 5.0);
		float lh = sh1(lane + 5.0);
		float run = sn(vec2(x * 0.3 + lh * 4.0, lane * 0.21));
		float keep = step(t * 0.8, lh * 0.5 + run * 0.65 + (1.0 - ab) * 0.4 - 0.15);
		float fibre = smoothstep(0.0, 0.2, lf) * smoothstep(1.0, 0.8, lf);
		m = max(keep * fibre, clamp((1.0 - ab) * 1.6, 0.0, 1.0) * (1.0 - t * 0.6));
		body = 1.0;
		hot = smoothstep(0.84, 0.92, ab) * (1.0 - smoothstep(0.95, 1.0, ab)) * 0.5;
		dk = 0.95;
	} else if (style == 6) {
		// Dark: smoke that darkens the screen, with a glowing edge on the smoke.
		float s1 = sn(vec2(x * 0.3 + t * 0.8, b * 0.8 - t * 0.6));
		float s2 = sn(vec2(x * 0.8 - t * 1.2 + 0.3, b * 1.7 + t * 0.9 + 0.2));
		float sm = s1 * 0.6 + s2 * 0.4;
		float v = sm * 0.95 + (1.0 - ab) * 0.55 - 0.35;
		m = smoothstep(0.0, 0.15, v);
		float band = smoothstep(0.0, 0.06, v) * (1.0 - smoothstep(0.06, 0.22, v));
		body = 0.15 * s2;
		hot = band * (0.3 + 0.4 * s2);
		dk = 0.9;
	} else if (style == 7) {
		// Light: a soft glow with thin diagonal rays and sparkles.
		float ray = pow(abs(sin((x * 1.1 + b * 0.5) * 3.14159265)), 24.0) * (0.4 + 0.8 * sn(vec2(x * 0.25, b * 0.5 + 0.4)));
		vec2 sp = vec2(x * 0.45, b * 0.9 + 0.5);
		vec2 sid = floor(sp);
		float star = ssparkle(fract(sp) - 0.5 + (vec2(sh2(sid + 2.0), sh2(sid + 5.0)) - 0.5) * 0.4) * step(0.5, sh2(sid + 9.0));
		body = 0.55 + 0.3 * sn(vec2(x * 0.3 - t, b + 0.2));
		hot = ray * 0.8 + star * 1.1 + (1.0 - ab) * 0.25;
	} else {
		// Petals: a soft pink body with petal shapes drifting across it.
		vec2 p = vec2(x * 0.8 - t * 1.0, b * 1.2 + x * 0.1);
		vec2 id = floor(p);
		vec2 q = fract(p) - 0.5;
		float h1 = sh2(id + 1.0);
		float h2 = sh2(id + 17.3);
		float ang = h1 * 6.2831853 + t * (h2 - 0.5) * 8.0;
		vec2 qr = vec2(cos(ang) * q.x - sin(ang) * q.y, sin(ang) * q.x + cos(ang) * q.y);
		float pet = 1.0 - smoothstep(0.0, 0.12, length(qr * vec2(1.0, 2.0) + vec2(0.0, qr.x * qr.x * 3.0)) - 0.16 - 0.06 * h2);
		body = 0.25 + 0.55 * sn(vec2(x * 0.3, b * 0.6)) + pet * 0.8;
		hot = pet * (0.5 + 0.6 * h1);
		m = 1.0 - smoothstep(0.7, 1.0, ab) * 0.6;
	}
	return vec4(m, body, hot, dk);
}
