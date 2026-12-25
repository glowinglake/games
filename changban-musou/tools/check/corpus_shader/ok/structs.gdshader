shader_type spatial;
struct Light {
	vec3 dir;
	float power;
};
struct Pair {
	Light a;
	Light b;
};
Light make(vec3 d) {
	return Light(d, 2.0);
}
void fragment() {
	Light l = make(vec3(0.0, 1.0, 0.0));
	Pair p = Pair(l, Light(vec3(1.0), 1.0));
	ALBEDO = l.dir * p.b.power + p.a.dir;
}
