import java.nio.file.*;
import java.util.*;
import com.google.common.collect.ImmutableList;
import net.irisshaders.iris.shaderpack.include.*;
import net.irisshaders.iris.shaderpack.option.*;
import net.irisshaders.iris.shaderpack.option.menu.OptionMenuContainer;
import net.irisshaders.iris.shaderpack.properties.ShaderProperties;
import net.irisshaders.iris.shaderpack.properties.PackShadowDirectives;
import net.irisshaders.iris.shaderpack.preprocessor.JcppProcessor;
import net.irisshaders.iris.shaderpack.parsing.*;
import net.irisshaders.iris.helpers.StringPair;
public class PackProbe {
 public static void main(String[] args) throws Exception {
  try(var fs=FileSystems.newFileSystem(Path.of(args[0]))){
   var root=fs.getPath("/shaders");
   if(args.length==1){
    var dh=new DispatchingDirectiveHolder();
    var values=new ArrayList<String>();
    dh.acceptConstVec4Directive("colortex1ClearColor",v->values.add(v.toString()));
    for(var d:ConstDirectiveParser.findDirectives(Files.readString(root.resolve("program/finish.glsl"))))
     dh.processDirective(d);
    if(values.size()!=1)throw new AssertionError(values);
    System.out.println("PASS Iris colortex1ClearColor "+values);
   }else{
    var macros=ImmutableList.of(new StringPair("MC_VERSION","260200"),new StringPair("IS_IRIS","1"));
    var paths=ImmutableList.<AbsolutePackPath>builder();
    try(var files=Files.walk(root)){
     files.filter(f->f.toString().matches(".*\\.[vf]sh$")).forEach(f->paths.add(AbsolutePackPath.fromAbsolutePath("/"+root.relativize(f))));
    }
    var graph=new IncludeGraph(root,paths.build(),true);
    if(!graph.getFailures().isEmpty())throw new AssertionError(graph.getFailures());
    for(int tier=0;tier<3;tier++){
     boolean quality=tier==2;
     var high=new HashMap<>(Map.of("PLAYER_MIRROR","true","WATER_SSR","true","ROOM_LIGHTING","true","FINE_SPILL","true","LIGHT_MEMORY","true","CAUSTICS","true","CLOUD_LAYERS","2","SOFT_PENUMBRA","true","shadowMapResolution","1536","shadowDistance","64.0"));
     high.put("LENS_GLOW","true");
     high.put("GLASS_LIGHT","true");
     high.put("LENS_DOF","true");
     high.put("WORLD_LAMPS","true");
     var opts=new ShaderPackOptions(graph,quality?high:tier==1?Map.of("PLAYER_MIRROR","true"):Map.of());
     var props=new ShaderProperties(Files.readString(root.resolve("shaders.properties")),opts,macros);
     var include=new IncludeProcessor(opts.getIncludes());
     var body=String.join("\n",include.getIncludedFile(AbsolutePackPath.fromAbsolutePath("/world0/gbuffers_terrain.fsh")))+"\n";
     var frag=JcppProcessor.glslPreprocessSource(body,macros);
     var sh=new PackShadowDirectives(props);
     var dh=new DispatchingDirectiveHolder();
     sh.acceptDirectives(dh);
     String entity=net.irisshaders.iris.shaderpack.loading.ProgramId.ShadowEntities.getSourceName();
     if(!entity.equals("shadow_entities") || !Files.exists(root.resolve("world0/"+entity+".fsh")))throw new AssertionError(entity);
     for(var d:ConstDirectiveParser.findDirectives(Files.readString(root.resolve("program/player_capture.glsl"))))dh.processDirective(d);
     if(!sh.getColorSamplingSettings().get(0).getClear() || sh.getColorSamplingSettings().get(0).getClearColor().w!=0.f)
        throw new AssertionError("Player capture clear alpha");
     for(var d:ConstDirectiveParser.findDirectives(frag))dh.processDirective(d);
     System.out.println("shadow "+sh.isShadowEnabled()+" res="+sh.getResolution()+" distance="+sh.getDistance()+" hw="+sh.getDepthSamplingSettings().get(0).getHardwareFiltering());
     if(!sh.isShadowEnabled().orElse(true)||!sh.shouldRenderTerrain()||sh.shouldRenderEntities()||sh.shouldRenderBlockEntities()||sh.shouldRenderTranslucent()!=quality||sh.shouldRenderPlayer()!=(tier>0))throw new AssertionError(sh);
     if(frag.contains("nearReflection(")!=(tier>0))throw new AssertionError("mirror tier "+tier);
     if(sh.getResolution()!=(quality?1536:1024)||sh.getDistance()!=(quality?64:48)||!sh.getDepthSamplingSettings().get(0).getHardwareFiltering())throw new AssertionError(sh);
     var profiles=ProfileSet.fromTree(props.getProfiles(),opts.getOptionSet());
     var menu=new OptionMenuContainer(props,opts,profiles);
     if(profiles.size()!=3||menu.mainScreen.elements.size()<4)throw new AssertionError(profiles.size());
     if(menu.mainScreen==null||!menu.subScreens.keySet().containsAll(List.of("LIGHT","LENS","WORLD","RIVER")))throw new AssertionError(menu.subScreens.keySet());
     System.out.println("PASS menu tier="+tier+" player="+sh.shouldRenderPlayer()+" | "+menu.subScreens.keySet()+" | profiles="+profiles.size());
    }
    var off=new ShaderPackOptions(graph,Map.of("TERRAIN_SHADOWS","false","AURORA_ALWAYS","true"));
    var propsOff=new ShaderProperties(Files.readString(root.resolve("shaders.properties")),off,macros);
    if(propsOff.getShadowEnabled().orElse(true))throw new AssertionError("Shadow disable failed");
    System.out.println("PASS shadow off");
   }
  }
 }
}
