shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
// Sword trail. The ribbon is built in the vertex shader from the stored blade samples,
// so the CPU does not rebuild a mesh. Samples run from oldest (0) to newest (count - 1).
// `mode` picks the pattern: 0 blade 1 heavy 2 musou 3 ink 4 flame 5 ice 6 lightning 7 petals
// 8 water 9 wind 10 dragon 11 dark 12 poison 13 light 14 spirit. Modes 0 to 2 are the original look.
// Across the ribbon: v = 0 at the hilt side, v = 1 at the cutting edge (the path of the tip).
const int N = 40;
uniform vec4 pb[N];   // xyz = blade base, w = age in seconds
uniform vec4 pt[N];   // xyz = blade tip, w = 1 when this sample starts a new swing
uniform int count = 0;
uniform int mode = 0;
uniform float life = 0.2;
uniform float clock = 0.0;
uniform vec2 wrange = vec2(0.1, 1.2);
uniform float intensity = 1.0;
uniform vec3 col_core : source_color = vec3(2.6, 3.2, 4.0);
uniform vec3 col_mid : source_color = vec3(0.6, 1.3, 2.8);
uniform vec3 col_tail : source_color = vec3(0.15, 0.35, 1.2);
uniform float refract_amt = 0.008;
uniform float seed = 0.0;
uniform float ramp = 1.0;
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform sampler2D screen_tex : hint_screen_texture, repeat_disable, filter_linear;
varying vec3 vdat;   // x = sample coordinate, y = across 0..1, z = age
varying float vlen;
varying vec3 wN;
varying vec3 wP;

vec3 cr(vec3 p0, vec3 p1, vec3 p2, vec3 p3, float u) {
	float u2 = u * u;
	float u3 = u2 * u;
	return 0.5 * ((2.0 * p1) + (-p0 + p2) * u + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3);
}

void vertex() {
	int n = max(count, 2);
	float f = UV.x * float(n - 1);
	int i1 = min(int(floor(f)), n - 2);
	float u = f - float(i1);
	int i2 = i1 + 1;
	int i0 = max(i1 - 1, 0);
	int i3 = min(i2 + 1, n - 1);
	if (pt[i1].w > 0.5) {
		i0 = i1;
	}
	if (i3 != i2 && pt[i3].w > 0.5) {
		i3 = i2;
	}
	vec3 c0 = (pb[i0].xyz + pt[i0].xyz) * 0.5;
	vec3 c1 = (pb[i1].xyz + pt[i1].xyz) * 0.5;
	vec3 c2 = (pb[i2].xyz + pt[i2].xyz) * 0.5;
	vec3 c3 = (pb[i3].xyz + pt[i3].xyz) * 0.5;
	vec3 d0 = pt[i0].xyz - pb[i0].xyz;
	vec3 d1 = pt[i1].xyz - pb[i1].xyz;
	vec3 d2 = pt[i2].xyz - pb[i2].xyz;
	vec3 d3 = pt[i3].xyz - pb[i3].xyz;
	vec3 c = cr(c0, c1, c2, c3, u);
	vec3 d = cr(d0, d1, d2, d3, u);
	float L = mix(length(d1), length(d2), u);
	d = normalize(d + vec3(0.0001)) * L;
	float w = mix(wrange.x, wrange.y, UV.y);
	vec3 wp = c + d * (w - 0.5);
	float age = mix(pb[i1].w, pb[i2].w, u);
	vec3 tdir = c2 - c1;
	tdir = length(tdir) > 0.0001 ? normalize(tdir) : vec3(0.0, 1.0, 0.0);
	wN = normalize(cross(tdir, normalize(d + vec3(0.0001))));
	wP = wp;
	vdat = vec3(f, UV.y, age);
	vlen = L;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

float nz(vec2 uv) {
	return texture(noise, uv).r;
}

float h2(vec2 p) {
	return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float h1(float n) {
	return fract(sin(n * 127.1 + 311.7) * 43758.5453);
}

// Four-point sparkle in a cell (q in -0.5..0.5).
float sparkle(vec2 q) {
	return exp(-abs(q.x) * 26.0) * exp(-abs(q.y) * 4.0) + exp(-abs(q.y) * 26.0) * exp(-abs(q.x) * 4.0);
}

// Zigzag: random values joined by straight lines (for lightning).
float zz(float x, float k) {
	float i = floor(x);
	return mix(h1(i + k * 17.0), h1(i + 1.0 + k * 17.0), fract(x));
}

void fragment() {
	int i = int(floor(vdat.x));
	int j = min(i + 1, N - 1);
	if (pt[j].w > 0.5 && vdat.x < float(i) + 0.9999) {
		discard;
	}
	float age01 = clamp(vdat.z / life, 0.0, 1.0);
	float w01 = vdat.y;
	float tc = (clock - vdat.z) * 3.2 + seed;   // fixed along the path: noise sticks to the swept surface
	float n1 = texture(noise, vec2(tc * 0.55, w01 * 2.3)).r;
	float n2 = texture(noise, vec2(tc * 1.3 + 0.37, w01 * 6.5 + 0.2)).r;
	float n3 = texture(noise, vec2(tc * 0.8 + 0.71, w01 * 15.0 + 0.6)).r;
	float fresh = 1.0 - age01;
	float soft = pow(fresh, 1.3);
	float lead = exp(-age01 * 14.0);
	float tipline = smoothstep(0.88, 1.0, w01);
	float basefade = smoothstep(0.0, 0.55, w01);
	float face = abs(dot(wN, normalize(CAMERA_POSITION_WORLD - wP)));
	float thin = mix(1.0, 0.38, face * face);
	float em = smoothstep(0.0, 0.05, w01) * (1.0 - smoothstep(0.985, 1.0, w01));
	float body = 0.0;
	float hot = 0.0;
	float dark = 0.0;     // how much of the screen behind is removed (ink, dark)
	float cover = 0.0;    // coverage that needs no glow (ink, dark)
	float rf = 1.0;       // refraction scale
	vec2 roff = vec2(n1, n3) - 0.5;
	vec3 cb = mix(col_mid, col_tail, smoothstep(0.05, 0.9, age01));
	vec3 cc = col_core;
	if (mode <= 2) {
		// The original ribbon: noise streaks that burn away with age, a hot edge, a hot head.
		float thr = pow(age01, 0.85) * 0.95;
		float alive = smoothstep(thr - 0.02, thr + 0.16, (n1 * 0.5 + n2 * 0.32 + n3 * 0.18) * 1.15 - 0.05);
		float streak = n1 * 0.5 + n2 * 0.32 + n3 * 0.18;
		float burn = smoothstep(thr - 0.02, thr + 0.05, streak * 1.15 - 0.05) * (1.0 - smoothstep(thr + 0.05, thr + 0.2, streak * 1.15 - 0.05));
		float sc = smoothstep(0.3, 0.85, streak);
		body = alive * (0.05 + 0.95 * sc * sc * sc) * (0.2 + 0.8 * basefade) * soft * ramp * thin;
		float edge = tipline * pow(fresh, 1.15) * (0.55 + 0.7 * n2);
		float head = lead * (0.25 + 0.75 * sc) * (0.3 + basefade * 0.7) * ramp;
		hot = edge * 1.5 + head * 0.7 + burn * soft * 0.55;
	} else if (mode == 3) {
		// Ink: dry brush. Bristle lanes run out one by one with age. The stroke removes light from the screen behind it
		// and has a thin pale edge on the cutting side.
		float lane = floor(w01 * 30.0);
		float lf = fract(w01 * 30.0);
		float lh = h1(lane + seed * 5.0);
		float prof = smoothstep(0.02, 0.2, w01) * (1.0 - smoothstep(0.88, 0.99, w01));
		float run = nz(vec2(tc * 0.55 + lh * 5.0, lane * 0.137));
		float keep = step(pow(age01, 0.7) * 0.9, lh * 0.55 + run * 0.6 + prof * 0.3 - 0.05);
		float fibre = smoothstep(0.0, 0.18, lf) * smoothstep(1.0, 0.82, lf);
		float solid = prof * pow(fresh, 1.5);
		float c0 = max(keep * fibre, solid);
		float spl = step(0.93, h2(floor(vec2(tc * 26.0, w01 * 14.0)) + seed)) * smoothstep(0.1, 0.4, w01) * (1.0 - age01);
		cover = clamp(c0 + spl * 0.7, 0.0, 1.0) * (1.0 - age01 * 0.4) * ramp;
		dark = 0.93;
		float rim = smoothstep(0.8, 0.9, w01) * (1.0 - smoothstep(0.93, 0.99, w01));
		hot = rim * c0 * pow(fresh, 1.2) * (0.5 + 0.8 * lh) * 0.8;
		rf = 0.2;
	} else if (mode == 4) {
		// Flame: tongues rise from the hot cutting edge. Two layers of tongues, bent by a flicker, with a few embers.
		float d = 1.0 - w01;
		float s1 = tc * 9.0;
		float t1 = floor(s1);
		float th1 = 0.4 + 0.6 * h1(t1 + seed * 3.0);
		float bend1 = sin(clock * 11.0 + t1 * 2.3 + d * 5.0) * 0.12 * d;
		float len1 = th1 * (1.0 - age01 * 0.75);
		float k1 = clamp(1.0 - d / max(len1, 0.02), 0.0, 1.0);
		float in1 = 1.0 - smoothstep(0.34 * pow(k1, 0.7), 0.34 * pow(k1, 0.7) + 0.09, abs(fract(s1) - 0.5 + bend1));
		in1 *= step(0.001, k1);
		float s2 = tc * 21.0 + 3.3;
		float t2 = floor(s2);
		float len2 = (0.12 + 0.3 * h1(t2 + 9.1 + seed)) * (1.0 - age01 * 0.85);
		float k2 = clamp(1.0 - d / max(len2, 0.02), 0.0, 1.0);
		float bend2 = sin(clock * 17.0 + t2 * 3.1 + d * 9.0) * 0.1 * d;
		float in2 = 1.0 - smoothstep(0.36 * pow(k2, 0.7), 0.36 * pow(k2, 0.7) + 0.1, abs(fract(s2) - 0.5 + bend2));
		in2 *= step(0.001, k2);
		float fk = 0.75 + 0.5 * nz(vec2(tc * 2.0, d * 2.0 - clock * 2.2));
		float heat = max(in1 * pow(k1, 0.6), in2 * pow(k2, 0.6) * 0.9) * fk;
		float shape = max(in1, in2 * 0.85);
		float root = smoothstep(0.16, 0.0, d);
		body = (shape * 0.85 + root * 0.6) * soft * ramp * (0.6 + 0.4 * thin);
		hot = (pow(heat, 5.0) * 0.3 + root * 0.3 * (0.6 + 0.6 * n2)) * pow(fresh, 0.8) + lead * shape * 0.08;
		vec2 ep = vec2(tc * 15.0, d * 5.0 - clock * 1.6);
		vec2 eid = floor(ep);
		float eh = h2(eid + seed);
		float ember = step(0.8, eh) * (1.0 - smoothstep(0.05, 0.14, length(fract(ep) - 0.5 + (vec2(h2(eid + 3.0), h2(eid + 8.0)) - 0.5) * 0.5))) * smoothstep(0.1, 0.5, d) * fresh;
		hot += ember * 1.2;
		cb = mix(col_mid, col_tail, clamp((1.0 - heat) * 0.85 + age01 * 0.3, 0.0, 1.0));
	} else if (mode == 5) {
		// Ice: faceted shards on a skewed lattice. Whole facets drop away with age, the edges stay bright.
		vec2 g = vec2(tc * 11.0 + w01 * 2.4, w01 * 5.0 - tc * 3.0);
		vec2 id = floor(g);
		vec2 fr = fract(g);
		float tri = step(1.0, fr.x + fr.y);
		float hs = h2(id + tri * 3.7 + seed);
		float hs2 = h2(id * 1.7 + tri * 9.1 + 5.0);
		float keep = step(pow(age01, 0.7) * 0.95, hs * 0.85 + 0.12 + w01 * 0.25);
		float ed = min(min(fr.x, fr.y), abs(fr.x + fr.y - 1.0));
		float edge_l = 1.0 - smoothstep(0.0, 0.07, ed);
		float shade = 0.2 + 0.8 * hs2 * hs2;
		float coarse = nz(vec2(tc * 0.9, w01 * 1.0 + 0.2));
		float teeth = smoothstep(0.0, 0.14, w01 * (0.6 + 0.8 * coarse) - 0.05);
		body = keep * shade * teeth * (0.3 + 0.7 * basefade) * soft * ramp * 0.9;
		vec2 gp = vec2(tc * 13.0, w01 * 6.0);
		vec2 gid = floor(gp);
		float glint = sparkle(fract(gp) - 0.5 + (vec2(h2(gid + 2.0), h2(gid + 5.0)) - 0.5) * 0.4) * step(0.7, h2(gid + 9.0)) * fresh;
		hot = keep * edge_l * (0.35 + 0.75 * hs2) * pow(fresh, 0.7) * teeth * 0.9 + tipline * pow(fresh, 1.2) * 0.8 * (0.6 + 0.6 * n2) + lead * 0.1 * keep + glint * 0.9;
		cb = mix(col_mid, col_core, edge_l * 0.25 + hs2 * 0.3);
	} else if (mode == 6) {
		// Lightning: three jagged strands and short forks. Each strand blinks on its own at a fast rate.
		float s = tc * 6.0;
		float fq = floor(clock * 22.0);
		float d1 = abs(w01 - (0.30 + (zz(s, 1.0) - 0.5) * 0.6 + (zz(s * 3.1, 2.0) - 0.5) * 0.28));
		float d2 = abs(w01 - (0.62 + (zz(s * 1.2 + 5.0, 3.0) - 0.5) * 0.6 + (zz(s * 2.9 + 3.0, 4.0) - 0.5) * 0.28));
		float d3 = abs(w01 - (0.86 + (zz(s * 0.9 + 9.0, 5.0) - 0.5) * 0.4 + (zz(s * 3.7 + 1.0, 6.0) - 0.5) * 0.18));
		float d4 = abs(w01 - (0.46 + (zz(s * 2.2 + 2.0, 7.0) - 0.5) * 0.8));
		float f1 = step(0.2, h1(fq + 1.7)) * (0.6 + 0.4 * h1(fq + 5.0));
		float f2 = step(0.2, h1(fq * 1.7 + 4.2)) * (0.6 + 0.4 * h1(fq + 9.0));
		float f3 = step(0.25, h1(fq * 2.3 + 8.8)) * (0.6 + 0.4 * h1(fq + 2.0));
		float fkv = step(0.5, h1(floor(s * 1.2) + fq * 3.1)) * smoothstep(0.35, 0.65, zz(s * 0.7 + 7.0, 8.0));
		float core = exp(-d1 * d1 * 2200.0) * f1 + exp(-d2 * d2 * 2200.0) * f2 + exp(-d3 * d3 * 2000.0) * f3 + exp(-d4 * d4 * 3500.0) * 0.8 * fkv;
		float halo = exp(-d1 * d1 * 110.0) * f1 + exp(-d2 * d2 * 110.0) * f2 + exp(-d3 * d3 * 110.0) * f3;
		float alive = smoothstep(0.0, 0.5, fresh);
		float prof = smoothstep(0.0, 0.1, w01) * (1.0 - smoothstep(0.94, 1.0, w01));
		body = halo * 0.3 * prof * soft * ramp;
		hot = core * prof * alive * ramp * 0.9 + lead * halo * 0.3;
		rf = 0.6;
	} else if (mode == 7) {
		// Petals: a soft pink body with petal shapes scattered over it. Each petal turns as it drifts.
		vec2 p = vec2(tc * 11.0 - clock * 0.6, w01 * 4.5 + tc * 1.2);
		vec2 id = floor(p);
		vec2 q = fract(p) - 0.5;
		float hp1 = h2(id + seed);
		float hp2 = h2(id + 17.3);
		float ang = hp1 * 6.2831853 + clock * (hp2 - 0.5) * 6.0;
		vec2 qr = vec2(cos(ang) * q.x - sin(ang) * q.y, sin(ang) * q.x + cos(ang) * q.y);
		float pet = 1.0 - smoothstep(0.0, 0.12, length(qr * vec2(1.0, 2.0) + vec2(0.0, qr.x * qr.x * 3.0)) - 0.15 - 0.06 * hp2);
		float present = step(age01 * 0.9, hp2 * 0.8 + 0.18);
		float mist = nz(vec2(tc * 1.0, w01 * 1.0 + 0.4));
		float prof = smoothstep(0.0, 0.3, w01) * (1.0 - smoothstep(0.85, 1.0, w01) * 0.5);
		body = (mist * 0.45 * prof + pet * present * (0.6 + 0.5 * hp1) * smoothstep(0.05, 0.4, w01)) * soft * ramp * (0.5 + 0.5 * thin);
		hot = pet * present * hp1 * pow(fresh, 1.2) * 0.8 + tipline * pow(fresh, 1.3) * 0.7 * (0.6 + 0.6 * n2) + lead * 0.3 * mist;
		cb = mix(col_mid, col_core, pet * 0.45);
	} else if (mode == 8) {
		// Water: flowing wave bands, a caustic net, strong refraction.
		float ph = w01 * 8.0 + 1.3 * sin(tc * 13.0 - clock * 6.0) + 0.7 * sin(tc * 29.0 + clock * 8.0 + w01 * 3.0);
		float band = pow(0.5 + 0.5 * sin(ph * 6.2831853), 3.0);
		float c1 = nz(vec2(tc * 1.6 + clock * 0.5, w01 * 1.0 + clock * 0.35));
		float c2 = nz(vec2(tc * 1.9 - clock * 0.4 + 0.5, w01 * 1.2 - clock * 0.3 + 0.3));
		float caus = 1.0 - smoothstep(0.0, 0.06, abs(c1 - c2));
		float prof = smoothstep(0.0, 0.2, w01) * (1.0 - smoothstep(0.93, 1.0, w01) * 0.4);
		float alive = smoothstep(pow(age01, 0.9) * 0.8 - 0.05, pow(age01, 0.9) * 0.8 + 0.2, nz(vec2(tc * 0.9 + 0.1, w01 * 1.0)) * 1.1 + 0.05);
		body = (0.3 + 0.35 * band) * prof * alive * soft * ramp;
		hot = (band * 0.35 + caus * 0.55) * prof * alive * pow(fresh, 0.9) + tipline * pow(fresh, 1.1) * 0.9 * (0.6 + 0.6 * band) + lead * band * 0.3;
		cb = mix(col_mid, col_core, band * 0.25);
		rf = 2.6;
		roff = vec2(band - 0.5, c1 - 0.5) * 1.3;
	} else if (mode == 9) {
		// Wind: long thin streak lines that waver a little. Each lane has its own dashes.
		float wv = w01 + sin(tc * 9.0 + w01 * 7.0 + clock * 3.0) * 0.012;
		float lane = floor(wv * 13.0);
		float lf = fract(wv * 13.0);
		float lh = h1(lane + 3.0 + seed);
		float dash = smoothstep(0.42, 0.62, nz(vec2(tc * 0.7 + lh * 7.0, lane * 0.173)));
		float lw = 0.07 + 0.16 * lh;
		float ln = 1.0 - smoothstep(lw * 0.5, lw, abs(lf - 0.5));
		float st = ln * dash * (0.45 + 0.55 * lh);
		float lane2 = floor(wv * 41.0 + 0.5);
		float lf2 = fract(wv * 41.0 + 0.5);
		float dash2 = smoothstep(0.5, 0.68, nz(vec2(tc * 1.4 + h1(lane2 + 8.0) * 9.0, lane2 * 0.311 + 0.2)));
		float st2 = (1.0 - smoothstep(0.03, 0.1, abs(lf2 - 0.5))) * dash2 * 0.45;
		float alive = step(pow(age01, 0.8) * 0.9, nz(vec2(tc * 0.9 + 0.3, lane * 0.4)) * 1.1 + 0.1);
		float prof = smoothstep(0.0, 0.12, w01) * (1.0 - smoothstep(0.93, 1.0, w01));
		body = (st + st2) * prof * alive * soft * ramp * 0.8;
		hot = st * prof * alive * pow(fresh, 1.4) * 0.8 + tipline * pow(fresh, 1.3) * 0.45 + lead * st * 0.8;
		rf = 0.5;
	} else if (mode == 10) {
		// Dragon: gold fish scales. Each scale is an arc that opens toward the head; rim bright, hot edge on the cutting side.
		vec2 g = vec2(tc * 12.0, w01 * 5.0);
		float row = floor(g.y);
		vec2 cell = vec2(fract(g.x + row * 0.5) - 0.5, fract(g.y) - 0.5);
		float d = length(cell * vec2(1.0, 1.1));
		float rim = smoothstep(0.33, 0.47, d) * (1.0 - smoothstep(0.47, 0.58, d));
		rim *= smoothstep(-0.1, 0.12, -cell.x);
		float sh = clamp(1.0 - d * 1.4 + cell.x * 0.4, 0.0, 1.0);
		float hsc = h2(vec2(floor(g.x + row * 0.5), row) + seed);
		float alive = smoothstep(pow(age01, 0.9) * 0.9 - 0.05, pow(age01, 0.9) * 0.9 + 0.15, nz(vec2(tc * 0.9 + 0.15, w01 * 1.0)) * 1.1 + 0.05);
		float prof = smoothstep(0.0, 0.1, w01);
		body = (0.3 + 0.55 * sh * (0.7 + 0.5 * hsc)) * prof * alive * soft * ramp * (0.5 + 0.5 * thin);
		hot = rim * prof * alive * (0.5 + 0.6 * hsc) * pow(fresh, 0.8) + tipline * pow(fresh, 1.1) * 1.2 + lead * 0.35 * alive;
		cb = mix(col_mid, col_tail, smoothstep(0.35, 1.0, d) * 0.6 + age01 * 0.3);
	} else if (mode == 11) {
		// Dark: purple-black smoke that darkens the screen, with a red glowing edge on the smoke.
		float s1 = nz(vec2(tc * 1.0 + clock * 0.3, w01 * 1.2 - clock * 0.7));
		float s2 = nz(vec2(tc * 2.4 - clock * 0.5 + 0.3, w01 * 2.0 + clock * 0.9 + 0.2));
		float sm = s1 * 0.62 + s2 * 0.38;
		float dry = pow(age01, 0.8) * 0.55;
		float prof = smoothstep(0.0, 0.25, w01) * (1.0 - smoothstep(0.9, 1.0, w01) * 0.5);
		float x = sm * 0.9 + prof * 0.55 - 0.3 - dry;
		cover = smoothstep(0.0, 0.16, x) * (1.0 - age01 * 0.5) * ramp;
		dark = 0.9;
		float band = smoothstep(0.0, 0.06, x) * (1.0 - smoothstep(0.06, 0.2, x));
		body = cover * 0.1 * s2;
		hot = band * pow(fresh, 0.9) * (0.6 + 0.8 * s2) * 0.9 + tipline * pow(fresh, 1.1) * 0.7 * cover + lead * band * 0.5;
		cb = mix(col_mid, col_tail, 0.5);
		rf = 0.7;
	} else if (mode == 12) {
		// Poison: green bubbles of two sizes that rise over a thin green mist.
		vec2 p1 = vec2(tc * 7.0, w01 * 3.2 + clock * 0.7);
		vec2 id1 = floor(p1);
		vec2 q1 = fract(p1) - 0.5;
		float hb1 = h2(id1 + seed);
		vec2 off1 = (vec2(h2(id1 + 4.1), h2(id1 + 9.7)) - 0.5) * 0.4;
		float d1 = length(q1 - off1);
		float r1 = 0.14 + 0.2 * hb1;
		float rim1 = smoothstep(r1 - 0.06, r1, d1) * (1.0 - smoothstep(r1, r1 + 0.05, d1));
		float fill1 = (1.0 - smoothstep(r1 - 0.02, r1, d1)) * 0.2;
		vec2 p2 = vec2(tc * 15.0 + 3.0, w01 * 6.5 + clock * 1.3 + 1.7);
		vec2 id2 = floor(p2);
		vec2 q2 = fract(p2) - 0.5;
		float hb2 = h2(id2 + 21.0);
		vec2 off2 = (vec2(h2(id2 + 1.3), h2(id2 + 6.1)) - 0.5) * 0.45;
		float d2 = length(q2 - off2);
		float r2 = 0.12 + 0.13 * hb2;
		float rim2 = smoothstep(r2 - 0.05, r2, d2) * (1.0 - smoothstep(r2, r2 + 0.04, d2));
		float pres1 = step(pow(age01, 0.8) * 0.9, hb1 * 0.85 + 0.15);
		float pres2 = step(pow(age01, 0.8) * 0.9, hb2 * 0.85 + 0.15);
		float mist = nz(vec2(tc * 1.2, w01 * 1.0 + clock * 0.3));
		float prof = smoothstep(0.0, 0.2, w01) * (1.0 - smoothstep(0.9, 1.0, w01) * 0.5);
		body = (mist * 0.45 * prof + (rim1 * 0.7 + fill1) * pres1 + rim2 * 0.5 * pres2) * soft * ramp;
		hot = (rim1 * pres1 * 0.7 + rim2 * pres2 * 0.5) * pow(fresh, 0.9) + tipline * pow(fresh, 1.2) * 0.6 * (0.6 + 0.7 * n2) + lead * mist * 0.2;
		cb = mix(col_mid, col_tail, 0.4 + age01 * 0.3);
	} else if (mode == 13) {
		// Light: a wide white-gold glow with thin diagonal rays, four-point sparkles and a white hot edge.
		float ray = pow(abs(sin((tc * 15.0 + w01 * 6.0) * 3.14159265)), 30.0) * (0.4 + 0.8 * nz(vec2(tc * 1.5, w01 * 1.0 + 0.4)));
		float ray2 = pow(abs(sin((tc * 9.0 + w01 * 4.0) * 3.14159265 + 1.7)), 40.0) * 0.7;
		float wide = smoothstep(0.0, 0.75, w01) * (1.0 - smoothstep(0.96, 1.0, w01) * 0.5);
		float alive = smoothstep(pow(age01, 0.9) * 0.8 - 0.05, pow(age01, 0.9) * 0.8 + 0.25, 0.4 + nz(vec2(tc * 0.9, w01 * 1.0)) * 0.8);
		vec2 sp = vec2(tc * 12.0, w01 * 5.0);
		vec2 sid = floor(sp);
		vec2 sq = fract(sp) - 0.5 + (vec2(h2(sid + 2.0), h2(sid + 5.0)) - 0.5) * 0.4;
		float star = sparkle(sq) * step(0.55, h2(sid + 9.0)) * fresh;
		body = wide * (0.35 + 0.2 * n2) * alive * soft * ramp;
		hot = (ray * 0.7 + ray2 * 0.4) * wide * alive * pow(fresh, 1.1) + tipline * pow(fresh, 0.9) * 1.2 + lead * (0.4 + 0.4 * n2) * wide + star * 1.1;
		cb = mix(col_mid, col_tail, age01);
	} else {
		// Spirit: pale smoky wisps. Soft ridged lines that curl slowly, with low alpha.
		float wr = (nz(vec2(tc * 1.4 + clock * 0.2, w01 * 1.0)) - 0.5) * 1.1;
		float r1 = 1.0 - abs(nz(vec2(tc * 1.5 - clock * 0.25, w01 * 1.4 + wr)) * 2.0 - 1.0);
		float r2 = 1.0 - abs(nz(vec2(tc * 3.0 + clock * 0.3 + 0.4, w01 * 2.6 + wr * 1.5 + 0.7)) * 2.0 - 1.0);
		float wisp = pow(r1, 6.0) * 0.7 + pow(r2, 9.0) * 0.4;
		float mist = nz(vec2(tc * 0.8, w01 * 1.0 + 0.5));
		float prof = smoothstep(0.0, 0.3, w01) * (1.0 - smoothstep(0.88, 1.0, w01));
		float alive = smoothstep(pow(age01, 0.85) * 0.9, pow(age01, 0.85) * 0.9 + 0.3, mist * 1.2 + 0.15);
		body = (wisp * 0.55 + mist * 0.22) * prof * alive * soft * ramp;
		hot = wisp * prof * alive * pow(fresh, 1.2) * 0.35 + tipline * pow(fresh, 1.4) * 0.35 * (0.6 + 0.6 * n2) + lead * wisp * 0.25;
		cb = mix(col_mid, col_tail, age01 * 0.7);
	}
	float I = (body * 0.8 + hot) * intensity * em;
	vec3 glow = (cb * body * 0.8 + cc * hot) * intensity * em;
	float a = max(smoothstep(0.0, 0.22, I), cover * em);
	vec2 off = roff * refract_amt * rf * a * (0.4 + soft);
	vec3 scr = texture(screen_tex, SCREEN_UV + off).rgb;
	ALBEDO = scr * (1.0 - dark) + glow / max(a, 0.05);
	ALPHA = a;
}
