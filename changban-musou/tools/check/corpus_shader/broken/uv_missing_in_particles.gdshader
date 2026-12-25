shader_type particles;
void process() {
	vec2 p = UV; // EXPECT: error undefined-identifier
}
