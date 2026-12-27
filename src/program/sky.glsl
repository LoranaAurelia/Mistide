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
#ifdef MC_RENDER_STAGE_STARS
uniform int renderStage;
#endif
/* RENDERTARGETS: 0 */
layout(location=0) out vec4 scene;
void main(){
#if defined(OVERWORLD) && defined(MC_RENDER_STAGE_STARS)
    // The procedural dome already includes stars. Some renderers still
    // submit vanilla star quads with additive blending below the horizon.
    if(renderStage==MC_RENDER_STAGE_STARS) discard;
#endif
    vec3 d=unit(mat3(gbufferModelViewInverse)*rayAt(gl_FragCoord.xy/vec2(viewWidth,viewHeight),.55));
#if defined(END_SKY)
    // The complete End dome is drawn from depth in deferred3.
    scene=vec4(fogTint(d),1.);
#elif defined(SKY_TEXTURE)
    scene=texture(gtexture,vUv)*vTint;
#elif defined(OTHER_WORLD)
    scene=vTint;
#elif defined(NETHER)
    scene=vec4(fogTint(d),1.);
#else
    scene=vec4(cloudSky(d),1.);
#endif
#ifdef OVERWORLD
    // Looking out from below the surface, only the upward cone can show
    // open sky. Fade towards the same scattering color as distant terrain.
    if(isEyeInWater==1){
        float clear=smoothstep(.28,.79,d.y);
        vec3 water=underwaterTint()*(.94+.24*sat(d.y));
        scene.rgb=mix(water,scene.rgb,clear*.81);
    }
#endif
}
#endif
