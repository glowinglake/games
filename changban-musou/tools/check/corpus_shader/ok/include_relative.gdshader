shader_type spatial;
#include "inc/helper.gdshaderinc"
#include "res://ok/inc/helper.gdshaderinc"
#include "inc/helper2.gdshaderinc"
void fragment() {
	ALBEDO = vec3(luma(vec3(1.0)) * HELPER_K * double_luma(vec3(0.5)));
}
