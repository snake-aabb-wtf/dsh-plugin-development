# DSH 0.2.2-rc.2 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.2-rc.2) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/ddac96760b6edf8fa0fe17cbdcf0b512f4c12b2c) · [开发入口](GUIDE.md)

- [插件管理器](https://github.com/deepseek-ai/deepseek-harness/blob/ddac96760b6edf8fa0fe17cbdcf0b512f4c12b2c/docs/upgrade-guide/v0.2.2-rc.1/plugin-update-method/guide.zh.md)的 `BundleInfo.update` 取代 `updatable`。可用 `wsl` 限定平台。`dsh-doc` 开始随附。
- 工具 guard 可返回 `{ reason, info? }`。新增缺上下文错误、结构化审批及 Job 错误。PTC 支持 `maxSubCallsPerMinute`。供应商自定义错误用 `LlmError.fromFailure`。
- 升级到 rc.3 时检查侧栏和工作区 UI 的扩展点。现有普通工具的执行器和参数 DSL 保持兼容。

[工具开发](references/tools.md) · [发布与安装](references/packaging.md) · [隔离验证](references/profile-integration.md)
