"""Render the actual sky functions into one small off-screen GL framebuffer."""
from check import *
import math,struct,zlib

def encode_png(w,h,rgba):
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    scanlines=b''.join(b'\0'+rgba[i*w*4:(i+1)*w*4] for i in reversed(range(h)))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(scanlines))+chunk(b'IEND',b'')

def test():
    files=pack()
    fn=context()
    renderer=gl_api(fn)
    w,h=480,218
    W,H=w*2,h*3
    F=C.c_float
    tex,fb=U(),U()
    fn('glGenTextures',None,I,P)(1,C.byref(tex))
    fn('glBindTexture',None,U,U)(3553,tex)
    fn('glTexImage2D',None,U,I,I,I,I,I,U,U,P)(3553,0,32856,W,H,0,6408,5121,None)
    fn('glGenFramebuffers',None,I,P)(1,C.byref(fb))
    fn('glBindFramebuffer',None,U,U)(36160,fb)
    fn('glFramebufferTexture2D',None,U,U,U,U,I)(36160,36064,3553,tex,0)
    assert fn('glCheckFramebufferStatus',U,U)(36160)==36053
    vs='#version 330 compatibility\nout vec2 coord;void main(){coord=gl_Vertex.xy;gl_Position=gl_Vertex;}'
    common=load(files,'shaders/lib/base.glsl')+'\n'+load(files,'shaders/lib/sky.glsl')
    fs='#version 330 compatibility\n#define OVERWORLD\n'+common.replace('#define CLOUD_LAYERS 1','#define CLOUD_LAYERS 2')+"""
in vec2 coord;
uniform int mode;
out vec4 color;
void main(){
    vec3 d=unit(vec3(coord.x*1.15,.46+coord.y*.46,-1.));
    color=vec4(mode==5?endSky(d):cloudSky(d),1.);
    if(mode==6)color=vec4(vec3(auroraEnvelope(frameTimeCounter)),1.);
}
"""
    prog=renderer(vs,fs)
    fn('glUseProgram',None,U)(prog)
    def loc(n):return fn('glGetUniformLocation',I,U,S)(prog,n.encode())
    def setf(n,x):fn('glUniform1f',None,I,F)(loc(n),x)
    def seti(n,x):fn('glUniform1i',None,I,I)(loc(n),x)
    def set3(n,*v):fn('glUniform3f',None,I,F,F,F)(loc(n),*v)
    fn('glUniformMatrix4fv',None,I,I,U,P)(loc('gbufferModelViewInverse'),1,0,(F*16)(*[1. if i%5==0 else 0. for i in range(16)]))
    setf('frameTimeCounter',46.)
    set3('fogColor',.69,.78,.9)
    begin=fn('glBegin',None,U)
    vertex=fn('glVertex2f',None,F,F)
    end=fn('glEnd',None)
    err=fn('glGetError',U)
    assert err()==0,'initialization'
    for i,(day,time,sun,rain) in enumerate(((2,6000,.9,0),(5,12000,.025,0),(3,18000,-.83,0),(4,5000,.8,1),(13,18000,-.94,0),(2,500,.0,0))):
        seti('worldDay',day)
        seti('worldTime',time)
        seti('moonPhase',day%8)
        setf('moonSoft',.5+.5*math.cos(day%8*math.pi/4))
        setf('frameTimeCounter',46. if i==4 else 260.)
        seti('mode',i)
        setf('sunAngle',time/24000.)
        set3('sunPosition',.24,sun,-math.sqrt(1.-sun*sun))
        setf('rainStrength',rain)
        fn('glViewport',None,I,I,I,I)(i%2*w,(2-i//2)*h,w,h)
        assert err()==0,'uniforms'
        begin(7)
        for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)):
            vertex(x,y)
        end()
        assert err()==0,'draw'
    raw=C.create_string_buffer(W*H*4)
    fn('glReadPixels',None,I,I,I,I,U,U,P)(0,0,W,H,6408,5121,raw)
    assert fn('glGetError',U)()==0
    assert max(raw.raw[1::4])>175 and min(raw.raw[1::4])<60
    png=encode_png(W,H,raw.raw)
    # Keep the observer, sun and smoothed moon identical. Replay the server
    # date jumps both during and outside an aurora. Recompile for each switch.
    def render(day,t,mode=2):
        fn('glViewport',None,I,I,I,I)(0,0,w,h)
        seti('worldDay',day)
        seti('moonPhase',day%8)
        seti('worldTime',18000)
        setf('moonSoft',.5)
        setf('sunAngle',.75)
        set3('sunPosition',.24,-.94,-.24)
        setf('frameTimeCounter',t)
        seti('mode',mode)
        begin(7)
        for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)):vertex(x,y)
        end()
        fn('glReadPixels',None,I,I,I,I,U,U,P)(0,0,w,h,6408,5121,raw)
        assert err()==0
        return raw.raw[:w*h*4]
    for t in (0,25,46,138,260,449.99,3599.99):
        reference=render(1657,t)
        for day in (1658,1659,1660,1661,1662,1657):assert render(day,t)==reference,(day,t)
    times=(0,12,25,38,80,124,138,152,449.99,450,3599.99)
    levels=[render(1657,t,6)[0] for t in times]
    assert all(abs(a-b)<=1 for a,b in zip(levels,[0,0,128,255,255,255,128,0,0,0,0]))
    print('PASS 42 jump comparisons, envelope',levels)
    cycle=[render(1657,t) for t in (46.,260.)]
    for toggle in ('always','off'):
        custom=fs.replace('//#define AURORA_ALWAYS','#define AURORA_ALWAYS') if toggle=='always' else fs.replace('#define AURORA\n','')
        prog=renderer(vs,custom)
        fn('glUseProgram',None,U)(prog)
        fn('glUniformMatrix4fv',None,I,I,U,P)(loc('gbufferModelViewInverse'),1,0,(F*16)(*[1. if i%5==0 else 0. for i in range(16)]))
        set3('fogColor',.69,.78,.9)
        for i,t in enumerate((46.,260.)):
            other=render(1662,t)
            changed=sum(x!=y for x,y in zip(other,cycle[i]))
            assert (changed>1000 if (toggle=='always')==bool(i) else changed==0),(toggle,t,changed)
            print('PASS',toggle,t,'changed channels vs cycle',changed)
    dest=ROOT/'reports'/('sky-'+hashlib.sha256(png).hexdigest()[:8]+'.png')
    save_new(dest,png,True)
if __name__=='__main__':test()
