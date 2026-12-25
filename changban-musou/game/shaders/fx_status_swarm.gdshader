shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Status sprites, additive: stars, Z, crosses, sparks, flames, embers, shards.
#include "res://shaders/fx_status_swarm.gdshaderinc"

void fragment() {
	int idx = int(v_a.x + 0.5);
	vec4 g = sw_glyph(idx, v_uv, v_a.y, v_a.z, v_a.w);
	ALBEDO = g.rgb * g.a * v_a.y * intensity * fade;
	ALPHA = 1.0;
}
