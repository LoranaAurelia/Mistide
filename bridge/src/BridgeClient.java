package dev.mistide.skyblock;

import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientLifecycleEvents;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.loader.api.FabricLoader;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class BridgeClient implements ClientModInitializer {
    private static final Logger LOG = LoggerFactory.getLogger("MistideSkyblockBridge");
    private PipelineLinks links;
    private int cooldown;
    private int lastWorld;

    @Override public void onInitializeClient() {
        try {
            FabricLoader loader = FabricLoader.getInstance();
            String game = loader.getModContainer("minecraft").orElseThrow().getMetadata().getVersion().getFriendlyString();
            links = new PipelineLinks(PipelineLinks.adapter(game), loader::isModLoaded);
            LOG.info("[MSB] Minecraft {}, {} candidate SkyBlock pipelines", game, links.pending());
            if (links.pending() == 0) return;
            // Wait until other client entrypoints have registered their own mappings.
            ClientLifecycleEvents.CLIENT_STARTED.register(client -> scan());
            ClientTickEvents.END_CLIENT_TICK.register(client -> {
                if (links == null) return;
                int world = System.identityHashCode(client.level);
                if (lastWorld != world) {
                    lastWorld = world;
                    cooldown = 0;
                    if (client.level != null) {
                        scan();
                        cooldown = 10;
                        return;
                    }
                }
                // Some render types are first created inside a dungeon.
                if (client.level != null && links.pending() > 0 && --cooldown <= 0) {
                    cooldown = 40;
                    scan();
                }
            });
        } catch (Exception | LinkageError e) {
            LOG.warn("[MSB] Incompatible client, leaving existing renderer unchanged", e);
        }
    }

    private void scan() {
        if (links == null) return;
        try {
            links.scan();
        } catch (RuntimeException | LinkageError e) {
            LOG.warn("[MSB] Registry unavailable, stopping additional scans", e);
            links = null;
            lastWorld = 0;
        }
    }
}
