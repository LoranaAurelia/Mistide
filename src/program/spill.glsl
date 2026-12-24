#include "/lib/base.glsl"
in vec2 screenUV;
uniform sampler2D depthtex0;
uniform sampler2D colortex4;
uniform sampler2D colortex3;
uniform mat4 gbufferPreviousModelView,gbufferPreviousProjection;
uniform vec3 previousCameraPosition;
uniform float frameTime;
uniform int frameCounter;
const bool colortex3Clear=false;
// The emitter atlas is already quarter-size. Filter it at the projected
// footprint so small lamps don't turn into eight disconnected bright spots.
const bool colortex4MipmapEnabled = true;
/* RENDERTARGETS: 3 */
layout(location=0) out vec4 result;
void main(){
    vec2 uv=screenUV;
    float depth=texture(depthtex0,uv).r;
    vec3 pos=rayAt(uv,depth);
    float z=-pos.z;
    result=vec4(0.,0.,0.,clamp(z,0.,2048.));
    if(depth>=.999999||z>52.) return;
    vec2 radius=vec2(viewHeight/viewWidth,1.)*clamp(.73/max(z,.5),.009,.134);
    float lod=max(0.,log2(max(1.,radius.y*viewHeight*.151)));
    vec3 spread=vec3(0.);
    const vec2 disk[8]=vec2[8](vec2(.31,.1),vec2(-.21,.34),vec2(-.38,-.12),vec2(.13,-.43),
        vec2(.74,-.21),vec2(.25,.74),vec2(-.85,.25),vec2(-.23,-.87));
#ifdef FINE_SPILL
    const int taps=16;
#else
    const int taps=8;
#endif
    for(int i=0;i<taps;i++){
        vec2 offset=disk[i%8];
#ifdef FINE_SPILL
        // Interleave a rotated kernel, no temporal jitter around small lamps.
        if(i>=8) offset=mat2(.7071,.7071,-.7071,.7071)*offset*(i<12?.74:1.08);
#endif
        vec2 q=uv+offset*radius;
        if(any(greaterThan(abs(q-.5),vec2(.499)))) continue;
        vec3 c=textureLod(colortex4,q,lod).rgb;
        if(max(max(c.r,c.g),c.b)>.003){
            vec3 delta=rayAt(q,texture(depthtex0,q).r)-pos;
            spread+=c*(1.-smoothstep(.2,5.,dot(delta,delta)))*(i%8<4?.32:.18);
        }
    }
    spread*=8./float(taps);
#ifdef GLASS_LIGHT
    // Wider lobe for luminous windows only. Mip alpha measures actual
    // transmitted light. Reject receivers far from the pane in view space.
    // Skip the wider kernel when the coarse mask contains no backlit panes.
    float coverage=smoothstep(0.,.006,textureLod(colortex4,uv,lod+2.8).a);
#if defined(OVERWORLD) && defined(WORLD_LAMPS) && defined(TERRAIN_SHADOWS) && defined(ROOM_LIGHTING)
    // The world-space field already carries most of the wide lobe nearby.
    coverage*=mix(.15,1.,smoothstep(5.,13.,length(pos)));
#endif
    if(coverage>0.){
        for(int i=0;i<16;i++){
            vec2 offset=disk[i%8];
            if(i>=8) offset=mat2(.7071,.7071,-.7071,.7071)*offset;
            vec2 q=uv+offset*radius*2.32;
            if(any(greaterThan(abs(q-.5),vec2(.499)))) continue;
            vec4 light=textureLod(colortex4,q,lod+1.55);
            if(light.a<.002) continue;
            vec3 delta=rayAt(q,textureLod(depthtex0,q,0.).r)-pos;
            float pass=1.-smoothstep(1.,12.25,dot(delta,delta));
            float weight=sat(light.a/max(.001,max(light.r,max(light.g,light.b))));
            spread+=light.rgb*(coverage*weight*pass*(i%8<4?.077:.031));
        }
    }
#endif
    float strength=max(spread.r,max(spread.g,spread.b));
    spread*=min(14.,inversesqrt(max(.0001,strength)) * 2.4);
    spread/=max(1.,max(spread.r,max(spread.g,spread.b)));
#ifdef LIGHT_MEMORY
    // Reproject only the low-frequency illumination. Never accumulate the scene.
    vec3 prev=mat3(gbufferModelViewInverse)*pos+(cameraPosition-previousCameraPosition);
    vec4 pv=gbufferPreviousModelView*vec4(prev,1.);
    vec4 cp=gbufferPreviousProjection*pv;
    vec2 old=cp.xy/max(cp.w,.001)*.5+.5;
    // Keep history only near edges where a lamp could have left the viewport.
    // On-screen removals must not leave the old occluder's silhouette behind.
    vec2 margin=min(uv,1.-uv)/radius;
    float edgeWeight=1.-smoothstep(.15,1.25,min(margin.x,margin.y));
    if(edgeWeight>.001&&frameCounter>2&&cp.w>0.&&all(lessThan(abs(old-.5),vec2(.499)))){
        vec4 history=texture(colortex3,old);
        if(abs(history.a+pv.z)<.09+.008*z && all(lessThanEqual(abs(history.rgb),vec3(1.001)))){
            float keep=edgeWeight*exp2(-max(.001,frameTime)*3.6);
            spread=max(spread,history.rgb*keep);
        }
    }
#endif
    result.rgb=spread;
}
