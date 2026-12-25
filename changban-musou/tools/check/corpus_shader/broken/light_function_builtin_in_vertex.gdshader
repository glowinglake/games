shader_type spatial;
void vertex() {
	float a = ATTENUATION; // EXPECT: error wrong-stage
}
