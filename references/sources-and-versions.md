# 来源、版本与更新

核查日期为 2026-12-29。入门示例见 DeepSeek Harness 官方教程 [Your first plugin](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)。

## 版本锚点

- **发行版。** 当前基线为 `0.4.0-rc.1`，对应标签 `dsh-v0.4.0-rc.1`、提交 `a27af8b2726eccfcbdbffc1c79b5100248bb81bc`（简称 `a27af8b2`）。工具模板使用 `dsh` 范围 `"^0.4.0-rc.1"`、`@deepseek-ai/dsh-tools@0.4.0-rc.1`、`@deepseek-ai/cordis` `"~4.3.0"`、`@deepseek-ai/schemastery` `"~3.21.0"`、TypeScript `7.1.2`（上游根清单以 `typescript7` 指向默认编译器，保留 TypeScript 6 作回退）。Node 版本要求为 `^24.22.3 || >=26.13.1`。[官方发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.4.0-rc.1) · [基线清单](../assets/baseline.json) · [版本示例](../assets/versions.example.json)
- **npm 标签（2026-12-29 核查）。** `@deepseek-ai/dsh` 和 `@deepseek-ai/dsh-tools` 的 `latest`、`next` 均指向 `0.4.0-rc.1`。Cordis 和 Schemastery 的 `latest` 分别为 `4.3.0` 和 `3.21.0`，两者的 `next` 仍是更早的 alpha。以宿主依赖范围和目标锁文件为准。[DSH 标签](https://registry.npmjs.org/-/package/@deepseek-ai/dsh/dist-tags) · [dsh-tools 标签](https://registry.npmjs.org/-/package/@deepseek-ai/dsh-tools/dist-tags)
- **历史基线。** 0.3.0-rc.1 → 0.3.0-rc.2 已退役 `@deepseek-ai/dsh-cua-bundle`，由 `loadProfileDirectory` 在启动时执行 `migrateCuaBundle`。旧包迁移与后续默认开关变化分开核查。

实际开发先查目标锁文件/安装包和对应 tag/commit；发现快照与目标不同时，按目标契约调整实现。升级或迁移仅在任务要求或解决兼容问题确有必要时提出。

<a id="rc41"></a>
## 从 0.3.0-rc.5 到 0.4.0-rc.1

对照[发布差异](https://github.com/deepseek-ai/deepseek-harness/compare/dsh-v0.3.0-rc.5...dsh-v0.4.0-rc.1)，共发现 54 份有变化的升级指南。28 份位于 0.4.0 的三个 alpha 目录，另外 25 份新增指南位于更早的目录。已删除的第 54 份是旧版 SSH 主机 Node 运行时指南，未将其作为新版要求。已对照两个发行标签核查迁移点，详见[按插件能力迁移](migration-0.4.md)。目录名本身不能证明某项能力在该 RC 已经可用。

<a id="rc5"></a>
## 从 0.3.0-rc.4 到 0.3.0-rc.5

[相邻发行版差异](https://github.com/deepseek-ai/deepseek-harness/compare/dsh-v0.3.0-rc.4...dsh-v0.3.0-rc.5)中没有针对 rc.4 的独立升级指南。需要调整的是调用内置 Shell、回放工具历史或自定义终端卡片的代码。

- **调用 PowerShell。** rc.5 的一次性 `pwsh` 与 `bash` 一样，模型侧仍声明 `description` 和 `command` 必填。执行和回放可以省略说明。要兼容 rc.4，继续传入非空白说明。
- **回放命令。** 省略说明时，结合结果记录的绝对 `meta.cwd` 识别一次性 Shell。前台调用超时转为后台任务时，保留原始输入输出并跟踪任务，不能推断退出码。详见[终端卡片规则](tool-advanced.md#rc5-shell)。
- **普通插件。** `defineTool`、批次调用、Native 根注册、Cordis、profile、HMR 和 Jobs 的核心实现未变。脚手架沿用现有 TypeScript 实现，更新 `engines.dsh` 与 `dsh-tools` 即可。

<a id="rc4"></a>
## 从 0.3.0-rc.2 到 0.3.0-rc.4

对照 [rc.2 → rc.3](https://github.com/deepseek-ai/deepseek-harness/compare/dsh-v0.3.0-rc.2...dsh-v0.3.0-rc.3) 和 [rc.3 → rc.4](https://github.com/deepseek-ai/deepseek-harness/compare/dsh-v0.3.0-rc.3...dsh-v0.3.0-rc.4) 的发布源码。前一段新增三份指南，后一段没有新增指南。

| 变更 | 适配要点 |
| --- | --- |
| [Chat 工具和工作目录](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/chat-tools/guide.zh.md) | 检查 Native 根的 `allow` 以及预设中的可选目录上下文，见[工具可见性](tools.md#native-allow)。 |
| [电脑操作默认开启](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/cua-default-enabled/guide.zh.md) | 在 macOS 和 Windows 上核对 `ui-cua.enabled`，显式配置继续生效。 |
| [内置 computer-use 技能](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/computer-use-skill/guide.zh.md) | 提供方 `offerSkill` 默认开启，检查同名技能来源，见[配置迁移](packaging.md#cua-migration)。 |
| [旧 CUA 构建产物](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/cua-native-cleanup/guide.zh.md) | 此指南在 rc.2 标签中已存在，差异清单不会列出。仅旧源码工作区遇到 `make clean` 报错时核对，独立插件无需清理。 |
| 无独立升级指南的接口变化 | rc.3 新增阻塞提问的 Host 超时，rc.4 调整内置 Bash 的执行与回放兼容性，见[工具进阶](tool-advanced.md#rc4-tools)。 |

从 rc.2 到 rc.4，`defineTool` DSL、Cordis 核心源码、app-boot、HMR、Jobs、LLM 和 storage-domain 的实现没有变化。普通工具仍按原契约注册，模板调整依赖版本即可。

## 本次验证范围

Windows x64、Node `26.15.0`、pnpm `10.34.10` 下，分别用 0.3.0-rc.5 归档和 0.4.0-rc.1 主目录生成 `@acme/dsh-rc-smoke`。两版均完成类型检查、行为测试、打包预检和构建后审计。使用相应 npm CLI、最小 Native 依赖和独立 `DSH_HOME`，按[集成路线](profile-integration.md)验证了添加、配置展开、正常调用、缺参和错型、同进程文件重载、overlay 切换 `allow`、profile 禁用与恢复、CLI 移除及自然退出。

在 0.4 的附加测试中，`allow: []` 使 `greet` 退出根列表，此时 `getRegistration` 仍能查到定义。禁用或卸载后注册消失。源码契约另测 Timer 注入、Fiber 卸载、事件顺序、前台任务转后台和 Agent 创建参数，检查持久化、PTC 和类型声明。测试未连接真实模型，也未启动完整 PTC、Desktop 或 Web 界面。

## 官方资料索引

| 主题 | 官方文档与源代码 |
| --- | --- |
| 基础、配置、发布 | [basic](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)、[config](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/config)、[publish](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/publish) |
| 工具教程 | [tool](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/tool) |
| 工具 DSL 与执行上下文 | [schema.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/schema.ts)、[contracts.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/contracts.ts) |
| 工具服务、注册表与事件 | [index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/index.ts)、[registry.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/registry.ts)、[events.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/events.ts) |
| Cordis 生命周期、服务、事件 | [vendor/cordis/src](https://github.com/deepseek-ai/deepseek-harness/tree/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src) |
| 插件框架教程 | [framework](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/) |
| CLI 与 profile | [apps/cli/reference](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/apps/cli/reference/README.md) |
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
| on/once 的公开 boolean disposer 声明与普通事件实现不一致（`0.4.0-rc.1` 仍成立） | `Fiber.effect` 包装后的撤销在普通事件路径仍返回 `undefined`；按撤销行为使用，不依赖布尔结果 |

不要因为某项在此表出现就把所有旧版本视为错误；先固定目标，再决定旧接口是否仍正确。

<!-- current-only -->
## 更新方法

每次上游发布新的 `dsh-vX.Y.Z-rc.N` 预发布时，遵循 [RC 预发布同步流程](rc-release-workflow.md) 执行标准五阶段更新：通过 `scripts/sync_rc.py discover` 发现新标签，用 `scripts/sync_rc.py diff-guides` 审计相邻版本的 `docs/upgrade-guide/` 与核心接口变更，用 `scripts/sync_rc.py inspect-npm` 与 `apply-versions` 核验并更新 [assets/baseline.json](../assets/baseline.json) 和 [assets/versions.example.json](../assets/versions.example.json)，按影响面更新参考文档、脚手架模板与契约测试，最后通过全部 Python 单元测试、Node 源码契约测试与端到端脚手架构建验证。保留来源锚点并说明验证版本，避免只改日期或仅复制新教程。
<!-- /current-only -->
