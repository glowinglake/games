shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Weather: rain, snow, ash, leaves, embers, fog, sand. Meshes of camera facing quads that FxState builds and moves with the camera.
// Mesh data: VERTEX.xy = corner (+-0.5), UV = corner 0..1, UV2 = (random a, random b), COLOR = (random c, random d, rank).
#include "res://shaders/fx_weather.gdshaderinc"

void vertex() {
	vec4 r = vec4(UV2.x, UV2.y, COLOR.r, COLOR.g);
	float rank = COLOR.b;
	vec3 q;
	vec3 e1;
	vec3 e2;
	vec4 va;
	wx_pose(CAMERA_POSITION_WORLD, TIME, r, q, e1, e2, va);
	vec3 wp = q + e1 * VERTEX.x + e2 * VERTEX.y;
	wy = wp.y;
	v_a = va;
	v_uv = UV * 2.0 - 1.0;
	if (rank > density || va.x <= 0.002 || fade <= 0.001) {
		POSITION = vec4(2.0, 2.0, 2.0, 1.0);
	} else {
		POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(wp, 1.0);
	}
}

void fragment() {
	vec4 g = wx_color(v_uv, v_a, wy);
	ALBEDO = g.rgb * intensity;
	ALPHA = clamp(g.a * v_a.x * fade, 0.0, 1.0);
}
