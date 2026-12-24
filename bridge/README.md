# Mistide Skyblock Bridge 0.1.0

这是给 Minecraft Java 26.2、26.3 的 Fabric 客户端模组。将单个 JAR 放入 mods，安装 Fabric API、Sodium 和对应游戏版本的 Iris 后重新启动客户端。与 Mistide 光影独立，切换光影无需重装。移除时关闭游戏，只移出本模组 JAR 即可。

## 范围

- 仅查找已安装的 Stella、Odin、NoammAddons 和 SkyblockCollectionTracker 注册的指定世界线框与填色管线。名单见 resources/mistide-skyblock-pipelines.txt。不会检查服务器地址或地图。只要这些模组加载，映射在整个客户端会话有效。
- 使用 IrisApi.assignPipeline，保留原管线的颜色、深度状态和绘制顺序。重复注册由已测试的 Iris 版本拒绝，原绑定保持不变。Iris 可能在拒绝前先打印一次 Found okay program match。
- 客户端启动和切换世界时检查注册表。缺少延迟创建的管线时，在世界内每 40 tick 复查。新出现的管线可能有短暂延迟。不会逐帧扫描，也不改动原 JAR、配置、网络或求解逻辑。
- 不映射全屏后处理、GUI、自定义深度复制、Render Chest 描边及 OIT 多目标管线。它们不能安全地当成普通位置颜色几何。不会生成缺失的路线、粒子或解题数据。NoammAddons 已注册的线条会保留。两个 Mage Beam 模组同时处理相同粒子所造成的冲突不在本模组的管线注册范围。

## 看日志

搜索 latest.log 中的 [MSB]。ADDED 为新增映射，EXISTING 为保留已有映射，SKIPPED 为格式不匹配，FAILED 为注册失败。启动时没有候选项表示未检测到支持的模组。仍在等待可能表示延迟创建、管线改名或版本差异。先比较关光影和开光影时同一场景，并核对模组相应功能已打开。

## 验证与维护

本版通过真实 26.2 和 26.3 客户端类、Iris 1.11.4 / 1.12.3、Sodium 0.9.2 / 0.9.4 的离线注册测试。测试使用锁定的公共 Java 库，分别使用对应版本的 Fabric API、客户端、Iris 与 Sodium。模拟 Fabric 开发标志，并用 Minecraft 构造的 18 条管线模拟模组输入，检查真实 Iris 映射返回 LINES 或 BASIC_COLOR。尚未验证完整客户端运行、实际模组提交或 Vulkan 设备绘制。

在仓库根目录使用 Python 3.11 和 JDK 25+ 运行 `python bridge/build.py --locked --write`。首次构建从 Mojang、Fabric 和 Modrinth 下载依赖，按 `bridge/dependencies.lock.json` 校验 SHA-256。客户端和依赖仅用于编译及测试，不随模组发布。

如已有本地实例，也可以离线构建。--game 指向 26.2 实例版本目录，需保留其上级 .minecraft/libraries、实例的版本 JSON、客户端 JAR、mods 中的 Iris、Sodium 和 Fabric API。--v3 指向另一个目录，其中放置 26.3.jar、fabric-api-*26.3.jar、sodium-fabric-*.jar。--iris263 指向配套的 Iris JAR。

```powershell
py -3.11 -B bridge/build.py --game "<26.2版本目录>" --v3 "<26.3依赖目录>" --iris263 "<26.3 Iris JAR>" --test
```

--write 在双版本测试通过后生成 dist 中的 JAR，拒绝覆盖不同内容。省略两个动作参数可预览路径。每次构建使用新的 .checks 子目录。

追加受支持的模组先核对 Fabric ID、管线全名、顶点格式与图元类型，再改名单并更新 Probe 的预期数量。新增游戏版本时检查 build.py 的 VERSIONS、input_files 和依赖，按需调整 Backend.java.in，更新 PipelineLinks.adapter、fabric.mod.json 及测试。只在各版本编译结果中的公共类字节码一致时合并。发行前需实测，尤其是原模组更新后的 ID 和透明层。
