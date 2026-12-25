shader_type spatial;
// Grass and reeds in MultiMesh chunks. COLOR.r = height along the blade (0 root .. 1 tip), COLOR.g = blade random.
// Wind comes from the global wind_field (xyz = m/s, w = time): gust bands roll across the field, the hero pushes blades aside,
// and blades shrink into the ground with distance. snow whitens the tips (0..1).
render_mode cull_disabled, diffuse_burley;

global uniform vec4 wind_field;

uniform vec3 root_col : source_color = vec3(0.07, 0.06, 0.03);
uniform vec3 mid_col : source_color = vec3(0.30, 0.26, 0.10);
uniform vec3 tip_col : source_color = vec3(0.62, 0.50, 0.24);
uniform vec3 green_col : source_color = vec3(0.16, 0.22, 0.07);
uniform vec3 tint : source_color = vec3(1.0);
uniform float green_amount = 0.35;
uniform float wind = 0.22;
uniform vec2 wind_dir = vec2(0.87, 0.5);
uniform float fade_start = 22.0;
uniform float fade_end = 40.0;
uniform float transmit = 0.55;
uniform float height_scale = 1.0;
uniform float snow = 0.0;
uniform vec3 hero_pos = vec3(0.0, 0.0, 1000.0);
uniform vec2 play_half = vec2(100000.0, 100000.0);   // half size of the walkable rectangle (world sets it)
uniform float cap_in = 99.0;       // highest plant (m) inside the rectangle and cap_margin m beyond it
uniform float cap_out = 99.0;      // highest plant further out (blends in over 4 m)
uniform float cap_margin = 6.0;
uniform float near_min = 1.0;      // height factor right at the camera or the hero (1 = off); rises to 1 at 6 m, so tall plants never fill the view

varying float v_h;
varying float v_r;
varying float v_patch;
varying float v_head;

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
	v_r = COLOR.g;
	v_head = COLOR.b;
	v_patch = vnoise(ip.xz * 0.045);
	float rnd = hash12(ip.xz * 7.13);
	float dist = distance(ip, CAMERA_POSITION_WORLD);
	float fade = 1.0 - smoothstep(fade_start, fade_end, dist);
	VERTEX.y *= height_scale * mix(0.75, 1.25, rnd) * mix(1.0, 0.35, v_patch * 0.4);
	float near_f = min(smoothstep(1.0, 6.0, dist), smoothstep(0.5, 6.0, length(ip.xz - hero_pos.xz)));
	VERTEX.y *= mix(near_min, 1.0, near_f);
	float sy = max(length(MODEL_MATRIX[1].xyz), 0.001);
	VERTEX.y = cap_height(VERTEX.y * sy, ip) / sy;
	VERTEX *= fade;

	// wind: direction and strength from the world wind (3 m/s is the old fixed strength), slow gust bands plus fast flutter
	vec2 wxz = wind_field.xz;
	float ws = length(wxz);
	vec2 wdir = ws > 0.01 ? wxz / ws : wind_dir;
	float wk = clamp(ws / 3.0, 0.2, 1.8);
	float gust = sin(dot(ip.xz, wdir) * 0.11 - wind_field.w * 0.85) * 0.5 + 0.5;
	gust = gust * gust;
	float flutter = sin(TIME * 2.3 + ip.x * 0.9 + ip.z * 0.6 + rnd * 6.0) * 0.5 + 0.5;
	float sway = wind * wk * (0.35 + gust * 0.9) * (0.7 + flutter * 0.5) * h * h * fade;
	vec3 dw = vec3(wdir.x, 0.0, wdir.y) * sway + vec3(-wdir.y, 0.0, wdir.x) * sin(TIME * 1.3 + ip.z) * sway * 0.25;

	// hero pushes grass aside and flattens it
	vec3 away = ip - hero_pos;
	float r = length(away.xz);
	float push = smoothstep(1.7, 0.1, r) * h;
	dw += normalize(vec3(away.x, 0.0, away.z) + vec3(0.001, 0.0, 0.0)) * push * 0.55;
	dw.y -= push * 0.35 * VERTEX.y;
	mat3 inv = inverse(mat3(MODEL_MATRIX));
	VERTEX += inv * dw;
}

void fragment() {
	float h = v_h;
	vec3 base = mix(root_col, mid_col, smoothstep(0.0, 0.45, h));
	base = mix(base, tip_col, smoothstep(0.35, 1.0, h));
	base = mix(base, green_col * (0.6 + 0.8 * h), smoothstep(0.45, 0.75, v_patch) * green_amount);
	base *= mix(0.72, 1.28, v_r);
	base *= tint;
	base = mix(base, vec3(0.16, 0.07, 0.03), v_head);
	base = mix(base, vec3(0.86, 0.9, 0.97) * (0.8 + 0.2 * v_r), snow * smoothstep(0.3, 0.85, h) * (1.0 - v_head) * 0.85);
	ALBEDO = base;
	ROUGHNESS = 0.78;
	SPECULAR = 0.25;
	AO = mix(0.25, 1.0, smoothstep(0.0, 0.5, h));
	AO_LIGHT_AFFECT = 0.8;
	BACKLIGHT = base * transmit;
	vec3 n = FRONT_FACING ? NORMAL : -NORMAL;
	vec3 up_v = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	NORMAL = normalize(mix(n, up_v, 0.6));
}
