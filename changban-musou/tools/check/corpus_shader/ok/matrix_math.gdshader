shader_type spatial;
void vertex() {
	mat3 m = MODEL_NORMAL_MATRIX;
	vec3 n = m * NORMAL;
	vec3 n2 = NORMAL * m;
	mat4 mv = MODELVIEW_MATRIX;
	vec4 p = mv * vec4(VERTEX, 1.0);
	mat2 r = mat2(vec2(1.0, 0.0), vec2(0.0, 1.0));
	vec2 q = r * vec2(1.0);
	mv[3].xyz += n * 0.0 + n2 * 0.0;
	VERTEX += p.xyz * 0.0 + vec3(q, 0.0);
}
