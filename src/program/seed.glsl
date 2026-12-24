// Four bilinear taps per 4x4 tile. The emitter atlas represents opaque
// geometry, while the spill pass measures the nearest (possibly wet) depth.
#include "/lib/base.glsl"
in vec2 screenUV;
uniform sampler2D colortex1;
uniform sampler2D depthtex0;
uniform sampler2D depthtex1;
#ifdef GLASS_LIGHT
uniform sampler2D colortex6;
#endif
/* RENDERTARGETS: 4 */
layout(location=0) out vec4 result;
void main(){
    vec2 d=1./vec2(textureSize(colortex1,0));
    float windowEnergy=0.;
    vec3 c=texture(colortex1,screenUV+d).rgb+texture(colortex1,screenUV-d).rgb+
        texture(colortex1,screenUV+vec2(d.x,-d.y)).rgb+texture(colortex1,screenUV+vec2(-d.x,d.y)).rgb;
    // Keep transmitted light in the scene itself. Do not project distant
    // light onto a water sheet or a pane as if the source were on its face.
    if(max(c.r,max(c.g,c.b))>.001){
        float front=textureLod(depthtex0,screenUV,0.).r;
        float back=textureLod(depthtex1,screenUV,0.).r;
        float gap=rayAt(screenUV,front).z-rayAt(screenUV,back).z;
        float pass=1.-.94*smoothstep(.24,2.2,gap);
#ifdef GLASS_LIGHT
        vec4 pane=textureLod(colortex6,screenUV,0.);
        if(pane.a>.98){
            // Only visible emitters can drive this. A distant source should
            // not light the window frame as if it touched the pane.
            float power=max(c.r,max(c.g,c.b));
            c=mix(c,vec3(power),.42)*mix(vec3(1.),pane.rgb,.92);
            pass=1.-.94*smoothstep(1.2,4.2,gap);
            windowEnergy=.25*power*pass;
        }
#endif
        c*=pass;
    }
    result=vec4(c*.25,windowEnergy);
}
