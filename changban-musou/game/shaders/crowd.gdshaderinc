// Skins each soldier in the vertex stage from a baked bone texture.
// INSTANCE_CUSTOM = current row, previous row (both fractional: two neighbour rows are blended), slot + 0.9 * blend, seed + 2 * flash.
#include "char.gdshaderinc"
uniform sampler2D t_bones : filter_nearest, repeat_disable;
uniform vec3 hero_pos;
uniform vec4 team_rim : source_color = vec4(0.0);   // team colour (rgb) and how strong it shows (a)
uniform sampler2D t_lag : filter_nearest, repeat_disable;   // one texel per soldier: trailing motion
varying float v_seed;
varying float v_flash;
varying vec3 v_world;

mat4 bone_m(int b, int row) {
	vec4 a = texelFetch(t_bones, ivec2(b * 3, row), 0);
	vec4 c = texelFetch(t_bones, ivec2(b * 3 + 1, row), 0);
	vec4 d = texelFetch(t_bones, ivec2(b * 3 + 2, row), 0);
	return mat4(vec4(a.x, c.x, d.x, 0.0), vec4(a.y, c.y, d.y, 0.0), vec4(a.z, c.z, d.z, 0.0), vec4(a.w, c.w, d.w, 1.0));
}
mat4 pose_m(vec4 ids, vec4 w, int row) {
	mat4 m = bone_m(int(ids.x + 0.5), row) * w.x;
	if (w.y > 0.01) m += bone_m(int(ids.y + 0.5), row) * w.y;
	if (w.z > 0.01) m += bone_m(int(ids.z + 0.5), row) * w.z;
	if (w.w > 0.01) m += bone_m(int(ids.w + 0.5), row) * w.w;
	return m;
}
// Skin matrix of a baked row. A fractional row blends the two rows next to it, so slow clips need few rows.
mat4 pose_row(vec4 ids, vec4 w, float row) {
	float r0 = floor(row);
	float f = row - r0;
	mat4 m = pose_m(ids, w, int(r0));
	if (f > 0.004) m = m * (1.0 - f) + pose_m(ids, w, int(r0) + 1) * f;
	return m;
}
void vertex() {
	mat4 m = pose_row(CUSTOM0, CUSTOM1, INSTANCE_CUSTOM.x);
	float mixv = fract(INSTANCE_CUSTOM.z) / 0.9;
	if (mixv < 0.99) m = pose_row(CUSTOM0, CUSTOM1, INSTANCE_CUSTOM.y) * (1.0 - mixv) + m * mixv;
	VERTEX = (m * vec4(VERTEX, 1.0)).xyz;
	NORMAL = normalize(mat3(m) * NORMAL);
	TANGENT = normalize(mat3(m) * TANGENT);
	BINORMAL = normalize(mat3(m) * BINORMAL);
	v_flash = floor(INSTANCE_CUSTOM.w * 0.5) / 15.0;
	v_seed = fract(INSTANCE_CUSTOM.w * 0.5) * 2.0;
	if (sway > 0.0) {
		vec4 lg = texelFetch(t_lag, ivec2(int(floor(INSTANCE_CUSTOM.z)), 0), 0);
		vec3 o = cloth_offset(VERTEX, NORMAL, COLOR.g * 2.0, v_seed * 40.0, lg.xyz, transpose(mat3(MODEL_MATRIX))) * lg.w;
		VERTEX += o;
		NORMAL = normalize(NORMAL - o * 0.9);
	}
	v_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}
void fragment() {
#ifdef NEAR
	if (!IN_SHADOW_PASS) {
		vec3 seg = hero_pos - CAMERA_POSITION_WORLD;
		float len = length(seg);
		float along = dot(v_world - CAMERA_POSITION_WORLD, seg / len);
		float side = length(v_world - CAMERA_POSITION_WORLD - seg / len * along);
		float open = (1.0 - smoothstep(0.45, 1.0, side)) * (1.0 - smoothstep(len - 1.1, len - 0.6, along));
		open = max(open, 1.0 - smoothstep(1.1, 2.0, along));
		float dither = fract(52.9829189 * fract(dot(floor(FRAGCOORD.xy), vec2(0.06711056, 0.00583715))));
		if (dither < open * 0.95) discard;
	}
#endif
	Surf s = char_surface(UV, UV2, COLOR, v_seed);
	vec3 alb = s.a * mix(1.0, s.ao, 0.45) * mix(0.78, 1.18, v_seed);
	// Small colour drift from soldier to soldier (same seed, same man): cloth is dyed a few percent differently, skin a little.
	vec3 drift = vec3(fract(v_seed * 5.37 + 0.11), fract(v_seed * 11.91 + 0.47), fract(v_seed * 19.13 + 0.83)) - 0.5;
	alb *= 1.0 + drift * (max(cloth, step(0.01, sway)) * vec3(0.26, 0.18, 0.26) + skin * vec3(0.14, 0.12, 0.12));
	vec3 emit = vec3(1.0, 0.55, 0.25) * v_flash * v_flash * 0.12;
	// Team colour so both armies read from far away: a rim light, and a band across the shoulders and collar (not on skin).
	float h = COLOR.g * 2.0;
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 2.2);
	emit += team_rim.rgb * team_rim.a * fres * mix(0.25, 1.0, smoothstep(0.7, 1.3, h));
	float band = smoothstep(1.28, 1.34, h) * (1.0 - smoothstep(1.46, 1.54, h)) * (1.0 - skin);
	alb = mix(alb, team_rim.rgb * (0.3 + 0.7 * dot(alb, vec3(0.33))), band * team_rim.a * 0.6);
	ALBEDO = alb;
	NORMAL_MAP = s.n;
	ROUGHNESS = s.r;
	METALLIC = s.m;
	SPECULAR = mix(0.5, 0.35, skin);
	AO = s.ao;
	AO_LIGHT_AFFECT = 0.35;
	RIM = cloth * 0.3;
	RIM_TINT = 0.7;
	EMISSION = emit;
}
