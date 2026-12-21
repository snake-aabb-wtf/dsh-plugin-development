# DSH 0.2.2-rc.1 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.2-rc.1) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/66491b05e3f05ad35bcdd4f6cd7ed26041d9e3db) · [开发入口](GUIDE.md)

- Native 工具由 `@deepseek-ai/dsh-tool-executor-native` 执行。`ctx.tools.guard` 只可返回拒绝字符串或 `undefined`。`tools/post-execute` 的 `block` 不支持 `info`。缺少 Agent 时自行抛出错误。
- `LlmError` 的构造器接受非空字符串。`pluginManager.listBundles()` 暴露布尔字段 `updatable`。平台声明只接受 Node 平台名。
- 升级到 rc.2 时重新检查 guard、审批和 Job 错误处理。将供应商失败转给 `LlmError.fromFailure`，将 `updatable` 迁移为可选的 `update`，再核查 PTC 子调用配额与 WSL 声明。

[工具开发](references/tools.md) · [发布与安装](references/packaging.md) · [隔离验证](references/profile-integration.md)
