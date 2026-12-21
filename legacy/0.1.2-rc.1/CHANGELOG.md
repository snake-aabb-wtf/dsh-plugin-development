# DSH 0.1.2-rc.1 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.1.2-rc.1) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/a66e4702047846cdaa10c66c9d3df3951f5ea70d) · [开发入口](GUIDE.md)

Windows 的 insert 请用 `./` 或 `../` 路径。此版只将这两种路径锚定为文件 URL，直接传盘符绝对路径可能触发 ESM 协议错误。读取 profile 使用 `loadProfile`。

[profile 加载器](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/packages/boot/app-boot/src/profile.ts) · [CLI 清单](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/apps/cli/package.json) · [路径解析](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/packages/boot/app-boot/src/index.ts)

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为 `native`、`ptc` 和 `both`。只有根调用会运行 `output.presentationMeta`，嵌套 PTC 子调用跳过此投影。
- 本版 profile 加载器不按 DSH peer 或 `engines.dsh` 筛选 bundle，也没有版本豁免命令。模板保留版本声明，须另行核对包管理器的解析结果和实际宿主。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.1.2-rc.1`。
- `patchReload: live` 时，profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
- `dsh.bundle.patch` 仅接受一个文件路径。`patchReload: live` 时监听用户 patch，增删 bundle 后重启。PTC 使用 `ctx.codeRuntime`。后台任务传 `JobStart.owner = exec.agent`。
