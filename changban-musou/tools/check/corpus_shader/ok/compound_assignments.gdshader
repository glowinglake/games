shader_type spatial;
void fragment() {
	vec3 v = vec3(1.0);
	v *= 2.0;
	v += vec3(1.0);
	v /= 2.0;
	v -= 0.5;
	int i = 0;
	i++;
	++i;
	i--;
	float f = float(i);
	f *= 2.0;
	ALBEDO = v * f;
}
