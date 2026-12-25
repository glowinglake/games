shader_type spatial;
global uniform vec4 wind_field;
global uniform float fog_amount;
void vertex() {
	VERTEX.xz += wind_field.xz * 0.01 * fog_amount;
}
void fragment() {
	ALBEDO = vec3(fog_amount);
}
