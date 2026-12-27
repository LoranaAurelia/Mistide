#include "/lib/material.glsl"
#include "/lib/daylight.glsl"
uniform sampler2D normals;
uniform sampler2D specular;
#ifdef PLAYER_MIRROR
#if defined(LAB_PBR) && defined(OVERWORLD) && defined(TERRAIN_SHADOWS) && defined(BLOCKS) && !defined(FLUID)
#define CAPTURE_PLAYER
#include "/lib/mirror.glsl"
uniform sampler2D shadowcolor0;
vec4 nearReflection(vec3 pos,vec3 face,vec3 mappedNormal,float gloss){
    float fade=(1.-smoothstep(1.6,4.8,length(pos)))*smoothstep(.57,.955,gloss);
    if(fade<.001 || isEyeInWater!=0)return vec4(0.);
    vec3 forward=cross(vec3(0.,1.,0.),captureRight());
    vec3 origin=pos+relativeEyePosition;
    vec3 mirrorN=unit(mix(face,mappedNormal,mix(.24,.068,gloss)));
    vec3 ray=reflect(unit(pos),mirrorN);
    float toward=-dot(ray,forward);
    if(toward<.18 || dot(origin,forward)<.04)return vec4(0.);
    float t=dot(origin,forward)/toward;
    vec2 uv=captureUV(origin+t*ray);
    if(!captureArea(uv))return vec4(0.);
    vec4 capture=textureLod(shadowcolor0,uv,0.);
#ifndef ROOM_LIGHTING
    // The balanced preset smooths the lower-resolution capture.
    vec2 stepUV=vec2(1.2,0.)/vec2(textureSize(shadowcolor0,0));
    capture=.4*capture+.15*(textureLod(shadowcolor0,uv+stepUV,0.)+
        textureLod(shadowcolor0,uv-stepUV,0.)+textureLod(shadowcolor0,uv+stepUV.yx,0.)+
        textureLod(shadowcolor0,uv-stepUV.yx,0.));
    fade*=.62;
#endif
    return vec4(capture.rgb/max(capture.a,.01),fade*sat(capture.a)*MIRROR_GAIN);
}
#endif
#endif

// Single shared surface evaluation for terrain, hands, mobs and Colorwheel.
// Base color is display encoded. Work in approximate linear light for specular.
vec3 shade(vec4 base,vec2 coord,vec2 light,vec3 normal,vec4 tangent,vec3 pos,int id,out vec3 emitter){
    vec3 n=unit(normal);
    vec3 view=unit(-pos);
    vec3 albedo=base.rgb*base.rgb;
    float dist=length(pos);
    vec4 spec=vec4(0.);
    float ao=1.;
#ifdef LAB_PBR
    vec4 mapped=texture(normals,coord);
    spec=texture(specular,coord);
    vec3 t=unit(tangent.xyz-dot(tangent.xyz,n)*n);
    if(dot(t,t)>.5 && abs(tangent.w)>.01){
        vec2 xy=clamp((mapped.rg*255.-127.)/128.,vec2(-1.),vec2(1.));
        float z=sqrt(max(.0001,1.-dot(xy,xy)));
        vec3 mappedN=unit((t*xy.x+cross(n,t)*sign(tangent.w)*xy.y)*PBR_RELIEF+n*z);
        n=unit(mix(n,mappedN,1.-.70*smoothstep(15.,58.,dist)));
    }
    ao=mix(.48,1.,mapped.b);
#if defined(PBR_TEST) && defined(BLOCKS) && !defined(FLUID)
    emitter=vec3(0.);
    float slope=sat(3.*length(mapped.rg-vec2(.5)));
    return max(vec3(.055),vec3(spec.r,spec.g,slope));
#endif
#endif
    Material m=materialFromSpecularMap(albedo,spec);
    if(dot(spec,spec)<.00001) m.f0=vec3(.04);
    bool metal=m.metalID!=0u;
    if(m.metalID>=1u&&m.metalID<=8u){
        vec3 eta;
        mat3x2 nk=getMetalN_K(m.metalID);
        eta=vec3(nk[0],nk[1].x);
        vec3 k=vec3(nk[1].y,nk[2]);
        m.f0=((eta-1.)*(eta-1.)+k*k)/((eta+1.)*(eta+1.)+k*k);
    }
    float block=sat(light.x);
    float sky=sat(light.y);
    float daylight=dayFactor();
    vec3 sun=sunDir();
    vec3 L=sun.y>0.?sun:-sun;
    float direct=smoothstep(.48,.985,sky)*(1.-rainStrength*.78);
    float ndl=dot(n,L);
    float lambert=max(ndl,0.)+m.sss*.35*max(-ndl,0.);
    vec3 key=mix(vec3(.153,.209,.31)*(.65+.35*moonLight()),vec3(1.,.974,.936),daylight);
    key=mix(key,weatherTint(),(1.-smoothstep(.03,.26,abs(sun.y)))*.76);
    // Keep daylight and the cave slider independent. Facets remain legible
    // without a sun vector or any lightmap contribution underground.
    float up=clamp(n.y,-1.,1.);
    float facet=.98+.15*up-.075*abs(n.x);
    // Keep the cave floor steady as the first few steps of block light
    // arrive. Fading it with raw block light caused a dark ring around lamps.
    float sheltered=1.-smoothstep(.0,.66,sky);
    float visibility=1.;
#ifdef OVERWORLD
    if(direct>.001)visibility=terrainLight(pos,unit(normal),L);
    // Suppress horizon flips when Iris switches between sun and moon.
    direct*=visibility*smoothstep(.006,.16,abs(sun.y));
#endif
    vec3 ambient=vec3(.924,.975,1.062)*mix(.172,CAVE_LIGHT*facet,sheltered);
#ifdef OVERWORLD
    // Cooler reflected skylight in stone interiors, neutral near lamps.
    float cool=sheltered*(1.-smoothstep(.16,.84,block));
    ambient*=mix(vec3(1.),vec3(.963,1.043,1.215),cool);
#endif
    ambient+=sky*mix(vec3(.109,.129,.171),vec3(.329,.367,.422),daylight)*(.86+.14*up);
    ambient*=mix(.89,1.,visibility);
    float wet=0.;
#if defined(NETHER)
    ambient=(vec3(.403,.343,.351)+fogTint(n)*.37)*facet;
    direct=0.;
#elif defined(END_SKY)
    ambient=vec3(.636,.618,.702)+n.y*.102;
    direct=0.;
#elif defined(MINING)
    ambient=max(ambient,vec3(.405,.429,.46)*facet);
    direct*=.28;
#elif defined(SPACE)
    ambient=vec3(.36,.398,.464)+sky*.16;
    direct=sky;
    key=vec3(.91,.945,1.);
#elif defined(OTHER_WORLD)
    ambient=mix(ambient,vec3(.49)+fogColor*.22,.28);
    direct*=.35;
#else
    wet=wetness*(1.-snowBlend)*smoothstep(.86,1.,sky)*smoothstep(.46,.98,n.y)*(1.-m.porosity*.48);
#endif
    // Block light is concentrated near emitters. Avoid washing out the
    // daylit surface by adding three brightness terms in display space.
    float falloff=block*(.23+.77*block);
    float skylit=daylight*sky*mix(.25,1.,visibility)*(1.-.55*rainStrength);
    vec3 lampHue=mix(vec3(.96,.922,.869),vec3(1.,.834,.662),smoothstep(.32,.95,block));
#ifdef OVERWORLD
    lampHue=mix(vec3(.935,.929,.96),vec3(1.,.839,.667),smoothstep(.28,.84,block));
    lampHue=mix(lampHue,vec3(1.,.902,.785),smoothstep(.87,1.,block));
#endif
    vec3 lamp=lampHue*falloff*.845*LAMP_GAIN*(1.-.50*skylit);
#ifdef OVERWORLD
    // Shape mid/high block-light levels, retaining the unlit floor. Use
    // the lightmap so a hanging lantern still lights the floor out of view.
    float pool=smoothstep(.48,.94,block)*(1.-.86*skylit)*LAMP_POOL;
    lamp+=lampHue*vec3(1.,.90,.82)*pool*(.162+.078*sheltered)*LAMP_GAIN;
#endif
    vec3 hand=heldLamp(dist)*(.70+.30*sat(dot(n,view)))*(1.-.42*skylit);
    vec3 baseLight=ambient+key*direct*lambert*.563;
    vec3 lamps=lamp+hand*.94;
    vec3 irradiance2=baseLight*baseLight+lamps*lamps+.42*lamps*baseLight;
    float local=sourceMask(id,base.rgb);
    vec3 E=typeColor(id)*local;
    emitter=clamp(E+base.rgb*m.emission,0.,1.);
    vec3 diffuse=albedo*irradiance2*ao*(1.-.14*wet);
    if(metal) diffuse*=.11;
    vec3 specLight=vec3(0.);
    if(metal||spec.r>.015||wet>.03){
        // GGX / Schlick, widen distant highlights to keep 16x surfaces stable.
        float a=clamp(m.roughness*(1.-wet*.54)+.09*smoothstep(10.,45.,dist),.105,1.);
        float a2=a*a;
        vec3 h=unit(view+L);
        float nv=max(.03,abs(dot(n,view)));
        float nl=sat(ndl);
        float nh=sat(dot(n,h));
        float D=a2/(3.14159*pow2(nh*nh*(a2-1.)+1.));
        float g=(a+1.)*(a+1.)*.125;
        float vis=1./(4.*mix(nv,1.,g)*mix(nl,1.,g));
        vec3 fres=mix(m.f0,vec3(1.),pow5(1.-sat(dot(view,h))));
        vec3 env=mix(m.f0,vec3(1.),pow5(1.-nv));
        vec3 hemi=mix(vec3(.48,.42,.39),vec3(.84,.942,1.),sat(reflect(-view,n).y*.75+.41));
        specLight=fres*min(1.45,nl*D*vis)*key*direct*.64;
        specLight+=env*(ambient*hemi+lamp*.42+hand*.66)*ao*(metal?.87:.58)*(1.-.64*a);
#if defined(OVERWORLD) && defined(BLOCKS) && !defined(FLUID)
        // A thin sky sheen on exposed paving. Keep porous and grassy
        // surfaces matte and leave the polished material response alone.
        if(wet>.03 && !metal){
            float chroma=max(base.r,max(base.g,base.b))-min(base.r,min(base.g,base.b));
            float coat=wet*ao*(1.-smoothstep(.08,.26,chroma))*(1.-smoothstep(.25,.65,spec.r));
            specLight+=coat*pow2(1.-nv)*(.048*ambient*hemi+.023*lamp);
        }
#endif
#if defined(LAB_PBR) && defined(BLOCKS) && !defined(FLUID)
        // Keep the stone matrix matte. Smoothness and reflectance come
        // from the material, so the same path works with non-ore packs.
        float polished=smoothstep(.42,.90,spec.r)*(1.-smoothstep(12.,36.,dist));
        float gain=polished*PBR_GAIN*ao;
        if(gain>.001){
            vec3 reflected=reflect(-view,n);
            // Approximate a finite held light below the eye. A broader
            // lobe on rough surfaces prevents single-pixel sparkles.
            vec3 grip=mat3(gbufferModelViewInverse)*vec3(.32,-.32,-.20);
            vec3 toHand=unit(grip-pos);
            float nhLocal=sat(dot(n,unit(view+toHand)));
            float lampLobe=exp2((nhLocal-1.)*mix(14.,82.,polished));
            float edge=pow5(1.-nv);
            float facing=smoothstep(-.42,.66,reflected.y);
            float facetBand=exp2(-8.*abs(reflected.y-.23));
            // Concentrate the response into individual facets. Suppress
            // the flat ambient approximation where a polished lobe replaces it.
            specLight*=1.-.48*sat(gain)*(1.-.70*direct);
            vec3 indirect=ambient*ambient*(.07+.82*facing+1.74*facetBand);
            indirect+=lamp*(.07+1.48*facetBand+.21*facing);
            vec3 highlight=mix(hand,vec3(luma(hand)),.29);
            indirect+=highlight*(.05+5.4*lampLobe*sat(dot(n,toHand)));
            indirect+=key*direct*exp2(-22.*(1.-sat(dot(reflected,L))))*1.35;
            vec3 albedoTint=metal?vec3(1.):mix(vec3(1.),unit(base.rgb)*1.4,.24);
            specLight+=env*indirect*albedoTint*gain*(metal?.40:1.);
#ifdef MATERIAL_TARGET
            vec3 viewN=unit(mat3(gbufferModelView)*n);
            float amount=polished*ao*(metal?.61:mix(sat(luma(m.f0)*1.72),.84,edge));
            // Alpha 1 is reserved for stained glass after the opaque resolve.
            surfaceReflection=vec4(viewN*.5+.5,min(.96,sat(amount)));
#endif
        }
#endif
    }
    vec3 color=sqrt(max(diffuse+specLight,vec3(0.)));
#if defined(LAB_PBR) && defined(BLOCKS) && !defined(FLUID)
    if(id==1033){
        // Ore mask from the actual material map. A missing specular texture
        // and the matte stone host both give zero weight.
        float mask=smoothstep(.012,.060,spec.g)*smoothstep(.36,.51,spec.r);
        float lift=ORE_LIFT*mask*(1.-smoothstep(.37,.90,luma(color)));
        color+=base.rgb*lift*(1.-clamp(color,0.,1.));
    }
#endif
#ifdef CAPTURE_PLAYER
    if(spec.r>.57 && dist<4.8 && local<.02){
        vec4 reflectedPlayer=nearReflection(pos,unit(normal),n,spec.r);
        vec3 fill=clamp(ambient+lamps*.53+key*direct*.38,vec3(.32),vec3(1.));
        vec3 imageColor=reflectedPlayer.rgb*fill*mix(vec3(1.),base.rgb,.17);
        color=mix(color,imageColor,reflectedPlayer.a);
    }
#endif
    // Lift the toe on dark rock, preserving true black and bright emissive pixels.
    color+=.031*color/(color+.047)*(1.-smoothstep(.12,.32,luma(color)))*sheltered;
    float selfLight=max(m.emission,local);
    color=mix(color,base.rgb*(1.+.105*selfLight),selfLight);
    color+=emitter*.044;
#ifdef NETHER
    // Preserve differences between glowing seams and cooler crust on lava
    // lakes. A screen-filling source needs much less secondary bloom.
    if(id==1022){
        color=mix(color,base.rgb*vec3(1.01,.93,.86),.84);
        emitter*=.30+.26*smoothstep(.40,.89,base.g);
    }
#endif
#ifdef OVERWORLD
    if(id==1011) color=mix(color,vec3(1.06,.938,.775),.44*smoothstep(.46,.92,base.g));
    // A very short, cool air perspective, never applied to open sky or water.
    if(isEyeInWater==0){
        float veil=.13*sheltered*smoothstep(5.,32.,dist)*(1.-selfLight);
        color=mix(color,vec3(.164,.218,.322),veil);
    }
#endif
    return mist(color,pos,sky);
}
