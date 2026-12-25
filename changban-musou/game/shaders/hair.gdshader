shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
uniform sampler2D t_col : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec4 tint : source_color = vec4(0.6, 0.55, 0.55, 1.0);
uniform float solid = 0.0;
void fragment() {
	vec4 c = texture(t_col, solid > 0.5 ? UV2 * vec2(3.0, 4.0) : UV);
	ALBEDO = c.rgb * tint.rgb;
	if (solid < 0.5) { ALPHA = c.a; ALPHA_SCISSOR_THRESHOLD = 0.42; ALPHA_ANTIALIASING_EDGE = 0.3; ALPHA_TEXTURE_COORDINATE = UV * 2048.0; }
	ROUGHNESS = 0.48;
	SPECULAR = 0.55;
	ANISOTROPY = 0.7;
	AO = COLOR.r;
	AO_LIGHT_AFFECT = 0.4;
}
