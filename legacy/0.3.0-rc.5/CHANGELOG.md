# DSH 0.3.0-rc.5 兼容与迁移

[开发指南](GUIDE.md) · [官方发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.5) · [上游源码](https://github.com/deepseek-ai/deepseek-harness/tree/42235f1263a2e7bd2e07617d27f498dcbb77a261)

此快照使用 `@deepseek-ai/dsh-tools@0.3.0-rc.5`、Cordis `~4.2.1`、Schemastery `~3.20.1` 和 TypeScript `6.0.3`。`engines.dsh` 的 `^0.3.0-rc.5` 不包含 `0.4.0-rc.1`。在该目录内使用随附的脚手架和审计工具，按[独立 profile 验证流程](references/profile-integration.md)验收。

## 从 0.3.0-rc.4 升级

内置一次性 `pwsh` 与 `bash` 的执行及回放均可省略 `description`。模型侧仍声明它和 `command` 必填。若需兼容 rc.4，调用 PowerShell 时提供非空白说明。前台调用超时转入后台时跟踪任务状态，避免误报退出码。见[终端卡片](references/tool-advanced.md#rc5-shell)。

## 与 0.4.0-rc.1 的边界

- 在此版本中，Timer 使用 `timer` 和 `ctx.timer`。事件监听器可以直接用 `{ prepend: true }`，这种写法在两版均可用。升级 Cordis 4.3 后改用 `std:timer` 和 `ctx.std.timer`。
- 0.3 的 JobRegistry 没有 `detach`，扩展任务注册表或实现前台转后台时要分别处理两版的可见性与事件。迁移还要检查自定义工具注册表、PTC 配置、Agent 工厂、会话持久化和工作区接口。
- [0.4.0-rc.1 发布说明](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.4.0-rc.1)列出了跨系列变更。迁移时分别锁定两个 CLI 版本与依赖，用独立的 `DSH_HOME` 验证。
