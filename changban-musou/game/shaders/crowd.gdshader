shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
// Near soldiers dissolve when they block the camera.
#define NEAR
#include "crowd.gdshaderinc"
