shader_type spatial;
void f() {
	return 1.0; // EXPECT: error return
}
void fragment() {
	f();
}
