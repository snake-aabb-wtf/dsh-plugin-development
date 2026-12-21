# 来源、版本与更新

核查日期为 2026-12-21。入门示例见 DeepSeek Harness 官方教程 [Your first plugin](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)。

## 版本锚点

- **发行版。** 当前基线为 `0.3.0-rc.4`，对应标签 `dsh-v0.3.0-rc.4`、提交 `22a53e17f6b4c38096bfa655da76c46f2f9887b3`（简称 `22a53e17`）。工具模板使用 `dsh` 范围 `"^0.3.0-rc.4"`、`@deepseek-ai/dsh-tools@0.3.0-rc.4`、`@deepseek-ai/cordis` `"~4.2.1"`、`@deepseek-ai/schemastery` `"~3.20.1"`、TypeScript `6.0.3`（上游同时支持 TypeScript 7 兼容检查）。Node 版本要求为 `^24.22.3 || >=26.13.1`。[官方发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.4) · [基线清单](../assets/baseline.json) · [版本示例](../assets/versions.example.json)
- **npm 标签（2026-12-21 核查）。** `@deepseek-ai/dsh` 的 `latest` 与 `next` 均为 `0.3.0-rc.4`，`alpha` 为 `0.3.0-alpha.1`；`@deepseek-ai/dsh-tools` 的 `next` 为 `0.3.0-rc.4`、`alpha` 为 `0.3.0-alpha.1`，但 `latest` 仍为 `0.0.1-rc.1`；`@deepseek-ai/cordis` 的 `latest` 为 `4.2.1`；`@deepseek-ai/schemastery` 的 `latest` 为 `3.20.1`。安装 `@deepseek-ai/dsh-tools` 时切勿直接使用 `latest`，标签可移动，复现构建应锁定目标精确版本并在 `engines.dsh` 中声明带预发布下界的 SemVer 范围（如 `^0.3.0-rc.4`）。[DSH 标签](https://registry.npmjs.org/-/package/@deepseek-ai/dsh/dist-tags) · [dsh-tools 标签](https://registry.npmjs.org/-/package/@deepseek-ai/dsh-tools/dist-tags)
- **历史基线。** rc.1 → rc.2 已退役 `@deepseek-ai/dsh-cua-bundle`，由 `loadProfileDirectory` 在启动时执行 `migrateCuaBundle`。旧包迁移与后续默认开关变化分开核查。

实际开发先查目标锁文件/安装包和对应 tag/commit；发现快照与目标不同时，按目标契约调整实现。升级或迁移仅在任务要求或解决兼容问题确有必要时提出。

<a id="rc4"></a>
## 从 rc.2 到 rc.4

对照 [rc.2 → rc.3](https://github.com/deepseek-ai/deepseek-harness/compare/dsh-v0.3.0-rc.2...dsh-v0.3.0-rc.3) 和 [rc.3 → rc.4](https://github.com/deepseek-ai/deepseek-harness/compare/dsh-v0.3.0-rc.3...dsh-v0.3.0-rc.4) 的发布源码。前一段新增三份指南，后一段没有新增指南。

| 变更 | 适配要点 |
| --- | --- |
| [Chat 工具和工作目录](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/docs/upgrade-guide/v0.3.0-rc.2/chat-tools/guide.zh.md) | 检查 Native 根的 `allow` 以及预设中的可选目录上下文，见[工具可见性](tools.md#native-allow)。 |
| [电脑操作默认开启](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/docs/upgrade-guide/v0.3.0-rc.2/cua-default-enabled/guide.zh.md) | 在 macOS 和 Windows 上核对 `ui-cua.enabled`，显式配置继续生效。 |
| [内置 computer-use 技能](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/docs/upgrade-guide/v0.3.0-rc.2/computer-use-skill/guide.zh.md) | 提供方 `offerSkill` 默认开启，检查同名技能来源，见[配置迁移](packaging.md#cua-migration)。 |
| [旧 CUA 构建产物](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/docs/upgrade-guide/v0.3.0-rc.2/cua-native-cleanup/guide.zh.md) | 此指南在 rc.2 标签中已存在，差异清单不会列出。仅旧源码工作区遇到 `make clean` 报错时核对，独立插件无需清理。 |
| 无独立升级指南的接口变化 | rc.3 新增阻塞提问的 Host 超时，rc.4 调整内置 Bash 的执行与回放兼容性，见[工具进阶](tool-advanced.md#rc4-tools)。 |

从 rc.2 到 rc.4，`defineTool` DSL、Cordis 核心源码、app-boot、HMR、Jobs、LLM 和 storage-domain 的实现没有变化。普通工具仍按原契约注册，模板调整依赖版本即可。

### 本次验证范围

在 Windows x64、Node `26.15.0`、pnpm `10.34.10` 上，用随附版本文件生成 `@acme/dsh-rc-smoke` 并本地链接到独立 rc.4 profile。按[集成路线](profile-integration.md)验证了 CLI 添加、配置展开、正常调用、缺参和错型、同进程 JS 重载、overlay 切换 `allow`、profile 禁用与恢复、CLI 移除及自然退出。首次精简安装缺少平台原生包，补齐后通过。验证使用 Native 根，未覆盖真实模型、PTC、Desktop 或 Web 界面。

## 官方资料索引

| 主题 | 官方文档与源代码 |
| --- | --- |
| 基础、配置、发布 | [basic](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)、[config](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/config)、[publish](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/publish) |
| 工具教程 | [tool](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/tool) |
| 工具 DSL 与执行上下文 | [schema.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/core/tools/src/schema.ts)、[contracts.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/core/tools/src/contracts.ts) |
| 工具服务、注册表与事件 | [index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/core/tools/src/index.ts)、[registry.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/core/tools/src/registry.ts)、[events.ts](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/core/tools/src/events.ts) |
| Cordis 生命周期、服务、事件 | [vendor/cordis/src](https://github.com/deepseek-ai/deepseek-harness/tree/22a53e17f6b4c38096bfa655da76c46f2f9887b3/vendor/cordis/src) |
| 插件框架教程 | [framework](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/) |
| CLI 与 profile | [apps/cli/reference](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/apps/cli/reference/README.md) |
| 具体高级主题 | 对应专题参考中包含已核实的文档与类型路径 |

参考文档均为面向开发的提炼与组合，不是上游文档镜像。API 代码片段用于解释和模板，权威定义仍是目标版本的公开契约。

## 已知差异与处理原则

| 差异 | 实施决定 |
| --- | --- |
| `tool-registry-native` / `tool-registry-ptc` 已取代 `tool-executor-*`，且 tools 服务移除了旧 mode/maxParallelSubCalls 配置 | 使用 `@deepseek-ai/dsh-tool-registry-native` / `-ptc`（行名 `tool-registry-native` / `tool-registry-ptc`）与 `ctx.tools.setRoot()`，不再引用已移除的 `tool-executor-*`、`setExecutor()` 或历史模式字段 |
| 旧调用示例可能展示单次 tools.execute | 当前快照用批量输入；优先用目标框架/testkit 产生合法调用 |
| Job owner 示例有时使用 agent 对象 | 当前源码要求 SessionId，示例若适用使用 `exec.agent.id` 并核实目标版本 |
| 旧 PTC 说明对 presentationMeta 的叙述不同 | 按目标 contracts 的 native/nested durable projection 契约 |
| Host presenters 与 Web UI 的实现范围不同 | 前端专用 slot 需要 client 插件；不承诺 host API 自动提供 Web 卡片 |
| LLM 教程与 runtime 错误归一化细节有差异 | 返回规范 adapter finish/error；查目标 LlmRuntime 与 adapter types |
| 基础教程要求 overlay 使用绝对路径，但当前 loader 会锚定相对 insert 名称 | `./`、`../` 按各 patch 文件目录解析；绝对路径也支持。非 insert 的 name 仍是字面断言 |
| 入门教程建议 bundle/profile 分开，但公开类型与 reader 接受多角色 | 普通包仍可分工；共存只作约定提示，不作为审计错误或完整激活保证 |
| 当前 bundle reader 接受空 patch 数组 | `patch: []` 合法，表示没有自身 patch 文件；仍拒绝错型/缺失及无效文件路径 |
| kill 请求与 owner/service teardown 的等待契约不同 | kill 可立即返回 stopping；资源复用须确认生产者 done/实际清理。teardown 可能强制失败记录，终态/settlement 本身不总能证明工作停止 |
| on/once 的公开 boolean disposer 声明与普通事件实现不一致（`0.3.0-rc.4` 仍成立） | `Fiber.effect` 包装后的撤销在普通事件路径仍返回 `undefined`；按撤销行为使用，不依赖布尔结果 |

不要因为某项在此表出现就把所有旧版本视为错误；先固定目标，再决定旧接口是否仍正确。

<!-- current-only -->
## 更新方法

每次上游发布新的 `dsh-vX.Y.Z-rc.N` 预发布时，遵循 [RC 预发布同步流程](rc-release-workflow.md) 执行标准五阶段更新：通过 `scripts/sync_rc.py discover` 发现新标签，用 `scripts/sync_rc.py diff-guides` 审计相邻版本的 `docs/upgrade-guide/` 与核心接口变更，用 `scripts/sync_rc.py inspect-npm` 与 `apply-versions` 核验并更新 [assets/baseline.json](../assets/baseline.json) 和 [assets/versions.example.json](../assets/versions.example.json)，按影响面更新参考文档、脚手架模板与契约测试，最后通过全部 Python 单元测试、Node 源码契约测试与端到端脚手架构建验证。保留来源锚点并说明验证版本，避免只改日期或仅复制新教程。
<!-- /current-only -->
