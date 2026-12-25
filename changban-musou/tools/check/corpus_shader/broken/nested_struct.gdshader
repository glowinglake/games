shader_type spatial;
struct A {
	struct B { // EXPECT: error struct
		float x;
	};
};
void fragment() {
}
