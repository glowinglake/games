shader_type spatial;
// Procedural flame tongue on a Y-axis billboard: noise-eroded, upward scrolling, heat colour ramp (HDR, additive).
// One shared material serves every fire: the variation (phase, speed) comes from the mesh vertex colour (r, g) that WorldFx bakes
// into 8 quad variants, so two fires never flicker in step and no per-instance parameter is needed.
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform float intensity = 2.2;
uniform float seed = 0.0;
uniform float flame_speed = 1.7;
// 0: the quad width ignores the node scale (the approved Changban camp look); 1: the width follows the node scale (fire_at flames)
uniform float scale_x = 0.0;
uniform vec3 hot_col = vec3(2.7, 1.6, 0.5);     // small yellow-orange core (not white: old tongues were orange with a bright core)
uniform vec3 mid_col = vec3(2.3, 0.7, 0.07);
uniform vec3 cool_col = vec3(0.8, 0.09, 0.012);
// 1: phase and speed come from the MultiMesh custom data (x, y) of the instance: many fires in one draw call (WorldFx field cells)
uniform float use_custom = 0.0;

varying float v_seed;
varying float v_speed;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x), mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {
	return vnoise(p) * 0.55 + vnoise(p * 2.1 + 3.7) * 0.3 + vnoise(p * 4.3 + 9.1) * 0.15;
}

void vertex() {
	vec2 var_ = mix(vec2(COLOR.r, COLOR.g), vec2(INSTANCE_CUSTOM.x, INSTANCE_CUSTOM.y), use_custom);
	v_seed = seed + var_.x * 37.0;
	v_speed = flame_speed * (0.85 + 0.3 * var_.y);
	float sx = mix(1.0, length(MODEL_MATRIX[0].xyz), scale_x);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0] * sx, MODEL_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
	float h = 1.0 - UV.y;
	VERTEX.x += (sin(TIME * 3.1 + v_seed + h * 4.0) * 0.5 + sin(TIME * 5.3 + v_seed * 2.0)) * 0.05 * h;
}

void fragment() {
	vec2 uv = UV;
	float h = 1.0 - uv.y;
	float x = (uv.x - 0.5) * 2.0;
	vec2 np = vec2(uv.x * 2.2 + v_seed, h * 2.6 - TIME * v_speed);
	float n = fbm(np);
	float n2 = fbm(np * 1.9 + vec2(7.1, -TIME * v_speed * 0.8));
	float width = mix(0.62, 0.0, pow(h, 0.75)) * (0.75 + 0.55 * n);
	float d = abs(x + (n - 0.5) * 0.9 * h);
	float body = smoothstep(width, width * 0.2, d);
	float fade = smoothstep(1.0, 0.45 + 0.35 * n2, h) * smoothstep(0.0, 0.05, h);
	float a = body * fade;
	float heat = clamp(a * (0.95 - h * 0.85) + (n2 - 0.5) * 0.25, 0.0, 1.0);
	vec3 col = mix(cool_col, mid_col, smoothstep(0.1, 0.55, heat));
	col = mix(col, hot_col, smoothstep(0.8, 1.0, heat));
	ALBEDO = col * intensity;
	ALPHA = a;
}
