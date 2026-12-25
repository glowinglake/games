shader_type spatial;
void vertex() {
	COLOR = vec4(1.0);
}
void fragment() {
	ALBEDO = vec3(v_color); // EXPECT: error undefined-identifier
}
