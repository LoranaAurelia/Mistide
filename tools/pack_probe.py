"""Reproduce pack-level Iris parsing without starting the live Minecraft window."""
from pathlib import Path
import os, subprocess, tempfile, zipfile, argparse
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--instance', type=Path,required=True)
parser.add_argument('pack',type=Path)
parser.add_argument('--menu',action='store_true')
args=parser.parse_args()
game=args.instance.resolve()
iris=next((game/'mods').glob('iris-fabric-1.11.4+mc26.2.jar'))
lib=game.parent.parent/'libraries'
(root/'.checks').mkdir(exist_ok=True)
work=Path(tempfile.mkdtemp(dir=root/'.checks'))
cp=[work,iris]+list(game.glob('*.jar'))
for group in ['com/google/guava/guava','com/google/guava/failureaccess','com/google/code/gson/gson','org/joml/joml','org/slf4j/slf4j-api','org/apache/logging/log4j/log4j-api','org/apache/logging/log4j/log4j-core','org/apache/commons/commons-lang3','it/unimi/dsi/fastutil','com/mojang/brigadier','com/mojang/datafixerupper','com/mojang/logging','com/mojang/authlib','net/fabricmc/fabric-loader','org/ow2/asm/asm','org/lwjgl/lwjgl','org/lwjgl/lwjgl-opengl','org/lwjgl/lwjgl-glfw','com/ibm/icu/icu4j']:
    cp.extend(sorted((lib/group).glob('*/*.jar')))
with zipfile.ZipFile(iris) as z:
    for name in z.namelist():
        if name.endswith('.jar') and any(t in name for t in ['jcpp','glsl-transformer','antlr4-runtime']):
            path=work/Path(name).name
            path.write_bytes(z.read(name))
            cp.append(path)
stubs={
'Iris.java':"""package net.irisshaders.iris;
import net.irisshaders.iris.config.IrisConfig;
public class Iris {
 public static final IrisLogging logger=new IrisLogging("Mistide-test");
 public static IrisConfig getIrisConfig(){return new IrisConfig();}
}""",
'IrisConfig.java':"""package net.irisshaders.iris.config;
public class IrisConfig {public boolean areDebugOptionsEnabled(){return false;}}"""}
stubs["IrisRenderSystem.java"]="""package net.irisshaders.iris.gl;
public class IrisRenderSystem {
 public static boolean supportsBufferBlending(){ return true; }
}"""
for f,t in stubs.items():(work/f).write_text(t)
classpath=os.pathsep.join(map(str,cp))
subprocess.run(['javac','-J-Xmx128m','-J-XX:ActiveProcessorCount=1','-proc:none','-cp',classpath,'-d','.',*stubs],cwd=work,check=True)
cmd=['java','-Xmx320m','-XX:ActiveProcessorCount=1','-XX:+UseSerialGC','-Djava.awt.headless=true','-cp',classpath,str(root/'tools/PackProbe.java'),str(args.pack.resolve())]
if args.menu:cmd.append('menu')
raise SystemExit(subprocess.run(cmd,cwd=work,timeout=55).returncode)
