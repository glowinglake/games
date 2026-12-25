shader_type spatial;
void fragment() {
	float length = 1.0;
	float l = length(vec3(1.0)); // EXPECT: error syntax
	ALBEDO = vec3(l);
}
