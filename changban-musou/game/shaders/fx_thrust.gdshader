shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Spear thrust. One shader for the three layers of the effect (each layer is a prop with a plane mesh, 2 x 2):
//   layer 0: the streak, a long spike that shoots along the axis. The plane turns around its x axis to face the camera.
//   layer 1: speed lines, thin streaks that rush past along the axis (a wider plane).
//   layer 2: a ring that spreads at the tip. The plane faces the camera.
// Local x is the thrust axis (hilt to tip), so MODEL_MATRIX[0] = axis * half length, MODEL_MATRIX[2] = half width.
// style: 0 spear 1 flame 2 ice 3 lightning 4 light 5 wind
uniform int layer = 0;
uniform int style = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform float len_m = 5.0;       // length of the plane in metres (for pattern scale)
uniform vec3 col_body : source_color = vec3(0.7, 1.4, 3.0);
uniform vec3 col_hot : source_color = vec3(3.0, 3.2, 3.6);
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
varying float cam_fade;

float sn(vec2 uv) {
	return texture(noise, uv).r;
}

float sh1(float n) {
	return fract(sin(n * 127.1 + 311.7 + seed) * 43758.5453);
}

float szz(float x, float k) {
	float i = floor(x);
	return mix(sh1(i + k * 17.0), sh1(i + 1.0 + k * 17.0), fract(x));
}

void vertex() {
	vec3 c = MODEL_MATRIX[3].xyz;
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - c);
	cam_fade = smoothstep(0.8, 3.0, distance(CAMERA_POSITION_WORLD, c));
	if (layer == 2) {
		float sx = length(MODEL_MATRIX[0].xyz);
		vec3 side = cross(vec3(0.0, 1.0, 0.0), to_cam);
		side = length(side) > 0.001 ? normalize(side) : vec3(1.0, 0.0, 0.0);
		vec3 up = cross(to_cam, side);
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(c + (side * VERTEX.x + up * VERTEX.z) * sx, 1.0);
	} else {
		vec3 ax = MODEL_MATRIX[0].xyz;
		float hl = max(length(ax), 0.0001);
		vec3 axn = ax / hl;
		float hw = length(MODEL_MATRIX[2].xyz);
		vec3 side = cross(axn, to_cam);
		side = length(side) > 0.001 ? normalize(side) : vec3(0.0, 1.0, 0.0);
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(c + ax * VERTEX.x + side * VERTEX.z * hw, 1.0);
	}
}

vec3 tint(float body, float hot) {
	return col_body * body * 0.4 + col_hot * hot * 0.3;
}

void fragment() {
	float u = UV.x;
	float v = UV.y * 2.0 - 1.0;
	float av = abs(v);
	vec3 c = vec3(0.0);
	if (layer == 0) {
		float pg = 1.0 - pow(1.0 - clamp(t / 0.2, 0.0, 1.0), 3.0);
		float tl = smoothstep(0.12, 0.7, t) * 0.95;
		float span = max(pg - tl, 0.02);
		float k = clamp((u - tl) / span, 0.0, 1.0);
		float inside = smoothstep(tl - 0.01, tl + 0.03, u) * (1.0 - smoothstep(pg - 0.004, pg, u));
		float wp = pow(k, 0.55) * (1.0 - pow(k, 5.0)) * 1.1;
		float um = u * len_m;
		float flick = 1.0;
		float coreL = -1.0;      // set by styles that draw their own core line
		float bodyL = 0.0;
		float lines = 0.0;
		float edge_n = 0.0;
		float bands = 1.0;
		if (style == 1) {
			float fn = sn(vec2(um * 0.35 - age * 4.0, v * 1.2 + seed));
			float fn2 = sn(vec2(um * 0.9 - age * 7.0 + 0.3, v * 2.4));
			edge_n = (fn * 0.6 + fn2 * 0.4 - 0.5) * 1.1;
			bands = 0.75 + 0.5 * fn2;
		} else if (style == 2) {
			// Ice: a spike with a saw edge and bright facet lines inside.
			float tri = 1.0 - abs(fract(um * 2.6) * 2.0 - 1.0);
			wp *= 0.72 + 0.45 * tri;
			float fq1 = fract(um * 2.0 + v * 0.9);
			lines = (1.0 - smoothstep(0.0, 0.07, min(fq1, 1.0 - fq1))) * 0.9;
			bands = 0.55 + 0.45 * abs(fract(um * 1.3 - v * 0.6) * 2.0 - 1.0);
		} else if (style == 3) {
			// Lightning: two jagged strands inside the spike, blinking.
			float fq = floor(age * 26.0);
			float z1 = (szz(um * 1.5 + fq * 0.37, 1.0) - 0.5) * 1.5 * wp + (szz(um * 4.0 + fq * 0.7, 2.0) - 0.5) * 0.5 * wp;
			float z2 = (szz(um * 1.2 + 4.0 - fq * 0.3, 3.0) - 0.5) * 1.5 * wp + (szz(um * 3.4 + fq * 0.5, 4.0) - 0.5) * 0.5 * wp;
			float d1 = abs(v - z1);
			float d2 = abs(v - z2);
			float envw = 1.0 - smoothstep(wp * 0.9, wp * 1.25 + 0.02, abs(v));
			coreL = (exp(-d1 * d1 * 500.0) + 0.7 * exp(-d2 * d2 * 500.0)) * envw;
			bodyL = (exp(-d1 * d1 * 45.0) + 0.5 * exp(-d2 * d2 * 45.0)) * 0.35 * envw;
			flick = 0.5 + 0.5 * step(0.25, sh1(fq + 4.0));
		} else if (style == 4) {
			bands = 0.8 + 0.2 * sin(um * 12.0 - age * 30.0);
		} else if (style == 5) {
			// Wind: thin spiral lines around a faint spike.
			float hx = pow(abs(sin(um * 4.0 - age * 24.0 + v * 3.0)), 6.0);
			float hx2 = pow(abs(sin(um * 4.0 - age * 24.0 - v * 3.0 + 1.6)), 6.0);
			lines = max(hx, hx2) * 1.1;
			bands = 0.35;
		}
		float d = abs(v) / max(wp, 0.03) + edge_n * 0.6;
		float shape = 1.0 - smoothstep(0.85, 1.1, d);
		float core = exp(-d * d * 14.0);
		float body = shape * 0.45 * bands;
		float halo = exp(-d * d * 1.2) * 0.2;
		float bright = 0.3 + 0.7 * k;
		float flare = exp(-(1.0 - k) * 16.0) * 1.4;
		float env = (1.0 - smoothstep(0.5, 1.0, t)) * smoothstep(0.0, 0.015, t);
		float rays = 0.0;
		if (style == 4) {
			rays = pow(abs(sin(v * 9.0 + um * 1.5)), 18.0) * exp(-abs(v) * 1.5) * (0.4 + 0.6 * k);
			halo *= 2.5;
		}
		float hotv = (core * (0.7 + flare) + lines * shape + rays * 0.6) * bright;
		float bodyv = (body + halo) * bright;
		if (coreL >= 0.0) {
			hotv = (coreL * (0.8 + flare * 0.5) + core * flare * 0.5) * bright;
			bodyv = (bodyL + halo * 0.5) * bright;
		}
		c = tint(bodyv, hotv) * inside * env * flick;
	} else if (layer == 1) {
		float lanes = 14.0;
		float lane = floor((v * 0.5 + 0.5) * lanes);
		float lf = fract((v * 0.5 + 0.5) * lanes);
		float lh = sh1(lane + 2.0);
		float lh2 = sh1(lane + 11.0);
		float start = lh * 0.25;
		float len = 0.25 + 0.5 * lh2;
		float pos = clamp(t / 0.4, 0.0, 1.0);
		float hd = start + pos * (1.1 - start + len);
		float tp = hd - len;
		float seg = smoothstep(tp, hd - len * 0.15, u) * (1.0 - smoothstep(hd - 0.02, hd, u));
		float ln = 1.0 - smoothstep(0.04, 0.16 + 0.1 * lh, abs(lf - 0.5));
		float fadev = 1.0 - smoothstep(0.55, 1.0, av);
		float env = (1.0 - smoothstep(0.3, 0.9, t)) * smoothstep(0.0, 0.02, t);
		float sp = ln * seg * fadev * env * (0.5 + 0.7 * lh2);
		c = tint(sp * 0.5, sp * 0.9);
	} else {
		vec2 p = UV * 2.0 - 1.0;
		float r = length(p);
		float e = 1.0 - pow(1.0 - clamp(t / 0.7, 0.0, 1.0), 3.0);
		float r0 = 0.12 + 0.88 * e;
		float wd = 0.05 + 0.08 * t;
		float ringv = exp(-pow((r - r0) / wd, 2.0));
		float ring2 = exp(-pow((r - r0 * 0.78) / (wd * 1.6), 2.0)) * 0.4;
		float ang = atan(p.y, p.x);
		float spokes = pow(abs(cos(ang * 9.0 + seed)), 40.0) * exp(-pow((r - r0 * 0.8) * 3.5, 2.0)) * 0.5;
		float nzr = 0.7 + 0.6 * sn(vec2(ang * 0.6 + seed, r * 1.5 - age * 2.0));
		float env = pow(1.0 - t, 1.6) * smoothstep(0.0, 0.03, t);
		float inr = 1.0 - smoothstep(0.92, 1.0, r);
		c = tint((ringv * 0.6 + ring2 * 0.6 + spokes * 0.4) * nzr, (ringv * 0.9 + spokes * 0.5) * nzr) * env * inr;
	}
	ALBEDO = c * intensity * cam_fade;
	ALPHA = 1.0;
}
