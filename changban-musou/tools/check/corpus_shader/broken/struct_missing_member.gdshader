shader_type spatial;
struct S {
	float a;
};
void fragment() {
	S s = S(1.0);
	float b = s.nope; // EXPECT: error member
	ALBEDO = vec3(b);
}
