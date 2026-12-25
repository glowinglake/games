shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Status sprites, alpha blend: mist, wisps, bubbles, grey arrows. They read on bright and dark ground.
#include "res://shaders/fx_status_swarm.gdshaderinc"

void fragment() {
	int idx = int(v_a.x + 0.5);
	vec4 g = sw_glyph(idx, v_uv, v_a.y, v_a.z, v_a.w);
	ALBEDO = g.rgb * intensity;
	ALPHA = clamp(g.a * v_a.y * fade, 0.0, 1.0);
}
