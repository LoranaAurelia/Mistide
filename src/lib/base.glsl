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
vec3 endGradient(vec3 d){
    vec3 c=mix(vec3(.021,.014,.046),vec3(.094,.052,.155),smoothstep(-.36,.22,d.y));
    return c+vec3(.034,.018,.049)*exp2(-10.*abs(d.y+.02));
}
vec3 fogTint(vec3 dir){
#if defined(NETHER)
    // Preserve vanilla biome fog hue, but temper saturated red in nearby shadows.
    vec3 b=fogColor/max(max(fogColor.r,fogColor.g),max(.055,fogColor.b));
    return mix(vec3(.225,.197,.232),b*.50, .33+.18*step(b.r,b.b));
#elif defined(END_SKY)
    return endGradient(dir);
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
// The distant terrain must converge to the same directional color as
// the sky. In particular, twilight and floating islands need more than
// the biome fog color. Do not draw stars or clouds on the mountains.
vec3 airGradient(vec3 d,vec3 horizon,vec3 sun,float day,float twilight,float sunView,vec3 peach){
    float h=sat(d.y);
    vec3 pole=mix(vec3(.023,.046,.112),vec3(.231,.474,.849),day);
    pole=mix(pole,vec3(.225,.316,.45)*(.45+.55*day),rainStrength);
    // Round off the derivative at the horizon and carry the gradient
    // below eye level for floating islands. Keep the zenith cool at dusk.
    float arc=sqrt(h+.0225)-.15;
    float rim=exp2(-12.*abs(d.y-.045));
    vec3 duskPole=mix(vec3(.135,.154,.324),vec3(.335,.46,.714),day);
    pole=mix(pole,duskPole,.74*twilight);
    vec3 c=mix(horizon,pole,sat(arc*1.24));
    vec3 dusk=mix(vec3(.46,.415,.61),peach,sunView*sunView);
    c=mix(c,dusk,twilight*(.35+.46*rim)*(1.-smoothstep(.03,.53,h)));
    c+=vec3(.195,.133,.074)*pow(sunView,16.)*(1.-rainStrength);
    c+=vec3(.095,.12,.17)*pow(sat(dot(d,-sun)),18.)*(1.-day)*moonLight();
    if(d.y<0.){
        vec3 lower=mix(vec3(.036,.064,.141),vec3(.384,.569,.79),day);
        lower=mix(lower,vec3(.36,.314,.50),twilight*.75);
        lower=mix(lower,horizon,.52*rainStrength);
        float below=smoothstep(.0,.54,-d.y);
        c=mix(c,lower,.87*below);
#if CLOUD_LAYERS == 2
        vec2 bank=d.xz/(.22-d.y)*2.6+frameTimeCounter*vec2(.003,.001);
        float vapor=noise2(bank)*.68+noise2(bank*3.2)*.32;
        c+=mix(vec3(.036,.042,.066),vec3(.12,.124,.14),day)*
           smoothstep(.37,.85,vapor)*smoothstep(.01,.20,-d.y);
#endif
    }
    return c;
}
vec3 underwaterTint(){
    return mix(vec3(.044,.265,.30),fogColor,.30);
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
    float limit=smoothstep(.78,1.,t);
#ifdef OVERWORLD
    if(isEyeInWater==0 && t>.43){
        vec3 sun=sunDir();
        float twilight=(1.-smoothstep(.03,.34,abs(sun.y)))*(1.-rainStrength);
        vec3 peach=mix(vec3(.966,.526,.379),weatherTint(),.38);
        vec3 air=airGradient(direction,tint,sun,dayFactor(),twilight,sat(dot(direction,sun)),peach);
        tint=mix(tint,air,smoothstep(.43,.86,t));
        // Spread the last few chunks of haze over a wider distance.
        // Keep enclosed caves from turning sky-bright at the draw limit.
        float outside=max(sky,smoothstep(12.,142.,float(eyeBrightnessSmooth.y)));
        limit=smoothstep(.56,1.,t)*mix(.16,1.,outside);
    }
#endif
    if(isEyeInWater==1){
        // Retain the biome hue without turning a shallow river ultramarine.
        // In the first few blocks red attenuates faster than blue-green.
        tint=underwaterTint();
        amount=1.-exp2(-dist*.061/WATER_CLARITY);
        rgb*=vec3(1.)-vec3(.23,.025,.05)*smoothstep(.0,.44,amount);
    }
    if(isEyeInWater>=2){tint=fogColor;amount=1.-exp2(-dist*.74);}
    return mix(rgb,tint,max(amount,limit));
}
#endif
