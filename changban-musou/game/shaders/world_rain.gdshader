shader_type spatial;
// Rain for WorldWeather (GPUParticles3D quads that follow the camera).
// mode 0: a streak that is stretched along the fall direction `axis` and turns around that axis to face the camera.
// mode 1: a flat ring on the ground (splash); the particle scale curve grows it, the colour ramp fades it.
// The particle colour (COLOR) carries the alpha over life. Distance fade keeps close drops from filling the screen.
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

uniform int mode = 0;
uniform vec3 axis = vec3(0.0, -1.0, 0.0);
uniform vec3 tint : source_color = vec3(0.72, 0.8, 0.92);
uniform float alpha = 0.5;
uniform float fade = 1.0;
uniform vec4 range = vec4(0.8, 3.0, 12.0, 19.0);   // near fade in (start, end), far fade out (start, end)

varying float v_a;
varying vec2 v_uv;

void vertex() {
	vec3 center = MODEL_MATRIX[3].xyz;
	float sw = length(MODEL_MATRIX[0].xyz);
	float sl = length(MODEL_MATRIX[1].xyz);
	float d = distance(center, CAMERA_POSITION_WORLD);
	v_a = smoothstep(range.x, range.y, d) * (1.0 - smoothstep(range.z, range.w, d)) * fade;
	v_uv = UV;
	vec3 wp = center;
	if (mode == 0) {
		vec3 up = normalize(axis);
		vec3 side = cross(up, CAMERA_POSITION_WORLD - center);
		float l = length(side);
		side = l > 0.0001 ? side / l : vec3(1.0, 0.0, 0.0);
		wp = center + side * VERTEX.x * sw + up * VERTEX.y * sl;
	} else {
		wp = center + vec3(VERTEX.x * sw, 0.0, VERTEX.y * sw);
	}
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

void fragment() {
	float a = 0.0;
	if (mode == 0) {
		float across = 1.0 - abs(v_uv.x * 2.0 - 1.0);
		float lead = 1.0 - v_uv.y;          // the lower end of the streak (the head) is at uv.y = 0
		a = smoothstep(0.0, 0.7, across) * pow(lead, 1.3);
	} else {
		vec2 p = v_uv * 2.0 - 1.0;
		float r = length(p);
		a = smoothstep(0.45, 0.75, r) * (1.0 - smoothstep(0.8, 1.0, r));
	}
	ALBEDO = tint * COLOR.rgb;
	ALPHA = clamp(a * COLOR.a * v_a * alpha, 0.0, 1.0);
}
