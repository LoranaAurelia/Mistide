#ifndef MISTIDE_DAYLIGHT
#define MISTIDE_DAYLIGHT
#ifdef OVERWORLD
const float sunPathRotation = -23.0;
#ifdef TERRAIN_SHADOWS
uniform sampler2DShadow shadowtex0;
uniform mat4 shadowModelView, shadowProjection;
const bool shadowHardwareFiltering = true;
const float shadowDistanceRenderMul = 1.0;
const float shadowIntervalSize = 2.0;
const int shadowMapResolution = 1024; // [512 1024 1536 2048]
const float shadowDistance = 48.0; // [24.0 32.0 48.0 64.0 80.0]
#endif
#endif

float terrainLight(vec3 eyeRelative,vec3 face,vec3 lightDir){
#if defined(OVERWORLD) && defined(TERRAIN_SHADOWS) && !defined(HAND)
    // Reconstruct player-relative position (the shadow view is anchored at the feet).
    vec3 p=eyeRelative+gbufferModelViewInverse[3].xyz;
    float d=length(p);
    if(d>=shadowDistance) return 1.;
    float ndl=dot(face,lightDir);
    float size=2.*shadowDistance/float(shadowMapResolution);
    float slope=sqrt(max(0.,1.-ndl*ndl));
    // Offset along the geometric normal, never the LabPBR micro-normal.
    vec3 offset=face*sign(ndl)*(.18+1.20*slope)*size+lightDir*(.18*size);
    vec4 clip=shadowProjection*(shadowModelView*vec4(p+offset,1.));
    vec3 uv=clip.xyz/clip.w*.5+.5;
#if defined(PLAYER_MIRROR) && defined(LAB_PBR)
    if(all(lessThan(uv.xy,vec2(.134,.144))))return 1.;
#endif
    if(any(greaterThan(abs(uv-.5),vec3(.496)))) return 1.;
    float fade=smoothstep(.72,1.,d/shadowDistance);
#ifdef SOFT_PENUMBRA
    vec2 st=vec2(.68,.31)/float(shadowMapResolution);
    vec2 perp=vec2(-st.y,st.x);
    float visibility=.25*(texture(shadowtex0,uv+vec3(st,0.))+texture(shadowtex0,uv-vec3(st,0.))
        +texture(shadowtex0,uv+vec3(perp,0.))+texture(shadowtex0,uv-vec3(perp,0.)));
#else
    float visibility=texture(shadowtex0,uv);
#endif
    return 1.-(1.-visibility)*(1.-fade)*SHADOW_GAIN;
#else
    return 1.;
#endif
}
#endif
