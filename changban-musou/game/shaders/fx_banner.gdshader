shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;
#include "res://shaders/fx_circle.gdshaderinc"
// A small war banner that flutters in the air (family FxStorm, banner_aura). A camera facing quad, drawn in piece
// coordinates: the pole is at the left edge, the cloth has a swallow tail and a burning edge.
// Particle conventions of fx_spark: INSTANCE_CUSTOM x age, y life, z random, w size; COLOR.rgb = cloth color.
uniform float base = 0.28;                       // half size in metres at particle size 1
uniform vec3 trim : source_color = vec3(1.0, 0.8, 0.3);
uniform vec3 fire : source_color = vec3(1.0, 0.45, 0.1);
uniform float glow = 1.0;
uniform vec3 tint_mul : source_color = vec3(1.0);
varying vec4 pv;   // xy piece coordinates, z age 0..1, w random
varying vec2 pf;   // x age in seconds, y fade near the camera

void vertex() {
	float age = INSTANCE_CUSTOM.x;
	float a01 = clamp(age / max(INSTANCE_CUSTOM.y, 0.001), 0.0, 1.0);
	float rnd = INSTANCE_CUSTOM.z;
	float sz = INSTANCE_CUSTOM.w * base;
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = normalize(cross(vec3(0.0, 1.0, 0.0), to_cam));
	vec3 up = cross(to_cam, side);
	vec2 p = VERTEX.xy * 2.0;
	vec2 q = p;
	q.x *= 0.7 + 0.3 * cos(age * 2.4 + rnd * 20.0);           // the banner swings around its pole
	float ang = 0.22 * sin(age * 1.9 + rnd * 17.0);
	q = fxrot(q, ang);
	vec3 wp = center + (side * q.x + up * q.y) * sz;
	pv = vec4(p, a01, rnd);
	pf = vec2(age, smoothstep(0.5, 2.2, distance(center, CAMERA_POSITION_WORLD)));
	if (age < 0.0 || INSTANCE_CUSTOM.y <= 0.0 || age > INSTANCE_CUSTOM.y) {   // not started, never used, or dead
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

void fragment() {
	vec2 p = pv.xy;
	float a01 = pv.z;
	float rnd = pv.w;
	float age = pf.x;
	float aa = max(max(fwidth(p.x), fwidth(p.y)), 0.006);
	// ripples run along the cloth, from the pole to the tail
	float u = clamp((p.x + 0.9) / 1.85, 0.0, 1.0);
	float ph = p.x * 5.5 - age * 9.0 + rnd * 6.0;
	vec2 q = vec2(p.x, p.y - 0.07 * sin(ph) * u);
	float flick = 1.0 + 0.5 * sin(q.y * 30.0 + age * 22.0 + rnd * 9.0) * u;
	float xr = 0.95 - 0.42 * (1.0 - clamp(abs(q.y) / 0.5, 0.0, 1.0)) + 0.045 * (flick - 1.0);
	float dcl = max(max(-0.9 - q.x, q.x - xr), abs(q.y) - 0.5);
	float cloth = clamp(0.5 - dcl / aa, 0.0, 1.0);
	float pole_d = max(abs(q.x + 0.92) - 0.035, abs(q.y) - 0.82);
	float pole = clamp(0.5 - pole_d / aa, 0.0, 1.0);
	// colors: body from the tint, gold trim lines, a round emblem, a burning edge
	vec3 body = COLOR.rgb * tint_mul * (0.78 + 0.28 * cos(ph));
	float trim_l = max(clamp(0.5 - (abs(abs(q.y) - 0.4) - 0.028) / aa, 0.0, 1.0) * step(q.x, xr - 0.12), 0.0);
	float em = length(vec2((q.x + 0.1) * 0.8, q.y));
	float emblem = clamp(0.5 - (abs(em - 0.2) - 0.03) / aa, 0.0, 1.0) + clamp(0.5 - (em - 0.07) / aa, 0.0, 1.0);
	float burn = smoothstep(0.34, 0.0, xr - q.x) * smoothstep(-0.2, 0.8, u);
	vec3 c = body;
	c = mix(c, trim * 1.2, max(trim_l, clamp(emblem, 0.0, 1.0)) * 0.9);
	c = mix(c, fire * (2.4 + 1.5 * burn) * glow, clamp(burn * burn * 1.1, 0.0, 1.0));
	c = mix(c, vec3(0.25, 0.17, 0.1), pole);
	float env = smoothstep(0.0, 0.1, a01) * (1.0 - smoothstep(0.7, 1.0, a01));
	ALBEDO = c;
	ALPHA = max(cloth, pole) * env * pf.y * 0.95;
}
