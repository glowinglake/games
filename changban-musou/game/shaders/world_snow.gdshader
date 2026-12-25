shader_type spatial;
// Snow flakes and ash flakes for WorldWeather (GPUParticles3D quads that follow the camera).
// shape 0: soft round flake. shape 1: ragged ash chip that flips over as it drifts (`flutter`).
// The per-particle random value comes from the particle scale (random between scale_min and scale_max, constant over life);
// colour and alpha over life come from the particle colour (COLOR).
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform vec3 tint : source_color = vec3(1.0);
uniform float shape = 0.0;
uniform float flutter = 0.0;
uniform float alpha = 0.9;
uniform float fade = 1.0;
uniform vec4 range = vec4(0.6, 2.0, 15.0, 23.0);   // near fade in (start, end), far fade out (start, end)

varying float v_a;
varying float v_r;
varying vec2 v_p;

void vertex() {
	vec3 center = MODEL_MATRIX[3].xyz;
	float sz = length(MODEL_MATRIX[0].xyz);
	float rnd = fract(sz * 413.7);
	float d = distance(center, CAMERA_POSITION_WORLD);
	v_a = smoothstep(range.x, range.y, d) * (1.0 - smoothstep(range.z, range.w, d)) * fade;
	v_r = rnd;
	v_p = UV * 2.0 - 1.0;
	vec3 fwd = CAMERA_POSITION_WORLD - center;
	fwd = normalize(fwd + vec3(0.0, 0.0001, 0.0));
	vec3 side = cross(vec3(0.0, 1.0, 0.0), fwd);
	float sl = length(side);
	side = sl > 0.0001 ? side / sl : vec3(1.0, 0.0, 0.0);
	vec3 up = cross(fwd, side);
	float ang = rnd * 6.2831853 + TIME * (rnd - 0.5) * 1.6;
	float ca = cos(ang);
	float sa = sin(ang);
	vec2 q = vec2(ca * VERTEX.x - sa * VERTEX.y, sa * VERTEX.x + ca * VERTEX.y);
	q.y *= mix(1.0, 0.3 + 0.7 * abs(sin(TIME * (0.8 + rnd * 1.6) + rnd * 20.0)), flutter);
	vec3 wp = center + (side * q.x + up * q.y) * sz;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

void fragment() {
	vec2 p = v_p;
	float r = length(p);
	float a = 0.0;
	if (shape < 0.5) {
		a = smoothstep(1.0, 0.15, r);
		a *= a;
	} else {
		float ang = atan(p.y, p.x);
		float edge = 0.58 + 0.16 * sin(ang * 2.0 + v_r * 31.0) + 0.1 * sin(ang * 3.0 + v_r * 17.0) + 0.05 * sin(ang * 5.0 + v_r * 53.0);
		a = smoothstep(edge, edge - 0.15, r);
	}
	ALBEDO = tint * COLOR.rgb * (0.9 + 0.1 * v_r);
	ALPHA = clamp(a * COLOR.a * v_a * alpha, 0.0, 1.0);
}
