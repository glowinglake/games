shader_type spatial;
varying flat int idx;
varying smooth vec3 sv;
varying vec4 fv;
void vertex() {
	idx = VERTEX_ID;
	sv = VERTEX;
}
void fragment() {
	fv = vec4(float(idx) * 0.01, sv.xy, 1.0);
	ALBEDO = sv;
}
void light() {
	DIFFUSE_LIGHT += fv.rgb * 0.0;
}
