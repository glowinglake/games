shader_type canvas_item;
uniform sampler2D dissolve_texture : source_color;
uniform float dissolve_value : hint_range(0, 1);
uniform float burn_size : hint_range(0, 2);
uniform vec4 burn_color : source_color;
void fragment() {
	vec4 main_texture = texture(TEXTURE, UV);
	vec4 noise_texture = texture(dissolve_texture, UV);
	main_texture.a *= floor(dissolve_value + min(1, noise_texture.x));
	float burn_size_step = burn_size * step(0.001, dissolve_value) * step(dissolve_value, 0.999);
	float threshold = smoothstep(noise_texture.x - burn_size_step, noise_texture.x, dissolve_value);
	vec4 border = burn_color * floor(dissolve_value + min(1, noise_texture.x));
	border *= 1.0 - threshold;
	COLOR = mix(main_texture, border, threshold);
}
