# DSH 0.1.5-rc.3 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.1.5-rc.3) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/a4c74a91e06b00fe0b0937bde982170c526cc842) · [开发入口](GUIDE.md)

CLI 清单将 Cordis 和 Schemastery 固定为 `4.0.2` 和 `3.18.2`。升级到 0.1.7 时将后台任务 owner 改为会话 ID，并重新检查版本声明、HMR 服务与 PTC 依赖。

[profile 加载器](https://github.com/deepseek-ai/deepseek-harness/blob/a4c74a91e06b00fe0b0937bde982170c526cc842/packages/boot/app-boot/src/profile.ts) · [CLI 清单](https://github.com/deepseek-ai/deepseek-harness/blob/a4c74a91e06b00fe0b0937bde982170c526cc842/apps/cli/package.json) · [路径解析](https://github.com/deepseek-ai/deepseek-harness/blob/a4c74a91e06b00fe0b0937bde982170c526cc842/packages/boot/app-boot/src/index.ts)

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为 `native`、`ptc` 和 `both`。只有根调用会运行 `output.presentationMeta`，嵌套 PTC 子调用跳过此投影。
- 本版 profile 加载器不按 DSH peer 或 `engines.dsh` 筛选 bundle，也没有版本豁免命令。模板保留版本声明，须另行核对包管理器的解析结果和实际宿主。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.1.5-rc.3`。
- `patchReload: live` 时，profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
- `dsh.bundle.patch` 仅接受一个文件路径。`patchReload: live` 时监听用户 patch，增删 bundle 后重启。PTC 使用 `ctx.codeRuntime`。后台任务传 `JobStart.owner = exec.agent`。
