shader_type spatial;
float fragment() { // EXPECT: error main-function
	return 1.0;
}
