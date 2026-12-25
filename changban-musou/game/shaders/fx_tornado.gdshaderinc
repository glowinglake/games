// Funnel effects. Shared by fx_tornado.gdshader (additive) and fx_tornado_mix.gdshader (alpha blend).
// The mesh is a tube of radius 1 and height 1 (UV.x around, seamless; UV.y 0 at the bottom). The vertex stage makes it a
// leaning funnel and the fragment stage turns the pattern around the axis.
// Modes: 0 wind, 1 fire, 2 water, 3 dark, 4 ice, 5 sand, 6 lightning. Additive: 1 6. Alpha: 0 2 3 4 5.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform float spin = 1.0;                                    // turns per second of the pattern
uniform vec2 dims = vec2(2.2, 7.0);                          // radius and height in metres
uniform vec3 col_a : source_color = vec3(1.0, 1.0, 1.0);     // highlight
uniform vec3 col_b : source_color = vec3(0.8, 0.85, 0.85);   // body
uniform vec3 col_c : source_color = vec3(0.35, 0.4, 0.42);   // dark side
varying float cfade;

float nz(vec2 p) {
	return texture(noise, p).r;
}
float h11(float n) {
	return fract(sin(n * 127.1 + seed * 3.7) * 43758.5453);
}

void vertex() {
	float v = UV.y;
	float k = 1.6;
	float tip = 0.16;
	if (mode == 2) {
		k = 1.9;
		tip = 0.12;
	} else if (mode == 5) {
		k = 1.3;
		tip = 0.25;
	} else if (mode == 3) {
		k = 1.4;
		tip = 0.2;
	} else if (mode == 6) {
		tip = 0.1;
	}
	float r = mix(tip, 1.0, pow(v, k));
	r *= 0.88 + 0.24 * nz(vec2(UV.x * 3.0 + seed, v * 0.7 - age * 0.35));
	r *= 1.0 - 0.4 * smoothstep(0.8, 1.0, t);
	VERTEX.xz *= r;
	VERTEX.x += sin(age * 2.2 + v * 3.5 + seed) * 0.22 * v;
	VERTEX.z += cos(age * 1.9 + v * 3.0 + seed) * 0.18 * v;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	cfade = smoothstep(1.0, 4.5, distance(wp, CAMERA_POSITION_WORLD));
}

// Returns rgb (HDR, not yet multiplied by the alpha) and the coverage in a.
vec4 tornado_color(vec2 uv, vec3 nrm, vec3 view) {
	float u = uv.x;
	float v = uv.y;
	float fac = clamp(abs(dot(normalize(nrm), normalize(view))), 0.0, 1.0);
	float rim = 1.0 - fac;
	float g = 1.0 - pow(1.0 - clamp(t / 0.2, 0.0, 1.0), 3.0);
	float front = 1.0 - smoothstep(g * 1.15 - 0.15, g * 1.15, v);
	float life = 1.0 - smoothstep(0.78, 1.0, t);
	float sp = age * spin;
	float tw = v * 1.5 - sp;                       // twist: pattern lags behind higher up
	float topfade = 1.0 - smoothstep(0.82, 1.0, v);
	float basefade = smoothstep(0.0, 0.05, v);
	vec3 c = col_b;
	float a = 0.0;
	if (mode == 0) {
		// Wind: bands of air that turn, with dust lines and a darker core.
		float b1 = pow(0.5 + 0.5 * sin((u * 6.0 + tw) * 6.2831853), 3.0);
		float n = nz(vec2(u * 4.0 + tw * 0.7 + seed, v * 0.8 - age * 0.4));
		float n2 = nz(vec2(u * 9.0 + tw * 1.4, v * 1.7 - age * 0.9));
		float streak = smoothstep(0.45, 0.8, n * 0.6 + n2 * 0.5);
		a = (0.14 + b1 * 0.3 + streak * 0.35) * (0.45 + 0.55 * fac + rim * 0.25);
		c = mix(col_c, col_b, clamp(0.35 + n * 0.6 + fac * 0.2, 0.0, 1.0));
		c = mix(c, col_a, clamp(b1 * 0.5 + streak * 0.5, 0.0, 1.0));
	} else if (mode == 1) {
		// Fire: flame tongues that spiral up. The tip is white hot.
		float n1 = nz(vec2(u * 4.0 + tw * 0.9 + seed, v * 0.8 - age * 1.4));
		float n2 = nz(vec2(u * 9.0 + tw * 1.8, v * 1.6 - age * 2.4));
		float d = n1 * 0.65 + n2 * 0.5 + 0.3 + fac * 0.12;
		a = smoothstep(0.3 + v * 0.55, 0.55 + v * 0.55, d);
		float h = clamp(d - 0.3 - v * 0.55, 0.0, 1.0);
		c = mix(col_c, col_b, smoothstep(0.0, 0.3, h));
		c = mix(c, col_a, smoothstep(0.55, 1.0, h + pow(1.0 - v, 3.0) * 0.3));
		a *= 0.55 + 0.45 * fac;
	} else if (mode == 2) {
		// Water: a waterspout. Spiral streaks, white spray at the base.
		float s1 = nz(vec2(u * 5.0 + tw * 1.0 + seed, v * 0.5 - age * 0.6));
		float s2 = nz(vec2(u * 11.0 + tw * 2.0, v * 1.2 - age * 1.1));
		float hl = smoothstep(0.55, 0.9, s1 * 0.55 + s2 * 0.6 + rim * 0.2);
		float spray = smoothstep(0.55, 0.95, nz(vec2(u * 7.0 - sp * 2.0, v * 3.0 - age * 1.0)) + (1.0 - smoothstep(0.0, 0.25, v)) * 0.5);
		a = 0.45 + 0.2 * fac + hl * 0.2 + spray * 0.25;
		c = mix(col_c, col_b, clamp(s1 * 1.1 + fac * 0.3, 0.0, 1.0));
		c = mix(c, col_a, clamp(hl * 0.55 + spray * 0.8, 0.0, 1.0));
	} else if (mode == 3) {
		// Dark: a black funnel with violet edges and veins.
		float n = nz(vec2(u * 3.0 + tw * 0.6 + seed, v * 0.5 - age * 0.35));
		float n2 = nz(vec2(u * 6.0 + tw * 1.2 + 0.5, v * 1.0 - age * 0.7));
		float dens = smoothstep(0.2, 0.7, n * 0.65 + n2 * 0.55 + fac * 0.25);
		float vein = pow(1.0 - clamp(abs(n2 - 0.5) * 7.0, 0.0, 1.0), 3.0);
		float edge = pow(rim, 2.2);
		a = dens * 0.92;
		c = mix(col_c, col_b, clamp(edge * 0.9 + vein * 0.8, 0.0, 1.0));
		c = mix(c, col_a, clamp(vein * edge, 0.0, 1.0));
	} else if (mode == 4) {
		// Ice: a blizzard. Pale streaks and glitter in a cold haze.
		float n = nz(vec2(u * 4.0 + tw * 0.9 + seed, v * 0.7 - age * 0.5));
		float n2 = nz(vec2(u * 10.0 + tw * 2.0, v * 1.8 - age * 1.0));
		float b1 = pow(0.5 + 0.5 * sin((u * 7.0 + tw) * 6.2831853), 4.0);
		float gl = pow(nz(vec2(u * 21.0 + tw * 3.0, v * 30.0 + floor(age * 4.0) * 0.31)), 13.0) * 10.0;
		a = (0.25 + 0.35 * smoothstep(0.35, 0.8, n * 0.6 + n2 * 0.5) + b1 * 0.2) * (0.5 + 0.5 * fac + rim * 0.2);
		c = mix(col_c, col_b, clamp(n * 1.2 + fac * 0.2, 0.0, 1.0));
		c = mix(c, col_a, clamp(b1 * 0.5 + gl, 0.0, 1.0));
		a = clamp(a + gl * 0.4, 0.0, 1.0);
	} else if (mode == 5) {
		// Sand: thick tan dust with dark flecks.
		float n = nz(vec2(u * 4.0 + tw * 0.8 + seed, v * 0.6 - age * 0.45));
		float n2 = nz(vec2(u * 9.0 + tw * 1.6, v * 1.4 - age * 0.9));
		float dens = smoothstep(0.15, 0.65, n * 0.6 + n2 * 0.5 + fac * 0.15);
		float fleck = pow(nz(vec2(u * 13.0 + tw * 2.0, v * 14.0 - age * 1.2)), 9.0) * 4.0;
		a = dens * 0.88;
		c = mix(col_c, col_b, clamp(n2 * 1.3 + fac * 0.25, 0.0, 1.0));
		c = mix(c, col_a, clamp(smoothstep(0.55, 0.8, n) * 0.5, 0.0, 1.0));
		c = mix(c, col_c * 0.3, clamp(fleck, 0.0, 0.8));
		a = clamp(a + fleck * 0.15, 0.0, 1.0);
	} else {
		// Lightning: a dim storm funnel with forks that wind around it.
		float tq = floor(age * 14.0) * 0.173;
		float mu = dims.x * 6.2831853;
		float kc = (mu * mu) / 0.0121;
		float kh = (mu * mu) / 0.16;
		float line = 0.0;
		float halo = 0.0;
		float n = nz(vec2(u * 3.0 + tw * 0.5 + seed, v * 0.7 - age * 0.5));
		for (int i = 0; i < 4; i++) {
			float fi = float(i);
			float cu = fract(fi / 4.0 + seed * 0.1 - tw * 0.3 + h11(fi + tq) * 0.05);
			float jag = (nz(vec2(v * 0.8 + fi * 3.1, fi * 0.37 + tq)) - 0.5) * 0.2 + (nz(vec2(v * 2.6 + fi, tq * 2.0)) - 0.5) * 0.05;
			float du = abs(u - cu - jag);
			du = min(du, 1.0 - du);
			line += exp(-du * du * kc);
			halo += exp(-du * du * kh);
		}
		float fl = 0.6 + 0.4 * h11(floor(age * 26.0));
		a = clamp(line * 1.4 + halo * 0.22 + (0.22 + 0.3 * n) * (0.4 + 0.6 * fac), 0.0, 1.0) * mix(0.7, 1.0, fl);
		c = mix(col_c, col_b, clamp(n * 0.8 + fac * 0.2, 0.0, 1.0));
		c = mix(c, col_a, clamp(line * 1.2, 0.0, 1.0));
	}
	a *= front * life * topfade * basefade * cfade;
	return vec4(c * intensity, clamp(a, 0.0, 1.0));
}
