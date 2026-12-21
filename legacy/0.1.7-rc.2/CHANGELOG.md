# DSH 0.1.7-rc.2 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.1.7-rc.2) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/477b4f420553e8a52c2fbccc464d7561b239c443) · [开发入口](GUIDE.md)

`loadProfileDirectory` 返回 `skippedBundles`，包含 `packageName` 和 `reason`。启动器用 `reportSkippedBundles` 报告诊断。迁移时避免重复打印跳过的 bundle。

[profile 加载器](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/boot/app-boot/src/profile.ts) · [CLI 清单](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/apps/cli/package.json) · [路径解析](https://github.com/deepseek-ai/deepseek-harness/blob/477b4f420553e8a52c2fbccc464d7561b239c443/packages/boot/app-boot/src/index.ts)

## 本版插件契约

- `ctx.tools.execute` 接收单个 `ToolExecutionInput`。传入解析后的 `arguments`，直接读取返回结果。见[调用示例](references/tools.md)。
- `ToolRuntime` 内置工具呈现和调度。`mode` 可用值为 `native`、`ptc` 和 `both`。只有根调用会运行 `output.presentationMeta`，嵌套 PTC 子调用跳过此投影。
- 按 `peerDependencies` 中的 `@deepseek-ai/dsh` 和 `@deepseek-ai/dsh-*` 范围判定兼容性。本版不读取 `engines.dsh`，模板中的同名字段供其他宿主和开发工具使用。模板将 `@deepseek-ai/dsh-tools` 固定为 `0.1.7-rc.2`。
- profile 和 home 的 patch 可热更新。修改 `--patch` 文件后重启。见[集成验证](references/profile-integration.md)。
- `dsh.bundle.patch` 支持字符串和有序数组。启用 `dsh-hmr` 后监听 bundle 列表。后台任务传 `JobSpec.owner = exec.agent.id`。
