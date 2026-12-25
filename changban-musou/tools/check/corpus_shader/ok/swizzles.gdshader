shader_type spatial;
void fragment() {
	vec4 c = vec4(1.0, 0.5, 0.25, 1.0);
	c.rgb *= 0.5;
	c.xy = c.yx;
	c.a = c.w * 0.5;
	vec3 s = c.zyx + c.stp;
	vec2 uv = UV.st;
	vec4 d = c.rrgg;
	ALBEDO = s + uv.xyx + d.xyz;
}
