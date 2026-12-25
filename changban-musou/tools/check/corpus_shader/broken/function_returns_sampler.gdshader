shader_type spatial;
uniform sampler2D t;
sampler2D pick() { // EXPECT: error syntax
	return t;
}
void fragment() {
}
