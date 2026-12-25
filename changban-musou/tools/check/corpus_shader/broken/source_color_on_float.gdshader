shader_type spatial;
uniform float k : source_color; // EXPECT: error hint
void fragment() {
	ALBEDO = vec3(k);
}
