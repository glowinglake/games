shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
const int NX = 7;      // grid of simulated points (ClothSim.GPU_NX, GPU_NY); the catmull-rom surface and the pleats make it smooth
const int NY = 9;
uniform vec3 pts[63];
uniform vec2 size = vec2(1.5, 1.2);
uniform float flow = 1.0;       // speed of the air over the cloth, m/s
uniform sampler2D t_col : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D t_nrm : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D t_trim : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D t_trim_n : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D t_dirt : repeat_enable, filter_linear_mipmap;
uniform vec4 outer : source_color = vec4(0.80, 0.79, 0.76, 1.0);
uniform vec4 lining : source_color = vec4(0.07, 0.17, 0.42, 1.0);
global uniform vec4 wind_field;
varying float v_ao;

vec4 cr(float t) {
	float a = t * t;
	float b = a * t;
	return 0.5 * vec4(-t + 2.0 * a - b, 2.0 - 5.0 * a + 3.0 * b, t + 4.0 * a - 3.0 * b, b - a);
}
vec3 at(int i, int j) { return pts[clamp(i, 0, NX - 1) + clamp(j, 0, NY - 1) * NX]; }
vec3 sheet(vec2 uv) {
	vec2 g = clamp(uv, 0.0, 1.0) * vec2(float(NX - 1), float(NY - 1));
	ivec2 c = ivec2(min(floor(g), vec2(float(NX - 2), float(NY - 2))));
	vec4 wx = cr(g.x - float(c.x));
	vec4 wy = cr(g.y - float(c.y));
	vec3 r = vec3(0.0);
	for (int y = 0; y < 4; y++) {
		vec3 q = at(c.x - 1, c.y + y - 1) * wx.x + at(c.x, c.y + y - 1) * wx.y + at(c.x + 1, c.y + y - 1) * wx.z + at(c.x + 2, c.y + y - 1) * wx.w;
		r += q * wy[y];
	}
	return r;
}
float pleat(vec2 uv) {
	// Deep gathers at the collar that open and wander toward the hem, plus moving flutter.
	float t = wind_field.w;
	float u = uv.x + 0.020 * sin(uv.y * 5.0 + uv.x * 9.0);
	float d = sin(u * 50.0) * 0.55 + sin(u * 31.0 + 1.3 + uv.y * 1.4) * 0.45;
	float depth = mix(0.010, 0.030, smoothstep(0.0, 0.55, uv.y));
	float edge = smoothstep(0.0, 0.05, uv.x) * smoothstep(1.0, 0.95, uv.x);
	float fl = sin(uv.y * 13.0 - t * 9.0 + uv.x * 7.0) * 0.6 + sin(uv.y * 23.0 - t * 14.0 - uv.x * 15.0) * 0.4;
	return d * depth * mix(0.6, 1.0, edge) + fl * uv.y * uv.y * clamp(flow, 0.0, 9.0) * 0.0032;
}
vec3 surf(vec2 uv) {
	const float e = 0.03;
	vec3 p = sheet(uv);
	vec3 a = sheet(uv + vec2(e, 0.0)) - sheet(uv - vec2(e, 0.0));
	vec3 b = sheet(uv + vec2(0.0, e)) - sheet(uv - vec2(0.0, e));
	return p + normalize(cross(a, b) + vec3(1e-6)) * pleat(uv);
}
void vertex() {
	const float e = 0.006;
	vec3 p = surf(UV);
	vec2 q = clamp(UV, vec2(e), vec2(1.0 - e));
	vec3 a = surf(q + vec2(e, 0.0)) - surf(q - vec2(e, 0.0));
	vec3 b = surf(q + vec2(0.0, e)) - surf(q - vec2(0.0, e));
	VERTEX = p;
	NORMAL = normalize(cross(a, b));
	TANGENT = normalize(a);
	BINORMAL = normalize(cross(NORMAL, TANGENT));
	v_ao = clamp(0.62 + pleat(UV) * 15.0, 0.25, 1.0);
}
void fragment() {
	vec2 m = UV * size;
	vec2 dist = vec2(min(UV.x, 1.0 - UV.x) * size.x, (1.0 - UV.y) * size.y);
	float border = 1.0 - smoothstep(0.052, 0.055, min(dist.x, dist.y));
	float piping = smoothstep(0.050, 0.053, min(dist.x, dist.y)) * (1.0 - smoothstep(0.060, 0.063, min(dist.x, dist.y)));
	float l = dot(texture(t_col, m * 3.5).rgb, vec3(0.333));
	vec3 base = FRONT_FACING ? outer.rgb : lining.rgb;
	vec3 c = base * (0.45 + l * 1.1);
	vec3 n = texture(t_nrm, m * 3.5).xyz;
	vec2 bu = m * 13.0;
	float scroll = 1.0 - smoothstep(0.25, 0.55, texture(t_trim, bu).r);
	vec3 band = mix(lining.rgb * 0.8, vec3(0.62, 0.40, 0.14), clamp(scroll * 1.6 + 0.15, 0.0, 1.0));
	c = mix(c, band, border);
	c = mix(c, vec3(0.70, 0.46, 0.17), piping);
	n = mix(n, texture(t_trim_n, bu).xyz, border);
	float dn = texture(t_dirt, m * 1.1).r;
	float mud = clamp(smoothstep(0.62, 1.05, UV.y + (dn - 0.5) * 0.55), 0.0, 1.0) * 0.75;
	c = mix(c, vec3(0.10, 0.07, 0.045), mud * 0.7);
	ALBEDO = c * mix(0.55, 1.0, v_ao);
	NORMAL_MAP = n;
	NORMAL_MAP_DEPTH = 0.9;
	if (!FRONT_FACING) NORMAL = -NORMAL * sign(dot(-NORMAL, VIEW) + 1e-5);
	ROUGHNESS = mix(0.72, 0.45, max(border, piping) * 0.8);
	METALLIC = max(border * clamp(scroll * 1.4, 0.0, 1.0), piping) * 0.6 * (1.0 - mud);
	SPECULAR = 0.35;
	AO = v_ao;
	AO_LIGHT_AFFECT = 0.5;
	BACKLIGHT = c * 0.35;
	RIM = 0.3;
	RIM_TINT = 0.7;
}
