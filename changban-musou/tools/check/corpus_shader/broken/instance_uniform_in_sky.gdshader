shader_type sky;
instance uniform float x; // EXPECT: error hint
void sky() {
	COLOR = vec3(1.0);
}
