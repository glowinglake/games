shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
#include "res://shaders/fx_circle.gdshaderinc"
// Ground symbols (family FxStorm), all drawn from math on a plane (UV 0..1, radius 1 = the edge of the plane).
// mode: 0 talisman 1 bagua 2 magic 3 seal 4 lotus 5 sun 6 moon 7 star
// v1 is drawn in `col` (the body), v2 in `col2` (the accent: glyphs, hot cores).
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform float age = 0.0;
uniform int mode = 0;
uniform float spin = 0.5;
uniform float intensity = 1.5;
uniform float seed = 0.0;
uniform vec3 col : source_color = vec3(1.0, 0.8, 0.3);
uniform vec3 col2 : source_color = vec3(1.0, 0.95, 0.8);

const float FXTAU = 6.2831853;

void vertex() {
}

// px is the width of a pixel in plane units; every function below that draws gets it as a parameter.
#define cv(d) fxcovp((d), px)
#define ringl(r, r0, w) cv(abs((r) - (r0)) - (w))
#define disc(r, r0) cv((r) - (r0))

// ---- talisman: paper charms with red strokes around a ring
vec2 m_talisman(vec2 p, float r, float ang, float px) {
	float v1 = ringl(r, 0.96, 0.011) + ringl(r, 0.925, 0.005) * 0.7 + ringl(r, 0.5, 0.009) + ringl(r, 0.46, 0.004) * 0.6;
	float v2 = 0.0;
	float sect = FXTAU / 8.0;
	float a = ang - age * spin * 0.45;
	float ia = floor(a / sect + 0.5);
	float la = a - ia * sect;
	vec2 q = vec2(r * sin(la), r * cos(la) - 0.725);
	vec2 hs = vec2(0.135, 0.2);
	float cd = fxbox(q, hs);
	float paper = cv(cd);
	float border = cv(abs(cd + 0.02) - 0.006);
	vec2 gp = q / hs;
	float cell = clamp(floor((gp.y + 1.0) * 1.5), 0.0, 2.0);
	vec2 lp = vec2(gp.x * 1.05, ((gp.y + 1.0) * 1.5 - cell - 0.5) * 2.0);
	float gd = fxglyph(lp * 1.05, seed + ia * 3.7 + cell * 1.9);
	float strokes = cv(gd - 0.1) * step(abs(gp.x), 0.82) * step(abs(gp.y), 0.86);
	float stamp = cv(fxbox(q - vec2(0.0, 0.17), vec2(0.045, 0.012)));
	float fib = 0.9 + 0.1 * sin(q.y * 90.0 + ia);
	v1 += paper * 0.55 * fib * (1.0 - strokes) + border * 0.5;
	v2 += strokes * 1.1 * paper + stamp * paper;
	// small tie dots, inner diamond with a glyph
	float dots = cv(length(vec2(r * sin(la), r * cos(la) - 0.5)) - 0.012);
	v1 += dots * 0.8;
	vec2 dp = fxrot(p, -age * spin * 0.7);
	float dia = cv(abs(dp.x) + abs(dp.y) - 0.34);
	float dline = cv(abs(abs(dp.x) + abs(dp.y) - 0.34) - 0.008);
	float dg = cv(fxglyph(dp * 4.4, seed + 11.0) - 0.14) * step(max(abs(dp.x), abs(dp.y)), 0.2);
	v1 += dline * 0.9 + dia * 0.1;
	v2 += dg * 0.9;
	return vec2(v1, v2);
}

// ---- bagua: eight trigrams around a yin yang
const int TRI[8] = int[8](7, 3, 5, 1, 0, 4, 2, 6);

vec2 m_bagua(vec2 p, float r, float ang, float px) {
	float v1 = ringl(r, 0.965, 0.011) + ringl(r, 0.915, 0.005) * 0.7 + ringl(r, 0.54, 0.008) + ringl(r, 0.5, 0.004) * 0.6;
	float v2 = 0.0;
	float sect = FXTAU / 8.0;
	float a = ang - age * spin * 0.25;
	float ia = floor(a / sect + 0.5);
	float la = a - ia * sect;
	vec2 q = vec2(r * sin(la), r * cos(la));
	int k = int(mod(ia + 8.0, 8.0));
	float tri = 0.0;
	for (int l = 0; l < 3; l++) {
		float y = 0.63 + float(l) * 0.095;
		bool solid = ((TRI[k] >> l) & 1) == 1;
		float lx = abs(q.x);
		float bar = max(lx - 0.255, abs(q.y - y) - 0.026);
		if (!solid) {
			bar = max(bar, 0.07 - lx);
		}
		tri += cv(bar);
	}
	v2 += tri * 0.95;
	// small marks between the trigrams
	float md = cv(length(vec2(r * sin(la - sect * 0.5), r * cos(la - sect * 0.5) - 0.9)) - 0.012);
	float md2 = cv(length(vec2(r * sin(la + sect * 0.5), r * cos(la + sect * 0.5) - 0.9)) - 0.012);
	v1 += (md + md2) * 0.7;
	// yin yang
	vec2 tp = fxrot(p, age * spin * 0.8) / 0.43;
	float sd_disc = length(tp) - 1.0;
	float sd_top = length(tp - vec2(0.0, 0.5)) - 0.5;
	float sd_bot = length(tp + vec2(0.0, 0.5)) - 0.5;
	float sd_yang = min(max(tp.x, -sd_bot), sd_top);
	sd_yang = max(sd_yang, -(length(tp - vec2(0.0, 0.5)) - 0.15));
	sd_yang = min(sd_yang, length(tp + vec2(0.0, 0.5)) - 0.15);
	float yang = cv(max(sd_yang, sd_disc));
	float body = cv(sd_disc);
	v2 += yang * 0.95;
	v1 += (body - yang) * 0.3 + cv(abs(sd_disc) - 0.03) * 0.9;
	return vec2(v1, v2);
}

// ---- magic circle: rune band, hexagram, inner triangle
float tri_lines(vec2 p, float rad, float off) {
	float d = 10.0;
	for (int i = 0; i < 3; i++) {
		float a0 = off + float(i) * FXTAU / 3.0;
		float a1 = off + float(i + 1) * FXTAU / 3.0;
		d = min(d, fxseg(p, vec2(cos(a0), sin(a0)) * rad, vec2(cos(a1), sin(a1)) * rad));
	}
	return d;
}

vec2 m_magic(vec2 p, float r, float ang, float px) {
	float v1 = ringl(r, 0.965, 0.012) + ringl(r, 0.93, 0.005) * 0.8 + ringl(r, 0.79, 0.006) + ringl(r, 0.765, 0.004) * 0.6;
	float v2 = 0.0;
	// rune band
	float sect = FXTAU / 20.0;
	float a = ang + age * spin * 0.4;
	float ia = floor(a / sect + 0.5);
	float la = a - ia * sect;
	vec2 q = vec2(r * sin(la), r * cos(la) - 0.862);
	vec2 gp = vec2(q.x / 0.07, q.y / 0.055);
	float gd = fxglyph(gp * 0.95, seed + ia * 1.3);
	float rune = cv(gd - 0.15) * step(abs(gp.x), 1.05) * step(abs(gp.y), 1.05);
	v2 += rune * 0.95;
	// hexagram, turning the other way
	vec2 hp = fxrot(p, -age * spin * 0.6);
	float hd = min(tri_lines(hp, 0.73, 1.5707963), tri_lines(hp, 0.73, 1.5707963 + 3.1415926));
	v1 += cv(hd - 0.011) + exp(-hd * 26.0) * 0.18;
	v1 += ringl(r, 0.73, 0.005) * 0.7;
	// inner circle with a small triangle and a pulse
	vec2 ip = fxrot(p, age * spin * 0.9);
	float id = tri_lines(ip, 0.34, 1.5707963);
	v1 += cv(id - 0.009) * 0.9 + ringl(r, 0.37, 0.007) + ringl(r, 0.2, 0.004) * 0.7;
	float pulse = 0.75 + 0.25 * sin(age * 5.0);
	v2 += (exp(-r * 9.0) * 0.9 + disc(r, 0.035)) * pulse;
	for (int i = 0; i < 6; i++) {
		float va = float(i) * FXTAU / 6.0 + 1.5707963 - age * spin * 0.6;
		v2 += cv(length(p - vec2(cos(va), sin(va)) * 0.73) - 0.024) * 0.9;
	}
	return vec2(v1, v2);
}

// ---- seal: a square seal with brush strokes
vec2 m_seal(vec2 p, float r, float ang, float px) {
	float v1 = ringl(r, 0.975, 0.01) + ringl(r, 0.945, 0.004) * 0.7;
	float v2 = 0.0;
	// a ring of small blades that turns
	float sect = FXTAU / 24.0;
	float a = ang + age * spin * 0.5;
	float ia = floor(a / sect + 0.5);
	float la = a - ia * sect;
	vec2 bq = vec2(r * sin(la), r * cos(la) - 0.885);
	float blade = cv(abs(bq.x) - 0.034 * (0.5 - bq.y / 0.09) * 0.8) * step(abs(bq.y), 0.045);
	v1 += blade * 0.55;
	// the square
	vec2 sp = fxrot(p, 0.05 * sin(age * 0.6));
	float bd = fxbox(sp, vec2(0.64));
	float face = cv(bd);
	float n1 = texture(noise, sp * 0.9 + seed).r;
	float n2 = texture(noise, sp * 3.5 + seed * 2.0).r;
	float wear = smoothstep(0.18, 0.5, n2 + 0.25);
	float frame = cv(abs(bd + 0.05) - 0.04) * wear;
	float frame2 = cv(abs(bd + 0.15) - 0.008);
	v1 += face * (0.2 + 0.08 * n1) + frame * 0.95 + frame2 * 0.6;
	// four characters in a 2x2 grid
	vec2 cell = floor((sp + 0.5) / 0.5);
	vec2 cc = (cell + 0.5) * 0.5 - 0.5;
	vec2 gp = (sp - cc) / 0.19;
	float cid = cell.x + cell.y * 2.0;
	float gd = fxglyph(gp, seed + cid * 4.3 + 2.0);
	float wv = 0.085 + 0.035 * sin(gp.x * 3.0 + gp.y * 2.0 + cid) + 0.04 * (n2 - 0.5);
	float st = cv(gd - wv) * step(abs(gp.x), 1.0) * step(abs(gp.y), 1.0) * step(max(abs(sp.x), abs(sp.y)), 0.54);
	st *= 0.65 + 0.35 * smoothstep(0.2, 0.55, texture(noise, sp * 6.0 + cid).r + 0.2);
	v2 += st * 1.15;
	v1 *= 1.0 - st * 0.6;
	return vec2(v1, v2);
}

// ---- lotus: layered petals that open
float petal_d(float ang, float r, float n, float rad, float off, float open, out float kk) {
	float sect = FXTAU / n;
	float la = ang - off;
	la = la - floor(la / sect + 0.5) * sect;
	float hw = sect * 0.5 * 0.94;
	float k = clamp(abs(la) / hw, 0.0, 1.0);
	kk = k;
	float rb = rad * open * (1.0 - pow(k, 1.5));
	return (r - rb) * 0.8;
}

vec2 petal_v(float ang, float r, float n, float rad, float off, float open, float tone, float px, out float cov) {
	float k;
	float d = petal_d(ang, r, n, rad, off, open, k);
	cov = cv(d) * step(0.06, r);
	float edge = cv(abs(d) - 0.011) * step(0.06, r);
	float vein = exp(-k * 7.0) * (1.0 - smoothstep(0.0, 0.9, r / max(rad * open, 0.01)));
	float body = (0.1 + 0.24 * (1.0 - k) + 0.12 * smoothstep(0.0, 0.3, -d)) * cov;
	return vec2(body * tone + edge * 0.95, vein * cov * 0.5 * tone);
}

vec2 m_lotus(vec2 p, float r, float ang, float px) {
	float v1 = ringl(r, 0.985, 0.007) * 0.55 + ringl(r, 0.17, 0.004) * 0.5;
	float v2 = 0.0;
	float tt = clamp(t * 1.5, 0.0, 1.0);
	float o0 = smoothstep(0.0, 0.5, tt);
	float o1 = smoothstep(0.12, 0.64, tt);
	float o2 = smoothstep(0.24, 0.8, tt);
	float cv0;
	float cv1;
	float cv2;
	vec2 l0 = petal_v(ang, r, 8.0, 0.95, age * spin * 0.08, o0, 0.8, px, cv0);
	vec2 l1 = petal_v(ang, r, 8.0, 0.73, 0.3927 - age * spin * 0.1, o1, 1.0, px, cv1);
	vec2 l2 = petal_v(ang, r, 6.0, 0.5, age * spin * 0.12 + 0.2, o2, 1.25, px, cv2);
	v1 += l0.x * (1.0 - 0.75 * cv1) * (1.0 - 0.75 * cv2);
	v1 += l1.x * (1.0 - 0.75 * cv2);
	v1 += l2.x;
	v2 += l0.y * (1.0 - cv1) * (1.0 - cv2) + l1.y * (1.0 - cv2) + l2.y;
	// pistil and stamens
	float st = 0.0;
	for (int i = 0; i < 9; i++) {
		float sa = float(i) * FXTAU / 9.0 + age * spin * 0.3;
		st += cv(length(p - vec2(cos(sa), sin(sa)) * 0.095) - 0.016);
	}
	v2 += (disc(r, 0.06) * 0.9 + st * 0.8 + exp(-r * 8.0) * 0.5) * smoothstep(0.1, 0.4, tt);
	return vec2(v1, v2);
}

// ---- sun: straight and wavy rays around a bright disc
vec2 m_sun(vec2 p, float r, float ang, float px) {
	float v1 = ringl(r, 0.985, 0.008) * 0.7 + ringl(r, 0.42, 0.006) * 0.8 + ringl(r, 0.37, 0.012);
	float v2 = 0.0;
	float pulse = 0.8 + 0.2 * sin(age * 4.0);
	v2 += disc(r, 0.31) * pulse + exp(-r * 4.5) * 0.45;
	v1 += disc(r, 0.33) * 0.35;
	float sect = FXTAU / 16.0;
	float a = ang - age * spin * 0.35;
	float ia = floor(a / sect + 0.5);
	float la = a - ia * sect;
	bool long_ray = mod(ia, 2.0) < 0.5;
	float rmax = long_ray ? 0.965 : 0.76;
	float wave = long_ray ? 0.0 : 0.06 * sin(r * 26.0 - age * 8.0 + ia * 1.7);
	float x = (la + wave) * r;
	float s = clamp((r - 0.44) / (rmax - 0.44), 0.0, 1.0);
	float hw = (long_ray ? 0.066 : 0.05) * (1.0 - s);
	float ray = cv(max(abs(x) - hw, max(r - rmax, 0.44 - r)));
	v1 += ray * (0.35 + 0.65 * (1.0 - s));
	v2 += ray * (1.0 - s) * (1.0 - s) * 0.7;
	return vec2(v1, v2);
}

// ---- moon: phases
float moon_d(vec2 q, float R, float k, float waxing) {
	float dc = length(q) - R;
	float w = sqrt(max(R * R - q.y * q.y, 0.0));
	float dt = k * w - q.x * waxing;
	return max(dc, dt);
}

vec2 m_moon(vec2 p, float r, float ang, float px) {
	float v1 = ringl(r, 0.975, 0.01) + ringl(r, 0.94, 0.004) * 0.7 + ringl(r, 0.62, 0.005) * 0.6;
	float v2 = 0.0;
	// the big moon grows from a crescent to nearly full
	float phi = 3.1415926 * (0.12 + 0.7 * smoothstep(0.0, 1.0, t));
	float R = 0.37;
	float lit = cv(moon_d(p, R, cos(phi), 1.0));
	float body = cv(length(p) - R);
	v2 += lit * 1.0 + exp(-max(r - R, 0.0) * 6.0) * 0.28 * (0.5 + 0.5 * lit);
	v1 += (body - lit) * 0.14 + cv(abs(length(p) - R) - 0.006) * 0.8;
	// eight small moons in a ring, new to full to new
	float sect = FXTAU / 8.0;
	float rot = age * spin * 0.2;
	float a = ang - rot;
	float ia = floor(a / sect + 0.5);
	float ca = ia * sect + rot;
	vec2 c = vec2(cos(ca), sin(ca)) * 0.78;
	float im = mod(ia + 8.0, 8.0);
	float ph = im <= 4.0 ? im : 8.0 - im;
	float wx = im <= 4.0 ? 1.0 : -1.0;
	vec2 q = p - c;
	float rs = 0.1;
	float sl = cv(moon_d(q, rs, cos(ph * 0.7853982), wx));
	float sb = cv(length(q) - rs);
	v2 += sl * 0.9;
	v1 += (sb - sl) * 0.1 + cv(abs(length(q) - rs) - 0.005) * 0.7;
	// stars
	float ss = FXTAU / 28.0;
	float sa = ang + age * spin * 0.08;
	float sia = floor(sa / ss + 0.5);
	float h1 = fxh(vec2(sia, seed));
	float h2 = fxh(vec2(sia + 5.0, seed));
	float sr = 0.5 + 0.08 * (h1 - 0.5) * 2.0;
	float sang = sia * ss - age * spin * 0.08 + (h2 - 0.5) * ss * 0.6;
	float tw = 0.5 + 0.5 * sin(age * 3.0 + h1 * 30.0);
	float star = cv(length(p - vec2(cos(sang), sin(sang)) * sr) - 0.008 - 0.008 * tw * h2);
	v2 += star * 0.9 * step(0.35, h1);
	return vec2(v1, v2);
}

// ---- star: a pentagram and a heptagram
float star_d(vec2 p, int n, int stp, float rad, float off) {
	float d = 10.0;
	for (int i = 0; i < 7; i++) {
		if (i >= n) {
			break;
		}
		float a0 = off + float(i) * FXTAU / float(n);
		float a1 = off + float(i + stp) * FXTAU / float(n);
		d = min(d, fxseg(p, vec2(cos(a0), sin(a0)) * rad, vec2(cos(a1), sin(a1)) * rad));
	}
	return d;
}

vec2 m_star(vec2 p, float r, float ang, float px) {
	float v1 = ringl(r, 0.975, 0.01) + ringl(r, 0.94, 0.004) * 0.7 + ringl(r, 0.85, 0.006) * 0.8;
	float v2 = 0.0;
	float off1 = 1.5707963 + age * spin * 0.4;
	float d1 = star_d(p, 5, 2, 0.85, off1);
	v1 += cv(d1 - 0.012) + exp(-d1 * 22.0) * 0.2;
	float off2 = 1.5707963 - age * spin * 0.55;
	float d2 = star_d(p, 7, 3, 0.52, off2);
	v1 += cv(d2 - 0.009) * 0.9 + exp(-d2 * 26.0) * 0.14;
	v1 += ringl(r, 0.52, 0.004) * 0.6 + ringl(r, 0.26, 0.005) * 0.7;
	for (int i = 0; i < 5; i++) {
		float va = off1 + float(i) * FXTAU / 5.0;
		vec2 vp = vec2(cos(va), sin(va)) * 0.85;
		float tw = 0.75 + 0.25 * sin(age * 6.0 + float(i) * 1.3);
		v2 += (cv(length(p - vp) - 0.03) + exp(-length(p - vp) * 20.0) * 0.4) * tw;
	}
	for (int i = 0; i < 7; i++) {
		float va = off2 + float(i) * FXTAU / 7.0;
		v2 += cv(length(p - vec2(cos(va), sin(va)) * 0.52) - 0.02) * 0.8;
	}
	float core = star_d(fxrot(p, age * spin * 0.7), 5, 2, 0.17, 1.5707963);
	v2 += cv(core - 0.01) + exp(-r * 7.0) * 0.8;
	return vec2(v1, v2);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float ang = atan(p.y, p.x);
	float px = max((fwidth(p.x) + fwidth(p.y)) * 0.5, 0.0005);
	vec2 v = vec2(0.0);
	if (mode == 0) {
		v = m_talisman(p, r, ang, px);
	} else if (mode == 1) {
		v = m_bagua(p, r, ang, px);
	} else if (mode == 2) {
		v = m_magic(p, r, ang, px);
	} else if (mode == 3) {
		v = m_seal(p, r, ang, px);
	} else if (mode == 4) {
		v = m_lotus(p, r, ang, px);
	} else if (mode == 5) {
		v = m_sun(p, r, ang, px);
	} else if (mode == 6) {
		v = m_moon(p, r, ang, px);
	} else {
		v = m_star(p, r, ang, px);
	}
	float rev_r = 1.14 * smoothstep(0.0, 0.22, t);
	float mask = 1.0 - smoothstep(rev_r - 0.14, rev_r, r);
	float edge = 1.0 - smoothstep(0.985, 1.0, r);
	float env = smoothstep(0.0, 0.05, t) * (1.0 - smoothstep(0.62, 1.0, t));
	float pulse = 0.93 + 0.07 * sin(age * 5.0 + r * 3.0);
	float haze = exp(-r * r * 2.8) * 0.1;
	float sw = (r - rev_r * 0.9) / 0.045;
	float sweep = exp(-sw * sw) * (1.0 - smoothstep(0.1, 0.3, t));
	vec3 c = col * (v.x + haze) + col2 * (v.y + sweep * 1.2);
	ALBEDO = c * mask * edge * env * pulse * intensity;
	ALPHA = 1.0;
}
