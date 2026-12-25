shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Shaped pieces of an impact burst (particle draw shader, same input as fx_spark: INSTANCE_CUSTOM x age, y life, z random, w size;
// MODEL_MATRIX[3] position, MODEL_MATRIX[1] velocity; COLOR.rgb is the tint that the burst gives).
// shape: 0 ice shard, 1 petal, 2 leaf, 3 water drop, 4 bubble, 5 flame tongue, 6 paper scrap.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int shape = 0;
uniform float size = 0.12;      // half size in metres when psize is 1
uniform float spin = 7.0;       // turning speed of the piece
uniform float gain = 1.0;
varying vec3 vd;                // xy: -1..1 over the piece, z: age 0..1
varying float rnd;
varying float vcam;
varying float vflip;
varying float vage;

void vertex() {
	float age = INSTANCE_CUSTOM.x;
	float a01 = clamp(age / max(INSTANCE_CUSTOM.y, 0.001), 0.0, 1.0);
	rnd = INSTANCE_CUSTOM.z;
	vage = age;
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 vel = MODEL_MATRIX[1].xyz;
	vec3 tc = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), tc));
	vec3 up = cross(tc, side);
	vec2 vs = vec2(dot(vel, side), dot(vel, up));
	float ang = 0.0;
	float sc = size * INSTANCE_CUSTOM.w;
	if (shape == 3) {
		ang = length(vs) > 0.05 ? atan(vs.y, vs.x) : 1.5708;
		sc *= 1.0 - 0.5 * smoothstep(0.6, 1.0, a01);
	} else if (shape == 5) {
		ang = 1.5708 + sin(age * 9.0 + rnd * 40.0) * 0.25;
		sc *= smoothstep(0.0, 0.18, a01) * (1.0 - 0.45 * a01);
	} else {
		ang = rnd * 6.2831853 + age * spin * (rnd - 0.5) * 2.0;
		sc *= 1.0 - 0.5 * smoothstep(0.65, 1.0, a01);
	}
	vflip = (shape == 3 || shape == 5 || shape == 4) ? 1.0 : 0.2 + 0.8 * abs(cos(age * spin * 0.6 + rnd * 20.0));
	float ca = cos(ang);
	float sa = sin(ang);
	vec2 q = vec2(ca * VERTEX.x - sa * VERTEX.y, sa * VERTEX.x + ca * VERTEX.y) * 2.0;
	vec3 wp = center + (side * q.x + up * q.y) * sc;
	vd = vec3(VERTEX.xy * 2.0, a01);
	vcam = smoothstep(0.5, 2.0, distance(center, CAMERA_POSITION_WORLD));
	if (age < 0.0) {
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

float nz(vec2 uv) {
	return texture(noise, uv).r;
}

void fragment() {
	vec2 p = vd.xy;
	float a01 = vd.z;
	p.y /= max(vflip, 0.05);
	float env = smoothstep(0.0, 0.06, a01) * (1.0 - smoothstep(0.55, 1.0, a01));
	vec3 c = vec3(0.0);
	if (shape == 0) {
		// ice shard: a long kite with two shades and a bright ridge
		float x = p.x;
		float hw = 0.42 * (x > 0.15 ? (1.0 - x) / 0.85 : (x + 0.85) / 1.0);
		float ay = abs(p.y);
		float inside = smoothstep(hw + 0.05, hw - 0.03, ay) * step(-0.85, x) * step(x, 1.0);
		float f = p.y > 0.0 ? 1.0 : 0.5;
		float ridge = exp(-pow(p.y / 0.06, 2.0));
		float edge = smoothstep(hw - 0.12, hw, ay);
		c = vec3(f * 0.9 + ridge * 0.8 + edge * 0.9) * inside;
	} else if (shape == 1) {
		// petal: a teardrop that is wider toward the tip, with a small notch
		float u = p.x * 0.5 + 0.5;
		float hw = 0.5 * pow(max(sin(clamp(u, 0.0, 1.0) * 3.14159265), 0.0), 0.7) * (0.55 + 0.45 * u);
		float notch = smoothstep(0.86, 1.0, u) * smoothstep(0.0, 0.1, abs(p.y));
		float inside = smoothstep(hw + 0.05, hw - 0.04, abs(p.y)) * step(0.0, u) * step(u, 1.0) * (1.0 - 0.5 * notch);
		c = vec3(0.65 + 0.4 * u + 0.35 * smoothstep(hw * 0.5, hw, abs(p.y))) * inside;
	} else if (shape == 2) {
		// leaf: a pointed oval with a mid rib and veins
		float u = p.x * 0.5 + 0.5;
		float hw = 0.46 * pow(max(sin(clamp(u, 0.0, 1.0) * 3.14159265), 0.0), 0.85);
		float inside = smoothstep(hw + 0.05, hw - 0.04, abs(p.y)) * step(0.0, u) * step(u, 1.0);
		float rib = exp(-pow(p.y / 0.045, 2.0));
		float vein = pow(abs(sin((p.x + abs(p.y) * 0.9) * 11.0)), 8.0) * 0.5;
		c = vec3(0.6 + 0.8 * rib + vein * 0.5) * inside;
	} else if (shape == 3) {
		// water drop: round head in front, a thin tail behind
		float hr = 0.36;
		float d_head = length(p - vec2(0.42, 0.0)) - hr;
		float tw = hr * clamp((p.x + 1.0) / 1.42, 0.0, 1.0);
		float d_tail = abs(p.y) - tw;
		float body = p.x < 0.42 ? d_tail : d_head;
		float inside = smoothstep(0.05, -0.04, body) * step(-1.0, p.x);
		float hl = exp(-pow(length(p - vec2(0.5, 0.14)) / 0.1, 2.0));
		c = vec3(0.7 + 1.2 * hl) * inside * (0.55 + 0.45 * smoothstep(-1.0, 0.4, p.x));
	} else if (shape == 4) {
		// bubble: a thin ring, a faint fill and a highlight
		float r = length(p);
		float ring = exp(-pow((r - 0.8) / 0.07, 2.0));
		float fill = smoothstep(0.85, 0.0, r) * 0.12;
		float hl = exp(-pow(length(p - vec2(-0.3, 0.32)) / 0.13, 2.0));
		c = vec3(ring * 1.3 + fill + hl * 1.1) * step(r, 1.0);
	} else if (shape == 5) {
		// flame tongue: pointed tip up, a hot base, ragged sides
		float x = p.x;
		float n = nz(vec2(x * 1.2 - (vage * 2.4), p.y * 1.6 + rnd * 7.0));
		float u = (x + 0.6) / 1.6;
		float rb = x < -0.35 ? sqrt(max(1.0 - pow((-0.35 - x) / 0.45, 2.0), 0.0)) : 1.0;
		float hw = 0.42 * pow(max(1.0 - max(u, 0.15), 0.0), 0.9) * rb * 1.15;
		hw *= 0.65 + 0.7 * n;
		float inside = smoothstep(hw + 0.04, hw - 0.06, abs(p.y)) * step(-0.8, x) * step(x, 1.0);
		float heat = clamp(1.0 - u * 0.9 - abs(p.y) * 1.2, 0.0, 1.0);
		c = vec3(0.55 + 1.5 * heat) * inside;
	} else {
		// paper scrap: a small slip with a red mark
		float box = max(abs(p.x) / 0.9, abs(p.y) / 0.45);
		float inside = smoothstep(1.0, 0.9, box);
		float mark = exp(-pow((p.y + p.x * 0.35) / 0.07, 2.0)) * step(abs(p.x), 0.6);
		c = vec3(0.55 + 1.6 * mark) * inside;
	}
	ALBEDO = c * COLOR.rgb * gain * env * vcam;
	ALPHA = 1.0;
}
