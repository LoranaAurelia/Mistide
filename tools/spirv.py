"""Compile Iris-discovered Vulkan shaders via the local LWJGL shaderc library."""
from check import *

def verify(sources,lib,work):
    jar=next((lib/'org/lwjgl/lwjgl-shaderc').glob('*/*-natives-windows.jar'))
    dll=ROOT/'.checks'/'shaderc.dll'
    with zipfile.ZipFile(jar) as z: data=z.read('windows/x64/org/lwjgl/shaderc/shaderc.dll')
    if not dll.exists():
        with dll.open('xb') as f:f.write(data)
    if data!=dll.read_bytes(): raise ValueError('cached compiler mismatch')
    api=C.CDLL(str(dll))
    def fun(name,r,*a):return proc(api,'shaderc_'+name,r,*a)
    compiler=fun('compiler_initialize',P)()
    opts=fun('compile_options_initialize',P)()
    fun('compile_options_set_target_env',None,P,U,U)(opts,0,(1<<22)|(3<<12))
    compile_one=fun('compile_into_spv',P,P,S,C.c_size_t,I,S,S,P)
    status=fun('result_get_compilation_status',I,P)
    err=fun('result_get_error_message',S,P)
    release=fun('result_release',None,P)
    count=0
    for key,code in sources.items():
        if 'clrwl' in key:continue
        src=code.encode()
        result=compile_one(compiler,src,len(src),int(key.endswith('fsh')),key.encode(),b'main',opts)
        if status(result):
            print(key,err(result).decode()[:1100],code[:440])
            with (work/'failed.glsl').open('x') as f:f.write(code)
            raise SystemExit(1)
        release(result)
        count+=1
    fun('compile_options_release',None,P)(opts)
    fun('compiler_release',None,P)(compiler)
    print('PASS: shaderc Vulkan 1.3 SPIR-V',count,'stages; no Colorwheel, no device pipelines.')
