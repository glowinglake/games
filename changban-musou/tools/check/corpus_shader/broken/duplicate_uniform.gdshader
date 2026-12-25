shader_type spatial;
uniform float u;
uniform vec3 u; // EXPECT: error redefinition
void fragment() {
	ALBEDO = vec3(1.0);
}
