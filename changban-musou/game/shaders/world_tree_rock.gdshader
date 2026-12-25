shader_type spatial;
// Poly Haven rock with a theme tint and a snow dusting on the upward facing surfaces. Textures come from the imported rock material.
render_mode diffuse_burley;

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float use_normal = 1.0;
uniform vec3 tint : source_color = vec3(0.82, 0.8, 0.78);
uniform float roughness = 0.88;
uniform float snow = 0.0;
uniform vec3 snow_col : source_color = vec3(0.9, 0.93, 0.98);

varying float v_up;
varying vec3 v_wp;

void vertex() {
	v_up = normalize(mat3(MODEL_MATRIX) * NORMAL).y;
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 c = texture(albedo_tex, UV).rgb * tint;
	float n = fract(sin(dot(floor(v_wp.xz * 9.0), vec2(12.9898, 78.233))) * 43758.5453);
	float cap = snow * smoothstep(0.45, 0.8, v_up + (n - 0.5) * 0.3);
	c = mix(c, snow_col, cap);
	ALBEDO = c;
	ROUGHNESS = mix(roughness, 0.95, cap);
	SPECULAR = 0.3;
	if (use_normal > 0.5) {
		NORMAL_MAP = texture(normal_tex, UV).rgb;
		NORMAL_MAP_DEPTH = 1.0 - cap * 0.7;
	}
}
