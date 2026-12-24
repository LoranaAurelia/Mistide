"""Offline GLSL validation on Windows, using an invisible native WGL context.
Iris-specific uniforms are simulated, not a Minecraft or Vulkan test.
"""
from build import *
import ctypes as C
from ctypes import wintypes as W
import sys

def proc(lib, name, restype, *args):
    fn=getattr(lib,name)
    fn.restype=restype
    fn.argtypes=args
    return fn

P=C.c_void_p
I=C.c_int
U=C.c_uint
S=C.c_char_p
def context(core33=False):
    user=C.WinDLL('user32',use_last_error=True)
    gdi=C.WinDLL('gdi32')
    gl=C.WinDLL('opengl32')
    win=proc(user,'CreateWindowExW',U if C.sizeof(P)==4 else P,U,W.LPCWSTR,W.LPCWSTR,U,I,I,I,I,P,P,P,P)(
        0,'STATIC','',0x80000000,0,0,8,8,None,None,None,None)
    assert win and not proc(user,'IsWindowVisible',I,P)(win)
    dc=proc(user,'GetDC',P,P)(win)
    pfd=C.create_string_buffer(40)
    import struct
    struct.pack_into('HHIBB',pfd,0,40,1,0x24,0,32)
    idx=proc(gdi,'ChoosePixelFormat',I,P,P)(dc,pfd)
    assert idx and proc(gdi,'SetPixelFormat',I,P,I,P)(dc,idx,pfd)
    ctx=proc(gl,'wglCreateContext',P,P)(dc)
    assert ctx and proc(gl,'wglMakeCurrent',I,P,P)(dc,ctx)
    get=proc(gl,'wglGetProcAddress',P,S)
    if core33:
        # The 26.2 client requests 3.3 core, unlike the legacy preview harness.
        create=C.WINFUNCTYPE(P,P,P,P)(get(b'wglCreateContextAttribsARB'))
        core=create(dc,None,(I*7)(0x2091,3,0x2092,3,0x9126,1,0))
        assert core and proc(gl,'wglMakeCurrent',I,P,P)(dc,core)
        proc(gl,'wglDeleteContext',I,P)(ctx)
    info=proc(gl,'glGetString',S,U)
    print(info(0x1F01),info(0x1F02))
    def fn(n,r,*a):
        addr=get(n.encode())
        if not addr: return proc(gl,n,r,*a)
        return C.WINFUNCTYPE(r,*a)(addr)
    return fn

def gl_api(fn):
    make=fn('glCreateShader',U,U)
    shader_src=fn('glShaderSource',None,U,I,P,P)
    compile_shader=fn('glCompileShader',None,U)
    new=fn('glCreateProgram',U)
    attach=fn('glAttachShader',None,U,U)
    link=fn('glLinkProgram',None,U)
    delete_shader=fn('glDeleteShader',None,U)
    def check(kind,ident,flag):
        status=I()
        fn('glGet'+kind+'iv',None,U,U,P)(ident,flag,C.byref(status))
        if not status.value:
            log=C.create_string_buffer(8192)
            fn('glGet'+kind+'InfoLog',None,U,I,P,P)(ident,len(log),None,log)
            raise RuntimeError(log.value.decode('utf8','replace'))
    def program(vs,fs,bind_position=False):
        program_id=new()
        for kind,source in ((0x8B31,vs),(0x8B30,fs)):
            sh=make(kind)
            ptr=S(source.encode())
            shader_src(sh,1,C.byref(ptr),None)
            compile_shader(sh)
            try:
                check('Shader',sh,0x8B81)
            except RuntimeError as err:
                lines=source.splitlines()
                for n in re.findall(r'0\((\d+)\)',str(err))[:4]:
                    i=int(n)-1
                    if 0<=i<len(lines): print(n,lines[i])
                raise
            attach(program_id,sh)
            delete_shader(sh)
        if bind_position:
            fn('glBindAttribLocation',None,U,U,S)(program_id,0,b'iris_Position')
        link(program_id)
        check('Program',program_id,0x8B82)
        return program_id
    return program

def load(files,path):
    def expand(s):
        return re.sub(r'^#include "(/[^"]+)"',lambda m:expand(files['shaders'+m[1]]),s,flags=re.M)
    return expand(files[path])

def variant(files,path,mode):
    src=load(files,path)
    extra=''
    if 'clrwl_gbuffers.fsh' in path:
        extra+='void clrwl_computeFragment(vec4 a,out vec4 b,out vec2 l,out float ao,out vec4 o){b=a;l=vec2(1.);ao=1.;o=vec4(0.);}\n'
    if mode!='lean':
        if path.endswith('.fsh'):
            extra+='#define IRIS_INLINE_GLINT\nbool mc_hasGlint(){return false;}\nvec3 mc_sampleGlint(){return vec3(0.);}\n'
    if mode in ('balanced','quality'):
        src=src.replace('//#define PLAYER_MIRROR','#define PLAYER_MIRROR')
    if mode=='quality':
        src=src.replace('#define CLOUD_LAYERS 1','#define CLOUD_LAYERS 2')
        src=src.replace('shadowMapResolution = 1024;', 'shadowMapResolution = 1536;').replace('shadowDistance = 48.0;', 'shadowDistance = 64.0;')
        for opt in ('WORLD_LAMPS','LENS_DOF','LENS_GLOW','GLASS_LIGHT','LIGHT_MEMORY','FINE_SPILL','ROOM_LIGHTING','CAUSTICS','WATER_SSR','SOFT_PENUMBRA'):
            src=src.replace('//#define '+opt,'#define '+opt)
    if mode=='lens':
        src=src.replace('//#define LENS_DOF','#define LENS_DOF').replace('//#define LENS_GLOW','#define LENS_GLOW')
    if mode=='diagnostic':
        src=src.replace('//#define MARKER_TEST','#define MARKER_TEST')
    if mode=='water_test':
        src=src.replace('//#define WATER_TEST','#define WATER_TEST')
    if mode=='pbr_test':
        src=src.replace('//#define PBR_TEST','#define PBR_TEST')
    if mode in ('lean','unshadowed'):
        src=src.replace('#define TERRAIN_SHADOWS','//#define TERRAIN_SHADOWS')
    if mode=='lean':
        src=src.replace('#define OVERLAY_CLARITY','//#define OVERLAY_CLARITY')
    if mode=='lean':
        src=re.sub(r'^#define (LAB_PBR|HAND_LIGHT|COLOR_SPILL|WATER_RIPPLES|WIND|AURORA|SKY_STARS|MAGIC_GLINT|SOFT_BLOOM|AUTO_EXPOSURE)$','',src,flags=re.M)
    return src.replace('compatibility\n','compatibility\n'+extra,1)

def main():
    files=pack()
    fn=context()
    program=gl_api(fn)
    delete=fn('glDeleteProgram',None,U)
    total=0
    for mode in ('default','balanced','quality','lens','lean'):
        for key in sorted(files):
            if not key.endswith('.vsh'): continue
            try:
                p=program(variant(files,key,mode),variant(files,key[:-3]+'fsh',mode))
                delete(p)
                total+=1
            except Exception:
                print('FAIL',mode,key,flush=True)
                raise
        print(mode,'linked',total,flush=True)
    print('PASS',total,'GLSL pairs; no Iris transforms or game data.')
if __name__=='__main__':
    main()
