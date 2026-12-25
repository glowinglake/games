shader_type spatial;
void fragment() {
	const float k; // EXPECT: error const-expr
	ALBEDO = vec3(k);
}
