shader_type spatial;
void fragment() {
	ALBEDO = vec3(missing_value); // EXPECT: error undefined-identifier
}
