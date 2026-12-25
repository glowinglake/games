shader_type spatial;
render_mode cull_disabled;
// Cloth fixed along its top edge (cape) or side edge (banner).
uniform vec3 color : source_color = vec3(0.5);
uniform vec3 trim : source_color = vec3(0.7);
uniform float amp = 0.12;
uniform float speed = 3.0;
uniform bool side_fixed = false;
uniform float lift = 0.0;
void vertex() {
	float k = side_fixed ? UV.x : UV.y;
	float w = side_fixed ? UV.y : UV.x;
	float o = NODE_POSITION_WORLD.x * 1.7 + NODE_POSITION_WORLD.z;
	if (side_fixed) o += float(INSTANCE_ID);
	VERTEX.z += (sin(TIME * speed - k * 5.0 + w * 1.5 + o) + 0.4 * sin(TIME * speed * 2.3 - k * 9.0)) * amp * k;
	VERTEX.z -= lift * k * k;
	VERTEX.y += lift * k * k * 0.35;
}
void fragment() {
	float edge = step(0.93, max(abs(UV.x * 2.0 - 1.0), abs(UV.y * 2.0 - 1.0)));
	ALBEDO = mix(color, trim, edge);
	ROUGHNESS = 0.9;
	BACKLIGHT = color * 0.6;
	if (!FRONT_FACING) NORMAL = -NORMAL;
}
