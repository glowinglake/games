shader_type spatial;
instance uniform sampler2D t; // EXPECT: error hint
void fragment() {
	ALBEDO = vec3(1.0);
}
