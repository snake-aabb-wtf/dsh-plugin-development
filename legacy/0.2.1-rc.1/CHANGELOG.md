# DSH 0.2.1-rc.1 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.1-rc.1) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/1600d8a1e140dcde43a1a0941940a0480712c011) · [开发入口](GUIDE.md)

从 0.2.0 升级时检查 `engines.dsh`，移除 `mode: both`。任务记录可关联 `JobSpec.toolCall`。[插件管理器](https://github.com/deepseek-ai/deepseek-harness/blob/1600d8a1e140dcde43a1a0941940a0480712c011/packages/boot/plugin-manager/src/types.ts)增加官方包来源与安装目标信息。[旧 schedule bundle](https://github.com/deepseek-ai/deepseek-harness/blob/1600d8a1e140dcde43a1a0941940a0480712c011/docs/upgrade-guide/v0.2.0-rc.2/schedule-bundle-retired/guide.md)已退役。

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为`native` 和 `ptc`。根调用与嵌套 PTC 子调用都可以运行 `output.presentationMeta`。
- 优先按 `engines.dsh` 判断兼容性，未声明时再检查 DSH 的 peer 依赖。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.2.1-rc.1`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
