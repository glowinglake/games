shader_type spatial;
// Cheap fake lights for lanterns, braziers and fleets (WorldFx.glow_points): one MultiMesh of soft additive sprites that face the
// camera, flicker, and fade out against the geometry behind them (soft particle) and with distance.
// The size of a sprite is the scale of its instance transform. One draw call for any number of points.
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_nearest;
uniform vec3 color : source_color = vec3(1.0, 0.55, 0.2);
uniform float energy = 1.6;
uniform float flicker = 0.25;      // 0 steady lantern, 0.3 fire
uniform float soft = 0.6;          // metres over which the sprite fades into a surface
uniform vec4 range = vec4(1.0, 3.0, 120.0, 220.0);   // near fade in (start, end), far fade out (start, end)

varying float v_k;

float hash11(float n) {
	return fract(sin(n * 127.1 + 3.7) * 43758.5453);
}

void vertex() {
	vec3 center = MODEL_MATRIX[3].xyz;
	float size = length(MODEL_MATRIX[0].xyz);
	float r = hash11(float(INSTANCE_ID) + 1.0);
	float d = distance(center, CAMERA_POSITION_WORLD);
	float f = 1.0 - flicker * (0.5 + 0.5 * sin(TIME * (7.0 + r * 9.0) + r * 40.0)) * (0.6 + 0.4 * sin(TIME * 2.3 + r * 13.0));
	v_k = f * smoothstep(range.x, range.y, d) * (1.0 - smoothstep(range.z, range.w, d)) * (0.75 + 0.5 * r);
	vec3 right = INV_VIEW_MATRIX[0].xyz;
	vec3 up = INV_VIEW_MATRIX[1].xyz;
	vec3 wp = center + (right * VERTEX.x + up * VERTEX.y) * size;
	POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
}

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r2 = dot(p, p);
	float core = exp(-r2 * 7.0);
	float halo = exp(-sqrt(r2) * 3.2) * 0.35;
	float g = clamp(core + halo, 0.0, 1.0) * (1.0 - smoothstep(0.8, 1.0, sqrt(r2)));
	float dz = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 sv = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, dz, 1.0);
	float scene_z = clamp(-sv.z / sv.w, 0.0, 3000.0);
	float fade = clamp((scene_z + VERTEX.z) / max(soft, 0.01), 0.0, 1.0);
	ALBEDO = color * energy * g * v_k * fade;
	ALPHA = clamp(g, 0.0, 1.0);
}
