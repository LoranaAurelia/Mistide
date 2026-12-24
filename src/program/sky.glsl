#include "/lib/base.glsl"
#ifdef VERTEX
out vec4 vTint;
out vec2 vUv;
void main(){
    vTint=gl_Color;
    vUv=(gl_TextureMatrix[0]*gl_MultiTexCoord0).xy;
    gl_Position=gl_ProjectionMatrix*(gl_ModelViewMatrix*gl_Vertex);
}
#else
#include "/lib/sky.glsl"
in vec4 vTint;
in vec2 vUv;
uniform sampler2D gtexture;
/* RENDERTARGETS: 0 */
layout(location=0) out vec4 scene;
void main(){
    vec3 d=unit(mat3(gbufferModelViewInverse)*rayAt(gl_FragCoord.xy/vec2(viewWidth,viewHeight),.55));
#if defined(END_SKY)
    scene=vec4(endSky(d),1.);
#elif defined(SKY_TEXTURE)
    scene=texture(gtexture,vUv)*vTint;
#elif defined(OTHER_WORLD)
    scene=vTint;
#elif defined(NETHER)
    scene=vec4(fogTint(d),1.);
#else
    scene=vec4(cloudSky(d),1.);
#endif
}
#endif
