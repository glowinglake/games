shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
// Spikes that burst out of the ground: ice, earth, crystal, thorn, lightning. Opaque, lit by a fake sun.
// The baked mesh holds many spikes (12 sides, 6 rows each). Per vertex:
//   UV = (angle 0..1, height 0 at the base .. 1 at the tip), UV2 = foot position in unit space,
//   COLOR = (height random, width random, start delay, id random). The id random doubles as the rank used by `show`.
// The vertex stage builds the cone, so the CPU only sets uniforms and the node position and yaw.
// Modes: 0 ice, 1 earth, 2 crystal, 3 thorn, 4 lightning.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec2 ext = vec2(8.0, 8.0);         // metres per unit of UV2.x and UV2.y
uniform vec2 spk = vec2(1.8, 0.35);         // spike height and base radius in metres
uniform float show = 1.0;                  // spikes with an id above this are folded away
uniform float delay_span = 0.4;            // fraction of the life over which the start delays spread
uniform float hold_end = 0.72;             // the spikes start to sink at this fraction of the life
uniform float lean = 0.2;                  // how far the spikes tilt outward
uniform vec3 sun_dir = vec3(0.35, 0.22, 0.9);
uniform vec3 col_a : source_color = vec3(0.95, 1.0, 1.0);    // tip and edge highlight
uniform vec3 col_b : source_color = vec3(0.55, 0.82, 1.0);   // lit side
uniform vec3 col_c : source_color = vec3(0.12, 0.28, 0.5);   // shaded side
varying float vv;
varying float rid;

float nz(vec2 p) {
	return texture(noise, p).r;
}

void vertex() {
	float v = UV.y;
	float a = UV.x * 6.2831853;
	rid = COLOR.a;
	vv = v;
	float dl = COLOR.b * delay_span;
	float x = clamp((t - dl) / 0.14, 0.0, 1.0);
	float grow = 1.0 + 2.70158 * pow(x - 1.0, 3.0) + 1.70158 * pow(x - 1.0, 2.0);
	grow = x <= 0.0 ? 0.0 : grow;
	float sink = 1.0 - smoothstep(hold_end + dl * 0.2, 1.0, t);
	float hgt = spk.x * (0.45 + 0.9 * COLOR.r) * grow * sink;
	float rad = spk.y * (0.6 + 0.8 * COLOR.g);
	float live = smoothstep(0.0, 0.1, grow * sink);      // a spike that has not started is a point
	vec3 base = vec3(UV2.x * ext.x, 0.0, UV2.y * ext.y);
	float r = rad * (1.0 - v);
	vec3 lo = vec3(0.0);
	float slope = 0.45;
	if (mode == 0) {
		r = rad * pow(1.0 - v, 0.9);
	} else if (mode == 1) {
		r = rad * pow(1.0 - v, 0.8) * (1.0 + 0.3 * sin(v * 17.0 + rid * 30.0) * (1.0 - v));
		lo.x += (nz(vec2(rid * 7.0, v * 2.0)) - 0.5) * 0.14 * hgt * v;
	} else if (mode == 2) {
		float fa = fract(UV.x * 6.0) - 0.5;
		float hexk = 0.866 / cos(fa * 1.0472);
		r = rad * hexk * (v < 0.62 ? 1.0 : (1.0 - v) / 0.38);
		slope = v < 0.62 ? 0.0 : 0.9;
	} else if (mode == 3) {
		r = rad * 0.65 * pow(1.0 - v, 1.2);
		lo.x += v * v * hgt * 0.4 * (rid > 0.5 ? 1.0 : -1.0);
		slope = 0.3;
	} else {
		r = rad * 0.55 * pow(1.0 - v, 1.4);
		lo.x += (nz(vec2(rid * 9.0, v * 3.0 + floor(age * 14.0) * 0.21)) - 0.5) * 0.7 * v;
		slope = 0.2;
	}
	r *= live;
	vec2 outd = normalize(vec2(UV2.x + 0.0001, UV2.y + 0.0001));
	float la = rid * 6.2831853;
	vec2 ld = outd * lean + vec2(cos(la), sin(la)) * lean * 0.7;
	vec3 local = vec3(cos(a) * r, v * hgt, sin(a) * r) + lo + vec3(ld.x, 0.0, ld.y) * v * v * hgt;
	if (COLOR.a > show) {
		local = vec3(0.0);
	}
	VERTEX = base + local;
	NORMAL = normalize(vec3(cos(a), slope, sin(a)));
}

void fragment() {
	vec3 n = normalize(NORMAL);
	if (mode == 2) {
		n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	}
	vec3 vw = normalize(VIEW);
	if (dot(n, vw) < 0.0) {
		n = -n;
	}
	vec3 L = normalize((VIEW_MATRIX * vec4(sun_dir, 0.0)).xyz);
	float diff = clamp(dot(n, L) * 0.5 + 0.5, 0.0, 1.0);
	float rim = pow(1.0 - clamp(dot(n, vw), 0.0, 1.0), 2.5);
	float v = vv;
	float mott = nz(vec2(UV.x * 5.0 + rid * 9.0, v * 2.0));
	vec3 c = mix(col_c, col_b, diff);
	if (mode == 0) {
		// Ice: glassy, bright rim and tip, faint inner streaks.
		c = mix(col_c, col_b, clamp(diff * (0.7 + 0.5 * mott), 0.0, 1.0));
		c = mix(c, col_a, clamp(rim * 0.8 + smoothstep(0.75, 1.0, v) * 0.7 + pow(diff, 4.0) * 0.3, 0.0, 1.0));
	} else if (mode == 1) {
		// Earth: rough rock with layers.
		float layer = 0.75 + 0.25 * sin(v * 28.0 + rid * 20.0 + mott * 4.0);
		c = mix(col_c, col_b, diff * (0.6 + 0.6 * mott) * layer);
		c = mix(c, col_a, smoothstep(0.55, 0.0, v) * 0.18 * mott + rim * 0.12);
	} else if (mode == 2) {
		// Crystal: hard facets, a glow inside near the foot, a white tip.
		float inner = smoothstep(0.6, 0.0, v) * (0.5 + 0.5 * mott);
		c = mix(col_c, col_b, clamp(diff * 1.1, 0.0, 1.0));
		c = mix(c, col_a, clamp(inner * 0.6 + rim * 0.7 + smoothstep(0.8, 1.0, v) * 0.6, 0.0, 1.0));
	} else if (mode == 3) {
		// Thorn: dark bark, light tip, ridges.
		float ridge = 0.8 + 0.2 * sin(UV.x * 6.2831853 * 3.0 + v * 6.0);
		c = mix(col_c, col_b, diff * ridge * (0.6 + 0.6 * mott));
		c = mix(c, col_a, smoothstep(0.7, 1.0, v) * 0.7 + rim * 0.15);
	} else {
		// Lightning: a needle of light.
		float fl = 0.75 + 0.25 * sin(age * 60.0 + rid * 50.0);
		c = mix(col_b, col_a, clamp(0.4 + (1.0 - v) * 0.6 + rim * 0.5, 0.0, 1.0)) * fl;
	}
	ALBEDO = c * intensity;
}
