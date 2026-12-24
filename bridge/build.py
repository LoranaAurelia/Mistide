"""Fabric bridge build using pinned downloads or local game instances."""
from pathlib import Path
import argparse, os, subprocess, zipfile, json, tempfile, hashlib, io, re

ROOT = Path(__file__).resolve().parent
DIST = ROOT.parent/'dist'
CACHE = ROOT.parent/'.checks'
META = json.loads((ROOT/'resources/fabric.mod.json').read_text('utf8'))
TARGET = DIST/('Mistide-Skyblock-Bridge-'+META['version']+'.jar')
VERSIONS = {
    '262': ('com.mojang.blaze3d.pipeline.RenderPipeline', 'return RenderPipelines.getStaticPipelines();'),
    '263': ('com.mojang.renderpearl.api.pipeline.RenderPipeline',
            'var all=new ArrayList<>(RenderPipelines.requiredPipelines()); all.addAll(RenderPipelines.optionalPipelines()); return all;')
}

def run(args, cwd):
    result=subprocess.run(list(map(str,args)),cwd=cwd,timeout=90,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                   creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    print(result.stdout.decode('utf8','replace')[-2400:],flush=True)
    if result.returncode: raise SystemExit(f'{args[0]} exited with code {result.returncode}')

def javac(sources, cp, out, cwd):
    run(['javac','-J-Xmx240m','-J-XX:ActiveProcessorCount=2','-J-XX:+UseSerialGC','--release','25',
         '-encoding','UTF-8','-proc:none','-g:source,lines','-classpath',os.pathsep.join(map(str,cp)),
         '-d',out,*sources],cwd)

def dependencies(instance):
    libs=instance.parent.parent/'libraries'
    client=next(instance.glob('*.jar'))
    paths=[]
    for dep in json.loads(client.with_suffix('.json').read_text('utf8'))['libraries']:
        name=dep['name']
        if 'natives' in name and not name.endswith('natives-windows'):continue
        group,artifact,ver,*extra=name.split(':')
        loc=libs/group.replace('.','/')/artifact/ver/('-'.join([artifact,ver,*extra])+'.jar')
        if loc.is_file():paths.append(loc)
    return paths

def local_inputs(options):
    game=options.game.resolve()
    lib=dependencies(game)
    v3=options.v3.resolve()
    input_files={
      '262':(next(game.glob('*.jar')),next((game/'mods').glob('iris-fabric-*.jar')),next((game/'mods').glob('fabric-api-*.jar')),next((game/'mods').glob('sodium-fabric-*.jar'))),
      '263':(v3/'26.3.jar',options.iris263.resolve(),next(v3.glob('fabric-api-*26.3.jar')),next(v3.glob('sodium-fabric-*.jar')))}
    return lib,input_files

def build(options):
    print('Target',TARGET,'exists',TARGET.exists(),flush=True)
    if options.locked:
        from locked import resolve
        if not options.test and not options.write:
            print('Lockfile',ROOT/'dependencies.lock.json','cache',CACHE/'locked')
            return
        lib,input_files=resolve(CACHE/'locked')
    else:
        lib,input_files=local_inputs(options)
    for key,paths in input_files.items():
        print(key,*[p.name for p in paths],flush=True)
        assert all(p.is_file() for p in paths)
    if not options.test and not options.write:return
    CACHE.mkdir(exist_ok=True)
    work=Path(tempfile.mkdtemp(dir=CACHE,prefix='bridge-'))
    print('New workspace',work,flush=True)
    classes={}
    versions={}
    for key,(mc,iris,fapi,sodium) in input_files.items():
        sub=work/key
        sub.mkdir()
        target=sub/'classes'
        target.mkdir()
        nested=[]
        for jar in (fapi,iris):
            with zipfile.ZipFile(jar) as z:
                for n in z.namelist():
                    if n.startswith('META-INF/jars/') and n.endswith('.jar') and re.search('fabric-(api-base|lifecycle-events-v1)|jcpp-|antlr4-runtime-|glsl-transformer-',n):
                        if jar==iris and 'fabric-' in n:continue
                        dep=sub/Path(n).name
                        with dep.open('xb') as dest:dest.write(z.read(n))
                        nested.append(dep)
        cp=[mc,iris,sodium,*nested,*lib]
        versions[key]=(sub,cp)
        pipeline,registry=VERSIONS[key]
        template=(ROOT/'src/Backend.java.in').read_text('utf8')
        adapter=sub/f'Backend{key}.java'
        with adapter.open('x',encoding='utf8') as f:
            f.write(template.replace('@VERSION@',key).replace('@PIPELINE@',pipeline).replace('@LIST@',registry))
        javac([*sorted((ROOT/'src').glob('*.java')),adapter],cp,target,sub)
        for p in target.rglob('*.class'):
            name=p.relative_to(target).as_posix()
            data=p.read_bytes()
            if name in classes and data!=classes[name]:
                raise RuntimeError('Common ABI drift: '+name)
            classes[name]=data
        print('Compiled',key,flush=True)
    payload=io.BytesIO()
    files={**classes,**{p.name:p.read_bytes() for p in (ROOT/'resources').iterdir() if p.is_file()}}
    files['LICENSE']=(ROOT.parent/'LICENSE').read_bytes()
    with zipfile.ZipFile(payload,'w') as z:
        for name,data in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name,(2026,1,1,0,0,0)),data,compress_type=zipfile.ZIP_DEFLATED)
    artifact=work/TARGET.name
    with artifact.open('xb') as f:f.write(payload.getvalue())
    with zipfile.ZipFile(artifact) as z:
        assert z.testzip() is None and 'fabric.mod.json' in z.namelist()
        assert all('dev/mistide/skyblock/Backend'+v+'.class' in z.namelist() for v in VERSIONS)
    print('SHA256',hashlib.sha256(payload.getvalue()).hexdigest(),flush=True)
    for key,(sub,cp) in versions.items():
        test=sub/'tests'
        test.mkdir()
        probe=sub/'Probe.java'
        with probe.open('x',encoding='utf8') as f:
            f.write((ROOT/'test/Probe.java.in').read_text('utf8').replace('@PIPELINE@',VERSIONS[key][0]))
        javac([probe,*sorted((ROOT/'test').glob('*.java'))],[artifact,*cp],test,sub)
        run(['java','-Xmx320m','-XX:ActiveProcessorCount=2','-XX:+UseSerialGC','-Djava.awt.headless=true',
             '-Dlog4j2.disableJmx=true','-cp',os.pathsep.join(map(str,[test,artifact,*cp])),
             'dev.mistide.skyblock.Probe','26.'+key[-1]],sub)
    if options.write:
        DIST.mkdir(exist_ok=True)
        if TARGET.exists():
            if TARGET.read_bytes()!=payload.getvalue():raise FileExistsError(TARGET)
        else:
            with TARGET.open('xb') as f:f.write(payload.getvalue())
        print('Verified',TARGET)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    inputs=ap.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--game',type=Path,help='26.2 version folder under .minecraft/versions')
    inputs.add_argument('--locked',action='store_true',help='Fetch SHA-256 pinned inputs without a launcher')
    ap.add_argument('--v3',type=Path,default=CACHE/'bridge-26.3')
    ap.add_argument('--iris263',type=Path,default=CACHE/'iris-26.3.jar')
    ap.add_argument('--test',action='store_true')
    ap.add_argument('--write',action='store_true')
    build(ap.parse_args())
