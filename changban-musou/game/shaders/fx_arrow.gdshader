shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
#include "res://shaders/fx_circle.gdshaderinc"
// One arrow of an arrow rain (family FxStorm). A camera facing quad along the velocity: the tip sits at the
// particle position, so a stuck arrow stands in the ground. Shapes are drawn in metres (before the particle size).
// style: 0 plain 1 fire 2 ice 3 light. Particle conventions as in fx_spark.gdshader.
uniform int style = 0;
uniform float arrow_len = 0.95;
uniform float half_w = 0.1;           // half width of the quad in metres
uniform float trail_k = 0.014;        // streak seconds behind a flying arrow
uniform vec3 tint_mul : source_color = vec3(1.0);
uniform float mov_add = 0.0;          // only for previews: pretend the arrow flies
uniform float spd_add = 0.0;
varying vec4 av;     // x across (m), y along from the tip (m), z age 0..1, w random
varying vec2 am;     // x flying 1 .. stuck 0, y fade near the camera

void vertex() {
	float age = INSTANCE_CUSTOM.x;
	float a01 = clamp(age / max(INSTANCE_CUSTOM.y, 0.001), 0.0, 1.0);
	float sz = INSTANCE_CUSTOM.w;
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 v = MODEL_MATRIX[1].xyz;
	float spd = length(v) + spd_add;
	vec3 ax = spd > 0.01 ? v / spd : vec3(0.0, -1.0, 0.0);
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = cross(ax, to_cam);
	float sl = length(side);
	side = sl > 0.0001 ? side / sl : vec3(1.0, 0.0, 0.0);
	float mov = clamp(smoothstep(0.06, 0.5, center.y) + mov_add, 0.0, 1.0);
	float len_n = arrow_len + trail_k * spd * mov / max(sz, 0.1) + 0.1;
	float x_n = VERTEX.x * 2.0 * half_w;
	float s_n = (0.5 - VERTEX.y) * len_n - 0.1;
	vec3 wp = center + side * x_n * sz - ax * s_n * sz;
	av = vec4(x_n, s_n, a01, INSTANCE_CUSTOM.z);
	am = vec2(mov, smoothstep(0.6, 2.4, distance(center, CAMERA_POSITION_WORLD)));
	if (age < 0.0 || INSTANCE_CUSTOM.y <= 0.0 || age > INSTANCE_CUSTOM.y) {   // not started, never used, or dead
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

void fragment() {
	float x = av.x;
	float s = av.y;
	float a01 = av.z;
	float rnd = av.w;
	float mov = am.x;
	float L = arrow_len;
	float ax_ = abs(x);
	float aa = max(fwidth(x), 0.0015);
	vec3 col = COLOR.rgb * tint_mul;
	float in_s = step(0.0, s);

	// plain arrow parts
	float sh = clamp(0.5 - (ax_ - 0.011) / aa, 0.0, 1.0) * in_s * (1.0 - step(L, s));
	float hw = mix(0.052 * clamp(s / 0.11, 0.0, 1.0), 0.011, smoothstep(0.11, 0.2, s));
	float head = clamp(0.5 - (ax_ - hw) / aa, 0.0, 1.0) * in_s * (1.0 - step(0.2, s));
	float fs = clamp((s - (L - 0.21)) / 0.21, 0.0, 1.0);
	float vw = 0.011 + 0.05 * pow(fs, 0.8) * (1.0 - 0.3 * smoothstep(0.8, 1.0, fs));
	float vane = clamp(0.5 - (ax_ - vw) / aa, 0.0, 1.0) * step(L - 0.21, s) * (1.0 - step(L, s));
	float barb = 0.8 + 0.2 * sin((s * 70.0 - ax_ * 50.0));
	float nock = clamp(0.5 - (ax_ - 0.017) / aa, 0.0, 1.0) * step(L - 0.02, s) * (1.0 - step(L + 0.02, s));

	vec3 c = vec3(0.0);
	float a = 0.0;
	if (style == 0) {
		vec3 wood = vec3(0.5, 0.34, 0.19) * (0.85 + 0.3 * smoothstep(0.011, 0.0, x));
		vec3 steel = vec3(1.5, 1.6, 1.75) * (0.7 + 0.5 * smoothstep(0.0, 0.03, ax_) * 0.0 + 0.5 * smoothstep(0.03, 0.0, x));
		vec3 fea = mix(vec3(0.92, 0.9, 0.82), vec3(0.75, 0.12, 0.08), step(0.0, x)) * barb;
		c = wood * sh;
		c = mix(c, steel, head);
		c = mix(c, fea, vane);
		c = mix(c, vec3(0.1, 0.07, 0.05), nock);
		a = max(max(sh, head), max(vane, nock));
		float tr = (1.0 - smoothstep(0.0, 0.05, ax_)) * smoothstep(L, L + 0.2, s) * (1.0 - smoothstep(L + 0.2, L + 0.9, s)) * mov;
		c += vec3(0.9, 0.85, 0.75) * tr * 0.3;
		a = max(a, tr * 0.22);
	} else if (style == 1) {
		vec3 wood = vec3(0.16, 0.09, 0.05);
		float glow = smoothstep(0.6, 0.0, s) * 1.2;
		c = wood * sh + vec3(2.0, 0.8, 0.2) * glow * sh;
		c = mix(c, vec3(3.0, 2.2, 1.2), head);
		c = mix(c, vec3(0.25, 0.12, 0.07), vane * 0.9);
		a = max(max(sh, head), vane * 0.9);
		// flame wrapped around the head, streaming back
		float flen = mix(0.45, 1.0, mov);
		float fl = clamp(s / (flen * 0.75), 0.0, 1.0);
		float flick = 1.0 + 0.3 * sin(s * 26.0 - a01 * 90.0 + rnd * 9.0) + 0.15 * sin(s * 51.0 + a01 * 60.0);
		float fw = 0.055 * pow(max(1.0 - fl, 0.0), 0.65) * smoothstep(-0.08, 0.06, s) * flick;
		float flame = clamp(0.5 - (ax_ - fw) / (aa + 0.012), 0.0, 1.0) * step(-0.08, s) * (1.0 - smoothstep(flen * 0.65, flen, s));
		vec3 fc = mix(vec3(4.0, 3.0, 1.6), col * vec3(3.0, 1.1, 0.25), smoothstep(0.0, 0.5, fl));
		fc = mix(fc, col * vec3(1.6, 0.25, 0.04), smoothstep(0.55, 1.0, fl));
		c = mix(c, fc, flame * 0.9);
		a = max(a, flame * 0.85);
	} else if (style == 2) {
		vec3 shaft = vec3(0.65, 0.88, 1.1);
		float cw = mix(0.075 * clamp(s / 0.1, 0.0, 1.0), 0.011, smoothstep(0.1, 0.26, s));
		float crystal = clamp(0.5 - (ax_ - cw) / aa, 0.0, 1.0) * in_s * (1.0 - step(0.27, s));
		vec3 cc = mix(vec3(0.7, 1.2, 1.6), vec3(2.2, 2.8, 3.2), smoothstep(0.05, 0.0, ax_) + smoothstep(0.2, 0.0, s) * 0.5);
		c = shaft * sh;
		c = mix(c, cc, crystal);
		c = mix(c, vec3(0.6, 0.9, 1.2), vane * 0.8);
		a = max(max(sh, crystal), vane * 0.75);
		float mist = (1.0 - smoothstep(0.0, 0.07, ax_)) * smoothstep(0.1, 0.5, s) * (1.0 - smoothstep(0.5, 1.5, s)) * mov;
		c += vec3(0.5, 0.85, 1.2) * mist * 0.9;
		a = max(a, mist * 0.45);
		vec2 cell = floor(vec2(x * 32.0, s * 14.0));
		vec2 cf = fract(vec2(x * 32.0, s * 14.0)) - 0.5;
		float hs = fxh(cell + floor(rnd * 9.0));
		float tw = pow(max(sin(a01 * 40.0 + hs * 30.0), 0.0), 3.0);
		float spk = step(0.9, hs) * tw * (1.0 - smoothstep(0.0, 0.3, length(cf))) * step(ax_, 0.11) * step(s, 1.2);
		c += vec3(2.5, 3.0, 3.5) * spk;
		a = max(a, spk);
	} else {
		float tp = 1.0 - 0.75 * smoothstep(0.0, L + 0.5, s);
		float core = clamp(0.5 - (ax_ - 0.013 * tp) / aa, 0.0, 1.0) * step(-0.05, s) * (1.0 - smoothstep(L, L + 0.5 * mov + 0.15, s));
		float halo = exp(-ax_ * (30.0 + 40.0 * (1.0 - tp))) * smoothstep(-0.1, 0.1, s) * (1.0 - smoothstep(0.2, L + 0.8 * mov + 0.2, s));
		float headg = exp(-(x * x + s * s) * 380.0);
		float flare = exp(-ax_ * 60.0) * exp(-abs(s) * 7.0) + exp(-abs(s) * 80.0) * exp(-ax_ * 9.0);
		vec3 gold = col * vec3(2.4, 1.8, 0.8);
		c = vec3(3.6, 3.4, 2.8) * core + gold * halo * 0.8 + vec3(4.0, 3.8, 3.0) * (headg + flare * 0.5);
		a = clamp(core + halo * 0.75 + headg + flare * 0.4, 0.0, 1.0);
	}
	float env = smoothstep(0.0, 0.04, a01) * (1.0 - smoothstep(0.72, 1.0, a01));
	ALBEDO = c;
	ALPHA = clamp(a, 0.0, 1.0) * env * am.y;
}
