# 来源、版本与更新

核查日期为 2026-12-21。入门示例见 DeepSeek Harness 官方教程 [Your first plugin](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)。

## 版本锚点

- **发行版。** 当前基线为 `0.3.0-rc.3`，对应标签 `dsh-v0.3.0-rc.3`、提交 `181d6850adc0aee018af2e4d66def7f42f23e3be`（简称 `181d6850`）。工具模板使用 `dsh` 范围 `"^0.3.0-rc.3"`、`@deepseek-ai/dsh-tools@0.3.0-rc.3`、`@deepseek-ai/cordis` `"~4.2.1"`、`@deepseek-ai/schemastery` `"~3.20.1"`、TypeScript `6.0.3`（上游同时支持 TypeScript 7 兼容检查）。Node 版本要求为 `^24.22.3 || >=26.13.1`。[官方发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.3) · [基线清单](../assets/baseline.json) · [版本示例](../assets/versions.example.json)
- **版本复现。** 以[本地基线](../assets/baseline.json)和[依赖清单](../assets/versions.example.json)为准。`@deepseek-ai/dsh-tools@0.3.0-rc.3` 已发布。npm 标签会移动，请按精确版本检查制品。
- **历史基线。** rc.1 → rc.2 已退役 `@deepseek-ai/dsh-cua-bundle`，由 `loadProfileDirectory` 在启动时执行 `migrateCuaBundle`。旧包迁移与后续默认开关变化分开核查。

实际开发先查目标锁文件/安装包和对应 tag/commit；发现快照与目标不同时，按目标契约调整实现。升级或迁移仅在任务要求或解决兼容问题确有必要时提出。

<a id="rc3"></a>
## 从 rc.2 到 rc.3

从 rc.2 升到 rc.3 时，上游新增三份升级指南。

| 变更 | 适配要点 |
| --- | --- |
| [Chat 工具和工作目录](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/docs/upgrade-guide/v0.3.0-rc.2/chat-tools/guide.zh.md) | 检查 Native 根的 `allow` 以及预设中的可选目录上下文，见[工具可见性](tools.md#native-allow)。 |
| [电脑操作默认开启](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/docs/upgrade-guide/v0.3.0-rc.2/cua-default-enabled/guide.zh.md) | 在 macOS 和 Windows 上核对 `ui-cua.enabled`，显式配置继续生效。 |
| [内置 computer-use 技能](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/docs/upgrade-guide/v0.3.0-rc.2/computer-use-skill/guide.zh.md) | 提供方 `offerSkill` 默认开启，检查同名技能来源，见[配置迁移](packaging.md#cua-migration)。 |
| [旧 CUA 构建产物](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/docs/upgrade-guide/v0.3.0-rc.2/cua-native-cleanup/guide.zh.md) | 此指南在 rc.2 标签中已存在，差异清单不会列出。仅旧源码工作区遇到 `make clean` 报错时核对，独立插件无需清理。 |
| 无独立升级指南的接口变化 | rc.3 新增阻塞提问的 Host 超时，见[工具进阶](tool-advanced.md#rc3-tools)。 |

从 rc.2 到 rc.3，`defineTool` DSL、Cordis 核心源码、app-boot、HMR、Jobs、LLM 和 storage-domain 的实现没有变化。普通工具仍按原契约注册，模板调整依赖版本即可。

## 快照核验

在 Windows x64 和 Node `26.15.0` 上，生成的插件解析到 `@deepseek-ai/dsh-tools@0.3.0-rc.3`、Cordis `4.2.1` 和 Schemastery `3.20.1`。类型检查、五项工具行为测试、打包预检与构建后审计均通过。发行版依赖范围允许的补丁版本可能随安装时间变化。复现时保留锁文件。

使用独立 `DSH_HOME` 与对应版本 Native 插件，验证了 CLI 添加和移除、调用成功、参数校验、同进程 JS 热重载、profile 禁用与恢复、卸载后的 `UNKNOWN_TOOL` 和自然退出。首次切换 `allow` 时等待配置事件超时。复测先确认启动时的配置重组完成，再依次设置 `[]`、`[greet]`，分别得到 `UNKNOWN_TOOL` 和正常返回。范围限于上述服务组合，不覆盖完整安装、模型、PTC 或图形界面。

## 官方资料索引

| 主题 | 官方文档与源代码 |
| --- | --- |
| 基础、配置、发布 | [basic](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)、[config](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/config)、[publish](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/publish) |
| 工具教程 | [tool](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/tool) |
| 工具 DSL 与执行上下文 | [schema.ts](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/packages/core/tools/src/schema.ts)、[contracts.ts](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/packages/core/tools/src/contracts.ts) |
| 工具服务、注册表与事件 | [index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/packages/core/tools/src/index.ts)、[registry.ts](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/packages/core/tools/src/registry.ts)、[events.ts](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/packages/core/tools/src/events.ts) |
| Cordis 生命周期、服务、事件 | [vendor/cordis/src](https://github.com/deepseek-ai/deepseek-harness/tree/181d6850adc0aee018af2e4d66def7f42f23e3be/vendor/cordis/src) |
| 插件框架教程 | [framework](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/) |
| CLI 与 profile | [apps/cli/reference](https://github.com/deepseek-ai/deepseek-harness/blob/181d6850adc0aee018af2e4d66def7f42f23e3be/apps/cli/reference/README.md) |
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
| on/once 的公开 boolean disposer 声明与普通事件实现不一致（`0.3.0-rc.3` 仍成立） | `Fiber.effect` 包装后的撤销在普通事件路径仍返回 `undefined`；按撤销行为使用，不依赖布尔结果 |

不要因为某项在此表出现就把所有旧版本视为错误；先固定目标，再决定旧接口是否仍正确。
