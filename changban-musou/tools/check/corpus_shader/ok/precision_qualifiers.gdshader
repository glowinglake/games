shader_type spatial;
uniform lowp float k = 1.0;
void fragment() {
	highp vec3 x = vec3(1.0);
	mediump float y = 0.5;
	lowp float z = k;
	ALBEDO = x * y * z;
}
