vec2 breeze(int id,vec3 position,vec2 uv,vec2 middle){
#ifdef WIND
#if defined(SPACE)
    return vec2(0.);
#endif
    if(id<1004||id>1009) return vec2(0.);
    float top=1.-step(middle.y,uv.y);
    float flex=id==1004?.5+.5*top:id==1005?.5*top:id==1009?.26:id==1007||id==1008?1.-top:top;
    float t=frameTimeCounter;
    vec2 w=position.xz+cameraPosition.xz;
    float gust=.58+.27*sin(dot(w,vec2(.118,.066))-t*.75);
    float a=dot(w,vec2(.61,.37))-t*1.53;
    float s=sin(a)+.21*sin(1.7*a+t);
    return vec2(s,.37*s+.24*cos(a*.86))*flex*.044*WIND_AMOUNT*gust*(1.+rainStrength*.51)
           *(1.-smoothstep(35.,76.,length(position)));
#else
    return vec2(0.);
#endif
}
