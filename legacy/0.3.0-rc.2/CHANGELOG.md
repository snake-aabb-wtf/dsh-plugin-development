# DSH 0.3.0-rc.2 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.2) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/3c8592f5417a5cb74e52832ac656260f3a3b58ee) · [开发入口](GUIDE.md)

自动电脑操作已移入内置 `ui-cua`，启动时迁移旧 CUA bundle。原生提供方的 `offerSkill` 和 `ui-cua.enabled` 此时尚未默认开启。

本版本的 Native 根不支持 `config.allow`。升级到 rc.3 时复核内置 Chat 的工具列表、工作目录提示、电脑操作开关和同名技能的优先级。
