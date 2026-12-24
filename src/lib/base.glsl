#ifndef MISTIDE_BASE
#define MISTIDE_BASE
#include "/lib/options.glsl"
uniform mat4 gbufferProjection, gbufferProjectionInverse;
uniform mat4 gbufferModelView, gbufferModelViewInverse;
uniform vec3 cameraPosition, skyColor, fogColor, sunPosition, upPosition;
uniform float frameTimeCounter, rainStrength, wetness, sunAngle, viewWidth, viewHeight, far;
uniform int worldDay, worldTime, moonPhase, isEyeInWater;
uniform ivec2 eyeBrightnessSmooth;
uniform float snowBlend, moonSoft;
const float TAU=6.283185307;
float sat(float x){return clamp(x,0.0,1.0);}
float pow2(float x){return x*x;}
float pow5(float x){return x*x*x*x*x;}
float luma(vec3 c){return dot(c,vec3(.2126,.7152,.0722));}
vec3 unit(vec3 x){return x*inversesqrt(max(dot(x,x),1.e-10));}
float hash21(vec2 p){
    vec3 q=fract(p.xyx*vec3(.1031,.1171,.0973));
    q+=dot(q,q.yzx+31.17);
    return fract((q.x+q.y)*q.z);
}
float noise2(vec2 p){
    vec2 v=floor(p), f=fract(p);
    f=f*f*(3.0-2.0*f);
    return mix(mix(hash21(v),hash21(v+vec2(1,0)),f.x),
               mix(hash21(v+vec2(0,1)),hash21(v+1.0),f.x),f.y);
}
vec3 rayAt(vec2 uv,float depth){
    vec4 v=gbufferProjectionInverse*vec4(uv*2.0-1.0,depth*2.0-1.0,1.0);
    return v.xyz/max(v.w,1.e-6);
}
vec3 sunDir(){return unit(mat3(gbufferModelViewInverse)*sunPosition);}
float dayFactor(){return smoothstep(-.14,.18,sunDir().y);}
float moonLight(){return sat(moonSoft);}
vec3 weatherTint(){
    // Give every dawn/dusk one stable seed. Climate modulates saturation, never reseeds it.
    float seed=hash21(vec2(float(worldDay),worldTime<6000||worldTime>18000?9.7:37.2));
    seed=clamp(seed+(.5-moonLight())*.17,0.0,1.0);
    vec3 tint=seed<.32?vec3(.96,.83,.80):(seed<.71?vec3(1.0,.635,.64):vec3(1.0,.56,.255));
    return mix(tint,vec3(.72,.755,.86),rainStrength*.84);
}
vec3 fogTint(vec3 dir){
#if defined(NETHER)
    // Preserve vanilla biome fog hue, but temper saturated red in nearby shadows.
    vec3 b=fogColor/max(max(fogColor.r,fogColor.g),max(.055,fogColor.b));
    return mix(vec3(.225,.197,.232),b*.50, .33+.18*step(b.r,b.b));
#elif defined(END_SKY)
    return vec3(.09,.061,.145);
#elif defined(OTHER_WORLD)
    return fogColor;
#else
    float day=dayFactor();
    vec3 haze=mix(vec3(.127,.182,.285),mix(vec3(.746,.838,.951),fogColor,.33),day);
    float toward=sat(dot(dir,sunDir())*.45+.55);
    haze=mix(haze,weatherTint(),(1.-smoothstep(.0,.28,abs(sunDir().y)))*(.19+.70*toward));
    vec3 storm=mix(vec3(.495,.578,.668),vec3(.745,.794,.902),snowBlend);
    return mix(haze,mix(vec3(.126,.164,.22),storm,day),rainStrength*.73);
#endif
}
vec3 mist(vec3 rgb,vec3 pos,float sky){
    float dist=length(pos);
    vec3 direction=unit(pos);
    float t=dist/max(32.,far);
#if defined(NETHER)
    float amount=1.-exp2(-dist*.012);
#elif defined(END_SKY)
    float amount=.4*smoothstep(.18,1.,t);
#elif defined(SPACE) || defined(MINING)
    float amount=.18*smoothstep(.58,1.,t);
#elif defined(OTHER_WORLD)
    float amount=smoothstep(.18,1.,t);
#else
    float amount=mix(.16,.45,rainStrength)*smoothstep(.07,.8,t)*sky;
#endif
    vec3 tint=fogTint(direction);
    if(isEyeInWater==1){tint=mix(vec3(.045,.20,.265),fogColor,.45);amount=1.-exp2(-dist*.063/WATER_CLARITY);}
    if(isEyeInWater>=2){tint=fogColor;amount=1.-exp2(-dist*.74);}
    return mix(rgb,tint,max(amount,smoothstep(.78,1.0,t)));
}
#endif
