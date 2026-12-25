shader_type spatial;
struct S {
	sampler2D t; // EXPECT: error struct
};
void fragment() {
}
