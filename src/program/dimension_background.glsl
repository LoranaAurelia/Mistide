#include "/lib/base.glsl"
#ifdef END_SKY
#include "/lib/sky.glsl"
#endif
in vec2 screenUV;
uniform sampler2D colortex0;
uniform sampler2D depthtex0;
/* RENDERTARGETS: 0 */
layout(location=0) out vec4 scene;
void main(){
    // The End sky mesh can leave gaps. The Nether has no sky mesh.
    // Fill the untouched depth before translucent geometry and effects.
    ivec2 pixel=ivec2(gl_FragCoord.xy);
    bool background=texelFetch(depthtex0,pixel,0).r>=.9999999;
#ifdef END_SKY
    vec3 d=unit(mat3(gbufferModelViewInverse)*rayAt(screenUV,.55));
    // Evaluate derivatives before branching, but skip the dust noise on terrain.
    float spark=starField(d);
    scene=background?vec4(endSky(d,spark),1.):texelFetch(colortex0,pixel,0);
#else
    // Match the color of fully fogged terrain at the chunk boundary.
    scene=background?vec4(fogTint(vec3(0.,0.,1.)),1.):texelFetch(colortex0,pixel,0);
#endif
}
