// Shared by world_tree (leaf cards), world_tree_bark (trunks, canes) and world_tree_rock.
// global wind: xyz = wind in m/s, w = time in seconds (World.update_wind keeps it current)
global uniform vec4 wind_field;

float tree_hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

// World space offset in metres for a point of a tree.
// root: tree origin in world space, h: height of the point above the root (m), wl: leaf weight 0..1 (flutter), ph: phase 0..1 of this tree,
// amp: stiffness factor (1 = tree, 3+ = bamboo).
vec3 tree_wind(vec3 root, float h, float wl, float ph, float amp) {
	vec2 w = wind_field.xz;
	float ws = length(w);
	vec2 dir = ws > 0.01 ? w / ws : vec2(0.87, 0.5);
	float k = clamp(ws / 3.0, 0.15, 2.0);
	float t = wind_field.w;
	float gust = 0.55 + 0.45 * sin(dot(root.xz, dir) * 0.07 - t * 0.9) + 0.2 * sin(t * 1.7 + ph * 6.283);
	float lean = k * gust * h * h * 0.0011 * amp;
	float fl = (sin(TIME * 3.1 + ph * 40.0 + h * 1.3) + 0.5 * sin(TIME * 5.3 + ph * 70.0)) * 0.03 * k * wl * amp;
	vec3 d = vec3(dir.x, 0.0, dir.y) * (lean + fl) + vec3(-dir.y, 0.0, dir.x) * fl * 0.6;
	d.y += fl * 0.4;
	return d;
}
