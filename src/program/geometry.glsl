#include "/lib/base.glsl"
#ifdef VERTEX
#include "/lib/wind.glsl"
out vec2 vUv;
out vec2 vLight;
out vec4 vColor;
out vec3 vView;
out vec3 vNormal;
out vec4 vTangent;
flat out int vId;
#if defined(BLOCKS) || defined(COLORWHEEL)
in vec2 mc_Entity;
in vec2 mc_midTexCoord;
#endif
#ifdef SURFACE
in vec4 at_tangent;
#endif
void main(){
    vUv=(gl_TextureMatrix[0]*gl_MultiTexCoord0).xy;
    vLight=clamp(((gl_TextureMatrix[1]*gl_MultiTexCoord1).xy*16.-.5)/15.,0.,1.);
    vColor=gl_Color;
    vec4 eyePosition=gl_ModelViewMatrix*gl_Vertex;
    vView=eyePosition.xyz;
    vNormal=gl_NormalMatrix*gl_Normal;
    vTangent=vec4(0.);
#ifdef SURFACE
    vTangent=vec4(gl_NormalMatrix*at_tangent.xyz,at_tangent.w);
#endif
    vId=0;
#if defined(BLOCKS) || defined(COLORWHEEL)
    vId=int(mc_Entity.x+.5);
#ifdef FLUID
    if(mc_Entity.y>.5 && vId==1034) vId=1001;
#ifdef WATER_TEST
    if(mc_Entity.y>.5 && vId!=1001){
        bool fallback=(vId<=0||vId==65535) && vColor.b>vColor.r*1.25 && vColor.g>vColor.r*1.08;
        vId=fallback?-2:-3;
    }
#endif
    // A waterlogged host can have no mapped block ID. Require both a
    // fluid vertex and a water-like biome tint, never just a blue texture.
    if(mc_Entity.y>.5 && (vId==0||vId==65535) &&
       vColor.b>vColor.r*1.25 && vColor.g>vColor.r*1.08) vId=1001;
#endif
#endif
    gl_Position=gl_ProjectionMatrix*eyePosition;
#if defined(BLOCKS) && defined(WIND) && !defined(FLUID)
    if(vId>=1004&&vId<=1009){
        vec3 w=mat3(gbufferModelViewInverse)*vView;
        w.xz+=breeze(vId,w,vUv,mc_midTexCoord);
        vView=mat3(gbufferModelView)*w;
        gl_Position=gl_ProjectionMatrix*vec4(vView,1.);
    }
#endif
}
#else
#include "/lib/light.glsl"
in vec2 vUv;
in vec2 vLight;
in vec4 vColor;
in vec3 vView;
in vec3 vNormal;
in vec4 vTangent;
flat in int vId;
uniform sampler2D gtexture;
uniform vec4 entityColor;
uniform float alphaTestRef;
#if defined(LAB_PBR) && defined(OVERWORLD) && defined(ROOM_LIGHTING) && defined(OUTPUT_LIGHT) && !defined(PBR_TEST)
#define MATERIAL_TARGET
layout(location=2) out vec4 surfaceReflection;
#endif
#ifdef SURFACE
#include "/lib/surface.glsl"
#endif
#ifdef FLUID
#include "/lib/water.glsl"
#endif
#if defined(FLUID) && defined(GLASS_LIGHT)
// The opaque resolve consumed the PBR normals. Reuse the full-size target
// for the nearest visible window without changing the opaque emitter map.
/* RENDERTARGETS: 0,6 */
layout(location=1) out vec4 paneLight;
#elif defined(OUTPUT_LIGHT)
#ifdef MATERIAL_TARGET
/* RENDERTARGETS: 0,1,6 */
#else
/* RENDERTARGETS: 0,1 */
#endif
layout(location=1) out vec4 glow;
#else
/* RENDERTARGETS: 0 */
#endif
layout(location=0) out vec4 scene;
void main(){
#if defined(FLUID) && defined(GLASS_LIGHT)
    paneLight=vec4(0.);
#endif
#ifdef MATERIAL_TARGET
    surfaceReflection=vec4(0.);
#endif
    vec2 light=vLight;
    vec4 base=vColor;
#ifndef PLAIN
    vec4 texel=texture(gtexture,vUv);
    base*=texel;
#endif
#ifdef COLORWHEEL
    vec4 overlay;
    float occlusion;
    clrwl_computeFragment(texel,base,light,occlusion,overlay);
    base.rgb=mix(base.rgb,overlay.rgb,overlay.a)*mix(.55,1.,occlusion);
    light=clamp((light*16.-.5)/15.,0.,1.);
#endif
#ifdef OUTPUT_LIGHT
    glow=vec4(0.);
#endif
#ifdef GLINT
    scene=vec4(glintEnergy(base.rgb*sat(base.a)),base.a);
#elif defined(UNLIT)
    scene=base;
#elif defined(WEATHER)
    // Blue atlas streaks can overwhelm stone and grass in peripheral vision.
    vec3 drop=vec3(.83,.925,1.)*max(luma(base.rgb),base.b*.70);
    base.rgb=mix(base.rgb,drop,.78*(1.-snowBlend));
    float snowOpacity=mix(.26,.52,smoothstep(.7,3.5,length(vView)));
    base.a*=mix(.44,snowOpacity,snowBlend);
    base.rgb*=mix(vec3(.75,.813,.89),vec3(.98,.993,1.),dayFactor());
    scene=base;
#elif defined(SURFACE)
    vec3 pos=mat3(gbufferModelViewInverse)*vView;
    vec3 normal=unit(mat3(gbufferModelViewInverse)*vNormal);
#ifdef FLUID
#ifdef WATER_TEST
    if(vId==1001||vId==-2||vId==-3){
        vec3 debugColor=vId==1001?vec3(.03,.84,.82):(vId==-2?vec3(.08,.21,.95):vec3(.99,.31,.035));
        scene=vec4(debugColor,1.);
        return;
    }
#endif
    if(vId==1001){
        scene=surfaceWater(vView,pos,normal,vColor.rgb);
        return;
    }
#endif
    if(base.a<max(.001,alphaTestRef)) discard;
#if defined(FLUID) && defined(GLASS_LIGHT)
    if(vId==1034){
        float peak=max(texel.r,max(texel.g,texel.b));
        vec3 dye=texel.rgb/max(.08,peak);
        paneLight=vec4(mix(vec3(.10),dye,.90)*(.24+.76*sqrt(peak)),1.);
    }
#endif
#if defined(LABEL_LAYER) && defined(OVERLAY_CLARITY)
    // The text and translucent-entity programs share a slot. Iris supplies
    // +Z where the vertex format lacks normals. Keep the texture coverage
    // and vertex color of labels, including their intentional black shadow.
    if(light.x>.985 || (vNormal.z>.999 && dot(vNormal.xy,vNormal.xy)<.00001)){
        scene=base;
        return;
    }
#endif
#ifdef MOB
    base.rgb=mix(base.rgb,entityColor.rgb,entityColor.a);
#endif
    vec4 tanWorld=vec4(mat3(gbufferModelViewInverse)*vTangent.xyz,vTangent.w);
    vec3 source;
    scene=vec4(shade(base,vUv,light,normal,tanWorld,pos,vId,source),base.a);
#if defined(IRIS_INLINE_GLINT) && (defined(MOB) || defined(HAND))
    if(mc_hasGlint()){
        vec3 energy=glintEnergy(mc_sampleGlint());
        scene.rgb+=energy*max(vec3(0.),1.-scene.rgb);
    }
#endif
#ifdef OUTPUT_LIGHT
    glow=vec4(source,light.x);
#endif
#else
    // Vertex/fullbright paths: keep names, particles and markers legible.
    float lit=max(light.x,light.y*(.51+.49*dayFactor()));
    scene=vec4(base.rgb*mix(.58,1.,lit),base.a);
#endif
#if !defined(SURFACE) && !defined(GLINT)
    if(scene.a<max(.001,alphaTestRef)) discard;
#endif
}
#endif
