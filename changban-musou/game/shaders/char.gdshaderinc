// Shared surface for all characters. COLOR.r = ambient occlusion, COLOR.g = rest height in metres / 2.
uniform sampler2D t_col : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D t_nrm : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D t_orm : hint_default_white, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D t_fold : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec2 uv_scale = vec2(1.0);
uniform vec4 tint : source_color = vec4(1.0);
uniform vec4 cord_tint : source_color = vec4(0.3, 0.02, 0.02, 1.0);
uniform float has_cord = 0.0;
uniform float gray = 0.0;          // 1 removes the texture's own hue (for example rust or dye)
uniform float metal_mul = 1.0;
uniform float rough_mul = 1.0;
uniform float nrm_depth = 1.0;
uniform float fold_depth = 0.0;
uniform float use_uv1 = 0.0;
uniform float skin = 0.0;
uniform float cloth = 0.0;
uniform float dirt = 0.5;
uniform vec4 dirt_col : source_color = vec4(0.10, 0.07, 0.045, 1.0);
uniform sampler2D t_dirt : repeat_enable, filter_linear_mipmap;

struct Surf { vec3 a; vec3 n; float d; float r; float m; float ao; float al; };

Surf char_surface(vec2 uv1, vec2 uv2, vec4 vc, float seed) {
	Surf s;
	vec2 uv = use_uv1 > 0.5 ? uv1 : uv2 * uv_scale;
	vec4 c = texture(t_col, uv);
	s.al = c.a;
	vec3 orm = texture(t_orm, uv).rgb;
	float l = dot(c.rgb, vec3(0.3, 0.59, 0.11));
	vec3 a = mix(c.rgb, vec3(l), gray) * tint.rgb;
	float cord = has_cord * smoothstep(0.3, 0.7, c.a);
	a = mix(a, cord_tint.rgb * (0.6 + l), cord);
	float h = vc.g * 2.0;
	float n = texture(t_dirt, uv2 * 2.3 + seed * 7.0).r;
	float mud = dirt * clamp(smoothstep(0.75, 0.05, h + (n - 0.5) * 0.5) + smoothstep(0.62, 0.9, n) * 0.35 + (1.0 - vc.r) * 0.35, 0.0, 1.0);
	a = mix(a, dirt_col.rgb * (0.7 + 0.6 * n), mud * 0.8);
	s.a = a;
	vec3 t = texture(t_nrm, uv).xyz * 2.0 - 1.0;
	vec3 f = texture(t_fold, uv1).xyz * 2.0 - 1.0;
	t.xy = t.xy * nrm_depth + f.xy * fold_depth;
	s.n = vec3(t.xy * 0.5 + 0.5, 1.0);
	s.r = clamp(mix(orm.g * rough_mul, 0.92, mud), 0.05, 1.0);
	s.m = orm.b * metal_mul * (1.0 - mud * 0.85) * (1.0 - cord);
	s.ao = orm.r * vc.r;
	return s;
}

uniform float sway = 0.0;                              // 0 stiff, 1 free cloth
global uniform vec4 wind_field;                        // xyz = world wind in m/s, w = time in seconds

// Offset for hanging cloth, in the space of the mesh. h = rest height, lag = trailing motion in m/s (world).
vec3 cloth_offset(vec3 v, vec3 n, float h, float phase, vec3 lag, mat3 world_to_local) {
	float k = clamp((1.42 - h) / 0.95, 0.0, 1.0);
	k = mix(clamp((1.0 - h) / 0.55, 0.0, 1.0), k, step(0.99, sway)) * sway;
	float t = wind_field.w;
	float gust = 0.62 + 0.38 * sin(t * 1.3 + phase) + 0.25 * sin(t * 2.9 + phase * 2.1);
	vec3 w = wind_field.xyz * gust * 0.052 - lag * 0.085;
	float len = min(length(w), 0.62);
	w = normalize(w + vec3(0.0001)) * len;
	float kk = k * k * 0.55 + k * 0.45;
	vec3 o = w * kk;
	o.y += dot(w, w) * kk * 0.55;                        // cloth rises when it swings out
	// Waves travel down the cloth. They grow with wind speed.
	float run = h * 9.0 + t * 7.5 + phase * 3.0;
	float a = atan(v.x, v.z);
	float wave = sin(run + a * 2.0) * 0.55 + sin(run * 1.73 - a * 5.0) * 0.30 + sin(run * 2.9 + a * 11.0) * 0.15;
	vec3 r = world_to_local * o + n * wave * kk * (0.022 + len * 0.17);
	return r;
}
