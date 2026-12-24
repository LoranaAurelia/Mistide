// Gbuffer shaders can sample colortex4 and up. Store scene color and
// a compact depth tag together to reject unrelated shoreline texels.
#include "/lib/base.glsl"
in vec2 screenUV;
uniform sampler2D colortex0;
uniform sampler2D depthtex0;
/* RENDERTARGETS: 7 */
layout(location=0) out vec4 result;
void main(){
    float depth=texture(depthtex0,screenUV).r;
    float z=max(0.,-rayAt(screenUV,depth).z);
    float tag=depth>=.999999?0.:.08+.84*z/(z+8.);
    result=vec4(clamp(texture(colortex0,screenUV).rgb,0.,1.),tag);
}
