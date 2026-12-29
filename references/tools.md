# 工具开发：Schema、规范返回值与执行契约

本页用于实现模型能调用的 Host 工具。先明确目标 Harness 版本，再复制接口。
本页于 2026-12-29 核对 DSH `0.4.0-rc.1` 的发布提交 `a27af8b2726eccfcbdbffc1c79b5100248bb81bc`。
目标项目的已安装声明、锁文件和同版本源码优先于网站的生成文档。

## 1. 一个可运行的工具插件

工具是 Cordis 插件的贡献；`inject` 确保注册服务就绪后才运行 `apply`。
下面沿用官方入门形状，增加非空值校验；没有绕过 Harness 自行拼模型请求。

```ts
import type { Context } from '@deepseek-ai/cordis'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'acme-greet-tool'
export const inject = ['tools']

export function apply(ctx: Context) {
  ctx.tools.register(defineTool({
    name: 'acme_greet',
    description: 'Greet a person by name.',
    parameters: {
      person: { type: 'string', required: true, description: 'Person to greet' },
    },
    output: {
      schema: { type: 'string' },
      render: (_args, value) => [{ type: 'text', text: value }],
    },
    async execute(args, exec) {
      exec.signal.throwIfAborted()
      if (!args.person.trim()) throw new Error('person must not be empty')
      return `Hello, ${args.person}!`
    },
  }))
}
```

`register()` 返回精确的撤销函数；贡献也随所属插件 fiber 销毁自动移除。
使用有命名空间的工具名避免同层重复；`run_code` 是保留名，不能注册或遮蔽。
不要注册后修改 definition、schema 或替换回调；热替换应先撤销旧贡献再注册新对象。
闭包内业务状态仍由插件管理，不能借共享 definition 对象跨调用改接口。

来源：[入门教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/tool)、[注册实现](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/index.ts)。

## 2. 输入 DSL 与业务校验分工

`parameters` 是属性表，隐含的根节点是开放 object；必填写在属性上。
显式嵌套 object 必须写 `additionalProperties: true | false`。
不要把完整 JSON Schema 的 `required: ['x']` 直接塞进此作者 DSL。

```ts
parameters: {
  request: {
    type: 'object', required: true, additionalProperties: false,
    properties: {
      query: { type: 'string', required: true },
      tags: { type: 'array', items: { type: 'string' } },
      format: { type: 'string', enum: ['text', 'json'] },
    },
  },
  cursor: { oneOf: [{ type: 'string' }, { type: 'null' }] },
}
```

支持 `string`、`number`、`integer`、`boolean`、`null`、`array`、`object`、
作者专用 `json` 与恰好命中一个分支的 `oneOf`；`enum` / `const` 必须匹配节点类型。
`oneOf` 不是“命中任意一个即可”；重叠分支会让同一值匹配多次而失败。
`default` 是注解，不会替你填入缺失参数；需要默认值时在业务实现中处理。
非空字符串、正数、长度限制、路径边界、跨字段约束应显式检查。
不要猜测 `minLength`、`minimum` 等任意 JSON Schema 关键字都受支持。
原始 Schema 只接受实现明确支持的子集；不支持的关键字会拒绝。

`defineTool()` 编译、验证并推导 `InferArgs`，无效模型参数在进入 body 前走错误结果。
直接注册原始 `ToolDefinition` 的作者自己负责输入校验。
类型推导在 16 层容器后扩宽为 `JsonValue`；运行时仍验证全部层级。
开放的参数根不代表模型传来的额外键可信；涉及权限的字段仍须在执行处验证。

回放内置 `bash` 和 `pwsh` 时，模型声明与执行校验有[单独的兼容规则](tool-advanced.md#rc5-shell)。自定义工具仍按字段声明校验。

来源：[DSL 定义和编译](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/schema.ts)、[Schema 契约测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/tests/schema.spec.ts)。

## 3. 先设计 canonical value，再设计模型文本

`execute(args, exec)` 只返回 `output.schema` 声明的无损 JSON 值。
返回根可以是 object、array、string、number、boolean 或 null。
成功值会快照、验证、冻结，再交给纯函数 `output.render(args, value)`。
不要从 body 返回 `{ content: [...] }` 充当 Harness 结果，也不要要求调用者从提示语解析 ID。

例如查询结果适合明确给出 `items`、`total` 与 `truncated`，让 PTC 可以继续处理：

```ts
output: {
  schema: {
    type: 'object', additionalProperties: false,
    properties: {
      items: { type: 'array', required: true, items: { type: 'string' } },
      total: { type: 'integer', required: true },
      truncated: { type: 'boolean', required: true },
    },
  },
  render: (_args, value) => [{
    type: 'text',
    text: `${value.items.join('\n')}\nTotal: ${value.total}; truncated: ${value.truncated}`,
  }],
}
```

业务上的“没找到”“进程以非零状态退出”可以是成功调用得到的合法领域结果。
基础设施故障、不可执行请求、无法满足输出契约时抛错。
`undefined`、BigInt、循环引用、非有限数及会丢失信息的对象不能当 canonical JSON。
输出不匹配和 renderer / metadata projector 失败会被规范化为 `isError`。

canonical value 只在本次执行中存在；Session 保存模型内容、错误信息和可选展示 `meta`。
因此重放能重建展示，不能拿 Session 还原所有程序中间值。
`output.render` 面向模型；`output.presentationMeta` 为可重放的 UI 提供有界 JSON 事实。
模型文本脱敏不会自动删除程序调用者能拿到的 value；保密策略必须阻断或替换 value。

来源：[输出契约](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/contracts.ts)、[输出与策略回归测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/tests/tools.spec.ts)。

## 4. exec、执行宿主、取消与并行

将 `args` 当只读输入；`callId`、`rootCallId`、`name`、`agent`、`token`、`parent`、`definition`、`host` 构成执行身份与上下文。
`exec.parent` 的类型为 `ToolCallParent`（`{ token, host }`）：
需要读取外层不透明 token 时用 `exec.parent?.token`（而非直接把 `exec.parent` 当 token 比较或作 Map 键）；构造嵌套程序调用时传 `parent: { token: exec.token, host: exec.host }`。
`ToolExecution` 还携带 `definition`（准备阶段解析出的本次执行定义，供策略直接读取）与 `host`（`ToolHostTarget | undefined`，非本地执行宿主目标，省略/未定义表示本地宿主）。

`ToolDefinition` 新增两项宿主元数据（均不进入模型参数 Schema）：

- `host?: 'bound' | 'explicit' | 'independent'`：声明工具与执行宿主机器的关系。**省略时仅支持本地宿主**，调用指向远程执行宿主时会在策略之前以 `HOST_UNSUPPORTED`（`HostUnsupportedError`）失败且绝不静默回退本地；`'bound'` 表示在目标宿主运行并从 `exec.host` 读取目标；`'explicit'` 表示工具在自有参数里接收宿主；`'independent'` 表示不依赖目标机器（如规划、提问或 Web 工具），`'explicit'` 与 `'independent'` 均不绑定 `exec.host`。
- `guidance?: ToolGuidance`：可随工具注册的字面系统提示段，仅在查看作用域解析到该定义时渲染；**不建议新工具使用**，新工具应把模型需要的信息直接写进 `description` 与参数描述中。

独立调用时 `exec.agent` 可能为空。需要 Agent 或已打开的 turn 才能运行的工具，在缺少该上下文时可抛出 `@deepseek-ai/dsh-tools` 导出的 `ToolContextUnavailableError`，调用方可据 `TOOL_CONTEXT_UNAVAILABLE` 分类。[错误类型](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/contracts.ts)
`exec.signal` 是必须遵守的操作性字段；传给支持取消的 I/O，并在清理完成后才 settle。

```ts
import { readFile } from 'node:fs/promises'
// 放在 defineTool 的 execute 内；对应输出 schema 为 string。
async execute(args, exec) {
  return readFile(args.path, { encoding: 'utf8', signal: exec.signal })
}
```

只检查 `signal.aborted` 然后发起不支持取消的长操作并不够。
不要用 `Promise.race()` 提前返回、把仍运行的工作遗留在后台。
同进程 JavaScript 无法被执行管线硬杀；协作取消与资源清理是工具自己的义务。
`timeoutMs` 仅声明正数预算，需组合相应 timeout policy 插件才有执行效果，详见高级页。
只有确认共享状态与 I/O 可安全重叠时，才添加纯同步 `isConcurrencySafe(args) => true`。
省略、异常、无效参数或非 `true` 返回均按独占处理；独占调用形成顺序屏障。

来源：[执行类型与宿主模式](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/contracts.ts)、[Native 根注册表限制](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tool-registry-native/README.md)、[执行宿主测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/tests/hosts.spec.ts)。

## 5. 可组合根 ToolRegistry 与批量执行

0.4.0-rc.1 保留了 0.3 的根 `ToolRegistry` 和批次执行接口，移除了 `@deepseek-ai/dsh-agent-tool-presentation` 选择器。自定义 preset 直接在 `plugins` 中声明所选根，或继承最近的根。复用基础组合包时只启用一个根，移除 `config.mode`。见[注册表迁移](migration-0.4.md#tools)。

`@deepseek-ai/dsh-tool-registry-native`（插件名 `native-tool-registry`，Loader row `tool-registry-native`）与
`@deepseek-ai/dsh-tool-registry-ptc`（插件名 `ptc-tool-registry`，Loader row `tool-registry-ptc`）。

```yaml
- name: '@deepseek-ai/dsh-tools'
- name: '@deepseek-ai/dsh-tool-registry-native'
```

同一 scope 只能通过 `ctx.tools.setRoot(registry)`（替代旧版 `setExecutor()`）安装一个根注册表；最近的根决定该作用域采用 Native 还是 PTC。
`ToolRegistry` 契约包含 `register()`、`include()`、`get()`、`getAll()`，不再有 `execute()` 方法；根注册表不得 `include` 或读取 `ctx.tools`（会以 `INVALID_TOOL_COMPOSITION` 失败）。
`ctx.tools.get()` 与 `ctx.tools.getAll()` 返回所选根暴露的入口（Native 根默认暴露所有可见工具，可用 `allow` 缩小范围，PTC 根下仅 `run_code`）；缺失或已卸载根注册表时抛出 `ToolRegistryUnavailableError`（错误码 `TOOL_REGISTRY_UNAVAILABLE`，替代旧版 `TOOL_EXECUTOR_UNAVAILABLE`），不会回退到其他根。
`dsh-tools.config.mode` 和 `maxParallelSubCalls` 已移除并被 Config 拒绝；不要沿用旧版 `dsh-tool-executor-*` 包名、`tool-executor-*` row id 或 `mode: ptc`。也不要给已有 profile 再装第二个同层根注册表，先用 `--dump-config` 检查现有组合。

### 诊断工具不可见

0.4 新增 `ctx.tools.getRegistration(name, scope?)`，可用来确认某个 Agent 或 preset 实际能看到的注册定义。它遵循作用域、继承限制与同名覆盖规则，直接查注册层。`ctx.tools.get(name, scope)` 和 `getAll(scope)` 则查询选中的根。用同一作用域比较两者。

- 两处都查不到时，检查提供方是否激活、卸载或被作用域限制。
- 有注册但根未暴露时，检查 Native 的 `allow` 或 PTC 的 `run_code` 入口。注册存在不代表模型能直调。执行仍通过 `ctx.tools.execute` 进入策略管道。
- 查询根时若抛出 `TOOL_REGISTRY_UNAVAILABLE`，先检查根配置和所需服务。注册定义有冲突时也可能抛出组合错误。

参见[查询实现](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/index.ts)和[作用域测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/tests/registry-composition.spec.ts)。

### 发起批次

所有模型直调批次统一由 `ctx.tools.execute()` 调度与执行，接收完整 `ToolBatchInput`：

```ts
import { ToolCallId } from '@deepseek-ai/dsh-llm'
const batch = await ctx.tools.execute({
  calls: [{ type: 'tool-call', id: ToolCallId('demo-1'),
    name: 'acme_greet', arguments: JSON.stringify({ person: 'Ada' }) }],
  signal: new AbortController().signal,
})
const outcome = batch.results[0]?.result
```

`arguments` 在 model-call wire 上是 JSON 字符串；body 中则是验证后的解析对象。
程序调用没有 `log` 时不生成根 `tool/call` / `tool/result` 事件；传 `agent` 仍提供工具作用域与执行上下文。
普通工具插件无需自定义根注册表；如需自定义根，可构造 `NativeToolRegistry`（来自 `@deepseek-ai/dsh-tools/pipeline`）或 `PtcToolRegistry` 后调用 `ctx.tools.setRoot()`。

来源：[ToolRegistry 与批次接口](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/registry.ts)、[注册表组合测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/tests/registry-composition.spec.ts)、[移除配置与管道测试](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/tests/tools.spec.ts)。

<a id="native-allow"></a>
### Native 根的允许列表与 Chat 预设

在已有的 `@deepseek-ai/dsh-tool-registry-native` 行上设置 `config.allow`。省略时提供作用域内全部可见工具，`[]` 表示一个也不提供。以下是预设插件列表中的行，按需替换现有根。

```yaml
- id: tool-registry-native
  name: '@deepseek-ai/dsh-tool-registry-native'
  config:
    allow: [web_search, web_fetch]
```

列表同时过滤 `get`、`getAll` 和实际调用，包括直接在 Agent 上注册的工具。列名不会注册工具或扩大作用域。未列出的工具不会声明，调用返回 `UNKNOWN_TOOL`。`new NativeToolRegistry(label?)` 只接受诊断标签，筛选由插件的 `apply` 实现。

Web、Desktop 和 SDK 的内置 `chat` 使用上面的列表。验证自定义工具时用 `standard` 新建会话。若已覆盖 `preset-chat.config.plugins`，旧列表仍然生效。要同步内置行为，保留其他必要行，替换原根，并加入 `optional-working-directory-context` 行（`@deepseek-ai/dsh-working-directory-context`，`config.required: false`，默认值为 `true`）。配合 persona 的 `includeRuntimeContext: false`，新请求省略常规工作目录提示。Host 仍校验目录，目录变化或恢复仍可发送通知。

参见 [Native 实现](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tool-registry-native/src/index.ts)、[Web 预设](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/bundle/web-app/presets/chat.patch.yml)、[SDK 预设](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/bundle/sdk-preset/presets/chat.patch.yml) 和[工作目录上下文](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/context/working-directory-context/src/index.ts)。

## 6. 按 Agent 动态提供工具与模型步快照

`0.4.0-rc.1` 已移除旧版步进条件注册 API：`register(tool, { when })`、`resolve()`、`ResolvedToolSet`、`ToolActivationContext`、`ToolActivationError` 均已删除，不再产生 `TOOL_ACTIVATION_FAILED`。

替代方案是由 provider 维护一个 `AgentToolRegistry`（值导出自 `@deepseek-ai/dsh-tools/pipeline`，类型也可从 `@deepseek-ai/dsh-tools` 导入），通过 `ctx.tools.include(registry)` 纳入作用域，并在状态变化时调用 `registry.set(agent, names)` 替换单个 Agent 可见的工具名集合：

- 在 `agent/created` 监听中初始化新创建或恢复的 Agent；
- 在插件加载时遍历 `ctx.agents.list()` 为已存在的 Agent 同步集合；
- 在依赖状态变化事件（如模型路由、凭据或业务状态变更）发生时再次 `set(agent, names)`；
- 若插件位于 agent preset 内，还在 `agent-preset/selected` 时同步。

`AgentToolRegistry` 的无作用域视图会列出其中注册的全部工具，以便 `ctx.tools.restrict()` 与 `toolOrder` 预先引用；不带 Agent 的独立调用会看到该无作用域视图，因此需要 Agent 的工具仍应在 body 中检查 `exec.agent`。单个 Agent 销毁时其集合自动释放，且不影响其他 Agent 或子 Agent。

对于自定义步进驱动，用 `ToolStep.capture(ctx.tools, agent)`（来自 `@deepseek-ai/dsh-tools/pipeline`）在模型步开始前捕获该步声明的入口，把同一个 `toolStep` 复用到系统提示拼装与 `ctx.tools.execute({ ..., toolStep })`。模型响应期间新增或替换的定义在下一步生效；已声明但在执行前被撤销或收回的工具对未开始调用以 `UNKNOWN_TOOL` 失败。

来源：[按 Agent 提供工具说明](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/README.md#per-agent-tools)、[AgentToolRegistry 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/agent-tools.ts)、[ToolStep 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/step.ts)。

## 7. 最小验证清单

- 有效调用返回期望 canonical value 与模型文本；无效、缺失、嵌套参数不进入业务实现。
- 输出错型、抛错、renderer / metadata 失败走规范错误，不产生伪成功字段。
- 已取消及运行中取消不留下子进程、监听器、文件句柄或未结算任务。
- 销毁贡献 fiber 后工具消失，再加载无重复注册；并行工具覆盖共享资源冲突。
- 在目标 profile 内真实调用一次；涉及 Web 或重放时继续按高级页验证。
- 按目标仓库测试政策选择测试层级，不把上游 CI 的全部命令硬套到外部插件。

来源：[上游测试政策](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/testing.md)。
