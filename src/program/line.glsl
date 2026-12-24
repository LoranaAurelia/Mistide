// BASIC_COLOR and LINES only need vertex position and color. Iris
// widens lines, while the same transform also works for triangle fans.
#include "/lib/options.glsl"
#ifdef VERTEX
out vec4 lineTint;
void main(){
    lineTint=gl_Color;
    gl_Position=gl_ProjectionMatrix*(gl_ModelViewMatrix*gl_Vertex);
}
#else
in vec4 lineTint;
/* RENDERTARGETS: 0 */
layout(location=0) out vec4 scene;
void main(){
    scene=lineTint;
#ifdef OVERLAY_CLARITY
    // Leave the vanilla black selection box, fades to zero and depth alone.
    float hi=max(lineTint.r,max(lineTint.g,lineTint.b));
    float lo=min(lineTint.r,min(lineTint.g,lineTint.b));
    float weight=smoothstep(.08,.4,hi-lo);
    scene.rgb=mix(lineTint.rgb,lineTint.rgb/max(.58,hi),weight);
#ifdef MARKER_FILL
    // Keep overlapping translucent areas readable. No cutout alpha test.
    scene.a+=.66*lineTint.a*(1.-lineTint.a)*weight;
#else
    scene.a+=lineTint.a*(1.-lineTint.a)*weight;
#endif
#endif
#ifdef MARKER_TEST
    // Never change coverage, depth or draw order when debugging a mod.
    if(lineTint.a<=0.) discard;
#ifdef MARKER_FILL
    scene=vec4(1.,.36,.04,.72);
#else
    scene=vec4(.04,.98,1.,1.);
#endif
#endif
}
#endif
