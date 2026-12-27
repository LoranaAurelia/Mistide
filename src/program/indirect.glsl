#include "/lib/base.glsl"
in vec2 screenUV;
uniform sampler2D colortex0;
uniform sampler2D colortex1;
uniform sampler2D depthtex0;
#if defined(WORLD_LAMPS) && defined(TERRAIN_SHADOWS) && defined(ROOM_LIGHTING)
#include "/lib/grid_light.glsl"
#endif
/* RENDERTARGETS: 5 */
layout(location=0) out vec4 result;

// Keep derivatives on the same side of a silhouette.
vec3 shortAxis(vec2 uv,vec2 dx,vec3 p){
    vec3 a=p-rayAt(uv-dx,textureLod(depthtex0,uv-dx,0.).r);
    vec3 b=rayAt(uv+dx,textureLod(depthtex0,uv+dx,0.).r)-p;
    return abs(a.z)<abs(b.z)?a:b;
}
void main(){
#ifdef ROOM_LIGHTING
    vec2 size=vec2(textureSize(depthtex0,0));
    vec2 uv=(floor(screenUV*size)+.5)/size;
    float depth=textureLod(depthtex0,uv,0.).r;
    vec3 p=rayAt(uv,depth);
    float z=-p.z;
    result=vec4(0.,0.,0.,clamp(z,0.,2048.));
    if(depth>=.999999 || z<.42 || z>=36. || isEyeInWater!=0) return;
    vec3 dx=shortAxis(uv,vec2(1./size.x,0.),p);
    vec3 dy=shortAxis(uv,vec2(0.,1./size.y),p);
    vec3 normal=unit(cross(dx,dy));
    normal*=sign(dot(normal,-p));
    vec2 scale=.5*abs(vec2(gbufferProjection[0][0],gbufferProjection[1][1]))/z;
    vec3 rgb=textureLod(colortex0,uv,0.).rgb;
    vec4 material=textureLod(colortex1,uv,0.);
    float exposure=1.-smoothstep(.38,.89,luma(rgb));
    float unlit=1.-smoothstep(.02,.45,max(material.r,max(material.g,material.b)));
    float receive=unlit*exposure;
#if defined(WORLD_LAMPS) && defined(TERRAIN_SHADOWS)
    result.rgb=localIrradiance(p,normal,material.a)*unlit*mix(.45,1.,exposure)*smoothstep(.42,.85,z);
#endif
    if(receive<.001) return;
    float ao=0.;
    vec3 light=vec3(0.);
    // Fixed spiral avoids a noisy grain on stationary blocks and thin edges.
    vec2 axis=vec2(.972,.235);
    for(int i=0;i<20;i++){
        float t=(float(i)+.5)/20.;
        float radius=.054+1.82*t*t;
        vec2 q=(floor((uv+scale*axis*radius)*size)+.5)/size;
        axis=mat2(-.73737,.67549,-.67549,-.73737)*axis;
        if(any(greaterThanEqual(abs(q-.5),vec2(.5)))) continue;
        float d=textureLod(depthtex0,q,0.).r;
        if(d>=.999999) continue;
        vec3 delta=rayAt(q,d)-p;
        float r2=dot(delta,delta);
        if(r2<.0001 || r2>5.76) continue;
        float cosine=max(0.,dot(normal,delta)*inversesqrt(r2)-.075);
        ao+=cosine*(1.-smoothstep(.015,.83,r2));
        if(cosine>.0 && material.a>.055){
            vec3 source=min(textureLod(colortex0,q,0.).rgb,vec3(1.));
            float excess=max(0.,luma(source)-luma(rgb)*.60-.067);
            float falloff=(1.-smoothstep(.28,5.76,r2))/(1.+.78*r2);
            light+=source*excess*falloff*cosine;
        }
    }
    float fade=smoothstep(.42,.85,z)*(1.-smoothstep(20.,36.,z));
    float dark=min(.31,ao*.094)*CONTACT_GAIN*mix(.48,1.,smoothstep(.04,.23,luma(rgb)));
    vec3 bounce=min(light*.27,vec3(.44))*BOUNCE_GAIN*smoothstep(.055,.49,material.a);
    // Signed fractional correction. Do not blur the scene or the ore detail.
    result.rgb+=(bounce-dark)*fade*receive;
#else
    result=vec4(0.);
#endif
}
