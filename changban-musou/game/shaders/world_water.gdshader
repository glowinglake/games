shader_type spatial;
// Water for WorldWater (rivers, lakes, marsh, sea). No planar reflection: the sky is reflected through a very low roughness and a
// Fresnel term, sun and fire lights give glints through the same specular. Two scrolling normal maps (two-phase flow, so the
// texture never smears), depth-based colour and transparency from the depth texture, foam on every contact line (shores, hulls,
// piles) and on sea crests. Render order: render_priority is set to -8 by WorldWater so that flames and smoke draw after it.
// Mesh data (vertex colour): r,g = flow direction (0.5 = 0), a = flow strength 0..1, b = edge alpha (the soft bank of a river).
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_lambert, specular_schlick_ggx;

uniform sampler2D nmap : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_nearest;
uniform vec3 deep_col : source_color = vec3(0.02, 0.07, 0.10);
uniform vec3 shallow_col : source_color = vec3(0.10, 0.25, 0.26);
uniform vec3 foam_col : source_color = vec3(0.82, 0.88, 0.9);
uniform float absorb = 2.0;           // metres of water until the colour is 63 percent deep colour
uniform float clarity = 0.8;          // metres of water until the bottom is nearly hidden
uniform float foam_width = 0.45;      // width of the foam band at a contact line, metres
uniform float foam_amount = 1.0;
uniform float chop = 0.0;             // crest foam of waves (sea)
uniform float normal_strength = 1.0;
uniform float tile_a = 0.19;          // normal map repeats per metre, large layer
uniform float tile_b = 0.53;          // small layer
uniform float flow_speed = 1.0;       // metres per second of a full strength current
uniform vec2 drift = vec2(0.12, 0.05);   // slow motion of every water, also without current
uniform float wave_amp = 0.0;         // vertex waves (sea, big rivers)
uniform float wave_len = 9.0;
uniform float roughness = 0.05;
uniform float wet = 0.0;              // 0..1 rain ripples; WorldWater copies the global `world_wet` of WorldWeather here

// Fake reflection of the nearest fires (WorldWater sets them every 0.25 s): xyz = flame position, w = strength (0 = unused). The reflected view
// ray is tested against a soft ball around each flame, so a fire at night draws a broken orange streak on the water that the wavy
// normals glitter, whatever the roughness. fire_col is the colour (HDR).
uniform vec4 fire_pos[4];
uniform vec3 fire_col : source_color = vec3(1.0, 0.5, 0.16);
uniform float fire_gain = 1.0;

varying vec2 v_flow;
varying float v_edge;
varying vec2 v_slope;
varying float v_h;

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

// Slope (x, z) of one normal map layer that is carried along `vel` (metres per second). Two phases that are half a cycle apart
// are blended with a triangle weight, so each phase jumps back exactly when its weight is zero.
vec2 flow_slope(vec2 wxz, vec2 vel, float tile, float t, vec2 off) {
	float cyc = 3.2;
	float p0 = fract(t / cyc);
	float p1 = fract(t / cyc + 0.5);
	float w0 = 1.0 - abs(2.0 * p0 - 1.0);
	vec2 n0 = texture(nmap, (wxz - vel * p0 * cyc) * tile + off).rg * 2.0 - 1.0;
	vec2 n1 = texture(nmap, (wxz - vel * p1 * cyc) * tile + off + vec2(0.37, 0.61)).rg * 2.0 - 1.0;
	return mix(n1, n0, w0);
}

// One layer of rain rings: a grid of cells, each with a ring that grows and fades. Returns a slope that points away from the centre.
vec2 rain_ring(vec2 p, float t, float cells) {
	vec2 g = p * cells;
	vec2 id = floor(g);
	vec2 f = fract(g) - 0.5;
	float r = hash12(id);
	float ph = fract(t * (0.7 + 0.5 * r) + r * 7.0);
	float d = length(f);
	float rad = ph * 0.42;
	float ring = exp(-pow((d - rad) * 20.0, 2.0)) * (1.0 - ph);
	return f / max(d, 0.001) * ring;
}

void vertex() {
	v_edge = COLOR.b;
	v_flow = (COLOR.rg * 2.0 - 1.0) * COLOR.a * flow_speed;
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float h = 0.0;
	vec2 sl = vec2(0.0);
	if (wave_amp > 0.0001) {
		float k1 = 6.2831853 / max(wave_len, 0.5);
		vec2 d1 = normalize(vec2(1.0, 0.35));
		vec2 d2 = normalize(vec2(-0.4, 1.0));
		vec2 d3 = normalize(vec2(0.8, -0.9));
		float p1 = dot(wp.xz, d1) * k1 - TIME * 1.1;
		float p2 = dot(wp.xz, d2) * k1 * 1.7 - TIME * 1.5;
		float p3 = dot(wp.xz, d3) * k1 * 2.9 - TIME * 2.1;
		h = sin(p1) * 0.6 + sin(p2) * 0.3 + sin(p3) * 0.1;
		sl = (d1 * cos(p1) * k1 * 0.6 + d2 * cos(p2) * k1 * 1.7 * 0.3 + d3 * cos(p3) * k1 * 2.9 * 0.1) * wave_amp;
		VERTEX.y += h * wave_amp;
	}
	v_slope = sl;
	v_h = h;
}

void fragment() {
	vec3 wpos = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 vdir = normalize(wpos - CAMERA_POSITION_WORLD);

	// surface normal from two flowing layers, vertex waves and rain rings
	vec2 va = v_flow + drift;
	vec2 vb = v_flow * 1.25 - vec2(drift.y, drift.x) * 0.8;
	vec2 s = flow_slope(wpos.xz, va, tile_a, TIME, vec2(0.0)) + flow_slope(wpos.xz, vb, tile_b, TIME + 1.3, vec2(0.5)) * 0.55;
	s *= normal_strength;
	s += v_slope;
	if (wet > 0.01) {
		s += (rain_ring(wpos.xz, TIME, 1.1) + rain_ring(wpos.xz + 7.3, TIME * 1.1, 1.7) * 0.7) * 0.8 * clamp(wet, 0.0, 1.0);
	}
	vec3 wn = normalize(vec3(s.x, 1.0, s.y));
	NORMAL = normalize((VIEW_MATRIX * vec4(wn, 0.0)).xyz);

	// water column below this pixel
	float dz = textureLod(depth_tex, SCREEN_UV, 0.0).r;
	vec4 sv = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, dz, 1.0);
	float scene_z = clamp(-sv.z / sv.w, 0.0, 3000.0);
	float thick = max(scene_z + VERTEX.z, 0.0);
	float dv = thick * clamp(abs(vdir.y), 0.12, 1.0);

	// foam on contact lines and on crests
	float fn = vnoise(wpos.xz * 1.9 + vec2(TIME * 0.06, -TIME * 0.04)) * 0.6 + vnoise(wpos.xz * 4.7 - vec2(TIME * 0.1, 0.0)) * 0.4;
	float contact = 1.0 - smoothstep(0.0, foam_width * (0.55 + 0.9 * fn), dv);
	float foam = contact * smoothstep(0.2, 0.55, fn + 0.25) * foam_amount;
	foam += chop * smoothstep(0.62, 0.95, v_h * 0.5 + 0.5) * smoothstep(0.35, 0.7, fn);
	foam = clamp(foam, 0.0, 1.0);

	// colour and transparency
	vec3 col = mix(shallow_col, deep_col, 1.0 - exp(-dv / absorb));
	col = mix(col, foam_col, foam);
	float a = mix(0.12, 0.95, 1.0 - exp(-dv / clarity)) * smoothstep(0.0, 0.06, dv);
	float ndv = clamp(dot(NORMAL, normalize(VIEW)), 0.0, 1.0);
	float fres = pow(1.0 - ndv, 4.0);
	a = max(a, fres * 0.9);
	a = clamp(a + foam * 0.85, 0.0, 1.0) * v_edge;

	// fire glints
	vec3 glint = vec3(0.0);
	float gl = 0.0;
	vec3 refl = reflect(vdir, wn);
	for (int i = 0; i < 4; i++) {
		float k = fire_pos[i].w;
		if (k > 0.001) {
			vec3 to = fire_pos[i].xyz - wpos;
			float t = dot(to, refl);
			if (t > 0.0) {
				float d2 = max(dot(to, to) - t * t, 0.0);
				float rad = 0.9;
				float g = exp(-d2 / (rad * rad)) * k;
				gl += g;
			}
		}
	}
	gl = gl * fire_gain * (0.25 + 0.75 * fres) * (1.0 - foam);
	glint = fire_col * gl;
	a = clamp(max(a, clamp(gl * 0.6, 0.0, 0.95) * v_edge), 0.0, 1.0);

	ALBEDO = col;
	EMISSION = glint;
	ROUGHNESS = mix(roughness, 0.85, foam);
	SPECULAR = mix(0.55, 0.2, foam);
	METALLIC = 0.0;
	ALPHA = a;
}
