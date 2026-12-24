#include "/lib/base.glsl"
uniform sampler2D colortex4;
in vec2 screenUV;
const bool colortex4MipmapEnabled = true;
/* RENDERTARGETS: 2 */
layout(location=0) out vec4 result;

// Downsampled emitter mask, independent of exposure and terrain brightness.
// Smooth on two scales. No threshold on the scene and no temporal sampling.
vec3 haloLayer(float lod){
    vec2 d=.93*exp2(lod)/vec2(textureSize(colortex4,0));
    vec3 sum=4.*textureLod(colortex4,screenUV,lod).rgb;
    sum+=2.*(textureLod(colortex4,screenUV+d.xy*vec2(1,0),lod).rgb
            +textureLod(colortex4,screenUV-d.xy*vec2(1,0),lod).rgb
            +textureLod(colortex4,screenUV+d.xy*vec2(0,1),lod).rgb
            +textureLod(colortex4,screenUV-d.xy*vec2(0,1),lod).rgb);
    sum+=textureLod(colortex4,screenUV+d,lod).rgb+textureLod(colortex4,screenUV-d,lod).rgb
        +textureLod(colortex4,screenUV+vec2(d.x,-d.y),lod).rgb
        +textureLod(colortex4,screenUV+vec2(-d.x,d.y),lod).rgb;
    return sum*(1./16.);
}
void main(){
    float lod=clamp(log2(viewHeight/360.)+.55,0.,4.);
    vec3 soft=haloLayer(lod)*.61+haloLayer(lod+1.42)*.39;
    // Compress bright clusters and leave the faint tail visible.
    result=vec4(soft/(max(soft.r,max(soft.g,soft.b))+.095),1.);
}
