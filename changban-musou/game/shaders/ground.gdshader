shader_type spatial;
// Battlefield ground (owner: world-core). Three scanned PBR layers - base, trample (paths, camps) and patch (litter, rock, grass) - chosen per theme,
// blended by a baked control map (trampled paths, puddles, wheel ruts), anti-tiled, with wet puddles. Steep slopes and cliffs get a rock layer by
// triplanar mapping. Rain wets the ground and snow whitens it through the global parameters world_wet and world_snow (WorldWeather).
// Far away (hills, ridges, mountains) it fades to the vertex colours of the terrain mesh and the theme's far colours.
// ctrl (RGBA): R trample, G puddle potential, B wheel rut profile, A grass density. zone (RGBA): R macro tint, G mid tint, B layer zone (0 base, .5 trample, 1 patch), A wet edge.
// Both maps cover the rectangle map_origin .. map_origin + map_size (the walkable rectangle plus 16 m).

global uniform float world_wet;
global uniform float world_snow;

uniform sampler2D base_a : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D base_n : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D trample_a : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D trample_n : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D patch_a : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D patch_n : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D rock_a : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D rock_n : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D ctrl : repeat_disable, filter_linear_mipmap;
uniform sampler2D zone : repeat_disable, filter_linear_mipmap;

uniform vec2 map_origin = vec2(-96.0, -96.0);
uniform vec2 map_size = vec2(192.0, 192.0);
uniform vec2 walk_half = vec2(96.0, 96.0);
uniform float tile_base = 0.32;
uniform float tile_trample = 0.45;
uniform float tile_patch = 0.38;
uniform float tile_rock = 0.22;
uniform vec3 tint_base : source_color = vec3(0.78, 0.72, 0.52);
uniform vec3 tint_trample : source_color = vec3(0.86, 0.80, 0.76);
uniform vec3 tint_patch : source_color = vec3(0.80, 0.70, 0.58);
uniform vec3 tint_rock : source_color = vec3(0.75, 0.72, 0.70);
uniform float boost_base = 0.62;
uniform float boost_trample = 1.7;
uniform float boost_patch = 1.0;
uniform float spec_base = 0.22;
uniform vec3 far_grass : source_color = vec3(0.11, 0.10, 0.05);
uniform vec3 far_rock : source_color = vec3(0.28, 0.26, 0.26);
uniform float normal_strength = 1.15;
uniform float puddle_level = 0.5;
uniform float rut_depth = 7.0;
uniform float time_scale = 1.0;
uniform float wet_base = 0.0;
uniform float snow_base = 0.0;
uniform vec3 snow_color : source_color = vec3(0.92, 0.95, 1.0);
uniform float cliff_rock = 1.0;
uniform int debug = 0;

varying vec3 wp;
varying vec3 vcol;
varying vec3 wn;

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

// Two taps with random offsets, blended by a slow noise, to hide texture repetition.
vec4 nt(sampler2D s, vec2 uv, vec2 dx, vec2 dy, float k) {
	float idx = k * 8.0;
	float i = floor(idx);
	float f = fract(idx);
	vec2 oa = sin(vec2(3.0, 7.0) * i);
	vec2 ob = sin(vec2(3.0, 7.0) * (i + 1.0));
	vec4 a = textureGrad(s, uv + oa, dx, dy);
	vec4 b = textureGrad(s, uv + ob, dx, dy);
	return mix(a, b, smoothstep(0.2, 0.8, f - 0.1 * (a.r + a.g + a.b - b.r - b.g - b.b)));
}

void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vcol = COLOR.rgb;
	wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 n = NORMAL;
	vec3 t = normalize(vec3(1.0, 0.0, 0.0) - n * n.x);
	TANGENT = t;
	BINORMAL = cross(n, t);
}

void fragment() {
	vec2 xz = wp.xz;
	vec2 muv = (xz - map_origin) / map_size;
	vec4 c = texture(ctrl, muv);
	vec4 z = texture(zone, muv);
	vec2 dxz = dFdx(xz);
	vec2 dyz = dFdy(xz);
	vec3 dpx = dFdx(wp);
	vec3 dpy = dFdy(wp);
	float k = vnoise(xz * 0.21);
	// distance outside the walkable rectangle (negative inside)
	vec2 q = abs(xz) - walk_half;
	float rect_d = length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0);

	float trample = c.r;
	float pot = c.g;
	float rut = c.b;

	vec4 ab = nt(base_a, xz * tile_base, dxz * tile_base, dyz * tile_base, k);
	vec4 nb = nt(base_n, xz * tile_base, dxz * tile_base, dyz * tile_base, k);
	vec4 at = nt(trample_a, xz * tile_trample, dxz * tile_trample, dyz * tile_trample, k);
	vec4 nr = nt(trample_n, xz * tile_trample, dxz * tile_trample, dyz * tile_trample, k);
	vec4 ap = nt(patch_a, xz * tile_patch, dxz * tile_patch, dyz * tile_patch, k);
	vec4 np = nt(patch_n, xz * tile_patch, dxz * tile_patch, dyz * tile_patch, k);

	// layer weights: authored zone + trampling, sharpened by the height maps
	float patchz = smoothstep(0.55, 0.9, z.b) * (1.0 - smoothstep(0.1, 0.5, trample));
	float trz = smoothstep(0.3, 0.75, trample * 0.85 + (z.g - 0.5) * 0.9 + (k - 0.5) * 0.35) + smoothstep(0.35, 0.7, pot) * 0.6;
	trz = clamp(trz, 0.0, 1.0);
	vec3 w = vec3(1.0 - trz - patchz * (1.0 - trz), trz, patchz * (1.0 - trz));
	w = max(w, vec3(0.0));
	vec3 hb = w + vec3(ab.a, at.a, ap.a) * 0.45 * (vec3(1.0) - step(vec3(0.999), w));
	float mx = max(hb.x, max(hb.y, hb.z)) - 0.22;
	vec3 b = max(hb - mx, vec3(0.0));
	b /= (b.x + b.y + b.z + 1e-4);

	vec3 alb = ab.rgb * tint_base * boost_base * b.x + at.rgb * tint_trample * boost_trample * b.y + ap.rgb * tint_patch * boost_patch * b.z;
	vec2 nxy = (nb.xy * b.x + nr.xy * b.y + np.xy * b.z) * 2.0 - 1.0;
	float rough = nb.b * b.x + nr.b * b.y + np.b * b.z;
	float ao = nb.a * b.x + nr.a * b.y + np.a * b.z;
	float hmix = ab.a * b.x + at.a * b.y + ap.a * b.z;

	// macro variation
	alb *= mix(0.62, 1.35, z.r) * mix(0.85, 1.15, z.g);

	// wheel ruts bend the normal (gradient of the baked rut profile) and darken the trampled ground
	float e = 1.0 / 4096.0;
	float rx = texture(ctrl, muv + vec2(e, 0)).b - texture(ctrl, muv - vec2(e, 0)).b;
	float rz = texture(ctrl, muv + vec2(0, e)).b - texture(ctrl, muv - vec2(0, e)).b;
	vec2 rn = vec2(rx, -rz) * rut_depth;
	alb *= 1.0 - rut * 0.35;

	// wetness: baked puddles, wet edge of the water, theme wetness and rain
	float wetk = clamp(wet_base + world_wet, 0.0, 1.0);
	float plevel = puddle_level - 0.22 * wetk;
	float water = smoothstep(plevel - 0.05, plevel + 0.05, pot - (hmix - 0.5) * 0.45);
	float wet = max(smoothstep(plevel - 0.28, plevel - 0.02, pot - (hmix - 0.5) * 0.3), max(z.a * 0.6, wetk * 0.55));
	alb = mix(alb, alb * vec3(0.55, 0.52, 0.5), wet * 0.7);
	rough = mix(rough, rough * 0.55, wet);
	vec3 water_col = vec3(0.030, 0.028, 0.024) * mix(1.0, 0.5, smoothstep(0.55, 0.85, pot));
	alb = mix(alb, water_col, water);
	// roughness no lower than 0.18: a mirror-sharp puddle turns a low sun into a burned-out white spot
	rough = mix(rough, 0.18, water);
	ao = mix(ao, 1.0, water);

	// ripples on the water
	vec2 rp = xz * 1.7 + vec2(TIME * 0.06, TIME * 0.045) * time_scale;
	vec2 rip = vec2(vnoise(rp * 3.1) - 0.5, vnoise(rp * 3.1 + 17.3) - 0.5) * 0.06
		+ vec2(vnoise(rp * 9.0 - TIME * 0.2) - 0.5, vnoise(rp * 9.0 + 5.0 + TIME * 0.15) - 0.5) * 0.025;
	float nz = sqrt(max(1.0 - dot(nxy, nxy), 0.05));
	nxy = mix(nxy * normal_strength, rip, water) + rn * (1.0 - water * 0.85);
	nz = mix(nz, 1.0, water);

	// steep slopes and cliffs: triplanar rock
	float slope = 1.0 - clamp(wn.y, 0.0, 1.0);
	float rockw = clamp(smoothstep(0.16, 0.42, slope) * cliff_rock, 0.0, 1.0);
	if (rockw > 0.01) {
		vec3 bw = pow(abs(wn), vec3(4.0));
		bw /= (bw.x + bw.y + bw.z + 1e-4);
		vec2 uvx = wp.zy * tile_rock;
		vec2 uvy = wp.xz * tile_rock;
		vec2 uvz = wp.xy * tile_rock;
		vec2 gxx = dpx.zy * tile_rock;
		vec2 gxy = dpy.zy * tile_rock;
		vec2 gyx = dpx.xz * tile_rock;
		vec2 gyy = dpy.xz * tile_rock;
		vec2 gzx = dpx.xy * tile_rock;
		vec2 gzy = dpy.xy * tile_rock;
		vec4 rax = textureGrad(rock_a, uvx, gxx, gxy);
		vec4 ray = textureGrad(rock_a, uvy, gyx, gyy);
		vec4 raz = textureGrad(rock_a, uvz, gzx, gzy);
		vec4 rnx = textureGrad(rock_n, uvx, gxx, gxy);
		vec4 rny = textureGrad(rock_n, uvy, gyx, gyy);
		vec4 rnz = textureGrad(rock_n, uvz, gzx, gzy);
		vec3 ralb = (rax.rgb * bw.x + ray.rgb * bw.y + raz.rgb * bw.z) * tint_rock * 1.1;
		vec4 rnn = rnx * bw.x + rny * bw.y + rnz * bw.z;
		alb = mix(alb, ralb, rockw);
		rough = mix(rough, rnn.b, rockw);
		ao = mix(ao, rnn.a, rockw);
		nxy = mix(nxy, (rnn.xy * 2.0 - 1.0) * 0.8, rockw);
		nz = mix(nz, sqrt(max(1.0 - dot(nxy, nxy), 0.05)), rockw);
	}

	// far field: hills and mountains - patchwork of grass, scrub and soil in the theme's far colours
	float far = smoothstep(-26.0, 52.0, rect_d);
	float fn1 = vnoise(xz * 0.011) * 0.55 + vnoise(xz * 0.046) * 0.3 + vnoise(xz * 0.19) * 0.15;
	float fn2 = vnoise(xz * 0.021 + 40.0);
	vec3 farc = mix(far_grass, far_grass * vec3(2.3, 2.0, 1.4), smoothstep(0.38, 0.62, fn1));
	farc = mix(farc, vec3(0.012, 0.016, 0.008), smoothstep(0.62, 0.78, fn2) * 0.85);
	farc = mix(farc, far_rock * mix(0.7, 1.4, vcol.g), vcol.r);
	alb = mix(alb, farc, far * 0.92);
	rough = mix(rough, 0.95, far);
	nxy *= 1.0 - far * 0.85 * (1.0 - rockw);

	// snow cover: not on steep rock, less on trampled ground, more on high ground
	float sn = clamp(snow_base + world_snow, 0.0, 1.0);
	if (sn > 0.0) {
		float cover = sn * (1.0 - 0.75 * trample) * (1.0 - smoothstep(0.35, 0.7, slope)) * (1.0 - water * 0.8);
		cover = clamp(cover * (0.75 + 0.5 * k), 0.0, 1.0);
		cover = smoothstep(0.15, 0.6, cover);
		alb = mix(alb, snow_color, cover);
		rough = mix(rough, 0.82, cover);
		nxy *= 1.0 - cover * 0.5;
	}

	if (debug == 1) alb = vec3(c.r);
	if (debug == 2) alb = vec3(c.g);
	if (debug == 3) alb = vec3(c.b);
	if (debug == 4) alb = vec3(water);
	if (debug == 5) alb = vec3(rough);
	if (debug == 6) alb = vec3(b);
	if (debug == 7) alb = vec3(z.b);
	ALBEDO = alb;
	ROUGHNESS = clamp(rough, 0.12, 1.0);
	SPECULAR = mix(spec_base, 0.4, clamp(wet, 0.0, 1.0)) * mix(1.0, 0.75, water);
	AO = ao;
	AO_LIGHT_AFFECT = 0.6;
	vec3 nt3 = normalize(vec3(nxy, nz));
	NORMAL_MAP = nt3 * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 1.0;
}
