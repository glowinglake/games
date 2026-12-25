shader_type spatial;
void fragment() {
	ALBEDO = LIGHT; // EXPECT: error wrong-stage
}
