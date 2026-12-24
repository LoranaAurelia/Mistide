#include "/lib/base.glsl"
#include "/lib/mirror.glsl"
#ifdef VERTEX
uniform mat4 shadowModelViewInverse;
out vec2 skinUV;
out vec2 tileUV;
out vec3 tint;
void main(){
    skinUV=(gl_TextureMatrix[0]*gl_MultiTexCoord0).xy;
    tint=gl_Color.rgb;
    vec3 p=(shadowModelViewInverse*(gl_ModelViewMatrix*gl_Vertex)).xyz;
    p+=relativeEyePosition-gbufferModelViewInverse[3].xyz;
    tileUV=captureUV(p);
    vec3 forward=cross(vec3(0.,1.,0.),captureRight());
    float depth=clamp(dot(p,forward),-2.,2.);
    gl_Position=vec4(tileUV*2.-1.,-.80-.075*depth,1.);
}
#else
uniform sampler2D gtexture;
in vec2 skinUV;
in vec2 tileUV;
in vec3 tint;
/* RENDERTARGETS: 0 */
layout(location=0) out vec4 portrait;
const vec4 shadowcolor0ClearColor = vec4(0.0, 0.0, 0.0, 0.0);
const bool shadowcolor0Clear = true;
void main(){
    vec4 skin=texture(gtexture,skinUV);
    if(!captureArea(tileUV)||skin.a<.45) discard;
    portrait=vec4(skin.rgb*tint,1.);
}
#endif
