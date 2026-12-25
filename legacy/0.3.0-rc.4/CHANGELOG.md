# DSH 0.3.0-rc.4 兼容与迁移

[官方发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.4) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/22a53e17f6b4c38096bfa655da76c46f2f9887b3) · [开发入口](GUIDE.md)

从 rc.3 升级后，一次性 `bash` 仍向模型声明 `description` 和 `command` 必填。执行和回放允许省略说明，传入时必须为非空白字符串。客户端可根据结果中绝对路径形式的 `meta.cwd` 识别没有说明的一次性 Bash。

**在 rc.4 上调用一次性 `pwsh` 时仍要提供非空白的 `description`。** 同时适配 rc.4 和 rc.5 时可统一提供说明。只有 [rc.5](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.5) 开始允许在执行和回放 PowerShell 时省略该字段，并在 Web 客户端区分超时转后台与进程结束。前台调用返回转入后台的回执时，依据任务的后续状态判断完成情况。

工具插件仍用 `defineTool` 和根 `ToolRegistry`。内置 Chat 的 Native 根限制可见工具，验证自定义工具请使用 Standard 新会话或[独立 profile](references/profile-integration.md)。本快照的 `dsh-tools` 固定为 `0.3.0-rc.4`，`engines.dsh` 为 `^0.3.0-rc.4`。运行跨版本测试时分别锁定 CLI 和依赖。
