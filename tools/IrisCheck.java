import java.nio.file.*;
import java.util.*;
import net.irisshaders.iris.pipeline.transform.*;
import net.irisshaders.iris.gl.blending.AlphaTest;
import net.irisshaders.iris.gl.state.ShaderAttributeInputs;
import net.irisshaders.iris.shaderpack.texture.TextureStage;
import it.unimi.dsi.fastutil.objects.Object2ObjectOpenHashMap;
import com.google.common.collect.ImmutableList;
import net.irisshaders.iris.shaderpack.include.*;
import net.irisshaders.iris.shaderpack.option.ShaderPackOptions;
import net.irisshaders.iris.shaderpack.preprocessor.JcppProcessor;

public class IrisCheck {
    static ShaderAttributeInputs inputs(String key){
        if(key.endsWith("gbuffers_basic.vsh"))return new ShaderAttributeInputs(true,false,false,false,false);
        if(key.endsWith("gbuffers_armor_glint.vsh"))return new ShaderAttributeInputs(false,true,false,false,false){
            public boolean isGlint(){return true;}
        };
        if(key.endsWith("gbuffers_entities_translucent.vsh") && System.getenv("MISTIDE_TEXT")!=null)
            return new ShaderAttributeInputs(true,true,false,true,false){
                public boolean isText(){return true;}
            };
        if(key.endsWith("gbuffers_line.vsh"))return new ShaderAttributeInputs(true,false,false,false,true){
            public boolean isNewLines(){return true;}
        };
        return new ShaderAttributeInputs(true,true,true,true,true);
    }
    public static void main(String[] args) throws Exception {
        try (var fs=FileSystems.newFileSystem(Path.of(args[0]))) {
            var shaders=fs.getPath("/shaders");
            var paths=ImmutableList.<AbsolutePackPath>builder();
            try (var files=Files.walk(shaders)) {
                files.filter(p->p.toString().matches(".*\\.[vf]sh$")).forEach(
                    p->paths.add(AbsolutePackPath.fromAbsolutePath("/"+shaders.relativize(p))));
            }
            var programs=paths.build();
            var graph=new IncludeGraph(shaders,programs,false);
            if (!graph.getFailures().isEmpty()) throw new Exception(graph.getFailures().toString());
            for (boolean quality:new boolean[]{false,true}) {
                var high=new HashMap<>(Map.of("PLAYER_MIRROR","true","WATER_SSR","true","ROOM_LIGHTING","true","FINE_SPILL","true","LIGHT_MEMORY","true","CAUSTICS","true","CLOUD_LAYERS","2","SOFT_PENUMBRA","true","shadowMapResolution","1536","shadowDistance","64.0"));
                high.put("LENS_GLOW","true");
                high.put("GLASS_LIGHT","true");
                high.put("WORLD_LAMPS","true");
                high.put("LENS_DOF","true");
                var opts=new ShaderPackOptions(graph,quality ? high : Map.of());
                var set=opts.getOptionSet();
                if (!quality) {
                    System.err.println(set.getBooleanOptions().keySet());
                    System.err.println(set.getStringOptions().keySet());
                }
                var include=new IncludeProcessor(opts.getIncludes());
                Map<String,String> sources=new TreeMap<>();
                for(var path:programs) {
                    var body=String.join("\n",include.getIncludedFile(path))+"\n";
                    var src=JcppProcessor.glslPreprocessSource(body,List.of());
                    if(path.getPathString().contains("/gbuffers_") && src.matches("(?s).*uniform\\s+sampler2D\\s+colortex[0-3]\\b.*"))
                        throw new AssertionError("Unavailable gbuffer sampler "+path);
                    if(path.getPathString().endsWith("gbuffers_water.fsh") && (quality!=src.contains("colortex7") || quality!=src.contains("paneLight")))
                        throw new AssertionError("Water / glass profile "+path);
                    if(path.getPathString().endsWith("/shadow.vsh") && quality!=src.contains("at_midBlock")) throw new AssertionError("Grid toggle");
                    if(path.getPathString().endsWith("/deferred1.fsh") && quality!=src.contains("float cosine"))
                        throw new Exception("Contact and bounce profile not applied");
                    if (path.getPathString().endsWith("gbuffers_water.fsh") && quality!=src.contains("traceShore"))
                        throw new Exception("Water profile not applied");
                    if(path.getPathString().endsWith("/final.fsh") && !src.contains("colortex3Format"))
                        throw new Exception("Iris format directive dropped by preprocessor");
                    if(path.getPathString().endsWith("/gbuffers_terrain.fsh") && !src.contains("RENDERTARGETS: 0,1"))
                        throw new Exception("Missing emitter target");
                    if(path.getPathString().endsWith("/gbuffers_water.fsh") && src.contains("RENDERTARGETS: 0,1"))
                        throw new Exception("Unexpected water target");
                    if (!src.contains("void main")) throw new Exception(path.toString());
                    sources.put(path.getPathString(),src);
                }
                for (String key:sources.keySet()){
                    if(!key.endsWith(".vsh"))continue;
                    String frag=key.replace(".vsh",".fsh");
                    String v=sources.get(key),f=sources.get(frag);
                    if(args.length>1&&!key.contains("clrwl_")){
                        Map<PatchShaderType,String> pair;
                        if(!key.contains("gbuffers_")&&!key.endsWith("/shadow.vsh")&&!key.endsWith("/shadow_entities.vsh")){
                            pair=TransformPatcher.patchComposite(key,v,null,f,key.contains("deferred")?TextureStage.DEFERRED:TextureStage.COMPOSITE_AND_FINAL,new Object2ObjectOpenHashMap<>());
                        }else if(key.contains("gbuffers_terrain")||key.contains("gbuffers_water")||key.endsWith("/shadow.vsh")){
                            pair=TransformPatcher.patchSodium(key,v,null,null,null,f,AlphaTest.ALWAYS,new Object2ObjectOpenHashMap<>(),false);
                        }else{
                            pair=TransformPatcher.patchVanilla(key,v,null,null,null,f,AlphaTest.ALWAYS,false,false,false,inputs(key),new Object2ObjectOpenHashMap<>());
                        }
                        v=pair.get(PatchShaderType.VERTEX);
                        f=pair.get(PatchShaderType.FRAGMENT);
                    }
                    for(String k:List.of(key,frag))System.out.println((quality?"Q":"P")+k+" "+Base64.getEncoder().encodeToString((k.equals(key)?v:f).getBytes(java.nio.charset.StandardCharsets.UTF_8)));
                }
            }
        }
    }
}
