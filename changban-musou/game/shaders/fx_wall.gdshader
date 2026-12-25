shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Tongues of flame, beams of light, wisps of wind and jets of water that stand in a row (wall) or in a disc (patch).
// The baked mesh holds many upright quads. Each quad turns around the vertical axis to face the camera.
// Per vertex: UV = corner (x across, y 0 at the bottom, 1 at the top), UV2 = foot position in unit space,
// COLOR = (width random, height random, start delay, id random).
// Modes: 0 fire, 1 light, 2 wind, 3 water.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int mode = 0;
uniform float t = 0.0;
uniform float age = 0.0;
uniform float intensity = 1.0;
uniform float seed = 0.0;
uniform vec2 ext = vec2(9.0, 1.0);       // metres per unit of UV2.x and UV2.y
uniform vec2 size = vec2(1.6, 2.4);      // tongue width and height in metres
uniform float grow_time = 0.18;          // fraction of the life used to grow
uniform vec3 pv = vec3(0.0, 0.0, 1.0);   // preview remap of UV (x offset, unused, x scale); leave at the default in the game
uniform vec3 col_a : source_color = vec3(1.0, 0.95, 0.7);
uniform vec3 col_b : source_color = vec3(1.0, 0.5, 0.12);
uniform vec3 col_c : source_color = vec3(0.55, 0.08, 0.02);
varying float rid;
varying float alive;
varying float cfade;

float nz(vec2 p) {
	return texture(noise, p).r;
}

void vertex() {
	rid = COLOR.a;
	float dl = COLOR.b * 0.3;
	float gi = clamp((t - dl) / grow_time, 0.0, 1.0);
	gi = 1.0 - pow(1.0 - gi, 3.0);
	float out_k = 1.0 - smoothstep(0.78 + COLOR.b * 0.1, 1.0, t);
	alive = out_k;
	vec3 base = vec3(UV2.x * ext.x, 0.0, UV2.y * ext.y);
	vec3 c = (MODEL_MATRIX * vec4(base, 1.0)).xyz;
	vec3 tc = CAMERA_POSITION_WORLD - c;
	tc.y = 0.0;
	float tl = length(tc);
	vec3 side = tl > 0.001 ? normalize(cross(vec3(0.0, 1.0, 0.0), tc)) : vec3(1.0, 0.0, 0.0);
	float w = size.x * (0.75 + 0.5 * COLOR.r);
	float flick = 1.0 + 0.12 * sin(age * 7.0 + rid * 40.0);
	float h = size.y * (0.55 + 0.9 * COLOR.g) * gi * (0.6 + 0.4 * out_k) * flick;
	vec3 wp = c + side * (UV.x - 0.5) * w + vec3(0.0, 1.0, 0.0) * UV.y * h;
	wp += side * sin(age * 3.0 + rid * 25.0 + UV.y * 3.0) * 0.1 * size.y * UV.y * UV.y;
	cfade = smoothstep(0.8, 3.5, distance(c, CAMERA_POSITION_WORLD));
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

void fragment() {
	vec2 q = vec2((UV.x - pv.x) * pv.z, UV.y);
	float cx = abs(q.x - 0.5) * 2.0;
	float y = q.y;
	vec3 c = col_b;
	float a = 0.0;
	if (mode == 0) {
		// Flame tongue.
		float wid = (1.0 - pow(y, 0.8)) * 0.95;
		float n = nz(vec2(q.x * 1.5 + rid * 7.0, y * 0.9 - age * 1.3));
		float n2 = nz(vec2(q.x * 3.0 + rid * 3.0, y * 1.8 - age * 2.3));
		float dens = wid * (0.55 + n * 0.9 + n2 * 0.3);
		a = smoothstep(cx * 0.95, cx * 0.95 + 0.22, dens);
		float hh = clamp(dens - cx * 0.7 - y * 0.2, 0.0, 1.0);
		c = mix(col_c, col_b, smoothstep(0.0, 0.3, hh));
		c = mix(c, col_a, smoothstep(0.6, 1.0, hh + (1.0 - y) * 0.1));
		a *= smoothstep(0.0, 0.04, y);
	} else if (mode == 1) {
		// Beam of light: a bright thin core, a wide soft halo, motes that rise.
		float core = exp(-cx * cx * 14.0);
		float halo = exp(-cx * cx * 3.0);
		float fadey = pow(1.0 - y, 0.9) * smoothstep(0.0, 0.03, y);
		float mote = pow(nz(vec2(q.x * 6.0 + rid * 5.0, y * 5.0 - age * 1.1)), 6.0) * 5.0;
		a = (core * 0.8 + halo * 0.22 + mote * 0.35 * halo) * fadey;
		c = mix(col_b, col_a, clamp(core * 1.2, 0.0, 1.0));
	} else if (mode == 2) {
		// Wisp of wind: curved bright lines inside a leaf shape that stands up and turns.
		float wid = pow(sin(y * 3.1416), 0.6) * 0.95;
		float ph = q.x * 3.0 + y * 2.2 - age * 1.8 + rid * 9.0;
		float l1 = pow(0.5 + 0.5 * sin(ph * 6.2831853), 8.0);
		float n = nz(vec2(q.x * 2.0 + rid * 4.0, y * 1.2 - age * 1.0));
		float shape = smoothstep(cx - 0.25, cx, wid * (0.6 + 0.6 * n));
		a = shape * (0.05 + l1 * 0.8) * (0.4 + 0.8 * n);
		c = mix(col_b, col_a, clamp(l1, 0.0, 1.0));
	} else {
		// Jet of water: thick at the foot, streaks run up, foam breaks at the tip.
		float wid = (1.0 - pow(y, 1.4)) * 0.9 + 0.08;
		float n = nz(vec2(q.x * 2.0 + rid * 6.0, y * 0.5 - age * 2.2));
		float n2 = nz(vec2(q.x * 5.0 + rid * 2.0, y * 1.5 - age * 3.4));
		float edge = cx - wid * (0.8 + 0.3 * n);
		a = smoothstep(0.08, -0.12, edge) * (0.7 + 0.3 * n2);
		float foam = smoothstep(0.55, 0.9, n2 + y * 0.45 + smoothstep(0.7, 1.0, cx) * 0.3);
		c = mix(col_c, col_b, clamp(n * 1.2 + (1.0 - cx) * 0.3, 0.0, 1.0));
		c = mix(c, col_a, foam);
		a *= 1.0 - smoothstep(0.75, 1.0, y + (n2 - 0.5) * 0.3);
	}
	a *= alive * cfade;
	ALBEDO = c * a * intensity;
	ALPHA = 1.0;
}
