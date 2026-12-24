#include "/lib/base.glsl"
in vec2 screenUV;
uniform sampler2D colortex0;
uniform sampler2D colortex5;
uniform sampler2D depthtex0;
#if defined(LAB_PBR) && defined(ROOM_LIGHTING) && !defined(PBR_TEST)
uniform sampler2D colortex6;
// Reflect the visible opaque scene only. Keep the analytic response on a
// miss, at screen edges and where the reflected ray leaves the near plane.
vec3 materialReflection(vec2 uv,vec3 p,vec3 color){
    vec4 packedSurface=texelFetch(colortex6,ivec2(gl_FragCoord.xy),0);
    if(packedSurface.a<.01 || PBR_GAIN<=0.) return color;
    vec3 n=unit(packedSurface.rgb*2.-1.);
    vec3 ray=reflect(unit(p),n);
    vec3 origin=p+n*.032;
    float travel=.055;
    float stepSize=.072;
    for(int i=0;i<14;i++){
        travel+=stepSize;
        vec3 q=origin+ray*travel;
        vec4 clip=gbufferProjection*vec4(q,1.);
        if(clip.w<.18)break;
        vec2 coord=.5+.5*clip.xy/clip.w;
        float border=min(min(coord.x,1.-coord.x),min(coord.y,1.-coord.y));
        if(border<.005)break;
        float depth=textureLod(depthtex0,coord,0.).r;
        float gap=rayAt(coord,depth).z-q.z;
        if(gap>0.){
            if(gap>.07+stepSize*1.25 || depth>.99999) break;
            float weight=smoothstep(.005,.10,border)*(1.-smoothstep(4.,8.,travel));
            weight*=smoothstep(.002,.023,length(coord-uv));
            vec3 hit=min(textureLod(colortex0,coord,0.).rgb,vec3(1.));
            float reflectivity=min(.67,packedSurface.a*PBR_GAIN*weight);
            return sqrt(max(vec3(0.),color*color*(1.-.38*reflectivity)+hit*hit*reflectivity));
        }
        stepSize*=1.30;
    }
    return color;
}
#endif
/* RENDERTARGETS: 0 */
layout(location=0) out vec4 result;
void main(){
    vec2 uv=screenUV;
    result=textureLod(colortex0,uv,0.);
#ifdef ROOM_LIGHTING
    float depth=textureLod(depthtex0,uv,0.).r;
    if(depth>=.999999 || isEyeInWater!=0) return;
    vec3 position=rayAt(uv,depth);
    float z=-position.z;
    if(z<.42 || z>=36.)return;
    ivec2 size=textureSize(colortex5,0);
    vec2 pos=uv*vec2(size)-.5;
    ivec2 base=ivec2(floor(pos));
    vec2 f=fract(pos);
    vec3 sum=vec3(0.);
    float total=.03;
    for(int i=0;i<4;i++){
        ivec2 offset=ivec2(i%2,i/2);
        ivec2 at=clamp(base+offset,ivec2(0),size-1);
        vec4 sampleLight=texelFetch(colortex5,at,0);
        vec2 w=mix(1.-f,f,vec2(offset));
        float weight=w.x*w.y*(1.-smoothstep(.012+.002*z,.072+.014*z,abs(sampleLight.a-z)));
        sum+=sampleLight.rgb*weight;
        total+=weight;
    }
    result.rgb*=1.+sum/total;
#if defined(LAB_PBR) && !defined(PBR_TEST)
    result.rgb=materialReflection(uv,position,result.rgb);
#endif
#endif
}
