shader_type spatial;
#ifdef SOMETHING
void fragment() {
	ALBEDO = vec3(1.0);
} // EXPECT: error preprocessor