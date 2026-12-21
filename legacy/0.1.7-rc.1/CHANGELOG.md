# DSH 0.1.7-rc.1 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.1.7-rc.1) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/46a7f68b0922371ce7144b668b90e377d8e799f4) · [开发入口](GUIDE.md)

加载器开始支持 patch 数组和 DSH peer 检查。跳过 bundle 时直接写 stderr，返回的 profile 尚无 `skippedBundles`。后台任务改用 `JobSpec.run(job)`，PTC 对接 `ctx.ptcRuntime`。

[profile 加载器](https://github.com/deepseek-ai/deepseek-harness/blob/46a7f68b0922371ce7144b668b90e377d8e799f4/packages/boot/app-boot/src/profile.ts) · [CLI 清单](https://github.com/deepseek-ai/deepseek-harness/blob/46a7f68b0922371ce7144b668b90e377d8e799f4/apps/cli/package.json) · [路径解析](https://github.com/deepseek-ai/deepseek-harness/blob/46a7f68b0922371ce7144b668b90e377d8e799f4/packages/boot/app-boot/src/index.ts)

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为 `native`、`ptc` 和 `both`。只有根调用会运行 `output.presentationMeta`，嵌套 PTC 子调用跳过此投影。
- 按 `peerDependencies` 中的 `@deepseek-ai/dsh` 和 `@deepseek-ai/dsh-*` 范围判定兼容性。本版不读取 `engines.dsh`，模板中的同名字段供其他宿主和开发工具使用。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.1.7-rc.1`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
- `dsh.bundle.patch` 支持字符串和有序数组。启用 `dsh-hmr` 后监听 bundle 列表。后台任务传 `JobSpec.owner = exec.agent.id`。
