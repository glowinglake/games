shader_type spatial;
// Wei army banner: woven cloth with a gold emblem, swallow-tail trailing edge, worn and sooty, flutters in the wind.
// Mesh: UV.x runs from the pole (0) to the free edge (1), UV.y from the top (0) to the bottom (1).
render_mode cull_disabled, diffuse_burley;

uniform vec3 cloth : source_color = vec3(0.05, 0.08, 0.2);
uniform vec3 gold : source_color = vec3(0.78, 0.6, 0.24);
uniform sampler2D weave : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D weave_n : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D glyph : source_color, filter_linear_mipmap, repeat_disable;
uniform vec2 size = vec2(1.15, 3.1);
uniform float amp = 0.34;
uniform float speed = 2.4;
uniform float seed = 0.0;
uniform float weave_mean = 0.09;
uniform float flash = 0.0;        // 0..1 short glow when the flag changes owner (WorldBanners)
uniform vec3 flash_col : source_color = vec3(1.0, 0.9, 0.6);

varying float v_k;

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}
float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x), mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y);
}

void vertex() {
	float k = UV.x;
	float w = UV.y;
	v_k = k;
	float a1 = TIME * speed - k * 5.5 + w * 1.3 + seed;
	float a2 = TIME * speed * 2.1 - k * 11.0 + w * 2.7 + seed * 1.7;
	float env = k * (0.35 + 0.65 * k);
	float s = sin(a1) + 0.35 * sin(a2);
	VERTEX.z += s * amp * env;
	VERTEX.y += cos(a1) * amp * 0.12 * env - 0.18 * k * k;
	float dzdk = amp * ((cos(a1) * -5.5 + 0.35 * cos(a2) * -11.0) * env + s * (0.35 + 1.3 * k));
	float dzdw = amp * env * (cos(a1) * 1.3 + 0.35 * cos(a2) * 2.7);
	NORMAL = normalize(vec3(-dzdk / size.x, dzdw / size.y, 1.0));
}

void fragment() {
	vec2 uv = UV;
	// swallow-tail with three flame points, frayed by noise
	float tri = 1.0 - abs(fract(uv.y * 3.0) * 2.0 - 1.0);
	float edge_u = 0.78 + 0.22 * tri;
	float fray = (vnoise(uv * vec2(30.0, 90.0) + seed) - 0.5) * 0.014 * smoothstep(0.5, 1.0, uv.x)
		+ (vnoise(uv * vec2(9.0, 22.0) + seed * 3.0) - 0.5) * 0.02 * smoothstep(0.55, 1.0, uv.x);
	float bottom_wear = (vnoise(uv * vec2(25.0, 18.0) + seed) - 0.5) * 0.02;
	if (uv.x > edge_u + fray || uv.y > 0.985 + bottom_wear) discard;

	vec2 wuv = uv * size * 1.7;
	vec3 wv = texture(weave, wuv).rgb;
	float lum = dot(wv, vec3(0.3, 0.55, 0.15));
	float detail = clamp(1.0 + (lum / weave_mean - 1.0) * 2.5, 0.6, 1.5) * (0.93 + 0.07 * sin(wuv.x * 180.0) * sin(wuv.y * 180.0));
	vec3 base = cloth * detail;
	// dye mottling and age
	float mott = vnoise(uv * vec2(6.0, 14.0) + seed);
	base *= mix(0.75, 1.15, mott);
	base *= 1.0 - 0.55 * smoothstep(0.55, 1.0, uv.y) * vnoise(uv * vec2(8.0, 10.0) + 4.0);
	base *= 1.0 - 0.35 * smoothstep(0.82, 1.0, uv.x);

	// gold border along the top, bottom and trailing edge, and a dark sleeve on the pole side
	float to_edge = edge_u - uv.x;
	float border = step(to_edge, 0.022) + step(uv.y, 0.016) + step(0.962, uv.y);
	border = clamp(border, 0.0, 1.0) * step(0.07, uv.x);
	float sleeve = 1.0 - smoothstep(0.045, 0.06, uv.x);

	// emblem
	vec2 gp = vec2((uv.x - 0.10) / 0.84, (uv.y - 0.11) / (0.84 * size.x / size.y));
	float g = 0.0;
	if (gp.x > 0.0 && gp.x < 1.0 && gp.y > 0.0 && gp.y < 1.0) {
		g = texture(glyph, gp).a;
	}
	g *= 0.55 + 0.45 * smoothstep(0.3, 0.6, vnoise(uv * vec2(60.0, 170.0)) + 0.25 * mott);
	float goldmask = clamp(max(g, border * 0.9), 0.0, 1.0);
	vec3 gcol = gold * (0.7 + 0.5 * detail) * mix(0.8, 1.1, mott);
	vec3 albedo = mix(base, gcol, goldmask);
	albedo = mix(albedo, base * 0.4, sleeve);

	vec2 nxy = (texture(weave_n, wuv).rg * 2.0 - 1.0) * 0.8;
	NORMAL_MAP = normalize(vec3(nxy, 1.0)) * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.7;
	ALBEDO = albedo;
	ROUGHNESS = mix(0.88, 0.5, goldmask);
	METALLIC = goldmask * 0.35;
	BACKLIGHT = albedo * 0.55;
	EMISSION = flash_col * flash * (0.5 + 0.5 * goldmask) * 1.6;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
