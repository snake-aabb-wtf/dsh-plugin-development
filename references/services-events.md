# 服务依赖、隔离与事件扩展

按需读取：提供新服务、消费可选能力、监听 agent/tool/session 事件或实现拦截时使用。
核对范围为官方教程、生成 API 和源码提交 `9c2670d3bce5275e0d1610272958121af87787bb` 的 `vendor/cordis/src`。
完整内置服务与事件清单应查对应 subsystem 的生成区域，不在插件里维护第二套静态表。

## 必要依赖与可选依赖

消费服务要声明必要依赖，否则普通属性读取可能抛出 `cannot get property ... without inject`：

```ts
import type { Context } from '@deepseek-ai/cordis'
import '@deepseek-ai/dsh-tools'

export const name = 'acme-tool-observer'
export const inject = ['tools']

export function apply(ctx: Context) {
  // 此处 tools 已就绪；根据真实任务调用公开方法。
  const optionalMetrics = ctx.get('acmeMetrics')
  optionalMetrics?.record('loaded', 1)
}
```

示例的 `acmeMetrics` 需由应用定义类型/实现；未声明的服务名 `ctx.get(string)` 会退化为 any。
可选服务不放进 `inject`，在每次使用点通过 `ctx.get()` 重新读取，避免长期缓存已经卸载的实例。
`get(name, strict = true)` 仅返回其提供 Fiber 已 ACTIVE 的实现，否则为 undefined。
依赖决定启动顺序，YAML 行顺序不能代替 `inject`。
`inject` 的对象形态表示依赖及其 intercept 配置，不能把 `{ service: false }` 当成可选依赖语法。

来源：[服务文档](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/service)、[依赖类型源码](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/vendor/cordis/src/registry.ts)、[服务解析源码](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/vendor/cordis/src/reflect.ts)。

## 提供带类型的服务

服务类负责实现；声明合并负责让消费者编译时知道属性：

```ts
import { Service, type Context } from '@deepseek-ai/cordis'

declare module '@deepseek-ai/cordis' {
  interface Context {
    acmeMetrics: AcmeMetrics
  }
}

export class AcmeMetrics extends Service {
  constructor(ctx: Context) {
    super(ctx, 'acmeMetrics')
  }

  record(event: string, value: number): void {
    console.log(event, value)
  }
}

export const name = 'acme-metrics'
export function apply(ctx: Context) {
  ctx.plugin(AcmeMetrics)
}
```

消费者导入声明所在模块的类型，使声明合并进入 TS 编译程序，然后声明 `inject = ['acmeMetrics']`。
命名采用产品前缀，避免与 `tools`、`llm` 等内置键冲突。
`Service` 构造器注册当前实例；整个类也可直接作为插件挂载。
注册不是跨进程持久化，服务消失时依赖者会被卸载。
异步初始化不要放到构造器里；当前类插件支持 `[Service.init]()`，由框架在构造后执行。
若要使用该钩子，直接对照目标版本 `service.ts` / `fiber.ts`，不引入旧框架的 `start()/stop()` 假设。

更轻的值服务可用 `ctx.provide(name, value)`；它返回撤销函数并受当前 Fiber 管理。
同隔离域重复提供、或与已有 accessor 冲突会抛错。
`ctx.set(name, value)` 仅允许提供者 Fiber 更新自己已经提供的名称；它不能从消费者覆盖别人的服务。

来源：[服务教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/cordis-tutorial/03-services)、[Service 源码](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/vendor/cordis/src/service.ts)、[Reflect 源码](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/vendor/cordis/src/reflect.ts)。

## 同名服务的独立实例

需要两个不同 shell 实现时，通过组合层隔离服务：

```yaml
- id: fast-shell-group
  name: '@deepseek-ai/cordis-plugin-group'
  group: true
  isolate:
    shell: true
  config:
    - name: '@deepseek-ai/dsh-bash-local'
      config:
        timeoutMs: 5000
    - name: '/absolute/path/to/acme-consumer.ts'
```

第二组使用独立 id 和另一份 `isolate: { shell: true }`，提供另一个 shell 实例。
消费者仍只依赖 `'shell'`，无需知道 provider 包名。
隔离是服务作用域，不是 OS 沙箱或安全权限边界。

来源：[服务隔离](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/service)、[Context API](https://deepseek-harness.github.io/deepseek-harness/en/reference/cordis-api/context)。

## 五种事件模式

事件的调度模式是事件契约的一部分；监听方不能凭需求自行更改生产者的模式。

| 模式 | 调用 | 行为 |
| --- | --- | --- |
| emit | `ctx.emit(name, ...args)` | 同步调用，不等待 Promise，不收集返回值 |
| parallel | `await ctx.parallel(name, ...args)` | 并发执行并等待全部 settle |
| serial | `await ctx.serial(name, ...args)` | 注册顺序执行并等待，首个 bail 值截断 |
| bail | `ctx.bail(name, ...args)` | 同步版 serial，不能用异步返回值作决策 |
| waterfall | `ctx.waterfall(name, ...args, next)` | around 链，调用 next 继续，不调用则截断 |

bail 值是除 `null`、`false`、`undefined` 之外的任何值；`0`、空字符串也会截断。
当前 `parallel` 实现使用 `Promise.allSettled`，所有处理结束后把错误汇总为 `AggregateError`。
普通 `emit` 没有通用逐监听器异常隔离保证；同步抛错可能阻止后续监听器。
异步监听 emit 事件时自行处理拒绝，或使用事件契约已支持的异步模式。

来源：[事件教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/cordis-tutorial/04-events)、[事件源码](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/vendor/cordis/src/events.ts)。

## 声明与监听

```ts
import type { Context } from '@deepseek-ai/cordis'

declare module '@deepseek-ai/cordis' {
  interface Events {
    'acme/report'(value: number): void
    'acme/transform'(input: string, next: () => Promise<string>): Promise<string>
  }
}

export function apply(ctx: Context) {
  ctx.on('acme/report', value => console.log(value))
  ctx.on('acme/transform', async (_input, next) => {
    const result = await next()
    return result.trim()
  })
  ctx.emit('acme/report', 1)
  void ctx.waterfall('acme/transform', ' hello ', async () => ' hello ')
}
```

命名用 `namespace/action`；`Events` 合并只产生类型，生产者仍须真实派发。
`ctx.on(name, listener, options?)`、`ctx.once(...)` 返回 disposer，并随当前插件移除。公开类型声明为 `() => boolean`，但当前核查源码的普通事件路径返回 `Fiber.effect` 包装句柄，首次撤销成功也会返回 `undefined`。只依赖调用后的撤销行为，不用 `if (off())` 判断是否移除；这是该提交的公开声明与实现差异，正常撤销和自动卸载仍成立。
`options` 可为 `{ prepend?: boolean, global?: boolean }`；boolean 简写表示 prepend。
`global: true` 绕过 Context filter，应只在已理解作用域契约时使用。
上例 waterfall 通过 next 保留其他插件与默认行为；明确负责拦截时才省略 next。

来源：[事件 API](https://deepseek-harness.github.io/deepseek-harness/en/reference/cordis-api/events)、[事件源码](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/vendor/cordis/src/events.ts)。

## Harness 事件与持久化 SessionEvent 的边界

`agent/pre-step`、`agent/request`、`tools/result`、`session/event` 是 Cordis 事件例子。
`turn/*`、`step/*`、`tool/call`、`tool/result`、`compaction/*` 是 SessionEvent 的记录类型。
观察后者应监听 `session/event` 并检查 `event.type`，不能注册虚构的同名 Cordis 事件。
每个事件的真实参数、this 绑定、派发模式应从所属 subsystem 的 `cordis-surface` 区域或导出 Events 核对。
若需要在 loop 调用前变更模型配置，研究 `agent/request`；不要修改已冻结的 `llm/stream` loop 请求。

来源：[事件系统边界](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/events)、[LLM 事件源码](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/llm/llm/src/index.ts)。

## 验证要点

- 缺少必要服务时不执行，提供服务后加载；移除/替换 provider 后消费者释放并重载。
- 可选能力缺席仍可运行，能力重载后使用点取得新实例。
- 验证事件实际生产者、模式和参数类型，尤其是 serial/bail 的意外返回值。
- waterfall 至少覆盖继续执行与明确截断两种路径。
- 卸载后再次派发事件，确认旧监听器已移除。
