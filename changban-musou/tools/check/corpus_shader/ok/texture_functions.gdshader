shader_type spatial;
uniform sampler2D tex : source_color, repeat_disable, filter_nearest;
uniform sampler2D depth_tex : hint_depth_texture;
uniform sampler2D screen_tex : hint_screen_texture, filter_linear_mipmap;
uniform samplerCube env : source_color;
uniform sampler3D vol;
void fragment() {
	vec4 a = texture(tex, UV);
	vec4 b = textureLod(tex, UV, 2.0);
	ivec2 sz = textureSize(tex, 0);
	vec4 c = texelFetch(tex, ivec2(UV * vec2(sz)), 0);
	float d = texture(depth_tex, SCREEN_UV).r;
	vec3 s = texture(screen_tex, SCREEN_UV).rgb;
	vec3 e = texture(env, NORMAL).rgb;
	float v = texture(vol, vec3(UV, 0.5)).r;
	float w = fwidth(UV.x) + dFdx(UV.y) + dFdy(UV.y);
	ALBEDO = a.rgb + b.rgb + c.rgb + vec3(d) + s + e + vec3(v + w);
}
