shader_type spatial;
uniform bool flag = true;
uniform ivec2 iv = ivec2(1, 2);
uniform uvec3 uv3;
uniform mat4 xform;
uniform vec2 v2 = vec2(0.5);
uniform bvec3 bv;
uniform sampler2DArray layers : source_color;
uniform isampler2D ids;
void fragment() {
	vec4 t = texture(layers, vec3(UV, 0.0));
	ALBEDO = t.rgb * float(flag) * float(iv.x) * (xform * vec4(1.0)).x + vec3(v2, 0.0) + vec3(float(uv3.x)) + vec3(float(texelFetch(ids, ivec2(0), 0).r));
}
