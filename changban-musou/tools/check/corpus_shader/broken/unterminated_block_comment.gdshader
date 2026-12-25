shader_type spatial;
/* EXPECT: error preprocessor
void fragment() {
	ALBEDO = vec3(1.0);
}
