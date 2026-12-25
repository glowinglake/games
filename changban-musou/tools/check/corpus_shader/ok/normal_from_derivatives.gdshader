shader_type spatial;
void fragment() {
	vec3 n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	bool inside = all(lessThan(UV, vec2(1.0)));
	bvec2 b2 = greaterThan(UV, vec2(0.5));
	ALBEDO = n * 0.5 + 0.5;
	if (inside && any(b2)) {
		ALBEDO = pow(ALBEDO, vec3(2.2));
	}
}
