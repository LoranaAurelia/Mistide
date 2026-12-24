package dev.mistide.skyblock;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.function.Predicate;
import net.irisshaders.iris.api.v0.IrisProgram;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

final class PipelineLinks {
    private static final Logger LOG = LoggerFactory.getLogger("MistideSkyblockBridge");
    interface Backend {
        List<?> pipelines();
        String location(Object pipeline);
        boolean compatible(Object pipeline, IrisProgram program);
        void assign(Object pipeline, IrisProgram program);
    }
    enum Outcome { ADDED, EXISTING, SKIPPED, FAILED }
    private final Backend backend;
    private final Map<String,IrisProgram> rules = new LinkedHashMap<>();
    private final Map<String,Object> seen = new HashMap<>();
    private final Map<String,Outcome> results = new TreeMap<>();

    static Backend adapter(String version) throws ReflectiveOperationException {
        String[] parts=version.split("\\.",3);
        if(parts.length<2) throw new IllegalArgumentException(version);
        String suffix = switch (parts[0]+"."+parts[1]) {
            case "26.2" -> "262";
            case "26.3" -> "263";
            default -> throw new IllegalArgumentException(version);
        };
        // Never link a descriptor containing the other renderer's pipeline class.
        return (Backend)Class.forName(PipelineLinks.class.getPackageName()+".Backend"+suffix)
            .getDeclaredConstructor().newInstance();
    }
    PipelineLinks(Backend backend, Predicate<String> installed) throws IOException {
        this.backend = backend;
        try (var lines = new BufferedReader(new InputStreamReader(Objects.requireNonNull(
                PipelineLinks.class.getResourceAsStream("/mistide-skyblock-pipelines.txt")), StandardCharsets.UTF_8))) {
            for (String row; (row=lines.readLine())!=null;) {
                row = row.strip();
                if (row.isEmpty() || row.startsWith("#")) continue;
                String[] cols = row.split("\\s+");
                if (cols.length!=3 || !(cols[2].equals("LINES") || cols[2].equals("BASIC")))
                    throw new IOException("Bad mapping " + row);
                if (installed.test(cols[0]) && rules.putIfAbsent(cols[1],IrisProgram.valueOf(cols[2]))!=null)
                    throw new IOException("Duplicate " + cols[1]);
            }
        }
    }
    int pending() { return rules.size() - seen.size(); }
    Map<String,Outcome> results() { return Map.copyOf(results); }

    void scan() {
        int changed = 0;
        for (Object pipeline: backend.pipelines()) {
            String id = backend.location(pipeline);
            IrisProgram rule = rules.get(id);
            if (rule==null || seen.put(id,pipeline)==pipeline) continue;
            changed++;
            Outcome outcome;
            try {
                if (!backend.compatible(pipeline,rule)) {
                    outcome = Outcome.SKIPPED;
                } else {
                    backend.assign(pipeline,rule);
                    outcome = Outcome.ADDED;
                }
            } catch (IllegalStateException collision) {
                // Both supported Iris versions refuse a second assignment without replacing the first.
                if (String.valueOf(collision.getMessage()).startsWith("Shader already assigned:")) {
                    outcome = Outcome.EXISTING;
                } else {
                    LOG.warn("[MSB] Registration failed for {}",id,collision);
                    outcome = Outcome.FAILED;
                }
            } catch (RuntimeException | LinkageError failure) {
                LOG.warn("[MSB] Registration failed for {}",id,failure);
                outcome = Outcome.FAILED;
            }
            results.put(id,outcome);
            LOG.info("[MSB] {} {} {}",outcome,id,rule);
        }
        if(changed>0) LOG.info("[MSB] Processed {}, still waiting for {} pipeline(s)",changed,pending());
    }
}
