shader_type spatial;
uniform float foo;
float foo() { // EXPECT: error redefinition
	return 1.0;
}
void fragment() {
	ALBEDO = vec3(1.0);
}
