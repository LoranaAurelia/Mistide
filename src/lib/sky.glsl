// A two-scale cloud deck. No raymarch; directions are fixed in world space.
float starField(vec3 d){
    vec2 p=d.xz/(1.06+d.y)*365.;
    vec2 c=floor(p);
    float h=hash21(c);
    vec2 s=fract(p)-.21-.58*vec2(fract(h*98.),fract(h*335.));
    float w=clamp(length(fwidth(p)),.15,1.0);
    float spark=1.-smoothstep(.0,.11+.42*w,length(s));
    return spark*smoothstep(.979,1.,h)*(.77+.15*sin(frameTimeCounter*1.6+260.*h));
}
float starBand(vec3 d){
    float across=dot(d,normalize(vec3(.42,-.83,-.34)));
    vec2 p=d.xz/(1.07+max(-.24,d.y));
    float drift=noise2(p*8.);
    float dust=noise2(p*46.)*.52+noise2(p*132.)*.28+noise2(p*279.)*.20;
    float w=abs(across+.079*(drift-.5)+.046*(dust-.5));
    float core=exp2(-29.*w)*(.21+.79*noise2(p*19.));
    return (core+.69*exp2(-w*8.))*dust*(.36+.83*drift);
}
vec3 endSky(vec3 d,float spark){
    vec3 c=endGradient(d);
#ifdef SKY_STARS
    vec3 star=spark*vec3(.57,.51,.78)+starBand(d)*vec3(.49,.302,.613);
    c+=star*smoothstep(-.06,.34,d.y)*STAR_GAIN;
#endif
    return c;
}
vec3 endSky(vec3 d){return endSky(d,starField(d));}
// A server can advance several world days while displaying the same night.
// Eight cycles fit the 3600 s Iris clock without locking to vanilla days.
float auroraEnvelope(float t){
#ifdef AURORA_ALWAYS
    return 1.;
#else
    float clockLocal=mod(t,450.);
    return smoothstep(12.,38.,clockLocal)*(1.-smoothstep(124.,152.,clockLocal));
#endif
}
vec3 cloudSky(vec3 d){
    vec3 sun=sunDir();
    float h=sat(d.y);
    float day=dayFactor();
    float twilight=(1.-smoothstep(.03,.34,abs(sun.y)))*(1.-rainStrength);
    float sunView=sat(dot(d,sun));
    vec3 peach=mix(vec3(.966,.526,.379),weatherTint(),.38);
    vec3 c=airGradient(d,fogTint(d),sun,day,twilight,sunView,peach);
#ifdef SKY_STARS
    vec3 night=starField(d)*vec3(.77,.81,.96)+starBand(d)*vec3(.305,.219,.464)*mix(1.,.63,moonLight());
    c+=night*(1.-day)*(1.-rainStrength)*STAR_GAIN*smoothstep(.015,.26,h);
#endif
    vec2 p=d.xz/(h+.141);
#if CLOUD_LAYERS == 2
    // Compute the footprint before the split at the horizon.
    float footprint=length(fwidth(p))*1.94;
#endif
    if(d.y<=0.)return c;
    float time=frameTimeCounter;
#ifdef AURORA
    float strength=auroraEnvelope(time)*smoothstep(.06,.38,-sun.y)*(1.-rainStrength);
    if(strength>.0001){
        float phase=TAU*(time/120.);
        float x=d.x*3.3+sin(d.z*4.+phase)*.20;
        float ribbon=h-.33-.091*sin(3.1*x+phase)-.105*d.z;
        float rays=.51+.49*noise2(vec2(27.*x+sin(phase),4.+cos(phase)));
        float light=smoothstep(-.052,.012,ribbon)*exp2(-max(ribbon,0.)*11.);
        c+=mix(vec3(.059,.44,.335),vec3(.31,.151,.49),smoothstep(-1.55,1.55,x+ribbon*2.))*light*rays*strength;
    }
#endif
    vec2 q=p*1.94+time*vec2(.008,.002);
    mat2 rot=mat2(.8,.6,-.6,.8);
    float low=noise2(q);
    float mid=noise2(rot*q*2.41);
    float fine=noise2(q*5.54);
    float detail=noise2(rot*q*13.7);
    float n=.49*low+.25*mid+.16*fine+.10*detail;
#if CLOUD_LAYERS == 2
    n+=(noise2(q*32.+detail)-.5)*.065*(1.-smoothstep(.014,.045,footprint));
    n+=(noise2(rot*q*68.)-.5)*.029*(1.-smoothstep(.005,.02,footprint));
#endif
    float edge=n-.554+.185*rainStrength-.067*(1.-day);
    float profile=smoothstep(.015,.20,h);
    vec3 lit=mix(vec3(.262,.307,.433),vec3(.984,.986,1.),day);
    lit=mix(lit,peach,twilight*(.42+.43*sunView));
    vec3 shade=mix(vec3(.075,.109,.197),vec3(.618,.707,.848),day);
    float cover=noise2(q+sun.xz*.12+vec2(.09,.03));
    float billow=sat(.36+1.75*(cover-low)+.45*(.5-fine)+.28*(.5-detail)+edge*1.44);
    vec3 cloud=mix(lit,shade,billow);
    cloud=mix(cloud,shade*mix(vec3(.56,.65,.77),vec3(.99,1.,1.05),snowBlend),rainStrength*(.3+.66*billow));
#if CLOUD_LAYERS == 2
    vec2 wisp=vec2(p.x+p.y*.42,p.y*6.+p.x*1.4+.7*low)+time*.003;
    float veil=smoothstep(.52,.83,noise2(wisp)*.63+noise2(wisp*2.31)*.37);
    c=mix(c,lit,.23*veil*profile);
#endif
    return mix(c,cloud,smoothstep(-.052,.059,edge)*profile*.965);
}
