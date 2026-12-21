# DSH 0.2.0-rc.1 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.0-rc.1) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/4878cdabd87d4041bdaff61d04c966883b9fd07a) · [开发入口](GUIDE.md)

独立 CLI 的 `plugin` 命令通过 PATH 找到 pnpm。后续 rc.2 开始支持由安装环境传入包管理器。排查路径问题时核对[此版 CLI](https://github.com/deepseek-ai/deepseek-harness/blob/4878cdabd87d4041bdaff61d04c966883b9fd07a/apps/cli/src/plugin.ts)，不要假定 Desktop 的内置启动入口已经存在。

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为`native`、`ptc` 和 `both`。只有根调用会运行 `output.presentationMeta`，嵌套 PTC 子调用跳过此投影。
- 按 `peerDependencies` 中的 `@deepseek-ai/dsh` 和 `@deepseek-ai/dsh-*` 范围判定兼容性。本版不读取 `engines.dsh`，模板中的同名字段供其他宿主和开发工具使用。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.2.0-rc.1`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
