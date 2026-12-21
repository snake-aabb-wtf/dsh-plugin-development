# 工具开发：Schema、规范返回值与执行契约

本页用于实现模型能调用的 Host 工具。先明确目标 Harness 版本，再复制接口。
本页于 2026-12-22 核对 DSH `0.1.5-rc.1` 的发布提交 `183f08e9c6dde7e36cd2318eaee70b0da08fb35e`。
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

来源：[入门教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/tool)、[注册实现](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/src/index.ts)。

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

来源：[DSL 定义和编译](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/src/schema.ts)、[Schema 契约测试](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/tests/schema.spec.ts)。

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

来源：[输出契约](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/src/index.ts)、[输出与策略回归测试](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/tests/tools.spec.ts)。

## 4. exec、取消与并行

将 `args` 当只读输入；`callId`、`rootCallId`、`name`、`agent`、`token`、`parent` 是执行身份。
`parent` 是不透明身份 token，不提供可修改的外层执行对象。
独立调用时 `exec.agent` 可能为空。工具需要 Agent 时先检查它，缺失时抛出带明确信息的 `Error`。本版没有专用的缺上下文错误类。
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

来源：[执行类型](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/src/index.ts)、[工具运行时说明](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/README.md)。

## 5. ToolRuntime 的单次执行

在满足 `systemPrompt` 依赖的组合中使用 `@deepseek-ai/dsh-tools`。`mode` 接受 `native`、`ptc` 和 `both`，默认 `native`。`maxParallelSubCalls` 管理 PTC 子调用并发，默认 10。以下是插件行，已有该服务时请修改原行。

```yaml
- name: '@deepseek-ai/dsh-tools'
  config:
    mode: native
    maxParallelSubCalls: 10
```

调用方声明 `inject = ['tools']`，等服务就绪后为每次调用提供新的唯一字符串 `id` 和自己的取消信号。

```ts
import type { Context } from '@deepseek-ai/cordis'
import { ToolCallId } from '@deepseek-ai/dsh-llm'
import type {} from '@deepseek-ai/dsh-tools'

export async function greet(ctx: Context, id: string, signal: AbortSignal) {
  const result = await ctx.tools.execute({
    callId: ToolCallId(id),
    name: 'acme_greet',
    arguments: { person: 'Ada' },
    signal,
  })
  if (result.isError) throw new Error(result.error.message)
  return result.value
}
```

`ToolExecutionInput.arguments` 是解析后的参数对象。传给服务的值与模型协议中的 JSON 字符串有区别。不要传 `calls` 数组，也不要读 `results[0]`。根调用可以省略 `rootCallId` 和 `parent`。`execute` 返回单个 `ToolExecutionResult`，按 `isError` 区分失败与成功。失败时从 `error.info?.code` 读取可用的错误分类。

## 6. 工具作用域与呈现

`register(definition)` 接收一份定义。用 `ctx.tools.get(name, scope?)` 查询工具，用 `ctx.tools.schemas(scope?)` 查看作用域中的 schema。在 Agent 作用域中使用 `agent.ctx` 或其子上下文，不能直接在全局上下文设置限制。可通过 `ctx.tools.restrict({ allow: ['acme_greet'] })` 限制可见的全局工具，或设置 `deny`。用对应插件上下文管理限制的生命周期。

`ctx.tools.presentAs(mode)` 可覆盖作用域的呈现方式。PTC 需要兼容的 runtime，模型实际收到的工具声明还受当前模式影响。`ptc` 下通过 `run_code` 绑定调用内部工具，模型直接调用隐藏的原生名称会得到 `UNKNOWN_TOOL`。只有根调用会运行 `output.presentationMeta`，嵌套 PTC 子调用跳过此投影。

来源见 [ToolRuntime 与单次调用契约](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/src/index.ts)、[PTC 调度](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/src/ptc.ts) 和 [工具测试](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/packages/core/tools/tests/tools.spec.ts)。

## 7. 最小验证清单

- 有效调用返回期望 canonical value 与模型文本；无效、缺失、嵌套参数不进入业务实现。
- 输出错型、抛错、renderer / metadata 失败走规范错误，不产生伪成功字段。
- 已取消及运行中取消不留下子进程、监听器、文件句柄或未结算任务。
- 销毁贡献 fiber 后工具消失，再加载无重复注册；并行工具覆盖共享资源冲突。
- 在目标 profile 内真实调用一次；涉及 Web 或重放时继续按高级页验证。
- 按目标仓库测试政策选择测试层级，不把上游 CI 的全部命令硬套到外部插件。

来源：[上游测试政策](https://github.com/deepseek-ai/deepseek-harness/blob/183f08e9c6dde7e36cd2318eaee70b0da08fb35e/docs/testing.md)。
