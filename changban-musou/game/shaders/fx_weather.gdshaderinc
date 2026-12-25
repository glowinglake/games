// Weather quads. Shared by fx_weather.gdshader. FxState builds the meshes of camera facing quads (see the header there).
// Every quad is a point in a box that repeats in world space: x and z wrap around the camera, so drops stay still in the world
// when the camera moves and the density is the same everywhere. `density` is the share of quads in use (rank is in COLOR.b).
// kind: 0 rain, 1 snow, 2 ash, 3 leaves, 4 embers, 5 fog puffs, 6 sand streaks, 7 rain splashes (flat), 8 sand haze puffs.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int kind = 0;
uniform float density = 1.0;
uniform float fade = 1.0;
uniform float intensity = 1.0;
uniform vec3 box = vec3(34.0, 22.0, 34.0);
uniform vec3 wind = vec3(2.2, 0.0, 0.8);
uniform float speed = 1.0;
uniform float size_k = 1.0;
uniform float opacity = 1.0;              // overall alpha of the quads (fog and haze are faint)
uniform vec2 yband = vec2(0.5, 3.5);      // puffs: lowest height and height range
uniform vec3 col_a : source_color = vec3(0.8, 0.85, 0.95);
uniform vec3 col_b : source_color = vec3(0.6, 0.65, 0.75);
uniform vec3 col_c : source_color = vec3(1.0, 0.5, 0.15);
varying vec4 v_a;     // x alpha, y random, z life or shade, w extra
varying vec2 v_uv;
varying float wy;

float wrapc(float v, float l) {
	return mod(v + 0.5 * l, l) - 0.5 * l;
}

// One quad: center q, edge vectors e1 and e2 (the corner is q + e1 * x + e2 * y for x and y in -0.5..0.5), and v_a data in va.
void wx_pose(vec3 cam, float T, vec4 r, out vec3 q, out vec3 e1, out vec3 e2, out vec4 va) {
	vec3 base = vec3(r.x * box.x, r.z * box.y, r.y * box.z);
	vec3 vel = vec3(0.0);
	float al = 1.0;
	float extra = 0.0;
	float life = 0.0;
	q = vec3(0.0);
	e1 = vec3(1.0, 0.0, 0.0);
	e2 = vec3(0.0, 1.0, 0.0);
	if (kind == 5 || kind == 8) {
		// Big soft puffs that drift near the ground.
		vel = wind * 0.35;
		vec3 pq = base + vel * T;
		q.x = cam.x + wrapc(pq.x - cam.x, box.x);
		q.z = cam.z + wrapc(pq.z - cam.z, box.z);
		q.y = yband.x + r.z * yband.y;
		float d = length(q.xz - cam.xz);
		float dc = distance(q, cam);
		al = smoothstep(3.0, 9.0, dc) * (1.0 - smoothstep(0.36 * box.x, 0.5 * box.x, d)) * (0.75 + 0.25 * sin(T * 0.3 + r.x * 30.0));
		float sc = (6.0 + 6.0 * r.w) * size_k;
		vec3 f = normalize(cam - q);
		vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), f));
		e1 = side * sc;
		e2 = cross(f, side) * sc;
		life = r.x;
	} else if (kind == 7) {
		// Splash rings on the ground near the camera.
		float period = 0.45 + 0.5 * r.w;
		float u = fract(T / period + r.z);
		q.x = cam.x + wrapc(base.x - cam.x, box.x);
		q.z = cam.z + wrapc(base.z - cam.z, box.z);
		q.y = 0.05;
		float d = length(q.xz - cam.xz);
		al = (1.0 - smoothstep(0.3 * box.x, 0.5 * box.x, d)) * smoothstep(1.0, 2.5, d);
		float sc = 0.55 * size_k;
		e1 = vec3(sc, 0.0, 0.0);
		e2 = vec3(0.0, 0.0, sc);
		life = u;
	} else {
		if (kind == 0) {
			vel = vec3(wind.x, -13.5 * (0.85 + 0.3 * r.w) * speed, wind.z);
		} else if (kind == 1) {
			vel = vec3(wind.x * 0.25, -1.25 * (0.6 + 0.8 * r.w) * speed, wind.z * 0.25);
		} else if (kind == 2) {
			vel = vec3(wind.x * 0.2, 0.38 * (0.5 + r.w) * speed, wind.z * 0.2);
		} else if (kind == 3) {
			vel = vec3(wind.x, -1.0 * (0.7 + 0.6 * r.w) * speed, wind.z);
		} else if (kind == 4) {
			vel = vec3(wind.x * 0.3, 1.1 * (0.6 + 0.8 * r.w) * speed, wind.z * 0.3);
		} else {
			vel = vec3(wind.x, -0.5 * r.w, wind.z);
		}
		vec3 pq = base + vel * T;
		if (kind == 1 || kind == 2 || kind == 4) {
			pq.x += sin(T * (0.6 + r.w) + r.x * 40.0) * 0.55;
			pq.z += cos(T * (0.5 + r.w) + r.y * 40.0) * 0.55;
		}
		if (kind == 3) {
			pq.x += sin(T * 2.1 + r.x * 30.0) * 0.9;
			pq.z += cos(T * 1.7 + r.y * 30.0) * 0.9;
		}
		q.x = cam.x + wrapc(pq.x - cam.x, box.x);
		q.z = cam.z + wrapc(pq.z - cam.z, box.z);
		q.y = mod(pq.y, box.y);
		float d = length(q.xz - cam.xz);
		float dc = distance(q, cam);
		float edge = 1.0 - smoothstep(0.34 * box.x, 0.5 * box.x, d);
		float nf = smoothstep(0.7, 2.2, dc);
		float gnd = smoothstep(0.0, 0.5, q.y);
		float top = 1.0 - smoothstep(box.y * 0.85, box.y, q.y);
		al = edge * nf * gnd * top;
		vec3 f = normalize(cam - q);
		if (kind == 0 || kind == 6) {
			// A thin streak along the velocity. The quad is one unit wide in e1 and one unit long in e2.
			vec3 ax = normalize(vel);
			vec3 side = cross(ax, f);
			float sl = length(side);
			side = sl > 0.0001 ? side / sl : vec3(1.0, 0.0, 0.0);
			float ln = ((kind == 0) ? 0.95 : 0.8) * (0.7 + 0.6 * r.w) * size_k;
			float wd = ((kind == 0) ? 0.018 : 0.025) * size_k + dc * 0.0008;
			e1 = side * wd;
			e2 = ax * ln;
			al *= (kind == 0) ? 0.6 : 0.5;
		} else if (kind == 3) {
			// Leaves tumble in 3D.
			float a1 = T * (1.5 + 2.0 * r.w) + r.x * 20.0;
			float a2 = T * (1.1 + 1.5 * r.z) + r.y * 20.0;
			vec3 ax = normalize(vec3(cos(a1), sin(a2) * 0.6, sin(a1)));
			vec3 az = normalize(cross(ax, vec3(sin(a2), cos(a2), 0.3)));
			vec3 ay = cross(az, ax);
			float sc = (0.15 + 0.1 * r.w) * size_k * 2.0;
			e1 = ax * sc;
			e2 = ay * sc;
			extra = 0.55 + 0.45 * abs(az.y);
		} else {
			vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), f));
			vec3 up = cross(f, side);
			float sc = 0.1;
			float ang = r.x * 6.28 + T * (r.w - 0.5) * 3.0;
			if (kind == 1) {
				sc = (0.06 + 0.07 * r.w) * (1.0 + dc * 0.015) * size_k;
			} else if (kind == 2) {
				sc = (0.05 + 0.06 * r.w) * size_k;
				extra = step(0.94, r.z);
			} else {
				sc = (0.05 + 0.05 * r.w) * size_k;
				al *= 0.5 + 0.5 * sin(T * 18.0 + r.x * 90.0);
				al *= 1.0 - q.y / box.y;
			}
			float ca = cos(ang);
			float sa = sin(ang);
			e1 = (side * ca + up * sa) * sc * 2.0;
			e2 = (up * ca - side * sa) * sc * 2.0;
		}
		life = r.x;
	}
	va = vec4(al * opacity, r.w, (kind == 7) ? life : ((kind == 3) ? extra : life), extra);
}

// Shape and color of one quad. p is -1..1 in the quad. Returns rgb and coverage.
vec4 wx_color(vec2 p, vec4 va, float wyv) {
	float r = length(p);
	float a = 0.0;
	vec3 c = col_a;
	if (kind == 0 || kind == 6) {
		float along = p.y * 0.5 + 0.5;
		a = smoothstep(1.0, 0.0, abs(p.x)) * pow(along, 1.4);
		c = col_a;
	} else if (kind == 1) {
		a = smoothstep(1.0, 0.2, r);
		c = col_a;
	} else if (kind == 2) {
		float n = texture(noise, p * 0.3 + 0.5 + vec2(va.y * 5.0, 0.0)).r;
		vec2 e = vec2(p.x, p.y * 1.5);
		a = smoothstep(1.0, 0.55, length(e) + (n - 0.5) * 0.7) * 0.95;
		c = mix(col_b, col_a, n);
		if (va.w > 0.5) {
			c = col_c * 1.6;
			a = max(a, smoothstep(1.0, 0.0, r) * 0.8);
		}
	} else if (kind == 3) {
		float y01 = p.y * 0.5 + 0.5;
		float w = 0.46 * sin(3.14159 * clamp(y01, 0.0, 1.0)) * (1.0 - 0.3 * y01);
		float body = smoothstep(w + 0.05, w - 0.05, abs(p.x * 0.5)) * step(0.02, y01) * step(y01, 0.98);
		float vein = smoothstep(0.03, 0.0, abs(p.x * 0.5)) * 0.35;
		float sel = fract(va.y * 7.0);
		vec3 lc = mix(col_a, col_b, smoothstep(0.0, 0.5, sel));
		lc = mix(lc, col_c, smoothstep(0.55, 1.0, sel));
		c = lc * (0.55 + 0.6 * va.z) - vec3(vein);
		a = body;
	} else if (kind == 4) {
		float core = exp(-r * r * 5.0);
		a = smoothstep(1.0, 0.0, r) * 0.9;
		c = mix(col_b, col_a, core) * (1.0 + core * 1.5);
	} else if (kind == 7) {
		float u = va.z;
		float ring = smoothstep(0.09, 0.0, abs(r - (0.15 + 0.8 * u))) * (1.0 - u) * (1.0 - u);
		float ang = atan(p.y, p.x);
		float specks = smoothstep(0.4, 0.0, abs(r - (0.1 + 0.6 * u))) * pow(abs(sin(ang * 5.0 + va.y * 30.0)), 30.0) * (1.0 - u) * 0.8;
		a = (ring + specks) * 0.7;
		c = col_a;
	} else {
		float n = texture(noise, p * 0.4 + 0.5 + vec2(va.y * 7.0, TIME * 0.01)).r;
		float n2 = texture(noise, p * 0.9 + 0.5 + vec2(0.3, va.y * 3.0)).r;
		a = smoothstep(1.0, 0.0, r + (n - 0.5) * 0.5) * (0.65 + n2 * 0.5);
		a *= smoothstep(0.0, 1.2, wyv);
		c = mix(col_b, col_a, n2);
	}
	return vec4(c, clamp(a, 0.0, 1.0));
}
