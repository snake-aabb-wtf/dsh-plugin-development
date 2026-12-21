# DSH 0.2.1-rc.2 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.1-rc.2) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/687f282e8625c6b8d11ff58211a90524be2e4317) · [开发入口](GUIDE.md)

网页能力扩展了 [DeepSeek API 搜索提供方](https://github.com/deepseek-ai/deepseek-harness/blob/687f282e8625c6b8d11ff58211a90524be2e4317/packages/web/web-deepseek-api/src/index.ts)。区分可用的 provider 和基础组合选中的 provider，检查 `web.searchProvider` 以及最终配置。单次工具执行接口沿用 rc.1。

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为`native` 和 `ptc`。根调用与嵌套 PTC 子调用都可以运行 `output.presentationMeta`。
- 优先按 `engines.dsh` 判断兼容性，未声明时再检查 DSH 的 peer 依赖。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.2.1-rc.2`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
