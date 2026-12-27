#include "/lib/base.glsl"
in vec2 screenUV;
uniform sampler2D colortex0;
uniform sampler2D colortex1;
uniform sampler2D colortex3;
uniform sampler2D colortex4;
uniform sampler2D depthtex0;
#ifdef LENS_GLOW
uniform sampler2D colortex2;
#endif
#ifdef GLASS_LIGHT
uniform sampler2D colortex6;
#endif
/* Iris format directives (GLSL has no native RGBA16F enum).
const int colortex0Format = RGBA16F;
const int colortex1Format = RGBA8;
const int colortex2Format = RGBA8;
const int colortex3Format = RGBA16F;
const int colortex4Format = RGBA8;
const int colortex5Format = RGBA16F;
const int colortex6Format = RGBA8;
const int colortex7Format = RGBA8;
const int colortex8Format = RGBA16F;
*/
#ifdef WORLD_LAMPS
const float voxelDistance = 24.0;
#endif
#if defined(GLASS_LIGHT) || (defined(OVERWORLD) && defined(LAB_PBR) && defined(ROOM_LIGHTING) && !defined(PBR_TEST))
const vec4 colortex6ClearColor = vec4(0.0, 0.0, 0.0, 0.0);
#endif
const vec4 colortex7ClearColor = vec4(0.0, 0.0, 0.0, 0.0);
// Iris parses this directive before GLSL and expects all four components.
const vec4 colortex1ClearColor = vec4(0.0, 0.0, 0.0, 0.0);
const float eyeBrightnessHalflife=11.0;
const float wetnessHalflife=16.0;
const float drynessHalflife=44.0;
layout(location=0) out vec4 result;
#ifdef LENS_DOF
vec3 distantFocus(vec2 uv,vec3 center){
    float edge=length((uv-.5)*vec2(viewWidth/viewHeight,1.));
    float depth=textureLod(depthtex0,uv,0.).r;
    float z=-rayAt(uv,depth).z;
    float blur=smoothstep(.16,.63,edge)*smoothstep(DOF_START,DOF_START+14.,z);
    if(blur<.01 || depth>=.999999) return center;
    vec2 d=max(1.05,viewHeight*.0021)*DOF_GAIN*blur/vec2(viewWidth,viewHeight);
    const vec2 disk[8]=vec2[8](vec2(.58,0),vec2(0,.58),vec2(-.58,0),vec2(0,-.58),
        vec2(.71,.71),vec2(.71,-.71),vec2(-.71,.71),vec2(-.71,-.71));
    vec3 sum=2.*center;
    float weight=2.;
    for(int i=0;i<8;i++){
        vec2 q=uv+d*disk[i];
        float other=-rayAt(q,textureLod(depthtex0,q,0.).r).z;
        float w=1.-smoothstep(.035,.11,abs(z-other)/max(.1,z));
        sum+=w*textureLod(colortex0,q,0.).rgb;
        weight+=w;
    }
    // Leave a sharp contribution for leaf cutouts, signs and thin geometry.
    return mix(center,sum/weight,.69*blur);
}
#endif
void main(){
    vec2 uv=screenUV;
    vec3 c=texture(colortex0,uv).rgb;
#ifdef LENS_DOF
    c=distantFocus(uv,c);
#endif
#ifdef GLASS_LIGHT
    vec4 pane=texelFetch(colortex6,ivec2(gl_FragCoord.xy),0);
    vec3 source=texture(colortex1,uv).rgb;
    if(pane.a>.98){
        float emitter=smoothstep(.025,.72,max(source.r,max(source.g,source.b)));
        c*=mix(vec3(1.),pane.rgb,.56*emitter);
    }
#endif
#ifdef COLOR_SPILL
    vec4 soft=texture(colortex3,uv);
    float block=texture(colortex1,uv).a;
    float z=-rayAt(uv,texture(depthtex0,uv).r).z;
    float accept=1.-smoothstep(.05,.47+.014*z,abs(soft.a-z));
    // Warm emitters already have a warm lightmap. Reserve strong chroma
    // for colored lamps and avoid an orange patch on neutral stone.
    float warm=smoothstep(.06,.44,soft.r-soft.b);
    vec3 dye=(soft.rgb-vec3(luma(soft.rgb)*.78))*mix(1.,.46,warm);
    float strength=max(soft.r,max(soft.g,soft.b));
    // Broad banks of lights already color the surface in the local grid.
    // Limit the second application of dye, especially on saturated wood.
    float spillWeight=1.;
#if defined(OVERWORLD) && defined(WORLD_LAMPS) && defined(TERRAIN_SHADOWS) && defined(ROOM_LIGHTING)
    spillWeight-=.48*smoothstep(.17,.81,strength)*(1.-smoothstep(6.,14.,z));
#endif
    float keepSurface=1.-smoothstep(.58,.98,max(c.r,max(c.g,c.b)));
    // Preserve the hue encoded by a small soul lantern, even against warm
    // vanilla block light. Saturate the local effect, never the whole image.
    c+=dye*(c+.12)*SPILL_GAIN*block*accept*keepSurface*mix(1.85,.88,strength)*spillWeight;
    c+=soft.rgb*(c+.05)*(.16*block*SPILL_GAIN*accept*keepSurface*LAMP_POOL);
#endif
#ifdef SOFT_BLOOM
    vec2 d=vec2(1.45)/vec2(textureSize(colortex4,0));
    vec3 glow=texture(colortex4,uv+d).rgb+texture(colortex4,uv-d).rgb+
              texture(colortex4,uv+vec2(-d.x,d.y)).rgb+texture(colortex4,uv+vec2(d.x,-d.y)).rgb;
    vec3 halo=glow*.25;
#ifdef COLOR_SPILL
    halo+=mix(soft.rgb,vec3(luma(soft.rgb)),.28*warm)*.45*accept*spillWeight;
#endif
    c+=min(halo,vec3(1.))*BLOOM_GAIN*(1.-.85*smoothstep(.46,.97,luma(c)));
#endif
#ifdef LENS_GLOW
    c+=texture(colortex2,uv).rgb*HALO_GAIN*(1.-.88*smoothstep(.24,.96,luma(c)));
#endif
#ifdef AUTO_EXPOSURE
    // Eye-level light rather than a scene histogram: skills cannot drive exposure.
    float eye=max(float(eyeBrightnessSmooth.x),float(eyeBrightnessSmooth.y)*dayFactor())/240.;
    c*=1.+EXPOSURE_RANGE*(.64-sat(eye));
#endif
    // Roll off highlights earlier while retaining chroma in warm flame cores.
    vec3 shoulder=max(c-.78,0.);
    c=min(c,vec3(.78))+shoulder/(1.+4.55*shoulder);
    result=vec4(max(c,vec3(0.)),1.);
}
