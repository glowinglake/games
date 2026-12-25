shader_type spatial;
#include "res://nope_does_not_exist.gdshaderinc" // EXPECT: error preprocessor
void fragment() {
	ALBEDO = vec3(1.0);
}
