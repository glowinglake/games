shader_type spatial;
void fragment() {
	int i = 1;
	switch (i) {
		case 1:
			ALBEDO = vec3(1.0);
			break;
		case 1: // EXPECT: error syntax
			ALBEDO = vec3(0.0);
			break;
	}
}
