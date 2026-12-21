# DSH 0.2.1-rc.4 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.1-rc.4) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/504a01a9578abc2c6f1fb896b1dc322c9fe24f66) · [开发入口](GUIDE.md)

[MCP 客户端](https://github.com/deepseek-ai/deepseek-harness/blob/504a01a9578abc2c6f1fb896b1dc322c9fe24f66/packages/mcp/mcp-client/src/connection.ts)在服务端未声明 resources 能力时返回空资源列表。接入 ACP 时保留 stdout 用于 JSON-RPC。升级到 rc.5 前复查自定义推理内容组件读取的字段。

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为`native` 和 `ptc`。根调用与嵌套 PTC 子调用都可以运行 `output.presentationMeta`。
- 优先按 `engines.dsh` 判断兼容性，未声明时再检查 DSH 的 peer 依赖。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.2.1-rc.4`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
