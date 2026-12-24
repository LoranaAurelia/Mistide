uniform sampler2D depthtex1;
#ifdef WATER_SSR
uniform sampler2D colortex7;
vec3 traceShore(vec3 start,vec3 ray,vec3 miss){
    // Track the first front-to-back crossing only. Do not march through
    // silhouettes and pick a second surface behind a pier or an embankment.
    float stepLen=.14;
    vec3 p=start;
    for(int i=0;i<12;i++){
        vec3 prev=p;
        p+=ray*stepLen;
        vec4 clip=gbufferProjection*vec4(p,1.);
        if(clip.w<.1) break;
        vec2 uv=clip.xy/clip.w*.5+.5;
        float edge=min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y));
        if(edge<.005) break;
        float depth=textureLod(depthtex1,uv,0.).r;
        if(depth<.999999 && rayAt(uv,depth).z>p.z){
            for(int k=0;k<3;k++){
                vec3 mid=.5*(prev+p);
                vec4 cp=gbufferProjection*vec4(mid,1.);
                vec2 q=cp.xy/cp.w*.5+.5;
                float d=textureLod(depthtex1,q,0.).r;
                if(d<.999999 && rayAt(q,d).z>mid.z){
                    p=mid;
                    uv=q;
                    depth=d;
                }else prev=mid;
            }
            float z=max(0.,-rayAt(uv,depth).z);
            float error=abs(z+p.z);
            float confidence=1.-smoothstep(.025+.065*stepLen,.12+.21*stepLen,error);
            vec4 hit=textureLod(colortex7,uv,0.);
            if(hit.a<.06 || hit.a>.94 || confidence<=0.)return miss;
            float expected=.08+.84*z/(z+8.);
            confidence*=1.-smoothstep(.012,.064,abs(hit.a-expected));
            confidence*=smoothstep(.04,.24,length(p-start));
            confidence*=smoothstep(.01,.105,min(min(uv.x,uv.y),min(1.-uv.x,1.-uv.y)));
            return mix(miss,hit.rgb,.84*confidence);
        }
        stepLen*=1.38;
    }
    return miss;
}
#endif
vec4 surfaceWater(vec3 vp,vec3 world,vec3 N,vec3 tint){
    vec2 uv=gl_FragCoord.xy/vec2(viewWidth,viewHeight);
    float bed=texture(depthtex1,uv).r;
    float path=max(0.,length(rayAt(uv,bed))-length(vp));
    // The opaque surface behind a waterfall may be across the room.
    // It cannot tell us how thick the sheet of moving water is.
    float side=1.-smoothstep(.20,.79,abs(N.y));
    path=mix(path,min(path,1.40),side);
    float absorb=1.-exp2(-min(path,120.)*.195/WATER_CLARITY);
    vec2 p=world.xz+cameraPosition.xz;
    float time=frameTimeCounter;
    float flow=0.;
    vec3 sideSlope=vec3(0.);
#ifdef WATER_RIPPLES
    if(side>.001){
        float u=dot(world.xz+cameraPosition.xz,abs(N.zx));
        float y=world.y+cameraPosition.y+time*1.32;
        flow=sin(u*13.+1.3*sin(y*2.3))*.58+sin(u*27.-y*3.7)*.42;
        sideSlope=vec3(abs(N.z)*flow,.42*sin(y*5.+u*2.),abs(N.x)*flow)*(.055*side);
    }
#endif
    vec2 slope=vec2(0.);
#ifdef WATER_RIPPLES
    float a=dot(p,vec2(1.25,2.08))+.97*time;
    float b=dot(p,vec2(-2.81,1.46))-1.13*time;
    slope=vec2(cos(a)+.65*sin(b),sin(b)+.5*cos(a))*.039;
    slope+=vec2(sin(p.x*6.+b+time),cos(p.y*7.+a))*.015;
    if(rainStrength>.02 && vLight.y>.81){
        vec2 cell=floor(p*2.);
        vec2 r=fract(p*2.)-.5;
        float wave=fract(time*1.47+hash21(cell));
        slope+=rainStrength*(1.-snowBlend)*r*.49*(1.-wave)*exp2(-420.*pow2(length(r)-wave*.5));
    }
    slope*=1.-smoothstep(24.,100.,length(vp));
#endif
    vec3 n=unit(N+vec3(slope.x,0.,slope.y)*abs(N.y)+sideSlope);
    vec3 v=unit(world);
    vec3 r=reflect(v,n);
    float grazing=sat(1.-abs(dot(n,v)));
    float fresnel=.035+.64*pow5(grazing)+.24*grazing*grazing;
    fresnel=mix(fresnel,min(.21,fresnel+.036),side);
    float warm=smoothstep(.35,.85,tint.g/max(.03,tint.b));
    vec3 shallow=mix(vec3(.146,.404,.584),vec3(.077,.719,.748),warm);
    shallow=mix(shallow,clamp(tint*1.23,vec3(.025),vec3(.87)),.27);
    vec3 deep=mix(vec3(.047,.141,.262),vec3(.031,.229,.382),warm);
    vec3 water=mix(shallow,deep,absorb);
    water=mix(water,vec3(.32,.60,.74)+.078*flow,side*.58);
    float day=dayFactor();
    float skyOpen=smoothstep(.06,.98,vLight.y);
    float vis=terrainLight(world,N,sunDir().y>=0.?sunDir():-sunDir());
    vec3 lit=vec3(.33+.67*day*skyOpen*mix(.51,1.,vis))+.49*vLight.x*vec3(1.,.8,.59)*LAMP_GAIN+.43*heldLamp(length(vp));
    vec3 reflection=mix(vec3(.112,.17,.235),fogTint(r)*(.98-.38*sat(r.y)),skyOpen);
    reflection+=vec3(.10,.145,.18)*sat(.48+6.*dot(slope,v.xz))*skyOpen*day;
#if defined(END_SKY) || defined(NETHER)
    reflection=fogTint(r);
#endif
#ifdef WATER_SSR
    if(side<.01 && isEyeInWater==0 && r.y>.005){
        vec3 shore=traceShore(vp,mat3(gbufferModelView)*r,reflection);
        reflection=mix(reflection,shore,smoothstep(.005,.065,r.y));
    }
#endif
#ifdef CAUSTICS
    float pattern=sin(p.x*4.+sin(p.y*3.+time))+cos(p.y*5.+sin(p.x*3.+time*.7));
    water+=vec3(.087,.17,.175)*pow2(sat(1.-abs(pattern)*4.))*(1.-absorb)*skyOpen*day*vis;
#endif
    float light=pow(sat(dot(r,sunDir())),260.)*day*(1.-rainStrength)*skyOpen*vis;
    // Unpremultiply before hardware blending so a shallow surface doesn't
    // attenuate the reflection twice. The riverbed still shows through.
    if(isEyeInWater==1) fresnel*=.20;
    float density=mix(mix(.16,.94,absorb),.43+.063*flow,side);
    float waterWeight=(1.-fresnel)*(isEyeInWater==1?.19:density);
    float alpha=clamp(waterWeight+fresnel,.16,.99);
    vec3 c=(water*lit*waterWeight+reflection*fresnel+light*vec3(.29,.27,.25))/alpha;
    return vec4(mist(c,world,skyOpen),alpha);
}
