shader_type spatial;
void fragment() {
	uint x = 0xF0F0u;
	uint y = (x >> 4u) & 0xFFu;
	y ^= x;
	y = ~y;
	int a = 5;
	a <<= 2;
	a |= 1;
	a &= 0xFF;
	uvec2 uv2 = uvec2(1u, 2u) % uvec2(2u);
	ALBEDO = vec3(float(y & 1u), float(a), float(uv2.x));
}
