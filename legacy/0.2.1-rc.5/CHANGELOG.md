# DSH 0.2.1-rc.5 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.1-rc.5) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/b830ec950faba0a46dda564be3e2d854afed94f1) · [开发入口](GUIDE.md)

[推理正文插槽](https://github.com/deepseek-ai/deepseek-harness/blob/b830ec950faba0a46dda564be3e2d854afed94f1/docs/upgrade-guide/v0.2.1-rc.4/reasoning-body-props/guide.md)用 `text` 提供显示文本，`rawText` 保留原始内容。迁移到 0.2.2 时需重写单次调用为批次输入，另挂载对应的执行器，移除 `dsh-tools` 的模式和并发配置。

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为`native` 和 `ptc`。根调用与嵌套 PTC 子调用都可以运行 `output.presentationMeta`。
- 优先按 `engines.dsh` 判断兼容性，未声明时再检查 DSH 的 peer 依赖。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.2.1-rc.5`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
