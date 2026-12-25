shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;
group_uniforms surface;
uniform vec4 albedo : source_color = vec4(1.0);
uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform float roughness_v : hint_range(0.0, 1.0, 0.01) = 0.5;
uniform int mode : hint_enum("A", "B", "C") = 1;
group_uniforms;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap;
void fragment() {
	vec4 t = texture(albedo_tex, UV) * albedo;
	ALBEDO = t.rgb;
	ALPHA = t.a;
	ROUGHNESS = roughness_v + float(mode) * 0.0;
	NORMAL_MAP = texture(normal_tex, UV).rgb;
}
