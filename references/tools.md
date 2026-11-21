# 工具开发：Schema、规范返回值与执行契约

本页用于实现模型能调用的 Host 工具。先明确目标 Harness 版本，再复制接口。
本页于 2026-11-21 核对 DSH `0.2.2-rc.5` 的发布提交 `9c2670d3bce5275e0d1610272958121af87787bb`。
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

来源：[入门教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/tool)、[注册实现](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/src/index.ts)。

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

来源：[DSL 定义和编译](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/src/schema.ts)、[Schema 契约测试](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/tests/schema.spec.ts)。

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

来源：[输出契约](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/src/contracts.ts)、[输出与策略回归测试](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/tests/tools.spec.ts)。

## 4. exec、取消与并行

将 `args` 当只读输入；`callId`、`rootCallId`、`name`、`agent`、`token`、`parent` 是执行身份。
`parent` 是不透明身份 token，不提供可修改的外层执行对象。
独立调用时 `exec.agent` 可能为空。需要 Agent 或已打开的 turn 才能运行的工具，在缺少该上下文时可抛出 `@deepseek-ai/dsh-tools` 导出的 `ToolContextUnavailableError`，调用方可据 `TOOL_CONTEXT_UNAVAILABLE` 分类。[rc.5 错误类型](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/src/contracts.ts#L310-L323)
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
同进程 JavaScript 无法被执行器硬杀；协作取消与资源清理是工具自己的义务。
`timeoutMs` 仅声明正数预算，需组合相应 timeout policy 插件才有执行效果，详见高级页。
只有确认共享状态与 I/O 可安全重叠时，才添加纯同步 `isConcurrencySafe(args) => true`。
省略、异常、无效参数或非 `true` 返回均按独占处理；独占调用形成顺序屏障。

来源：[执行类型](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/src/contracts.ts)、[Native 执行器限制](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tool-executor-native/README.md)。

## 5. 注册服务与执行器必须匹配版本

上述源码快照把“注册服务”与“模型交互及批次执行器”分开：

```yaml
- name: '@deepseek-ai/dsh-tools'
- name: '@deepseek-ai/dsh-tool-executor-native'
```

同一 scope 只能有一个执行器；最近的作用域提供者决定 Native 或 PTC。
基线中 `dsh-tools.config.mode` 和 `maxParallelSubCalls` 已被移除，会拒绝旧配置。
不要因为网站旧示例出现 `mode: ptc` 就把它写进新项目。
也不要给已有 profile 再装第二个同层执行器；先检查它已经组合的插件。

当前 `ctx.tools.execute()` 接收完整批次，不能复制旧版单调用签名：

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
程序调用没有 `log` 时不生成根 `tool/call` / `tool/result` 事件；传 Agent 仍提供工具作用域。
若实现自定义执行器，需同时检查 `ToolBatchInput`、`ToolBatchResult` 与每项原顺序结算义务。
普通工具插件无需自定义执行器。

来源：[批次执行接口](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/src/executor.ts)、[移除配置的测试](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/tests/tools.spec.ts)。

## 6. 可选：按模型步骤决定可见性

仅当目标版本声明 `ToolRegistrationOptions.when` 时启用此能力。
`ctx.tools.register(tool, { when: ({ agent, modelSelection, signal }) => boolean | Promise<boolean> })`
每个模型步骤解析一次；返回 false 同时排除声明、PTC binding 与执行权限。
条件只读取可用性，不启动工具工作、不修改注册表；异步条件必须遵守取消。
条件抛错是 `TOOL_ACTIVATION_FAILED`，不能悄悄视为 false。
自定义步进驱动需 `resolve()` 得到同一步的 `ResolvedToolSet`，复用到 prompt 与批次，最后 dispose。
没有该集合的直接调用不能执行条件工具；不能只给 schema 隐藏、仍让 SDK 偷调。
旧集合不会授权别的 Agent、同名替换注册或已撤销的贡献。

来源：[条件注册说明](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/README.md#conditional-tools)、[条件注册测试](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/tools/tests/activation.spec.ts)。

## 7. 最小验证清单

- 有效调用返回期望 canonical value 与模型文本；无效、缺失、嵌套参数不进入业务实现。
- 输出错型、抛错、renderer / metadata 失败走规范错误，不产生伪成功字段。
- 已取消及运行中取消不留下子进程、监听器、文件句柄或未结算任务。
- 销毁贡献 fiber 后工具消失，再加载无重复注册；并行工具覆盖共享资源冲突。
- 在目标 profile 内真实调用一次；涉及 Web 或重放时继续按高级页验证。
- 按目标仓库测试政策选择测试层级，不把上游 CI 的全部命令硬套到外部插件。

来源：[上游测试政策](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/docs/testing.md)。
