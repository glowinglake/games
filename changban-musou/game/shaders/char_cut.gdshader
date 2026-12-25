// Same as char.gdshader with an alpha scissor: materials with "cut" > 0 in the mesh descriptor.
shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
#include "char.gdshaderinc"
uniform float flash = 0.0;
uniform vec3 lag;
uniform vec4 fx_glow = vec4(0.0);     // body glow set by the game: rgb color, a strength (armor pulse, status, telegraph)
uniform vec4 emission = vec4(0.0);    // material emission from the mesh descriptor: rgb color, a energy
uniform vec4 rim_col = vec4(0.0);     // faint rim of the player body set by the game: rgb team colour, a strength (0 = off)
uniform float cut = 0.5;              // alpha scissor threshold (hair cards, feathers, banner edges)
void vertex() {
	if (sway > 0.0) {
		vec3 o = cloth_offset(VERTEX, NORMAL, COLOR.g * 2.0, 0.0, lag, transpose(mat3(MODEL_MATRIX)));
		VERTEX += o;
		NORMAL = normalize(NORMAL - o * 0.9);
	}
}
void fragment() {
	Surf s = char_surface(UV, UV2, COLOR, 0.0);
	ALPHA = s.al;
	ALPHA_SCISSOR_THRESHOLD = cut;
	ALBEDO = s.a * mix(1.0, s.ao, 0.45);
	NORMAL_MAP = s.n;
	NORMAL_MAP_DEPTH = 1.0;
	ROUGHNESS = s.r;
	METALLIC = s.m;
	SPECULAR = mix(0.5, 0.35, skin);
	AO = s.ao;
	AO_LIGHT_AFFECT = 0.35;
	SSS_STRENGTH = skin * 0.10;
	BACKLIGHT = s.a * cloth * 0.25;
	RIM = cloth * 0.35;
	RIM_TINT = 0.7;
	EMISSION = vec3(0.9, 0.12, 0.05) * flash * 0.25 + fx_glow.rgb * fx_glow.a * (0.25 + 0.75 * s.a.r) + emission.rgb * emission.a;
	if (rim_col.a > 0.0) {
		EMISSION += rim_col.rgb * rim_col.a * pow(1.0 - clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0), 3.0);
	}
}
