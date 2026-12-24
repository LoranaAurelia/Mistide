"""Optional Iris 1.11.4 frontend test. Point --instance at a PCL 26.2 version folder."""
from check import *
import os, subprocess, base64, tempfile

def run(root, newer=None,legacy=None):
    iris=newer or (ROOT/'.checks'/('iris-'+legacy+'.jar') if legacy else next((root/'mods').glob('iris-fabric-1.11.4+mc26.2.jar')))
    lib=root.parent.parent/'libraries'
    cp=[iris]
    for part in ('org/slf4j/slf4j-api','com/google/guava/guava','com/google/guava/failureaccess',
                 'it/unimi/dsi/fastutil','org/apache/commons/commons-lang3','com/google/code/gson/gson',
                 'org/joml/joml','org/apache/logging/log4j/log4j-api','org/apache/logging/log4j/log4j-core',
                 'org/ow2/asm/asm','net/fabricmc/fabric-loader','com/mojang/logging'):
        matches=list((lib/part).glob('*/*.jar'))
        if matches:cp.append(matches[-1])
    cp.extend(root.glob('*.jar'))
    testroot=ROOT/'.checks'
    testroot.mkdir(exist_ok=True)
    work=Path(tempfile.mkdtemp(dir=testroot))
    print('Non-destructive test directory:',work,flush=True)
    with zipfile.ZipFile(iris) as archive:
        for member in archive.namelist():
            if member.startswith('META-INF/jar') and member.endswith('.jar') and any(x in member for x in ['jcpp','glsl-transformer','antlr4-runtime']):
                dest=work/Path(member).name
                with dest.open('xb') as f: f.write(archive.read(member))
                cp.append(dest)
    if legacy=='1.20.1':
        (work/'class_293.java').write_text('package net.minecraft; public class class_293 {}')
    if legacy=='1.21.1':
        antlr=work/'antlr4-runtime-4.13.1.jar'
        if not antlr.exists():
            with zipfile.ZipFile(next((root/'mods').glob('iris-fabric-1.11.4+mc26.2.jar'))) as local:
                with antlr.open('xb') as f:f.write(local.read('META-INF/jars/'+antlr.name))
            cp.append(antlr)
    inp=work/'verify.zip'
    with inp.open('xb') as f:f.write(bundle(pack()))
    # Stand in for the two application singletons so no Minecraft bootstrap, config or UI is touched.
    (work/'Iris.java').write_text('package net.irisshaders.iris; import net.irisshaders.iris.config.IrisConfig; public class Iris { public static IrisConfig getIrisConfig(){return new IrisConfig();} }')
    (work/'IrisConfig.java').write_text('package net.irisshaders.iris.config; public class IrisConfig {public boolean areDebugOptionsEnabled(){return false;}}')
    for cls,body in [('RenderSystem','public static GpuDevice getDevice(){return new GpuDevice();}'),
                     ('GpuDevice','public DeviceInfo getDeviceInfo(){return new DeviceInfo();}'),
                     ('DeviceInfo','public boolean isZZeroToOne(){return Boolean.getBoolean("zeroToOne");}')]:
        pkg='com.mojang.blaze3d.systems'
        typ='class '
        if newer:
            if cls=='RenderSystem':
                pkg+='; import com.mojang.renderpearl.api.device.*'
                body=body.replace('new GpuDevice()','new GpuDevice(){}')
            else:
                pkg='com.mojang.renderpearl.api.device'
                if cls=='GpuDevice':
                    typ='interface '
                    body='default '+body
        (work/(cls+'.java')).write_text('package '+pkg+'; public '+typ+cls+'{'+body+'}')
    if newer:
        (work/'GraphicsBackend.java').write_text('package net.irisshaders.iris.pipeline; public enum GraphicsBackend {OPENGL, VULKAN; public static boolean isVulkan(){return true;} public static boolean isOpenGL(){return false;}}')
    subprocess.run(['javac','-J-Xmx96m','-J-XX:ActiveProcessorCount=1','-d','.',*map(str,work.glob('*.java'))],cwd=work,check=True)
    cp.insert(0,work)
    cmd=['java','-Djava.awt.headless=true','-Xmx340m','-XX:ActiveProcessorCount=1','-XX:+UseSerialGC',
         '-cp',os.pathsep.join(map(str,cp)),str(ROOT/'tools/IrisCheck.java'),str(inp)]
    if os.getenv('MISTIDE_PATCH'):cmd.append('patch')
    if newer:
        java=(ROOT/'tools/IrisCheck.java').read_text().replace('new Object2ObjectOpenHashMap<>()','new Object2ObjectOpenHashMap<>(),Set.of()')
        java=java.replace('body,List.of()', 'body,List.of(new net.irisshaders.iris.helpers.StringPair("IRIS_INLINE_GLINT","1"),new net.irisshaders.iris.helpers.StringPair("IRIS_VULKAN","1"))')
        java=java.replace(': Map.of());', ': Map.of(),new Properties(),"Mistide");')
        java=java.replace('v=pair.get(', 'pair=net.irisshaders.iris.pipeline.transform.vulkan.VulkanShaderPatcher.discover(pair).sources(); v=pair.get(')
        (work/'IrisCheck.java').write_text(java)
        cmd[cmd.index(str(ROOT/'tools/IrisCheck.java'))]=str(work/'IrisCheck.java')
        cmd.insert(1,'-DzeroToOne=true')
        if cmd[-1]!='patch':cmd.append('patch')
    if legacy:
        java=(ROOT/'tools/IrisCheck.java').read_text()
        java=java.replace('false,false,false,inputs(key)','false,false,inputs(key)')
        extra=''
        if legacy=='1.20.1':
            java=java.replace('IncludeGraph(shaders,programs,false)','IncludeGraph(shaders,programs)')
            extra='new ShaderAttributeInputs(true,true,true,true,true),'
        java=java.replace('AlphaTest.ALWAYS,new Object2ObjectOpenHashMap<>(),false','AlphaTest.ALWAYS,'+extra+'new Object2ObjectOpenHashMap<>()')
        (work/'IrisCheck.java').write_text(java)
        cmd[cmd.index(str(ROOT/'tools/IrisCheck.java'))]=str(work/'IrisCheck.java')
    out=subprocess.run(cmd,cwd=work,stdout=subprocess.PIPE,timeout=110)
    if out.returncode: raise SystemExit(out.returncode)
    sources={}
    for line in out.stdout.splitlines():
        if not line.startswith((b'P/',b'Q/')):continue
        key,encoded=line.split(b' ',1)
        s=base64.b64decode(encoded).decode()
        defs=''
        if 'clrwl_gbuffers.fsh' in key.decode():
            defs+='void clrwl_computeFragment(vec4 a,out vec4 b,out vec2 l,out float ao,out vec4 o){b=a;l=vec2(1.);ao=1.;o=vec4(0.);}\n'
        sources[key.decode()]=re.sub(r'(#version[^\n]*\n)',lambda m:m[0]+defs,s,count=1)
    print('Iris processed',len(sources))
    assert len(sources)==sum(s.endswith(('.fsh','.vsh')) for s in pack())*2
    if newer:
        from spirv import verify
        return verify(sources,lib,work)
    core33=bool(os.getenv('MISTIDE_CORE33'))
    fn=context(core33)
    program=gl_api(fn)
    for key,v in sources.items():
        if not key.endswith('.vsh'):continue
        if core33 and 'clrwl_' in key: continue
        f=sources[key[:-3]+'fsh']
        if os.getenv('MISTIDE_DUMP') and key in ('P/world0/gbuffers_line.vsh','P/world0/gbuffers_entities.vsh','P/world0/gbuffers_terrain.vsh','P/world0/gbuffers_skybasic.vsh'):
            (work/Path(key).name).write_text(v)
        try:
            pid=program(v,f,bind_position='iris_Position' in v)
            fn('glDeleteProgram',None,U)(pid)
        except Exception:
            print(key,v[:170],f[:170])
            raise
    print('PASS: Iris includes, option overrides, JCPP, native WGL link')
if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--instance',required=True,type=Path)
    arg.add_argument('--iris263',type=Path)
    arg.add_argument('--legacy',choices=['1.20.1','1.21.1'])
    a=arg.parse_args()
    run(a.instance.resolve(),a.iris263.resolve() if a.iris263 else None,a.legacy)
