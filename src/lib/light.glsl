vec3 typeColor(int id){
    if(id==4002||id==1015||id==1016||id==1028) return vec3(.22,.75,1.);
    if(id==4003||id==1030) return vec3(.77,.89,1.);
    if(id==4004||id==1017) return vec3(1.,.20,.135);
    if(id==4005||id==1018||id==1021||id==1032) return vec3(.81,.52,1.);
    if(id==1020) return vec3(.46,1.,.76);
    if(id==1022||id==1027||id==1011) return vec3(1.,.395,.123);
    return vec3(1.,.706,.395);
}
float sourceMask(int id, vec3 tex){
    float hi=max(max(tex.r,tex.g),tex.b);
    if(id==1035) return .84*smoothstep(.09,.38,tex.r-tex.g)*smoothstep(.48,.85,tex.r);
    if(id==1011||id==1022||id==1021||id==1029) return .78;
    if(id==1012||(id>=1013&&id<=1020)||id==1027||id==1028||(id>=1030&&id<=1032))
        return smoothstep(.40,.89,hi);
    return 0.;
}
uniform int heldItemId, heldItemId2, heldBlockLightValue, heldBlockLightValue2;
vec3 heldLamp(float distanceToEye){
#ifdef HAND_LIGHT
    float a=max(float(heldBlockLightValue),heldItemId>=4001 && heldItemId<=4005 ? 10. : 0.);
    float b=max(float(heldBlockLightValue2),heldItemId2>=4001 && heldItemId2<=4005 ? 10. : 0.);
    float bright=max(a,b);
    vec3 tint=(typeColor(heldItemId)*a+typeColor(heldItemId2)*b)/max(1.,a+b);
    // Keep a dim cool lamp useful beyond arm's length. Smooth both ends,
    // without squaring away the middle of the falloff.
    float radius=max(1.,min(14.,bright*.72+3.));
    float reach=1.-smoothstep(.35,radius,distanceToEye);
    float strength=bright*.040+.113*smoothstep(1.,10.,bright);
    return tint*HAND_GAIN*strength*reach;
#else
    return vec3(0.);
#endif
}
// Both paths return a bounded contribution for screen blending. The
// standalone program receives the strength in alpha on Iris 26.2.
vec3 glintEnergy(vec3 raw){
    vec3 sheen=clamp(raw,vec3(0.),vec3(1.));
#ifdef MAGIC_GLINT
    float t=.5+.5*sin(frameTimeCounter*1.41+gl_FragCoord.x*.009+gl_FragCoord.y*.007);
    sheen=max(sheen.r,max(sheen.g,sheen.b))*mix(vec3(.82,.58,1.),vec3(.44,.905,1.),t);
#endif
    return sheen*sheen*pow2(GLINT_GAIN);
}
