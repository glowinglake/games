// Camera facing ribbon for effects. Shared by fx_ribbon.gdshader (additive) and fx_ribbon_mix.gdshader (alpha).
// The CPU gives up to 24 points. The vertex shader joins them with a Catmull-Rom curve.
const int N = 24;
uniform vec4 pts[N];      // xyz = position, w = width scale 0..1
uniform int count = 0;
uniform int mode = 0;
uniform float width = 0.2;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform float t = 0.0;     // life 0..1
uniform float age = 0.0;   // seconds
uniform vec3 col_a : source_color = vec3(1.0);
uniform vec3 col_b : source_color = vec3(0.6);
uniform vec3 col_c : source_color = vec3(0.2);
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
varying vec3 vdat;        // x = along 0..1, y = across -1..1, z = width scale

vec3 cr3(vec3 p0, vec3 p1, vec3 p2, vec3 p3, float u) {
	float u2 = u * u;
	float u3 = u2 * u;
	return 0.5 * ((2.0 * p1) + (-p0 + p2) * u + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3);
}

vec3 curve_pos(float f) {
	int n = max(count, 2);
	f = clamp(f, 0.0, float(n - 1) - 0.0001);
	int i1 = int(floor(f));
	float u = f - float(i1);
	int i0 = max(i1 - 1, 0);
	int i2 = min(i1 + 1, n - 1);
	int i3 = min(i1 + 2, n - 1);
	return cr3(pts[i0].xyz, pts[i1].xyz, pts[i2].xyz, pts[i3].xyz, u);
}

void vertex() {
	int n = max(count, 2);
	float f = UV.x * float(n - 1);
	vec3 p = curve_pos(f);
	float e = 0.02;
	vec3 tg = curve_pos(f + e) - curve_pos(f - e);
	tg = length(tg) > 0.00001 ? normalize(tg) : vec3(0.0, 1.0, 0.0);
	int i1 = min(int(floor(min(f, float(n - 1) - 0.0001))), n - 2);
	float ws = mix(pts[i1].w, pts[i1 + 1].w, f - float(i1));
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - p);
	vec3 side = cross(tg, to_cam);
	side = length(side) > 0.00001 ? normalize(side) : vec3(1.0, 0.0, 0.0);
	float v = UV.y * 2.0 - 1.0;
	vec3 wp = p + side * v * width * ws;
	vdat = vec3(UV.x, v, ws);
	if (count < 2) {
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

float nz(vec2 uv) {
	return texture(noise, uv).r;
}

// Returns rgb = color (HDR), a = coverage 0..1.
vec4 ribbon_color() {
	float u = vdat.x;
	float v = vdat.y;
	float av = abs(v);
	float k = t;
	float env_t = smoothstep(0.0, 0.08, k) * (1.0 - smoothstep(0.65, 1.0, k));
	float ends = smoothstep(0.0, 0.06, u) * smoothstep(1.0, 0.94, u);
	vec3 c = col_b;
	float a = 0.0;
	if (mode == 0) {
		// Beam: a hot core and a soft halo.
		float core = exp(-v * v * 22.0);
		float halo = exp(-v * v * 3.0);
		float pulse = 0.85 + 0.15 * sin(u * 30.0 - age * 12.0);
		a = clamp(core * 1.3 + halo * 0.35, 0.0, 1.0) * pulse;
		c = mix(col_b, col_a, core);
	} else if (mode == 1) {
		// Lightning: thin white core, blue halo, fast flicker.
		float core = exp(-v * v * 60.0);
		float halo = exp(-v * v * 6.0) * 0.4;
		float fl = 0.65 + 0.35 * sin(age * 90.0 + seed * 7.0 + u * 20.0);
		a = clamp(core * 1.6 + halo, 0.0, 1.0) * fl;
		c = mix(col_b, col_a, clamp(core * 1.4, 0.0, 1.0));
	} else if (mode == 2) {
		// Dragon: scales, a bright belly, and flame wisps on the edge.
		vec2 g = vec2(u * 16.0, v * 3.2);
		float row = floor(g.y + 0.5);
		vec2 cell = vec2(fract(g.x + row * 0.5) - 0.5, fract(g.y + 0.5) - 0.5);
		float d = length(cell * vec2(1.0, 1.15));
		float rim = smoothstep(0.28, 0.5, d);
		float body = 1.0 - smoothstep(0.82, 1.0, av);
		float belly = smoothstep(0.55, -0.2, v);
		vec3 sc = mix(col_b, col_a, belly * 0.7);
		c = mix(sc * (0.55 + 0.45 * (1.0 - d)), col_a, rim * 0.55);
		float wisp = nz(vec2(u * 3.0 - age * 1.5, v * 1.2 + seed)) * smoothstep(0.7, 1.0, av) * (1.0 - smoothstep(1.0, 1.0, av));
		a = max(body * 0.95, wisp * 0.6);
		c = mix(c, col_c, wisp * 0.6);
	} else if (mode == 3) {
		// Flame ribbon.
		float n1 = nz(vec2(u * 2.5 - age * 1.8, v * 0.6 + seed));
		float n2 = nz(vec2(u * 5.0 - age * 3.0 + 0.3, v * 1.3 + seed * 2.0));
		float shape = pow(max(1.0 - av, 0.0), 1.1);
		float heat = clamp(shape * (0.45 + n1 * 0.9) + n2 * 0.15 - u * 0.0, 0.0, 1.0);
		a = smoothstep(0.12, 0.5, heat);
		c = mix(col_c, col_b, smoothstep(0.2, 0.6, heat));
		c = mix(c, col_a, smoothstep(0.6, 0.95, heat));
	} else if (mode == 4) {
		// Wind: thin streaks that slide along the ribbon.
		float n = nz(vec2(u * 1.5 - age * 1.4, v * 0.5 + seed));
		float lines = pow(abs(sin(v * 9.0 + n * 4.0 + seed)), 14.0);
		float lines2 = pow(abs(sin(v * 21.0 - n * 3.0 + 1.3)), 24.0) * 0.6;
		a = (lines + lines2) * (1.0 - av) * (0.35 + n * 0.8);
		c = mix(col_b, col_a, lines);
	} else if (mode == 5) {
		// Water stream: smooth body, moving highlights, foam at the edge.
		float wv = sin(u * 16.0 - age * 9.0 + v * 2.5) * 0.5 + 0.5;
		float body = 1.0 - smoothstep(0.7, 1.0, av);
		float foam = smoothstep(0.55, 0.95, nz(vec2(u * 6.0 - age * 2.0, v * 2.0 + seed)) + av * 0.5);
		a = body * (0.55 + 0.35 * wv) + foam * smoothstep(0.6, 1.0, av) * 0.5;
		c = mix(col_c, col_b, wv);
		c = mix(c, col_a, foam * smoothstep(0.5, 1.0, av));
	} else if (mode == 6) {
		// Ink stroke: dry brush bristles and a tapered tail. Use fx_ribbon_mix for a dark stroke.
		float br = nz(vec2(u * 0.5, v * 5.0 + seed));
		float br2 = nz(vec2(u * 1.7 + 0.4, v * 12.0 + seed * 3.0));
		float taper = smoothstep(0.0, 0.3, u) * (0.6 + 0.4 * smoothstep(1.0, 0.7, u));
		float lim = (1.0 - av * av) * taper;
		float dry = smoothstep(0.38, 0.62, br * 0.6 + br2 * 0.4 + lim * 0.75 - 0.35 - (1.0 - u) * 0.0);
		a = dry * smoothstep(0.0, 0.12, lim + 0.05);
		c = mix(col_c, col_b, br2);
	} else if (mode == 7) {
		// Holy beam: broad soft glow with a white core and slow rays.
		float core = exp(-v * v * 30.0);
		float glow = exp(-av * 1.8);
		float rays = 0.6 + 0.4 * sin(v * 18.0 + age * 2.0 + nz(vec2(u * 2.0, seed)) * 6.0);
		a = clamp(core * 1.4 + glow * 0.5 * rays, 0.0, 1.0);
		c = mix(col_b, col_a, clamp(core * 1.5, 0.0, 1.0));
	} else if (mode == 8) {
		// Energy: two twisting lines around a core.
		float h = sin(u * 26.0 - age * 15.0 + seed) * 0.5;
		float l1 = exp(-pow((v - h) * 8.0, 2.0));
		float l2 = exp(-pow((v + h) * 8.0, 2.0));
		float core = exp(-v * v * 40.0) * 0.8;
		a = clamp(l1 + l2 + core, 0.0, 1.0);
		c = mix(col_b, col_a, clamp(core + (l1 + l2) * 0.4, 0.0, 1.0));
	} else if (mode == 9) {
		// Poison: bubbly noise with bright blobs.
		float n = nz(vec2(u * 4.0 - age * 0.8, v * 1.4 + seed));
		float blobs = smoothstep(0.5, 0.62, n + (1.0 - av) * 0.35);
		float rimb = smoothstep(0.5, 0.58, n + (1.0 - av) * 0.35) - smoothstep(0.58, 0.7, n + (1.0 - av) * 0.35);
		a = blobs * 0.85;
		c = mix(col_c, col_b, blobs);
		c = mix(c, col_a, rimb * 2.0);
	} else {
		// Spirit: smoky, pale, with soft wisps.
		float n = nz(vec2(u * 2.0 - age * 0.9, v * 0.8 + seed));
		float n2 = nz(vec2(u * 4.0 - age * 1.7 + 0.5, v * 1.7 + seed * 2.0));
		float shape = pow(max(1.0 - av, 0.0), 1.3);
		a = clamp(shape * (0.2 + n * 0.9) + n2 * 0.1 * shape, 0.0, 1.0);
		c = mix(col_b, col_a, shape * n);
	}
	a *= ends * env_t;
	return vec4(c * intensity, clamp(a, 0.0, 1.0));
}
