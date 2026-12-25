shader_type spatial;
uniform float height_scale = 0.5;
uniform sampler2D noise;
varying vec2 tex_position;
void vertex() {
	vec2 pos = VERTEX.xz / 2.0 + 0.5;
	float height = texture(noise, pos).x;
	VERTEX.y += height * height_scale;
	tex_position = VERTEX.xz / 2.0 + 0.5;
}
void fragment() {
	float height = texture(noise, tex_position).x;
	ALBEDO.xyz = vec3(0.3, 0.1, 0.5) + height;
}
