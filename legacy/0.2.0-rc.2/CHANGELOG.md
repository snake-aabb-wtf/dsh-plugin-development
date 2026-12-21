# DSH 0.2.0-rc.2 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.0-rc.2) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/639ed015397290b3745d163aafe02ffee4aa3f84) · [开发入口](GUIDE.md)

[CLI 插件命令](https://github.com/deepseek-ai/deepseek-harness/blob/639ed015397290b3745d163aafe02ffee4aa3f84/apps/cli/src/plugin.ts)可接收安装环境的包管理器配置，Desktop 有[独立入口](https://github.com/deepseek-ai/deepseek-harness/blob/639ed015397290b3745d163aafe02ffee4aa3f84/apps/desktop-host/src/cli.ts)。升级到 0.2.1 前将 `both` 改为所需的单一模式，检查 `engines.dsh` 与 PTC 子调用的展示数据。

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为`native`、`ptc` 和 `both`。只有根调用会运行 `output.presentationMeta`，嵌套 PTC 子调用跳过此投影。
- 按 `peerDependencies` 中的 `@deepseek-ai/dsh` 和 `@deepseek-ai/dsh-*` 范围判定兼容性。本版不读取 `engines.dsh`，模板中的同名字段供其他宿主和开发工具使用。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.2.0-rc.2`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
