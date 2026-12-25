shader_type spatial;
// Alpha-cut grass cards (crossed quads) in MultiMesh chunks, with wind, hero push and distance shrink.
// Wind comes from the global wind_field (xyz = m/s, w = time). snow whitens the upper half of the blades (0..1).
// uv_off / uv_scl pick a tile of an atlas (crops card: three tiles side by side); the defaults use the whole texture.
render_mode cull_disabled, diffuse_burley;

global uniform vec4 wind_field;

uniform sampler2D card : source_color, filter_linear_mipmap, repeat_disable;
uniform vec3 tint : source_color = vec3(1.0);
uniform vec3 green_tint : source_color = vec3(0.7, 0.95, 0.55);
uniform float green_amount = 0.4;
uniform float wind = 0.28;
uniform vec2 wind_dir = vec2(0.87, 0.5);
uniform float fade_start = 20.0;
uniform float fade_end = 38.0;
uniform float transmit = 0.6;
uniform float snow = 0.0;
uniform vec2 uv_off = vec2(0.0, 0.0);
uniform vec2 uv_scl = vec2(1.0, 1.0);
uniform vec3 hero_pos = vec3(0.0, 0.0, 1000.0);
uniform vec2 play_half = vec2(100000.0, 100000.0);   // half size of the walkable rectangle (world sets it)
uniform float cap_in = 99.0;       // highest plant (m) inside the rectangle and cap_margin m beyond it
uniform float cap_out = 99.0;      // highest plant further out (blends in over 4 m)
uniform float cap_margin = 6.0;
uniform float near_min = 1.0;      // height factor right at the camera or the hero (1 = off); rises to 1 at 6 m, so tall plants never fill the view

varying float v_h;
varying float v_r;
varying float v_patch;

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

// Soft height cap: below 72 % of the cap nothing changes, above it the height approaches the cap and never passes it.
float cap_height(float hw, vec3 ip) {
	float od = length(max(abs(ip.xz) - play_half, vec2(0.0)));
	float cap = mix(cap_in, cap_out, smoothstep(cap_margin, cap_margin + 4.0, od));
	float knee = cap * 0.72;
	if (hw > knee) {
		hw = knee + (cap - knee) * (1.0 - exp(-(hw - knee) / (cap - knee)));
	}
	return hw;
}

void vertex() {
	vec3 ip = MODEL_MATRIX[3].xyz;
	float h = COLOR.r;
	v_h = h;
	v_patch = vnoise(ip.xz * 0.05);
	float rnd = hash12(ip.xz * 5.71);
	v_r = rnd;
	float dist = distance(ip, CAMERA_POSITION_WORLD);
	float fade = 1.0 - smoothstep(fade_start, fade_end, dist);
	VERTEX.y *= mix(0.8, 1.2, rnd) * mix(1.0, 0.55, smoothstep(0.55, 0.9, v_patch));
	float near_f = min(smoothstep(1.0, 6.0, dist), smoothstep(0.5, 6.0, length(ip.xz - hero_pos.xz)));
	VERTEX.y *= mix(near_min, 1.0, near_f);
	float sy = max(length(MODEL_MATRIX[1].xyz), 0.001);
	VERTEX.y = cap_height(VERTEX.y * sy, ip) / sy;
	VERTEX *= fade;
	vec2 wxz = wind_field.xz;
	float ws = length(wxz);
	vec2 wdir = ws > 0.01 ? wxz / ws : wind_dir;
	float wk = clamp(ws / 3.0, 0.2, 1.8);
	float gust = sin(dot(ip.xz, wdir) * 0.11 - wind_field.w * 0.85) * 0.5 + 0.5;
	gust *= gust;
	float flutter = sin(TIME * 2.1 + ip.x * 0.8 + ip.z * 0.55 + rnd * 6.0 + VERTEX.x * 3.0) * 0.5 + 0.5;
	float sway = wind * wk * (0.3 + gust * 0.9) * (0.7 + flutter * 0.5) * h * h * fade;
	vec3 dw = vec3(wdir.x, 0.0, wdir.y) * sway;
	vec3 away = ip - hero_pos;
	float r = length(away.xz);
	float push = smoothstep(1.8, 0.1, r) * h;
	dw += normalize(vec3(away.x, 0.0, away.z) + vec3(0.001, 0.0, 0.0)) * push * 0.5;
	dw.y -= push * 0.3 * VERTEX.y;
	VERTEX += inverse(mat3(MODEL_MATRIX)) * dw;
}

void fragment() {
	vec4 t = texture(card, UV * uv_scl + uv_off);
	ALPHA = t.a;
	ALPHA_SCISSOR_THRESHOLD = 0.5;
	vec3 c = t.rgb * tint * mix(0.78, 1.25, v_r);
	c = mix(c, c * green_tint, smoothstep(0.5, 0.8, v_patch) * green_amount);
	c = mix(c, vec3(0.86, 0.9, 0.97) * (0.8 + 0.2 * v_r), snow * smoothstep(0.3, 0.85, v_h) * 0.85);
	ALBEDO = c;
	ROUGHNESS = 0.8;
	SPECULAR = 0.2;
	AO = mix(0.35, 1.0, smoothstep(0.0, 0.45, v_h));
	AO_LIGHT_AFFECT = 0.8;
	BACKLIGHT = c * transmit;
	vec3 n = FRONT_FACING ? NORMAL : -NORMAL;
	vec3 up_v = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	NORMAL = normalize(mix(n, up_v, 0.65));
}
