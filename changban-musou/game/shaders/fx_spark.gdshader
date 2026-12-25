shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Spark streak. A billboard that stretches along the particle velocity.
uniform float width = 0.024;
uniform float stretch = 0.065;
uniform float min_len = 0.05;
uniform float boost = 1.0;
uniform vec3 hot : source_color = vec3(3.2, 2.6, 1.4);
uniform vec3 cold : source_color = vec3(2.0, 0.55, 0.12);
uniform float flicker = 0.35;
varying vec3 uvr;
varying float rnd;

void vertex() {
	float age = INSTANCE_CUSTOM.x;
	float a01 = clamp(age / max(INSTANCE_CUSTOM.y, 0.001), 0.0, 1.0);
	vec3 center = MODEL_MATRIX[3].xyz;
	vec3 v = MODEL_MATRIX[1].xyz;
	float spd = length(v);
	vec3 ax = spd > 0.001 ? v / spd : vec3(0.0, 1.0, 0.0);
	vec3 to_cam = normalize(CAMERA_POSITION_WORLD - center);
	vec3 side = cross(ax, to_cam);
	float sl = length(side);
	side = sl > 0.0001 ? side / sl : vec3(1.0, 0.0, 0.0);
	float sz = INSTANCE_CUSTOM.w;
	float len = max(spd * stretch, min_len) * sz;
	float w = width * sz * (1.0 - a01 * 0.5);
	vec3 wp = center + side * VERTEX.x * 2.0 * w - ax * (0.5 - VERTEX.y) * len;
	uvr = vec3(VERTEX.x * 2.0, VERTEX.y + 0.5, a01);
	rnd = INSTANCE_CUSTOM.z;
	if (age < 0.0) {
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

void fragment() {
	float across = abs(uvr.x);
	float along = uvr.y;
	float taper = max(smoothstep(0.0, 0.75, along), 0.04);
	float prof = clamp(1.0 - across / taper, 0.0, 1.0);
	prof = prof * prof * (3.0 - 2.0 * prof);
	float cap = smoothstep(1.0, 0.82, along) * 0.0 + 1.0;
	float a01 = uvr.z;
	float fade = (1.0 - a01);
	fade *= fade;
	float fl = 1.0 - flicker * (0.5 + 0.5 * sin(TIME * 70.0 + rnd * 60.0));
	vec3 col = mix(cold, hot, pow(along, 2.0) * (1.0 - a01 * 0.7));
	ALBEDO = col * COLOR.rgb * prof * pow(along, 0.8) * fade * fl * boost * cap;
	ALPHA = 1.0;
}
