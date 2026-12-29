# 工具高级契约：策略、后台任务、PTC 与 UI

本页延续 [tools.md](tools.md)，基线为 DSH `0.4.0-rc.1`（`a27af8b2726eccfcbdbffc1c79b5100248bb81bc`）。请按目标版本确认导出和组合方式。
网站 cookbook 与当前源码存在漂移，不能把不同版本接口拼接成一个示例。

## 1. 部署策略放在工具执行管道

内置 Native / PTC 根注册表复用的共享管道顺序为：
输入快照与宿主解析 / 取消检查 → `tools/pre-execute` → 单调 guard → `tools/execute`
→ body / canonical output → `projectContent` → `tools/post-execute`
→ `finalizeContent` → 冻结规范结果 → `tools/result`。
外层失败可能跳过部分阶段，不能假定每次都进入 post hook。
自定义根注册表下模型直调仍经由 `ctx.tools.execute()` 进入共享管道；自定义嵌套派发则需审查它自己如何保持部署策略。

| 扩展点 | 合同与用途 |
|---|---|
| `tools/pre-execute(exec, next)` | 返回 allow / deny / cancel / ask；决定是否执行 |
| `ctx.tools.guard(fn)` | 返回 `undefined` 时继续。拒绝时同步返回字符串或 `{ reason, info? }`，首个拒绝生效 |
| `tools/execute(exec, next)` | 包装派发，返回 `ToolExecutionResult`；用于 deadline、观测等 |
| `tools/post-execute(exec, result, next)` | accept 替换一种投影、附加上下文，或 block |
| `tools/result(exec, result)` | 只观察最终冻结结果；监听器失败被隔离 |

```ts
// 部署侧示例；通常单独放进 policy 插件并声明 inject: ['tools']。
ctx.on('tools/pre-execute', async (exec, next) => {
  if (exec.name === 'acme_delete_all') {
    return { kind: 'deny', reason: 'Bulk deletion is disabled.' }
  }
  return next()
})
ctx.tools.guard(exec => {
  if (exec.name === 'acme_destroy_workspace') {
    return {
      reason: 'Workspace destruction is disabled.',
      info: { name: 'WorkspacePolicyError', code: 'WORKSPACE_PROTECTED' },
    }
  }
})
```

`ask` 仅在 approval 返回 `allowed-once` 后执行；缺服务、无可用通道、拒绝或取消不能放行。
策略需要查看当前调用对应的工具定义时，直接读取 `exec.definition`，不再调用 `ctx.tools.get(exec.name, exec.agent)`（PTC 根下 `ctx.tools.get` 只返回 `run_code`）。
pre hook 不改写参数：调用已被记录和展示，身份、目标宿主（`exec.host`）及输入都已经固定。
post 的 `accept` 可替换 `content` 或 `value`，不能同一 decision 同时替换两者。
替换 content 保留原 canonical value；替换 value 必须过原输出 schema，并重新投影文本和 metadata。
guard 的 `reason` 会显示给模型，可选的 `info`（`ToolErrorInfo`）提供结构化错误标识（`name`、`code` 及仅持久化的可选 `reason`），供策略和持久化诊断读取；`tools/pre-execute` 的 `deny` 与 post 的 `block` 同样支持 `info`，且 `block` 会将结果变成无成功 value 的失败（已经发生的副作用仍然存在）。
失败结果记录的持久化错误标识还包括审批拒绝（`name: 'ApprovalError'`，错误码 `APPROVAL_REJECTED` / `APPROVAL_CANCELLED` / `APPROVAL_UNAVAILABLE`）以及执行宿主错误（`HostUnsupportedError` / `HOST_UNSUPPORTED`、`HostUnavailableError` / `HOST_UNAVAILABLE`）；这些结构化字段仅用于策略和持久化诊断，不会混入模型文本。
隐私脱敏必须考虑 Native 文本、PTC value、metadata、持久日志四个表面。
不要自动重试具有副作用的工具；先确认幂等性、部分提交和重复执行的语义。

来源：[事件签名](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/events.ts)、[post 决策与 guard 类型](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/contracts.ts)、[结构化错误码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/error-codes.ts)。

## 2. 超时必须等待实际清理

工具声明 `timeoutMs` 时，需组合 `@deepseek-ai/dsh-tool-call-timeout-policy`。
该预算是 Host 元数据，不进入模型 Schema；同进程工具仍必须协作响应 `exec.signal`。
只有 around-dispatch 视图允许替换 signal，并且必须恢复；原调用的取消会重新融合进替换信号。
不能删除信号、篡改 call identity，也不能以“超时已返回”为由放任底层工作继续。
工具持有的连接、子进程、临时文件和监听器应在 promise 结算前释放。
`projectContent` 在 post policy 前安装执行期准备的内容，后续 policy 仍然有最终权威。
`finalizeContent` 同步处理所有规范结果，包括绕过 post 的外层失败；返回 undefined 表示保留。
它应是全函数且不抛错，不负责改 canonical value、错误身份或执行状态。

来源：[Timeout policy 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/guard/timeout-policy/src/index.ts)、[清理与取消回归测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/tests/tools.spec.ts)。

## 3. 后台任务必须由 jobs runtime 持有

在已有 agent/tools 基础组合上，后台能力的典型提供者和模型控制器为：

```yaml
- name: '@deepseek-ai/dsh-jobs-local'
- name: '@deepseek-ai/dsh-tool-jobs'
```

`@deepseek-ai/dsh-jobs` 本身是抽象契约，直接加载它不会得到可工作的 registry。
生产者还应通过配置决定是否暴露 `run_in_background`，并在执行时再次拒绝禁用分支。
`start()` 先验证 owner、controller 与准入，再同步调用 `run(job)` 启动工作。
如果 owner 的组合没有控制器，必须在工作开始前失败，不能创建无法收集或停止的任务。
基线 `JobSpec.owner` 是 **SessionId**，应取 `exec.agent.id`，不是 Agent 对象。
无 owner 的任务对所有调用者开放；不要将漏写 owner 作为正常会话工具的降级。
任务 ID 是不透明的注册结果，不能自己拼接、猜后缀或依赖旧文档 `bash-1` 的格式。

### 前台任务转后台

支持超时转后台的前台任务以 `attached: true` 注册。`ctx.jobs.list(sessionId)` 仍返回该会话可访问的附着记录，`job_list` 和界面会过滤它们。确定转后台时调用 `ctx.jobs.detach(id, sessionId)`。该方法按 `get` 的规则校验归属，首次切换清除 `attached` 并发出 `detached`，再次调用不重复派发。自定义 `JobRegistry` 和测试替身须实现该方法，穷举 `JobEvent` 时补齐此分支。`description` 去除首尾空白后用于显示，空白时回退到 `label`。转后台后仍需等待最终结算。

下面是生产者适配器，`work` 是插件自己的业务函数，承诺取消后释放资源再结算。
在 `defineTool.execute` 中调用它之前，应完成配置、参数与权限验证。

```ts
import type { Context } from '@deepseek-ai/cordis'
import { ToolContextUnavailableError, type ToolRunContext } from '@deepseek-ai/dsh-tools'
import type { JobOutcome } from '@deepseek-ai/dsh-jobs'
declare module '@deepseek-ai/dsh-jobs' {
  interface JobKindMap { 'acme-export': 'acme-export' }
}

function startExport(ctx: Context, exec: ToolRunContext,
  work: (signal: AbortSignal, append: (text: string) => void) => Promise<void>) {
  exec.signal.throwIfAborted()
  if (!exec.agent) throw new ToolContextUnavailableError('Export requires an owning agent')
  const jobId = ctx.jobs.start({
    kind: 'acme-export', label: 'Export data', owner: exec.agent.id,
    toolCall: { callId: exec.callId, rootCallId: exec.rootCallId },
    outputLimitBytes: 4096,
    run(job) {
      const controller = new AbortController()
      const done: Promise<JobOutcome> = (async () => {
        try {
          await work(controller.signal, text => job.append(text))
          return { status: controller.signal.aborted ? 'killed' : 'completed' }
        } catch (error) {
          return { status: controller.signal.aborted ? 'killed' : 'failed',
            detail: error instanceof Error ? error.message : String(error) }
        }
      })()
      return { cancel: reason => controller.abort(reason), done }
    },
  })
  return { kind: 'background' as const, jobId }
}
```

调用插件需要声明 jobs 依赖，并为 `{ kind: 'background', jobId }` 定义输出 Schema。
`cancel(reason?)` 必须同步、幂等，最终让 `done` 结算；`done` 不得 reject。
`done` 表示资源已释放，不能只表示业务计算结束。
公开任务 ID 后用任务自己的取消信号；外层调用后来的取消不应误杀已经发布的后台任务。
停止由 `job_kill`、owner 销毁和服务 teardown 管理；前台任务仍跟随 `exec.signal`。`JobRegistry.kill` 同步发出取消请求并返回 `requested` 或 `already-finished`；`job_kill` 返回 `cancellation-requested` 时任务仍可处于 `stopping`。不能把 `await job_kill` 返回当作 producer 已释放资源：应确认生产者清理完成并结算 `done`，再复用临时目录、端口等资源。正常 registry settlement/终态由生产者完成推动，owner/service teardown 会等待 settlement；但若 teardown 时 `cancel` 抛错，运行时可仅强制把记录标为 failed 并报告工作可能遗留，此时 settlement/终态本身不能证明底层工作已停止，必须另行确认资源释放。
`start()` 的同步 starter 抛错时，生产者自己回收已分配的部分资源。
本地 registry 不承诺进程重启后继续执行；持久日志不等于持久执行。

来源：[JobSpec / JobHooks](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/jobs/jobs/src/types.ts)、[正式 Bash 生产者](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/shell/tool-bash/src/index.ts)、[JobKind 合并测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/jobs/jobs-local/tests/jobs.spec.ts)。

## 4. 输出流、通知与上下文

`JobHandle.append(text, options?)` 推入有界输出环，`updateProgress(line)` 更新短状态。
或由 `JobSpec.output` 提供按绝对字节偏移读取的 pull source，registry 负责泵送和最终 drain。
模型的 `read()` 消费游标；观察者的 `readAt()` 不消费，两者不能相互偷走输出。
保留窗口溢出时必须报告 `lossy` / gap；不要让截断结果看起来完整。
`stdout` / `stderr` 进入模型消费面，`log` 仅供观察者；`outputLimitBytes` 与环保留大小是独立限制。
不要用定时循环反复 `agent.inject` 模拟 jobs；控制器已经负责完成通知和防止重复投递。
普通异步上下文可用 `exec.agent.inject`，但不会唤醒 idle Agent；当前 API 接受合法的 `UserMessage`。
在 `@deepseek-ai/dsh-llm/types` 上合并 `MessageSourceMap` 并通过消息工厂构造消息，见[类型扩展示例](migration-0.4.md#llm)。
不要照抄退役的 `{ kind: 'plugin', plugin: '...' }` wrapper 或省略当前消息标识要求。
调用尚未结束时要随结果携带上下文，使用 `exec.deferContext()`，不要制造结果前的乱序注入。

来源：[Job registry 契约](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/jobs/jobs/src/index.ts)、[Agent inbox 方法](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/agent/src/runtime-types.ts)。

## 5. PTC 自动使用同一份工具契约

基线选择 `@deepseek-ai/dsh-tool-registry-ptc`（Loader row `tool-registry-ptc`）和兼容的 TypeScript PTC runtime（`@deepseek-ai/dsh-ptc-runtime-node`），而不是旧版 `dsh-tool-executor-ptc` 或 `dsh-tools.config.mode`。
旧版 `/run-code` 入口、`createRunCodeTool()` 与 `RunCodeConfig` 均已移除：需要在直调工具旁挂载命名程序工具时，使用 `new PtcToolRegistry(ctx, { name, description?, runtime?, host?, config? })` 并通过 `ctx.tools.include()` 纳入作用域，配置类型改为 `PtcToolRegistry.Config`。
Python PTC（`@deepseek-ai/dsh-experimental-ptc-runtime-python` 及任何 `language: 'python'` provider）已彻底移除，`PtcRuntime` 必须声明 `language: 'typescript'`。
0.4 的 Node PTC 只使用严格模式 `scoped-repl`，拒绝顶层 `return`。删除 `executionMode`、`scriptPersistence`、`replScoped` 以及 `/configuration` 导入。旧默认值仅为兼容而忽略，不能再选择 `per-call`。用 `runtime.retainsState` 和实际 `stateOwner` 判断保留行为。常规 `run_code` 按存活 Agent 保留变量，一次性提权和部分嵌套调用使用临时进程。子调用按运行时提供的绑定参数工作，不要自行补入被省略的权限字段。

PTC 模型直接调用保留的 `run_code`，程序内通过自动生成的 SDK 调用能力：

```ts
const greeting = await tools.acme_greet({ person: 'Ada' })
inspect(greeting)
// 非标识符工具名采用 tools['acme-export'](args)。
```

`ToolArgsMap` / `ToolOutputMap` 由参数与 canonical output schema 生成。
成功 binding 得到策略之后的 canonical value；失败抛 `ToolCallError`。
程序只依赖它的 `name`、`toolName` 与人类可读 `message`，不要假设有内部错误 code 或失败 union。
工具无需另写 PTC 专用 handler，也不能从 Native 提示语中正则提取任务 ID。
作用域限制、`AgentToolRegistry` 可见性和执行策略同样作用于子调用；隐藏工具不能通过程序绕过。
模型直接调用仅绑定在程序内的工具名时，会在 `tools/pre-execute`、approval、guard 与包装器**之前**直接以 `UNKNOWN_TOOL` 拒绝，并列出可直接调用的入口名（例如 `unknown tool "<name>"; tools you can call directly: run_code`）。
当前 PTC 根注册表单独配置子调用配额（`maxSubCallsPerMinute`）与并发（`maxParallelSubCalls`）；根 `run_code` 独占，子调用仍受并行安全分类约束。
canonical 中间值没有模型结果截断上限，不代表无限内存；生产者自己约束获取量与内存。
只有外层程序日志和返回值跨模型输出上限；把巨大结果全打印会失去 PTC 的筛选收益。
取消和超时可能保留已经完成的副作用；PTC 不会自动安全重放有副作用的整段程序。

来源：[PTC 根注册表](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tool-registry-ptc/README.md)、[生成的 SDK 契约](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tool-registry-ptc/src/ts-types.ts)。

## 6. Host 卡片与 Web Client 是两个消费路径

`output.render` 提供模型内容；Host `presentCall` / `presentResult` 提供中立展示意图。
pending card 可选 `generic` / `terminal` / `diff`；结果另有 `read` / `search` / `web`。
它们必须只从 args 与结果投影，不做文件读取、请求、随机、时间读取或 Session 查询。
读文件和检索没有对应的 pending `read` / `search` card，执行前用 generic。
diff 的真实旧文本与应用后 hunk 应在执行时获取并投影到 durable metadata。
不要为 UI 在 canonical value 或 Native 文本中混入 console 围栏、相对路径装饰或 React props。
`defineTool` 的展示包装会软校验旧日志参数，损坏或不兼容输入应退回 generic。

Web Client **不消费 Host 的 presentCall / presentResult**。
它通过 Client 插件的 keyed slot `tool.call.toolview` 按 wire 工具名选择组件。
组件从 ToolCallBlock 的 args、content、isError、meta、parentCallId 与 Session 路径事实派生 props。
浏览器侧独立验证 wire 值；缺失、错误或旧版数据退回通用行，不能使会话重放崩溃。
需要专用 Web 卡片时实现 Client 扩展；不要把 Host 工具实现 import 到浏览器包。
`output.presentationMeta(args, value)` 保存有界领域事实，不能保存“选中了哪个 React 卡片”。
本基线 native 和嵌套 PTC 都投影 metadata；网站 cookbook 的“嵌套调用跳过 projector”已落后。

在 `0.4.0-rc.1` 上编写或维护 Web Client 插件时，还需注意四项前端契约变化：

- **`immediately: true` 动态 Client 包与 `/client` 路径**：`@deepseek-ai/dsh-client-ui-slots`、`@deepseek-ai/dsh-client-ui-primitives`、`@deepseek-ai/dsh-client-ui-dockkit` 与 `@deepseek-ai/dsh-client-ui-react` 均为 `immediately: true` 动态插件包。引用类型、值或 `declare module` 扩充时推荐统一使用 `<package>/client`（Node 侧包根现在只是空的 Host 入口）；自定义完整 Web `cordis.yml` 必须显式列出它们的 row。外部插件不应直接 `require('@deepseek-ai/dsh-client-ui-primitives')` 依赖内部控件，而应使用 `--dsw-alias-*` 主题 token 实现自有控件以防上游变动导致 slot 崩溃。
- **React 19 运行时**：Web 与 Desktop 客户端已升级为 React 19（由 `ui-react` 注入浏览器模块表，不再支持 React 18）。插件应在 manifest 中对齐 `react` / `react-dom` `^19.3.1` 与 `@types/react` `~19.3`，并在打包时将 `react`、`react/jsx-runtime`、`react-dom`、`react-dom/client` 保持 external。
- **前端读取 Cordis 配置**：插件只需在 Host 侧声明一次 `Config`；Client 侧从 `@deepseek-ai/dsh-client-config/types` 使用 `import type` 引入 `SyncedConfig<C>`，在 `apply` 中以 `SyncedConfigRef`（`get()` / `getSnapshot` / `subscribe`）读取顶层 `.volatile()` 字段，或通过 `ctx.config.resolveConfigByPackage<C>(packageName)` 只读查询其他包的已同步配置，且需容错字段为 `undefined`。
- **`dsh-client-ui-session-status` 拆分与长操作进度条**：`SessionStatus` / `SessionStatusSnapshot` / `UseSessionStatus` 及 `useSessionStatus` 已从 `@deepseek-ai/dsh-client-ui-session/client` 拆出至 `@deepseek-ai/dsh-client-ui-session-status/client`；读取 `ctx.uiSession.sessionStatus` 或使用 `useSessionStatus` 的插件必须在 Cordis `inject` 中声明 `'uiSession:sessionStatus'`（并在 `dsh.client.inject` 列出该包），自定义组合也要显式挂载该 row。此外，对用户等待或监视的耗时操作，UI 应显示进度条（有可度量进度时显示确定进度，否则显示不确定进度条）。

来源：[中立卡片类型](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/presentation.ts)、[Client 派生呈现决策](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/.agents/notes/archived/architecture/2026-08-23-client-derived-tool-presentation.md)、[Web slot 实例](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/ui-deliverables/src/client/index.ts)、[React 19 共享行](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/ui-react/README.md)、[Session 状态拆分](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/ui-session-status/README.md)、[前端配置同步类型](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/config/README.md)。

## 7. 高级能力的验收

- policy：拒绝不进入 body；guard 无法被 allow 反转；content 脱敏与 value 阻断分别验证；策略读取 `exec.definition` 与结构化 `ToolErrorInfo` 分类正确。
- background：无 controller、错误 owner、预取消时不启动；kill 仅请求取消并可返回 stopping，生产者清理完成后才结算 `done`；owner/service dispose 等待 settlement，但强制失败的记录不证明工作停止。
- stream：多观察者、消费游标、截断标记、完成通知只交付一次；未知或外会话 ID 不泄漏结果。
- PTC：同一工具的值、策略与错误语义等价；模型直调程序内工具在策略前拒绝；取消后没有仍运行的子调用。
- cards：实时、刷新、日志重放、坏 metadata、缺 Client 插件均保持可读 fallback；React 19 无控制台告警。
- assembled：按目标仓库政策补充真实 profile、Web 与 Session 证据；单元通过不证明产品可用。

来源：[工具管道测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/tests/tools.spec.ts)、[后台契约测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/jobs/jobs-local/tests/jobs.spec.ts)、[测试政策](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/testing.md)。

<a id="rc4-tools"></a>
## 阻塞提问与终端卡片

- `ctx.userQuestions.ask({ questions, agent, timeoutMs })` 的超时由 Host 执行，取值为 1 至 2147483647 的整数毫秒。非法值报 `BAD_TIMEOUT`，没有答复方报 `NO_PROVIDER`，超时报 `ASK_TIMED_OUT`，问题不会进入会话投影。答复事件的 `timeout.id` 与 `wait` 互斥。所属 Agent 可通过 `watchTimeout(agent, id, signal)` 观察期限，用 `holdTimeout(agent, id)` 永久取消本次到期。`askTimed` 仍用 `attachWait` 认领前台等待，超时可返回 pending。自定义卡片分别处理 `QuestionCardSnapshot.autoReject` 与 `countdown`，审批卡片另有 `ApprovalCardInput.rejectCountdown`。[提问服务](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/interaction/user-questions/src/index.ts) · [问题卡片](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/ui-user-questions/src/client/contract/slots.ts) · [审批卡片](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/ui-approval/src/client/contract/slots.ts)

<a id="rc5-shell"></a>
## 一次性 Shell 的参数与回放

| 内置工具 | 模型看到的必填字段 | 执行和回放可省略 `description` 的起点 |
| --- | --- | --- |
| `bash` | `description`、`command` | `0.3.0-rc.4` |
| `pwsh` | `description`、`command` | `0.3.0-rc.5` |

新调用按模型说明提供 `description` 和 `command`。回放旧记录时，`command` 仍须是非空白字符串。若版本允许省略说明，可保留缺失状态，执行时传入空白字符串会校验失败。从 0.3.0-rc.5 起，`pwsh` 在没有说明时省略前台调用卡片的 `description` 和后台启动卡片的 `content`。这是内置工具对模型声明和执行参数的分别处理，普通插件仍须遵守 `defineTool` 的 `required: true`。

### 在 Web 客户端显示结果

- **省略说明。** 已返回结果的 `bash` 和 `pwsh` 只有在 `meta.cwd` 记录了绝对路径时才能据此识别为一次性调用。缺少这项证据时，可能是持久 Shell。即使已知会话目录，也要保留通用展示，避免虚构进程退出码。
- **前台超时转后台。** 结构化结果使用 `value.kind === 'promoted'`。Web 回放遇到末行形如 `[still running after 3000ms; moved to background job pwsh-1]` 的提示时，和输出溢出预览一样保留可展开的原始输入输出，省略终端退出状态。中间行出现同样文字不足以判定转后台。用任务 ID 查询 `job_output`，确认任务结束后再报告结果。
- **显式后台启动。** `run_in_background: true` 返回启动回执。成功启动时，Web 终端卡片保留命令和可用的工作目录，启动回执不提供命令的最终退出码。失败时保留错误信息。

[Bash 定义](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/shell/tool-bash/src/index.ts) · [PowerShell 定义](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/shell/tool-pwsh/src/index.ts) · [终端卡片模型](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/ui-tool/src/client/tool/models/terminal-card-model.ts) · [Web 展示](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/client/ui-tool/src/client/tool/toolviews/bash-sample.tsx)
