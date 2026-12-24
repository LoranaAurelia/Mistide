// Reserve the player capture tile outside the circular shadow receiver range.
#include "/lib/base.glsl"
#if defined(WORLD_LAMPS) && defined(ROOM_LIGHTING) && defined(TERRAIN_SHADOWS)
#define CAPTURE_GRID
#include "/lib/grid.glsl"
const int shadowMapResolution = 1024; // [512 1024 1536 2048]
#endif
#if defined(PLAYER_MIRROR) && defined(LAB_PBR) && defined(TERRAIN_SHADOWS)
#define RESERVE_CORNER
#endif
#ifdef VERTEX
#ifdef RESERVE_CORNER
out vec2 terrainUV;
#endif
#include "/lib/wind.glsl"
in vec2 mc_Entity;
in vec2 mc_midTexCoord;
#ifdef CAPTURE_GRID
in vec4 at_midBlock;
flat out int lightCode;
flat out vec2 centerUV;
#ifdef MC_RENDER_STAGE_TERRAIN_TRANSLUCENT
uniform int renderStage;
#endif
#endif
uniform mat4 shadowModelViewInverse;
out vec2 shadowUV;
void main(){
    shadowUV=(gl_TextureMatrix[0]*gl_MultiTexCoord0).xy;
    vec4 p=gl_ModelViewMatrix*gl_Vertex;
    int id=int(mc_Entity.x+.5);
#ifdef CAPTURE_GRID
    lightCode=0;
    centerUV=mc_midTexCoord;
#ifdef RESERVE_CORNER
    terrainUV=vec2(.5);
#endif
    bool glass=id==1034 && mc_Entity.y<.5;
    bool lamp=(id>=1011 && id<=1020)||id==1027||id==1028||id==1030||id==1031||id==1035;
    if(shadowMapResolution>=1024 && (lamp||glass)){
        vec3 eye=(shadowModelViewInverse*p).xyz-gbufferModelViewInverse[3].xyz;
        ivec3 cell=ivec3(floor(gridPosition(eye+at_midBlock.xyz/64.)));
        if(inGrid(cell)){
            // Map the four sprite corners onto exactly one atlas texel.
            vec2 corner=sign(shadowUV-centerUV)*vec2(.49,-.49);
            vec2 pixel=vec2(gridPixel(cell))+float(shadowMapResolution)-128.5;
            lightCode=id;
            gl_Position=vec4((pixel+corner)*2./float(shadowMapResolution)-1.,-.98,1.);
            return;
        }
    }
    bool transparent=id==1001 || id==1002 || id==1034;
#ifdef MC_RENDER_STAGE_TERRAIN_TRANSLUCENT
    transparent=transparent || renderStage==MC_RENDER_STAGE_TERRAIN_TRANSLUCENT;
#endif
    if(transparent){
        gl_Position=vec4(2.,2.,2.,1.);
        return;
    }
#endif
#ifdef WIND
    if(id>=1004 && id<=1009){
        vec3 world=(shadowModelViewInverse*p).xyz;
        vec2 dx=breeze(id,world,shadowUV,mc_midTexCoord);
        p.xyz+=mat3(gl_ModelViewMatrix)*vec3(dx.x,0.,dx.y);
    }
#endif
    gl_Position=gl_ProjectionMatrix*p;
#ifdef RESERVE_CORNER
    terrainUV=gl_Position.xy/gl_Position.w*.5+.5;
#endif
}
#else
#ifdef RESERVE_CORNER
in vec2 terrainUV;
#endif
uniform sampler2D gtexture;
in vec2 shadowUV;
#ifdef CAPTURE_GRID
#include "/lib/light.glsl"
flat in int lightCode;
flat in vec2 centerUV;
/* RENDERTARGETS: 0 */
layout(location=0) out vec4 gridRecord;
const vec4 shadowcolor0ClearColor = vec4(0.0, 0.0, 0.0, 0.0);
const bool shadowcolor0Clear = true;
#endif
void main(){
#ifdef CAPTURE_GRID
    gridRecord=vec4(0.,0.,0.,1.);
    if(lightCode!=0){
        if(lightCode==1034){
            vec3 tex=textureLod(gtexture,centerUV,0.).rgb;
            float peak=max(tex.r,max(tex.g,tex.b));
            vec3 dye=tex/max(.07,peak);
            gridRecord=vec4(mix(vec3(.04),dye*dye,.96)*(.20+.80*sqrt(peak)),.5);
        }else{
            float gain=lightCode==1035?.36:lightCode==1017?.48:1.;
            gridRecord=vec4(typeColor(lightCode)*gain,1.);
        }
        return;
    }
    if(shadowMapResolution>=1024 && all(greaterThanEqual(gl_FragCoord.xy,vec2(float(shadowMapResolution)-130.)))) discard;
#endif
    if(texture(gtexture,shadowUV).a<.45) discard;
#ifdef RESERVE_CORNER
    if(all(lessThan(terrainUV,vec2(.13,.14)))) discard;
#endif
}
#endif
