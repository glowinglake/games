shader_type spatial;
render_mode cull_disabled, diffuse_burley, specular_schlick_ggx;
// No discard here, so the GPU can reject hidden pixels early.
#include "crowd.gdshaderinc"
