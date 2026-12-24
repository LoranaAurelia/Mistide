#include "/lib/base.glsl"
#include "/lib/grid.glsl"
/* RENDERTARGETS: 8 */
layout(location=0) out vec4 result;
#ifdef GRID_SEED
uniform sampler2D shadowcolor0;
vec4 atCell(ivec3 cell){
    ivec2 size=textureSize(shadowcolor0,0);
    if(!inGrid(cell)||size.x<1024) return vec4(0.);
    return texelFetch(shadowcolor0,size-ivec2(129)+gridPixel(cell),0);
}
vec4 inject(ivec3 cell){
    vec4 here=atCell(cell);
    if(here.a<.01)return vec4(0.);
    vec3 lamp=vec3(0.);
    float filtered=0.;
#ifdef GLASS_LIGHT
    const ivec3 steps[6]=ivec3[6](ivec3(1,0,0),ivec3(-1,0,0),ivec3(0,1,0),
        ivec3(0,-1,0),ivec3(0,0,1),ivec3(0,0,-1));
    for(int i=0;i<6;i++){
        vec4 neighbor=atCell(cell+steps[i]);
        if(neighbor.a>.8)lamp=max(lamp,neighbor.rgb);
        if(neighbor.a>.2 && neighbor.a<.8)filtered=1.;
    }
#endif
    // A dyed pane is a secondary source only if a lamp touches it.
    if(here.a<.8){
        float energy=max(lamp.r,max(lamp.g,lamp.b));
        return vec4(here.rgb*mix(lamp,vec3(energy),.72)*1.5,energy);
    }
    return vec4(here.rgb*mix(1.,.23,filtered),0.);
}
#else
uniform sampler2D colortex8;
vec4 gatherCell(ivec3 cell){
    if(!inGrid(cell))return vec4(0.);
    return texelFetch(colortex8,gridPixel(cell),0);
}
#endif
void main(){
    ivec2 xy=ivec2(gl_FragCoord.xy);
    ivec3 cell=ivec3(xy.x%32,xy.x/32+4*(xy.y/32),xy.y%32);
#ifdef GRID_SEED
    result=inject(cell);
#else
#ifdef GRID_X
    const ivec3 axis=ivec3(1,0,0);
#elif defined(GRID_Y)
    const ivec3 axis=ivec3(0,1,0);
#else
    const ivec3 axis=ivec3(0,0,1);
#endif
    // Compact separable falloff. Never filter across packed slice seams.
    vec4 sum=gatherCell(cell);
    for(int j=1;j<=5;j++){
        float w=exp2(-.193*float(j*j));
        sum+=w*(gatherCell(cell+j*axis)+gatherCell(cell-j*axis));
    }
    result=sum;
#endif
}
