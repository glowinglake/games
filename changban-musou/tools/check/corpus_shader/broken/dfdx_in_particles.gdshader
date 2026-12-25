shader_type particles;
void process() {
	float d = dFdx(1.0); // EXPECT: error stage-restricted
}
