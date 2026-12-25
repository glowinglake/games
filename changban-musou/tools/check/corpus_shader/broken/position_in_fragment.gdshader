shader_type spatial;
void fragment() {
	POSITION = vec4(1.0); // EXPECT: error wrong-stage
}
