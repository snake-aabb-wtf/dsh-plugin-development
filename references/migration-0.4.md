# 从 DSH 0.3.0-rc.5 迁移到 0.4.0-rc.1

先按插件使用的能力选读下表。只注册普通工具的插件通常只需调整依赖并重建。碰到自定义组合或宿主服务时，再查对应一节。此页依据[官方发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.4.0-rc.1)和两个标签的[源码差异](https://github.com/deepseek-ai/deepseek-harness/compare/dsh-v0.3.0-rc.5...dsh-v0.4.0-rc.1)。部分新指南归在旧版本目录，下文按实际接口分组。

| 插件使用的能力 | 先查哪里 | 验证结果 |
| --- | --- | --- |
| 所有插件 | [版本与加载](#install) | 版本检查通过，目标行实际激活 |
| Timer、关联服务、事件 | [Cordis](#cordis) | 服务可注入，监听顺序正确，卸载后回调停止 |
| 工具、PTC、前台任务 | [工具与任务](#tools) | 根注册表唯一，前后台切换只通知一次 |
| Agent、重试、委派 | [请求和生命周期](#agents) | 成功请求不会重发，结束后句柄回收 |
| 消息扩展、适配器 | [LLM](#llm) | 声明合并和类型检查通过 |
| 分支、存储、工作区 | [持久化与工作区](#sessions) | 恢复、分支、取消、删除和多目录读写符合预期 |
| Web、执行主机及组合包 | [其他集成](#integrations) | 实际宿主加载所需服务，客户端能看到变更 |

<a id="install"></a>
## 版本与加载

1. 定位旧 profile、preset、overlay、锁文件和插件 manifest。使用两个独立的 `DSH_HOME`。若需回退，升级前备份工作区与调度存储，尤其是 `storages/workspace.json`、`storages/schedule.json` 或对应 SQLite 数据库。保留会话副本，避免让旧版读取已升级的数据。
2. 以[版本文件](../assets/versions.example.json)核对依赖。`^0.3.0-rc.5` 不接受新版，升级后使用 `^0.4.0-rc.1` 和精确的 `@deepseek-ai/dsh-tools@0.4.0-rc.1`。与宿主统一 Cordis `~4.3.0`、Schemastery `~3.21.0`。上游[清单](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/package.json)保留 TypeScript 6 回退，本模板直接安装 `typescript@7.1.2` 并运行 `tsc`。
3. 用目标 CLI 添加插件，检查 `skippedBundles`、`--dump-config` 和启动日志。若必需的 [凭据服务](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/credentials-required-at-startup/guide.zh.md)启动失败，应用会停止。不要用豁免掩盖依赖或配置不匹配。用[真实 profile](profile-integration.md)复测工具、HMR 与卸载。

<a id="cordis"></a>
## Cordis 4.3

- 需要在卸载时等待的异步操作可使用 [Fiber 任务](runtime.md)。把 `ctx.fiber.signal` 交给任务，并保证它能在 effect 释放前退出。
- [Timer](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/cordis-std-timer/guide.zh.md) 的提供方仍是 `@deepseek-ai/cordis-plugin-timer`。将 `inject: ['timer']` 和 `ctx.timer` 分别改为 `inject: ['std:timer']` 与 `ctx.std.timer`。沿用旧依赖会让插件等待服务。使用 `ctx.interval` 等混入方法也需声明依赖。参见[示例](services-events.md)。
- [关联服务键](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/cordis-associate-colon/guide.zh.md)在依赖、隔离和拦截列表中用冒号，如 `'uiSession:sessionStatus'`。运行时属性访问仍写 `ctx.uiSession.sessionStatus`。
- [监听选项](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/cordis-event-options/guide.zh.md)统一传对象。把 `ctx.once(name, handler, true)` 改为 `ctx.once(name, handler, { prepend: true })`。`ctx.on` 同理。测试回调顺序和撤销后的效果。

<a id="tools"></a>
## 根注册表、PTC 和任务

`defineTool`、`ctx.tools.register`、`ToolBatchInput` 和 `ctx.tools.setRoot` 继续适用。普通工具的 `execute` 仍返回规范值，[输出投影与批次调用](tools.md)不需要为 0.4 重写。

排查 `UNKNOWN_TOOL` 时，用 `getRegistration(name, scope)` 确认作用域中的注册，再以 `get` 和 `getAll` 确认根实际暴露的入口。

**自定义组合**要移除[旧选择器](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/tool-registry-selector/guide.zh.md) `@deepseek-ai/dsh-agent-tool-presentation` 和 `config.mode`。在原声明或 `insert` 中换包名。覆盖行上的 `name` 仅作断言。使用基础组合时启用所选根并禁用另一个。preset 直接在 `plugins` 声明根，或继承最近的根。不要再嵌套调用 `ctx.plugin()` 隐藏 PTC 的依赖。

| 原模式 | 直接声明的包 | 宿主行 ID |
| --- | --- | --- |
| `native` | `@deepseek-ai/dsh-tool-registry-native` | `tool-registry-native` |
| `ptc` | `@deepseek-ai/dsh-tool-registry-ptc` | `tool-registry-ptc` |

[Node PTC](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/ptc-remove-execution-mode/guide.zh.md) 使用严格 `scoped-repl`。删除 `executionMode`、`scriptPersistence`、`replScoped` 和 `/configuration` 导入。原默认值仅作兼容，旧的非默认值会被拒绝。移除顶层 `return`，用 `inspect` 输出。确认 `systemPrompt`、TypeScript `ptcRuntime` 和 Agent 所需的 `workingDirectory` 已提供。用 `retainsState` 和请求的 `stateOwner` 判断是否跨调用保留变量，避免假定所有请求共享状态。

[任务分离](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/job-registry-detach/guide.zh.md)要求 `JobRegistry` 子类与测试替身实现 `detach(id, caller?)`。前台任务可用 `attached: true` 注册。原始列表按归属返回记录，[模型列表](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/jobs/tool-jobs/src/index.ts)另行过滤。转后台时先核对调用会话，再清除附着标记，发一次 `detached`。测试跨会话拒绝、重复分离、任务最终结算和取消清理。[任务实现与显示](tool-advanced.md)分别处理。

<a id="agents"></a>
## Agent、模型请求与子代理

[创建方](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/agent-loop-create/guide.zh.md)注入 `agents`，保留默认工厂提供方 `dsh-agent-loop`，移除 `ctx.agentLoop.create()`。使用 `handle.agent`，并在任务完成或插件释放时等待 `handle.dispose()`。实现[自定义工厂](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/agent-factory-start/guide.zh.md)时统一实现 `start(ownerCtx, request)`。

| 目的 | 调用 | `request.kind` |
| --- | --- | --- |
| 创建空会话 | `ctx.agents.create({ sessionId, meta, agentOptions })` | `create` |
| 导入或分支 | 准备好 `SessionData` 后调用 `ctx.agents.createFromData(data, { signal })` | `data` |
| 恢复已存会话 | `ctx.agents.resume({ resumeSessionId, signal })` | `resume` |

不要把历史 seed 或父会话数据传给 `create`。`data` 分支进入工厂时移交数据所有权。准备后未交付的数据由准备方关闭。工厂需要处理调用取消、所有者释放和卸载。测试注册改用 [registerTestAgent](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/agent-testing-register/guide.zh.md)。

[请求结束事件](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/agent-request-finish-event/guide.zh.md)取代 `agent/request-error`。它在每次尝试后触发，成功、失败、取消都会进入。`config.provider` 取代原来的 `provider`。下面的观察器透传所有分支。若负责重试，先排除取消、成功和不可重试的失败，限制次数。只在决定重试时返回 `{ kind: 'retry' }`，异步准备可通过 `beforeResend` 执行。

```ts
import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-agent'

export function apply(ctx: Context) {
  ctx.on('agent/request-finish', async ({ reason, config }, next) => {
    if (reason.kind === 'error' || reason.kind === 'aborted') {
      ctx.logger.warn('request ended', config.provider, reason.failure.code)
    }
    return next()
  })
}
```

- [作用域事件](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/agent-carrier/guide.zh.md)用 `agentEvents(ctx, agent)`。直接派发时以 `@deepseek-ai/dsh-scope` 的 `scopeTarget(agent, agent)` 替代 `agentCarrier`。
- [委派设置](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/subagent-parent-options/guide.zh.md)删除 `parentAgentOptionsForDelegation`。读取 `parent.model.current()` 与 `parent.options.maxTokens`，本地子代理用 `resolveChildDepth` 和 `resolveChildAgentOptions`。
- [子代理结果](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/subagent-results/guide.zh.md)不再接收 `outputSchema`。移除强制调用 `structured_output` 的提示。先检查 `result.stopReason`，再读 `result.output`，文件交付另验产物。[进程内分支](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/subagent-fork-step/guide.zh.md)可能在首轮结束前继承锁定预设的事件。需要全新预设时评估 `spawn`。

<a id="llm"></a>
## 消息、模型与压缩

[声明合并](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.3/llm-type-map-declarations/guide.zh.md)改在 `@deepseek-ai/dsh-llm/types` 进行。`ContentBlockMap`、`FinishReasonMap`、`ModelModalityMap` 同样适用。运行时值仍按公开导出导入。

```ts
import type {} from '@deepseek-ai/dsh-llm/types'

declare module '@deepseek-ai/dsh-llm/types' {
  interface MessageSourceMap {
    'acme-report': { kind: 'acme-report' }
  }
}
```

- [辅助模型](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/auxiliary-models/guide.zh.md)按任务配置。迁移标题、时间线、翻译和自动审查时核对提供方、模型、输出限制和计费。若依赖具体模型，分别核查 [pi-ai 1.10](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/pi-ai-1-10-model-catalog/guide.zh.md)、[1.11](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/pi-ai-1-11-model-catalog/guide.zh.md) 目录和[图片尺寸](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/pi-image-dimensions/guide.zh.md)限制。
- 基础压缩删除 `compactionRetries`。核对[近期消息保留方式](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/compaction-basic-retain-keys/guide.zh.md)、[压力触发](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/compaction-pressure-trigger/guide.zh.md)和[摘要输出空间](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/compaction-summary-output-room/guide.zh.md)。默认 `thresholdRatio` 为 0.9、`headroomTokens` 为 32768。小窗口配置需检查 `minSummaryTokens`。

<a id="sessions"></a>
## 会话存储、删除与工作区

- [普通分支](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/session-fork-origin-removed/guide.zh.md)去掉 `origin`，侧边对话用 `sidechat.fork`。解析 [atSeq](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/session-fork-stored-cut/guide.zh.md) 时排除仅冷读补出的崩溃结束事件。后端从已存日志读取继承前缀，[parentSource](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/session-persistence-fork-continuation/guide.zh.md) 传 `{ sessionId, endSeq, continuation }`，续写事件与继承前缀分开处理。
- [持久化后端](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/session-persistence-deletion-members/guide.zh.md)必须实现 `capabilities()` 和 `reserveDeletion(id, options?)`。不支持时声明 `{ delete: false }` 并以 `SESSION_DELETE_UNSUPPORTED` 拒绝预留。支持时预留期间阻止写入，提交调用 `delete()`，放弃调用 `release()`。验证父会话删除后已复制的分支仍可用。
- [workspace/session-stop](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/workspace-session-stop-session-ids/guide.zh.md) 接收 `{ sessionIds }`。逐个停止活动并释放资源，覆盖永久删除路径。检查正在写入和取消时的行为。
- [工作区环境](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/workspace-environment/guide.zh.md)支持多个目录。使用 `ctx.workspaceRegistry.environments.mainDirectory(workspace.defaultEnvironmentId)` 获取主目录，移除 `Workspace.path` 与 `workspace.status()`。调度和 webhook 使用 [workspaceId](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/workspace-identity-by-id/guide.zh.md)。工作区和调度存储升级到版本 3。
- [Workspace Files](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/explicit-hostid-workspace-files/guide.zh.md) 的读写相关 RPC 以 `{ path, hostId? }` 描述位置。`path` 为绝对路径，授权范围使用 `roots`。不要凭本机目录猜远程主机。按[客户端环境流](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/workspace-client-environments/guide.zh.md)同时处理基线、增量和环境移除。
- [会话历史](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.3/session-history-events/guide.zh.md)改用 `session/events`。全文检索依赖 [ctx.sessionSearch](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/session-search-service/guide.zh.md)，客户端和访问策略改用 [session/searchStream](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/session-search-remote-stream/guide.zh.md)，处理流结束、取消与不可用状态。

<a id="integrations"></a>
## 其他集成按需核对

| 涉及范围 | 迁移要点 |
| --- | --- |
| 自定义 Web 组合 | 在 `ui-commands` 前挂载[命令服务](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/client-commands/guide.zh.md)。单独加载[输入触发服务](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/input-trigger/guide.zh.md)。处理新的 [Chat 会话统计](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.2/chat-session-stats/guide.zh.md)与[目录读取接口](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/session-directory-readers/guide.zh.md)。 |
| 工作区与会话列表 | [插槽声明](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/ui-workspace/src/client/contract/slots.ts)包含 `sidebar.workspaces.header.action`。核对[滚动标记](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/conversation-scroll-marks/guide.zh.md)、[正文宽度变量](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/transcript-width-variables/guide.zh.md)和[只读预览](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.1/new-file-preview-removal/guide.zh.md)。 |
| 执行主机 | 迁移到 [exec-host-policy](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.3/exec-host-policy-rename/guide.zh.md)，按[主机工作区](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.3/exec-host-workspaces/guide.zh.md)配置，核实[会话可用主机](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.3/exec-host-allowed-hosts/guide.zh.md)和 [SSH 连接时限](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/ssh-connect-timeout/guide.zh.md)。 |
| 工作流与团队 | 清除被移除的 [workflow 与 Ralph](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.3/workflow-ralph-removal/guide.zh.md) 依赖和配置。团队菜单会影响[新根会话的默认值](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/team-menu-default/guide.zh.md)。 |
| Forge | [工作树](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/forge-worktree-split/guide.zh.md)独立，变更请求相关操作按[服务分组](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/forge-service-domains/guide.zh.md)调用。检查 `findByHead` 的失败返回值。 |
| Computer Use | 窗口坐标用 [normalized](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/cua-normalized-coordinates/guide.zh.md)，核对[系统输入请求](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.3.0-rc.4/cua-system-input-requests/guide.zh.md)与[预构建辅助程序](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.4.0-alpha.2/cua-helper-build/guide.zh.md)。保留用户既有授权选择。 |
