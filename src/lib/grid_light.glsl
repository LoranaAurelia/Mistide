#include "/lib/grid.glsl"
uniform sampler2D colortex8;
vec4 gridLayer(vec2 xz,int y){
    vec2 uv=(xz+vec2(gridPixel(ivec3(0,y,0))))/128.;
    return textureLod(colortex8,uv,0.);
}
vec3 localIrradiance(vec3 viewPosition,vec3 viewNormal,float block){
    vec3 p=gridPosition(mat3(gbufferModelViewInverse)*(viewPosition+viewNormal*.28));
    vec3 border=min(p,vec3(gridSize)-p);
    float edge=smoothstep(1.,5.5,min(border.x,min(border.y,border.z)));
    float gate=edge*smoothstep(.12,.70,block);
    if(gate<=.001)return vec3(0.);
    int layer=int(floor(p.y-.5));
    vec4 field=mix(gridLayer(p.xz,layer),gridLayer(p.xz,layer+1),fract(p.y-.5));
    float peak=max(field.r,max(field.g,field.b));
    vec3 tint=field.rgb/max(.001,peak);
    float window=smoothstep(.005,.105,field.a);
    // Preserve a readable toe while replacing some generic warm block
    // light with the measured hue. Compress energy from banks of lamps.
    float energy=peak/(peak+mix(.34,.20,window));
    energy*=1.-.24*smoothstep(1.2,4.5,peak);
    vec3 color=mix(tint,vec3(1.),.055);
    // Counteract the amber lightmap underneath blue/cyan windows.
    color*=mix(vec3(1.),vec3(.89,1.08,1.23),window);
    vec3 gain=color*mix(.58,1.16,window)-mix(.15,.54,window);
    // Remove the vanilla amber cast only where an unfiltered, cool lamp
    // dominates. Preserve the hue of dyed panes and mixed lighting.
    float cool=smoothstep(.035,.215,tint.b-tint.r)*(1.-window);
    gain+=cool*vec3(-.43,-.14,.22);
    return clamp(gain*energy*gate*LOCAL_GAIN,vec3(-.48),vec3(.76));
}
