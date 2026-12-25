shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;
// Crescent energy wave for the heavy sweep. Local +x is the travel direction.
uniform sampler2D noise : repeat_enable, filter_linear_mipmap;
uniform float t = 0.0;
uniform vec3 hot : source_color = vec3(3.0, 2.6, 1.9);
uniform vec3 edge : source_color = vec3(0.9, 1.5, 3.0);
uniform float cut = 0.3;

void fragment() {
	vec2 p = UV * 2.0 - 1.0;
	float r = length(p);
	float outer = 1.0 - smoothstep(0.93, 1.0, r);
	float rc = length(p + vec2(cut, 0.0));
	float inner = smoothstep(0.88 - 0.0, 0.96, rc);
	float shape = outer * inner;
	float rim = smoothstep(0.55, 0.99, r) * outer;
	float st = texture(noise, vec2(p.x * 0.5 - t * 1.6, p.y * 5.0)).r;
	float st2 = texture(noise, vec2(p.x * 0.9 - t * 2.4, p.y * 11.0 + 3.0)).r;
	float body = shape * (0.3 + 0.9 * st * st2 * 2.0);
	float env = pow(1.0 - t, 1.5) * smoothstep(0.0, 0.05, t);
	float tipfade = 1.0 - smoothstep(0.6, 1.0, abs(p.y));
	vec3 c = mix(edge, hot, clamp(rim * 1.3, 0.0, 1.0));
	ALBEDO = c * (body * 1.3 + rim * rim * shape * 2.6) * env * (0.35 + tipfade * 0.65);
	ALPHA = 1.0;
}
