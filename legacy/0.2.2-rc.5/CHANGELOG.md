# DSH 0.2.2-rc.5 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.2-rc.5) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/9c2670d3bce5275e0d1610272958121af87787bb) · [开发入口](GUIDE.md)

本版本使用 `@deepseek-ai/dsh-tool-executor-native` 或 `-ptc`，工具通过 `setExecutor` 选择执行器。使用旧的步进激活和执行上下文前查阅本目录的[工具指南](references/tools.md)。升级到 0.3 时迁移至根 `ToolRegistry`，重查按 Agent 提供工具的方式和 `exec.parent` 类型。

发行标签只在启动时读取 `--patch`。热重载改用 profile 或 home 的 `cordis.patch.yml`。后续开发提交即使版本号相同也可能采用不同的 watcher。模板保留精确的 `engines.dsh`，升级前重新验证。
