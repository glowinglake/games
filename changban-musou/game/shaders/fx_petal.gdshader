shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
#include "res://shaders/fx_circle.gdshaderinc"
// Pieces of a storm (family FxStorm): one shader, one material per kind. Camera facing quads that flip in 3D.
// Particle conventions of fx_spark: INSTANCE_CUSTOM x age, y life, z random, w size; COLOR.rgb = tint;
// MODEL_MATRIX[3] = position, MODEL_MATRIX[1] = velocity.
// kind: 0 petal 1 feather 2 leaf 3 snow 4 ember 5 spark 6 ash 7 paper 8 ink 9 bubble 10 rune

uniform int kind = 0;
uniform float base = 0.13;           // half size in metres when the particle size is 1
uniform float flip_rate = 0.0;       // rad/s, the piece turns over around its long axis
uniform float flip_amp = 0.0;        // rad, a slow swing around the same axis
uniform float spin_rate = 0.0;       // rad/s, turn in the screen plane
uniform float grow = 0.0;            // extra size at the end of life
uniform float wobble = 0.0;          // squash and stretch (bubbles)
uniform float alpha_max = 0.95;
uniform vec3 tint_mul : source_color = vec3(1.0);

varying vec4 pv;   // xy piece coordinates -1..1, z age 0..1, w random
varying vec3 pf;   // x shade, y fade near the camera, z age in seconds

void vertex() {
	float age = INSTANCE_CUSTOM.x;
	float a01 = clamp(age / max(INSTANCE_CUSTOM.y, 0.001), 0.0, 1.0);
	float rnd = INSTANCE_CUSTOM.z;
	float sz = INSTANCE_CUSTOM.w * base * (1.0 + grow * (1.0 - exp(-a01 * 3.0)));
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - center);
	vec2 p = VERTEX.xy * 2.0;
	vec3 wp;
	float shade = 1.0;
	if (kind == 5) {
		// A short streak along the velocity: the head is at the particle position.
		vec3 v = MODEL_MATRIX[1].xyz;
		float spd = length(v);
		vec3 ax = spd > 0.001 ? v / spd : vec3(0.0, 1.0, 0.0);
		vec3 side = cross(ax, to_cam);
		float sl = length(side);
		side = sl > 0.0001 ? side / sl : vec3(1.0, 0.0, 0.0);
		float len = max(spd * 0.05, 0.12) * INSTANCE_CUSTOM.w * 0.5;
		wp = center + side * p.x * sz * 0.5 - ax * (0.5 - VERTEX.y) * len;
		p.y = VERTEX.y * 2.0;
	} else {
		vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), to_cam));
		vec3 up = cross(to_cam, side);
		vec2 q = p;
		if (flip_rate + flip_amp > 0.0) {
			float th = flip_rate * (0.6 + rnd) * age + rnd * 40.0 + flip_amp * sin(age * 3.1 + rnd * 11.0);
			float cf = cos(th);
			float cfa = max(abs(cf), 0.12);
			q.x *= cf < 0.0 ? -cfa : cfa;
			shade = 0.62 + 0.38 * abs(cf);
		}
		if (wobble > 0.0) {
			float s = sin(age * 9.0 + rnd * 20.0) * wobble;
			q *= vec2(1.0 + s, 1.0 - s);
		}
		float ang = rnd * 6.2831853 + spin_rate * (rnd * 2.0 - 1.0) * age;
		q = fxrot(q, ang);
		wp = center + (side * q.x + up * q.y) * sz;
	}
	pv = vec4(p, a01, rnd);
	pf = vec3(shade, smoothstep(0.5, 2.2, distance(center, CAMERA_POSITION_WORLD)), age);
	if (age < 0.0 || INSTANCE_CUSTOM.y <= 0.0 || age > INSTANCE_CUSTOM.y) {   // not started, never used, or dead
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

// Each shape sets the color c and the coverage a. aa is the edge width in piece coordinates.

void shape_petal(vec2 p, float rnd, float aa, vec3 col, out vec3 c, out float a) {
	vec2 q = p;
	q.x += (0.05 + 0.1 * rnd) * q.y * q.y - 0.04 * q.y;
	float u = clamp(q.y * 0.5 + 0.5, 0.0, 1.0);
	float w = 1.05 * pow(u, 0.7) * pow(1.0 - u, 0.24);
	float d = abs(q.x) - w;
	d = max(d, (q.y - (0.96 - 0.24 * exp(-q.x * q.x * 45.0))) * 0.7);
	a = clamp(0.5 - d / aa, 0.0, 1.0);
	vec3 hi = mix(col, vec3(1.0), 0.55);
	vec3 body = mix(hi, col, smoothstep(0.1, 0.9, u));
	body *= 0.78 + 0.22 * smoothstep(0.0, 0.3, -d);
	float vein = 0.5 + 0.5 * cos(q.x / max(w, 0.06) * 9.0);
	body *= 1.0 - 0.16 * vein * (1.0 - u * 0.6);
	body = mix(body, col * 0.85, smoothstep(0.55, 1.0, u) * 0.25);
	c = body;
}

void shape_feather(vec2 p, float rnd, float aa, vec3 col, out vec3 c, out float a) {
	vec2 q = p;
	float u = q.y * 0.5 + 0.5;
	q.x -= 0.2 * sin(u * 3.14159) * (0.5 + rnd) + 0.06 * sin(u * 6.28);
	float vu = clamp((u - 0.12) / 0.88, 0.0, 1.0);
	float vane = 0.32 * pow(max(sin(3.14159 * pow(vu, 0.85)), 0.0), 0.65) * (q.x > 0.0 ? 0.78 : 1.0);
	float barb = sin(q.y * 46.0 - abs(q.x) * 70.0);
	float soft = aa + 0.045;
	float d = abs(q.x) - vane * (0.95 + 0.05 * barb);
	float cov = clamp(0.5 - d / soft, 0.0, 1.0) * step(0.001, vane);
	float qd = abs(q.x) - 0.016 * (1.0 - u * 0.6);
	float quill = clamp(0.5 - qd / aa, 0.0, 1.0) * (1.0 - smoothstep(0.9, 0.99, u));
	float lines = 0.84 + 0.16 * barb;
	vec3 body = mix(col, vec3(1.0), 0.42) * mix(1.0, lines, smoothstep(0.02, 0.15, abs(q.x)));
	body *= 0.9 + 0.1 * smoothstep(0.35, 0.0, abs(q.x));
	body = mix(body, col * 0.8, smoothstep(0.7, 1.0, abs(q.x) / max(vane, 0.05)) * 0.25);
	vec3 qc = col * 0.7 + vec3(0.06, 0.05, 0.03);
	c = mix(body, qc, quill);
	a = max(cov * 0.9, quill);
}

void shape_leaf(vec2 p, float rnd, float aa, vec3 col, out vec3 c, out float a) {
	vec2 q = p;
	q.x += 0.35 * (rnd - 0.5) * q.y * q.y;
	float u = q.y * 0.5 + 0.5;
	float lu = clamp((u - 0.14) / 0.86, 0.0, 1.0);
	float w = 0.55 * pow(max(sin(3.14159 * pow(lu, 0.7)), 0.0), 0.85);
	float d = abs(q.x) - w;
	float blade = clamp(0.5 - d / aa, 0.0, 1.0) * step(0.14, u);
	float stem = clamp(0.5 - (abs(q.x) - 0.03) / aa, 0.0, 1.0) * step(0.02, u) * (1.0 - step(0.2, u));
	float rib = clamp(0.5 - (abs(q.x) - 0.026 * (1.0 - lu * 0.7)) / aa, 0.0, 1.0) * step(0.1, u) * (1.0 - smoothstep(0.86, 0.97, lu));
	float sv = abs(fract(lu * 6.0 - abs(q.x) * 2.6) - 0.5);
	float vein = (1.0 - smoothstep(0.035, 0.075, sv)) * smoothstep(0.05, 0.16, abs(q.x)) * (1.0 - smoothstep(0.6, 0.95, abs(q.x) / max(w, 0.05)));
	vec3 body = col * (0.78 + 0.22 * smoothstep(0.0, 0.3, -d));
	vec3 lite = mix(col, vec3(1.0, 0.95, 0.6), 0.45);
	body = mix(body, lite, max(vein * 0.7, rib));
	body = mix(body, col * 0.55, stem);
	c = body;
	a = max(blade, stem);
}

void shape_snow(vec2 p, float rnd, float a01, out vec3 c, out float a, vec3 col) {
	float r = length(p);
	float core = exp(-r * r * 14.0);
	float soft = 1.0 - smoothstep(0.2, 0.75, r);
	float ang = atan(p.y, p.x);
	float arm = pow(abs(cos(ang * 3.0 + rnd * 6.0)), 18.0) * (1.0 - smoothstep(0.2, 0.95, r)) * step(0.55, rnd) * 0.7;
	float tw = 0.85 + 0.15 * sin(a01 * 40.0 + rnd * 50.0);
	a = clamp((core * 1.1 + soft * soft * 0.5 + arm) * tw, 0.0, 1.0);
	c = mix(col, vec3(1.0), 0.5 * core) * (0.95 + 0.4 * core);
}

void shape_ember(vec2 p, float rnd, float a01, float age, out vec3 c, out float a, vec3 col) {
	float r = length(p);
	float core = exp(-r * r * 16.0);
	float halo = exp(-r * r * 3.2);
	float fl = 0.75 + 0.25 * sin(age * 28.0 + rnd * 50.0);
	float heat = (1.0 - a01) * fl;
	vec3 hot = mix(col, vec3(1.0, 0.95, 0.7), 0.6);
	c = mix(col * vec3(1.0, 0.35, 0.15), hot, clamp(core * 1.4 * heat + heat * 0.25, 0.0, 1.0)) * (1.0 + 3.0 * core * heat);
	a = clamp(core + halo * 0.45 * heat, 0.0, 1.0);
}

void shape_spark(vec2 p, float rnd, float a01, out vec3 c, out float a, vec3 col) {
	float across = abs(p.x);
	float along = p.y * 0.5 + 0.5;
	float taper = max(smoothstep(0.0, 0.8, along), 0.05);
	float prof = clamp(1.0 - across / taper, 0.0, 1.0);
	prof = prof * prof * (3.0 - 2.0 * prof);
	float fade = (1.0 - a01) * (1.0 - a01);
	float fl = 0.8 + 0.2 * sin(a01 * 60.0 + rnd * 40.0);
	c = mix(col, vec3(1.0, 0.95, 0.8), pow(along, 3.0)) * (2.0 + 2.5 * along * along);
	a = clamp(prof * pow(along, 0.7) * fade * fl * 1.6, 0.0, 1.0);
}

void shape_ash(vec2 p, float rnd, float a01, float aa, out vec3 c, out float a, vec3 col) {
	vec2 q = p * vec2(1.0, 1.0 + 0.6 * rnd);
	float d = -1.0;
	for (int i = 0; i < 6; i++) {
		float fi = float(i);
		float an = fi * 1.0471976 + (fxh(vec2(fi, rnd * 9.0)) - 0.5) * 0.7;
		float hh = 0.36 + 0.3 * fxh(vec2(fi + 7.0, rnd * 13.0));
		d = max(d, dot(q, vec2(cos(an), sin(an))) - hh);
	}
	float cov = clamp(0.5 - d / aa, 0.0, 1.0);
	float spot = 0.5 + 0.5 * sin(q.x * 11.0 + rnd * 30.0) * sin(q.y * 9.0 + rnd * 17.0);
	vec3 body = col * (0.65 + 0.55 * spot);
	body *= 0.8 + 0.3 * smoothstep(0.0, 0.2, -d);
	float warm = (1.0 - smoothstep(0.0, 0.3, a01)) * smoothstep(-0.2, 0.0, d);
	c = body + vec3(1.0, 0.35, 0.08) * warm * 1.8;
	a = cov * 0.92;
}

void shape_paper(vec2 p, float rnd, float aa, vec3 col, out vec3 c, out float a) {
	vec2 q = vec2(p.x * 2.4, p.y);   // the scrap is 0.83 wide and 2 long in piece units: x in -0.42..0.42
	float jit = 0.025 * sin(q.y * 21.0 + rnd * 30.0) + 0.015 * sin(q.y * 53.0 + rnd * 9.0);
	float ytop = 0.97 - 0.12 * sin(q.x * 3.0 + rnd * 7.0) * step(0.5, rnd);
	float ybot = -0.97 + 0.1 * sin(q.x * 2.5 + rnd * 3.0) * step(0.35, rnd);
	float d = max(abs(q.x) - 1.0 + jit, max(q.y - ytop, ybot - q.y));
	d *= 0.42;
	a = clamp(0.5 - d / aa, 0.0, 1.0);
	// fibres and a red border and glyph strokes
	float fib = 0.93 + 0.07 * sin(q.y * 60.0 + q.x * 7.0 + rnd * 20.0);
	vec3 body = col * fib;
	vec3 red = vec3(0.78, 0.07, 0.03);
	float border = (1.0 - smoothstep(0.03, 0.06, abs(abs(q.x) - 0.8))) * step(-0.86, q.y) * step(q.y, 0.86);
	float cell = floor((q.y + 0.78) / 0.52);
	cell = clamp(cell, 0.0, 2.0);
	vec2 gp = vec2(q.x / 0.62, (q.y + 0.78 - cell * 0.52 - 0.26) / 0.26);
	float gd = fxglyph(gp, rnd * 31.0 + cell * 7.0);
	float gl = (1.0 - smoothstep(0.07, 0.13, gd)) * step(abs(gp.x), 1.0) * step(abs(gp.y), 1.0) * step(-0.78, q.y) * step(q.y, 0.78);
	float stamp = step(abs(q.x), 0.28) * step(abs(q.y - 0.88), 0.07);
	float ink = max(max(border * 0.85, gl), stamp);
	c = mix(body, red, ink);
}

void shape_ink(vec2 p, float rnd, float a01, float aa, out vec3 c, out float a, vec3 col) {
	float r = length(p);
	float ang = atan(p.y, p.x);
	float spread = smoothstep(0.0, 0.7, a01);
	float rb = 0.5 + (0.025 + 0.09 * spread) * sin(ang * 3.0 + rnd * 20.0) + (0.015 + 0.06 * spread) * sin(ang * 5.0 + rnd * 40.0);
	float edge = aa + 0.015 + 0.06 * spread;
	float blob = clamp(0.5 - (r - rb * (0.85 + 0.45 * spread)) / edge, 0.0, 1.0);
	float tend = pow(max(sin(ang * 7.0 + rnd * 30.0), 0.0), 5.0) * (1.0 - smoothstep(0.45, 0.98, r)) * smoothstep(0.2, 0.55, r) * spread;
	float wash = (1.0 - smoothstep(0.1, 1.0, r)) * 0.2 * spread;
	float dens = clamp(blob * (1.0 - 0.4 * spread) + tend * 0.5 + wash, 0.0, 1.0);
	vec2 g = p - vec2(-0.2, 0.22);
	float glint = exp(-dot(g, g) * 90.0) * (1.0 - spread) * blob;
	c = mix(col, vec3(0.45, 0.5, 0.6), glint * 0.7);
	a = clamp(dens + glint * 0.3, 0.0, 1.0);
}

void shape_bubble(vec2 p, float rnd, float a01, out vec3 c, out float a, vec3 col) {
	float r = length(p);
	float ang = atan(p.y, p.x);
	float ring = smoothstep(0.7, 0.94, r) * (1.0 - smoothstep(0.94, 1.0, r));
	float fill = smoothstep(0.0, 1.0, r) * 0.09;
	vec3 irid = 0.5 + 0.5 * cos(vec3(0.0, 2.1, 4.2) + ang * 2.0 + rnd * 12.0 + a01 * 3.0);
	vec3 rc = mix(col, irid, 0.55);
	vec2 h1 = p - vec2(-0.38, 0.42);
	float hl1 = exp(-dot(h1 * vec2(1.0, 2.2), h1 * vec2(1.0, 2.2)) * 18.0);
	vec2 h2 = p - vec2(0.36, -0.4);
	float hl2 = exp(-dot(h2, h2) * 90.0) * 0.6;
	float inside = 1.0 - smoothstep(0.96, 1.0, r);
	c = rc * (ring * 1.2 + fill * 3.0) + vec3(1.0) * (hl1 + hl2) * 1.6;
	a = clamp(ring * 0.75 + fill + (hl1 + hl2) * 0.9, 0.0, 1.0) * inside;
}

void shape_rune(vec2 p, float rnd, float a01, float age, out vec3 c, out float a, vec3 col) {
	float gd = fxglyph(p * 1.1, rnd * 53.0);
	float core = 1.0 - smoothstep(0.045, 0.085, gd);
	float glow = exp(-gd * 7.0) * 0.55;
	float r = length(p);
	float frame = (1.0 - smoothstep(0.03, 0.07, abs(r - 0.93))) * step(0.5, rnd);
	float fl = 0.85 + 0.15 * sin(age * 22.0 + rnd * 30.0);
	float v = clamp(core + frame * 0.8, 0.0, 1.0);
	c = mix(col, vec3(1.0), 0.55 * v) * (1.2 + 1.8 * v) * fl;
	a = clamp(v + glow * (1.0 - smoothstep(0.9, 1.0, r)), 0.0, 1.0);
}

void fragment() {
	vec2 p = pv.xy;
	float a01 = pv.z;
	float rnd = pv.w;
	float age = pf.z;
	float aa = max(max(fwidth(p.x), fwidth(p.y)), 0.006);
	vec3 col = COLOR.rgb * tint_mul;
	vec3 c = vec3(0.0);
	float a = 0.0;
	float env = smoothstep(0.0, 0.1, a01) * (1.0 - smoothstep(0.72, 1.0, a01));
	if (kind == 0) {
		shape_petal(p, rnd, aa, col, c, a);
	} else if (kind == 1) {
		shape_feather(p, rnd, aa, col, c, a);
	} else if (kind == 2) {
		shape_leaf(p, rnd, aa, col, c, a);
	} else if (kind == 3) {
		shape_snow(p, rnd, a01, c, a, col);
	} else if (kind == 4) {
		shape_ember(p, rnd, a01, age, c, a, col);
		env = smoothstep(0.0, 0.04, a01) * (1.0 - smoothstep(0.55, 1.0, a01));
	} else if (kind == 5) {
		shape_spark(p, rnd, a01, c, a, col);
		env = 1.0;
	} else if (kind == 6) {
		shape_ash(p, rnd, a01, aa, c, a, col);
	} else if (kind == 7) {
		shape_paper(p, rnd, aa, col, c, a);
	} else if (kind == 8) {
		shape_ink(p, rnd, a01, aa, c, a, col);
		env = smoothstep(0.0, 0.04, a01) * pow(1.0 - a01, 1.2);
	} else if (kind == 9) {
		shape_bubble(p, rnd, a01, c, a, col);
		env = smoothstep(0.0, 0.08, a01) * (1.0 - smoothstep(0.88, 1.0, a01));
	} else {
		shape_rune(p, rnd, a01, age, c, a, col);
		env = smoothstep(0.0, 0.08, a01) * (1.0 - smoothstep(0.5, 1.0, a01));
	}
	ALBEDO = c * pf.x;
	ALPHA = clamp(a, 0.0, 1.0) * env * pf.y * alpha_max;
}
