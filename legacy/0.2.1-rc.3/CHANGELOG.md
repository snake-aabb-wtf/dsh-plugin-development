# DSH 0.2.1-rc.3 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.1-rc.3) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/1f81c047fc48fa190a683e469daa699857e9afe8) · [开发入口](GUIDE.md)

工作区中新建会话可能[复用已有的空白 Session](https://github.com/deepseek-ai/deepseek-harness/blob/1f81c047fc48fa190a683e469daa699857e9afe8/docs/upgrade-guide/v0.2.1-rc.2/new-session-blank-reuse/guide.md)。绑定会话资源时核对 Session 身份，避免假定每次点击都产生新实例。[DeepSeek 模型列表](https://github.com/deepseek-ai/deepseek-harness/blob/1f81c047fc48fa190a683e469daa699857e9afe8/packages/llm/llm-deepseek/src/listing.ts)也要按当前配置核对。

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为`native` 和 `ptc`。根调用与嵌套 PTC 子调用都可以运行 `output.presentationMeta`。
- 优先按 `engines.dsh` 判断兼容性，未声明时再检查 DSH 的 peer 依赖。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.2.1-rc.3`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
