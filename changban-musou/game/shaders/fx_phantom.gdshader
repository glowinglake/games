shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Phantom weapons. One MultiMesh of 16 instances; the mesh holds every weapon kind, a trail strip, an impact star and a glow quad.
// The CPU sets a few uniforms and `t`. This vertex shader places every weapon: it appears on a pattern, hovers with a bob,
// pulls back, flies to its own point near `target` and plants there. INSTANCE_CUSTOM = (index, random, random, random).
// Mesh tags: UV2.x = part: 0 sword 1 spear 2 halberd 3 arrow 4 fan 5 dagger, 6 trail, 7 impact star, 8 glow.
// UV = (along the weapon 0..1, 1 on an edge vertex), COLOR.r = material brightness. Trail UV = (along, side 0/1).
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform int kind = 0;
uniform int pattern = 0;           // 0 ring, 1 arc, 2 rain, 3 fan
uniform float count = 8.0;
uniform vec3 center = vec3(0.0, 1.2, 0.0);
uniform vec3 fwd = vec3(0.0, 0.0, 1.0);
uniform vec3 target = vec3(0.0, 1.1, 8.0);
uniform float radius = 2.5;
uniform float wsize = 1.3;
uniform float t = 0.0;             // life 0..1
uniform float life = 1.4;          // seconds
uniform float seed = 0.0;
uniform float t_launch = 0.34;
uniform float t_stag = 0.3;
uniform float t_fly = 0.13;
uniform float intensity = 1.0;
uniform vec3 col_a : source_color = vec3(1.0, 1.0, 1.0);
uniform vec3 col_b : source_color = vec3(0.55, 0.75, 1.0);
uniform vec3 col_c : source_color = vec3(0.2, 0.4, 1.0);
varying float v_part;
varying vec3 v_dat;     // along, edge, material
varying vec3 v_fx;      // dissolve, white-hot boost, amplitude (flash, glow, trail)
varying vec3 v_loc;
varying float v_rnd;
varying vec2 v_uv;

// distance from the mesh origin to the tip, per kind
const float TIPZ[6] = float[6](0.8, 1.5, 1.5, 0.5, 0.36, 0.36);
// size of each kind relative to `wsize`: long weapons are drawn smaller so a ring stays readable
const float KSCALE[6] = float[6](1.0, 0.7, 0.7, 0.9, 1.1, 1.3);

// Hover slot of one weapon: position, the way it points, and the point it will strike.
void hover(float u, float r1, float r2, float r3, float ah, out vec3 pos, out vec3 aim, out vec3 tgt) {
	vec3 up = vec3(0.0, 1.0, 0.0);
	vec3 lf = normalize(cross(up, fwd));
	float sp = 0.9 * wsize;
	tgt = target + lf * (r1 - 0.5) * sp * 2.0 + up * (r2 - 0.5) * sp + fwd * (r3 - 0.5) * sp;
	if (pattern == 0) {
		// a halo behind the hero, turning slowly
		float a = TAU * u + ah * 0.7;
		vec3 rc = center + up * max(0.6, radius * 0.6) - fwd * 0.8;
		pos = rc + (lf * cos(a) + up * sin(a)) * radius;
		pos.y = max(pos.y, 0.3);
		aim = normalize(lf * cos(a) + up * sin(a));
	} else if (pattern == 1) {
		// an arch over the hero from left to right
		float a = mix(-1.15, 1.15, u);
		vec3 rd = lf * sin(a) + up * cos(a);
		pos = center + fwd * 0.9 + rd * radius * 1.2 + up * 0.3;
		aim = normalize(rd + fwd * 0.25);
	} else if (pattern == 3) {
		// a fan in front, spread out like a peacock tail
		float a = mix(-0.95, 0.95, u);
		vec3 rad = fwd * cos(a) + lf * sin(a);
		pos = center + rad * radius * 0.9 + up * (0.15 + 0.35 * sin(u * PI));
		aim = normalize(mix(rad, normalize(tgt - pos), 0.2));
	} else {
		// rain: a field over the target, points down
		float a = TAU * r1;
		float rr = sqrt(r2) * radius * 1.4;
		vec3 g = target + (lf * cos(a) + fwd * sin(a)) * rr;
		tgt = vec3(g.x, target.y, g.z);
		pos = vec3(g.x, target.y + 6.0 + 3.5 * r3, g.z);
		aim = normalize(vec3((r1 - 0.5) * 0.3, -1.0, (r2 - 0.5) * 0.3));
	}
	pos += up * sin(ah * 3.2 + r1 * 6.0) * 0.07;
}

void vertex() {
	float part = UV2.x;
	v_part = part;
	v_dat = vec3(UV.x, UV.y, COLOR.r);
	v_loc = VERTEX;
	v_uv = UV;
	float idx = INSTANCE_CUSTOM.x;
	float r1 = fract(INSTANCE_CUSTOM.y + seed);
	float r2 = fract(INSTANCE_CUSTOM.z + seed * 1.7);
	float r3 = fract(INSTANCE_CUSTOM.w + seed * 2.3);
	v_rnd = r1;
	bool off = idx > count - 0.5;
	if (part < 5.5 && int(part + 0.5) != kind) {
		off = true;
	}
	float u = (idx + 0.5) / max(count, 1.0);
	float order = u;
	if (pattern == 3) {
		order = abs(u - 0.5) * 2.0;
	} else if (pattern == 2) {
		order = r2;
	}
	float tl = t_launch + t_stag * order;
	float tland = tl + t_fly;
	vec3 up = vec3(0.0, 1.0, 0.0);
	vec3 hp;
	vec3 aim;
	vec3 tg;
	hover(u, r1, r2, r3, min(t, tl) * life, hp, aim, tg);
	float pull = smoothstep(tl - 0.08, tl, t);
	vec3 sp = hp - aim * 0.45 * pull;
	vec3 dirf = normalize(tg - hp);
	float wk = wsize * KSCALE[kind];
	float tipl = TIPZ[kind] * wk;
	vec3 land = tg - dirf * tipl * 0.85;
	float len = length(land - sp);
	vec3 lat = pattern == 2 ? vec3(0.0) : normalize(cross(dirf, up) + vec3(0.0001, 0.0, 0.0));
	vec3 warc = pattern == 2 ? vec3(0.0) : lat * (r1 - 0.5) * len * 0.25 + up * len * 0.06;
	float kf = clamp((t - tl) / t_fly, 0.0, 1.0);
	vec3 pos = mix(sp, land, kf * kf) + warc * sin(kf * PI);
	vec3 vel = (land - sp) * 2.0 * kf + warc * PI * cos(kf * PI);
	vec3 dfl = normalize(vel + dirf * 0.02 * len);
	vec3 dir = normalize(mix(aim, dfl, smoothstep(0.0, 0.25, kf)));
	// appear, dissolve at the end
	float app = 0.02 + 0.2 * (pattern == 2 ? r3 : u);
	float ka = clamp((t - app) / 0.13, 0.0, 1.0);
	float sc = mix(0.3, 1.0, 1.0 - (1.0 - ka) * (1.0 - ka));
	float kv = clamp((t - tland - 0.04) / 0.16, 0.0, 1.0);
	float dis = max(1.0 - ka, kv);
	float boost = smoothstep(tl - 0.05, tl + 0.01, t) * (1.0 - smoothstep(tland, tland + 0.12, t));
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - pos);
	vec3 wp = pos;
	vec3 wn = vec3(0.0, 0.0, 1.0);
	float amp = 1.0;
	float yv = boost;
	if (part < 5.5) {
		// the flat of the blade faces the camera side: thickness axis is as close to `fwd` as possible
		vec3 nref = fwd;
		if (abs(dot(dir, nref)) > 0.92) {
			nref = up;
		}
		vec3 yr = normalize(nref - dir * dot(dir, nref));
		vec3 xr = cross(yr, dir);
		float roll = (r2 - 0.5) * 0.5;
		if (kind == 3) {
			roll += kf * TAU * 1.5;
		} else if (kind == 4) {
			roll += kf * 18.0;
		}
		vec3 xr2 = xr * cos(roll) + yr * sin(roll);
		vec3 yr2 = yr * cos(roll) - xr * sin(roll);
		wp = pos + (xr2 * VERTEX.x + yr2 * VERTEX.y + dir * VERTEX.z) * wk * sc;
		wn = normalize(xr2 * NORMAL.x + yr2 * NORMAL.y + dir * NORMAL.z);
	} else if (part < 6.5) {
		// trail: follows the exact flight path backwards
		float uu = UV.x;
		float s = UV.y * 2.0 - 1.0;
		float kk = max(kf - uu * 0.9, 0.0);
		vec3 pu = mix(sp, land, kk * kk) + warc * sin(kk * PI);
		vec3 sd = cross(dir, to_cam);
		sd = length(sd) > 0.0001 ? normalize(sd) : vec3(1.0, 0.0, 0.0);
		amp = smoothstep(0.0, 0.08, kf) * (1.0 - smoothstep(tland, tland + 0.14, t));
		wp = pu + sd * s * 0.1 * wsize * (1.0 - uu * 0.85);
		if (amp < 0.002) {
			off = true;
		}
	} else if (part < 7.5) {
		// impact star at the point of the strike
		float kfl = (t - tland) / 0.14;
		if (kfl < 0.0 || kfl > 1.0) {
			off = true;
		}
		vec3 c2 = tg + up * 0.15;
		vec3 vc = normalize(CAMERA_POSITION_WORLD - c2);
		vec3 rt = normalize(cross(up, vc));
		vec3 up2 = cross(vc, rt);
		vec2 q = (UV - 0.5) * 2.0;
		float szf = (0.5 + 1.1 * (1.0 - (1.0 - kfl) * (1.0 - kfl))) * wsize;
		wp = c2 + (rt * q.x + up2 * q.y) * szf;
		amp = (1.0 - kfl) * (1.0 - kfl);
		yv = kfl;
	} else {
		// glow halo on the hovering weapon
		vec3 vc = normalize(CAMERA_POSITION_WORLD - pos);
		vec3 rt = normalize(cross(up, vc));
		vec3 up2 = cross(vc, rt);
		vec2 q = (UV - 0.5) * 2.0;
		wp = pos + (rt * q.x + up2 * q.y) * wsize * (0.55 + 0.25 * boost) * sc;
		amp = ka * (1.0 - kv) * (0.55 + 0.25 * sin(t * life * 9.0 + r1 * 6.0) + 0.5 * boost);
	}
	v_fx = vec3(dis, yv, amp);
	NORMAL = wn;
	if (off) {
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

void fragment() {
	float part = v_part;
	vec3 c = vec3(0.0);
	if (part < 5.5) {
		float nz = texture(noise, v_loc.xz * 1.6 + vec2(v_loc.y * 1.1 + v_rnd * 7.0, v_rnd * 3.0)).r;
		float kk = nz - (v_fx.x * 1.25 - 0.12);
		if (kk < 0.0) {
			discard;
		}
		float band = 1.0 - smoothstep(0.0, 0.1, kk);
		float fres = pow(1.0 - abs(dot(normalize(NORMAL), normalize(VIEW))), 1.8);
		float tip = smoothstep(0.82, 1.0, v_dat.x);
		float mat = v_dat.z;
		c = col_b * (0.2 + 0.28 * mat) + col_c * fres * 1.5 * (0.5 + 0.5 * mat);
		c += col_a * (fres * 0.5 * mat + v_fx.y * (0.35 + 0.5 * mat) + v_dat.y * 0.22 * mat + tip * 0.45 * mat);
		c += col_a * band * 2.2;
	} else if (part < 6.5) {
		float uu = v_uv.x;
		float s = v_uv.y * 2.0 - 1.0;
		float n = texture(noise, vec2(uu * 1.4 - t * 3.0, s * 0.4 + v_rnd * 5.0)).r;
		float a = pow(1.0 - uu, 1.6) * (1.0 - s * s) * (0.55 + n * 0.9);
		c = mix(col_b, col_a, pow(1.0 - uu, 3.0)) * a * 1.6;
		c *= v_fx.z;
	} else if (part < 7.5) {
		vec2 q = v_uv * 2.0 - 1.0;
		float r = length(q);
		float ang = atan(q.y, q.x);
		float core = exp(-r * r * 36.0);
		float rays = pow(abs(cos(ang * 3.0 + v_rnd * 6.0)), 26.0) * exp(-r * 3.4);
		float ring = exp(-pow((r - v_fx.y * 0.9) * 9.0, 2.0)) * 0.7;
		c = (col_a * (core * 1.6 + rays * 1.1) + col_b * (ring + exp(-r * r * 5.0) * 0.25)) * v_fx.z * 1.4;
	} else {
		vec2 q = v_uv * 2.0 - 1.0;
		float r = length(q);
		float g = exp(-r * r * 4.0);
		float cross_f = exp(-abs(q.x) * 30.0) * exp(-abs(q.y) * 3.0) + exp(-abs(q.y) * 30.0) * exp(-abs(q.x) * 3.0);
		c = (col_b * g * 0.5 + col_c * g * g * 0.4 + col_a * cross_f * 0.35) * v_fx.z;
	}
	ALBEDO = c * intensity;
	ALPHA = 1.0;
}
