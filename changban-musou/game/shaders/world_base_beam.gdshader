shader_type spatial;
// Faint light column over a contested base (WorldBanners): an open cylinder, additive, bright at the foot, fading upwards,
// soft at the silhouette, with slow rising stripes. Mesh: a CylinderMesh centred on its origin, height `height`.
render_mode unshaded, blend_add, cull_disabled, depth_draw_never, shadows_disabled, fog_disabled;

uniform vec3 col : source_color = vec3(1.0, 0.45, 0.2);
uniform float energy = 0.9;
uniform float height = 14.0;
uniform float fade = 1.0;

varying float v_h;
varying float v_ang;

void vertex() {
	v_h = clamp(VERTEX.y / max(height, 0.01) + 0.5, 0.0, 1.0);
	v_ang = atan(VERTEX.z, VERTEX.x);
}

void fragment() {
	float side = pow(clamp(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.0, 1.0), 1.7);
	float up = pow(1.0 - v_h, 1.6);
	float stripes = 0.75 + 0.25 * sin(v_h * 16.0 - TIME * 1.4 + v_ang * 3.0);
	float a = side * up * stripes * fade;
	ALBEDO = col * energy * a;
	ALPHA = clamp(a, 0.0, 1.0);
}
