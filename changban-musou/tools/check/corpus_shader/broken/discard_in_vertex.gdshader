shader_type spatial;
void vertex() {
	discard; // EXPECT: error discard
}
