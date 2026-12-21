# DSH 0.3.0-rc.1 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.1) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/bb6cdc38265d7e445b9ae6e18ff025cc918a9b87) · [开发入口](GUIDE.md)

0.3 系列使用 `@deepseek-ai/dsh-tool-registry-native` 或 `-ptc` 安装根注册表。旧 `tool-executor-*` 插件和 `setExecutor` 已移除。`--patch` 可在 HMR 下触发重组。Native 根没有 `config.allow`。

本版本仍可使用独立 CUA bundle。升级到 rc.2 时改查内置 `ui-cua` 和启动迁移，避免重复安装旧 bundle。
