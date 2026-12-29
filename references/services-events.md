# 服务依赖、隔离与事件扩展

按需读取：提供新服务、消费可选能力、监听 agent/tool/session 事件或实现拦截时使用。
核对范围为官方教程、生成 API 和源码提交 `a27af8b2726eccfcbdbffc1c79b5100248bb81bc`（DSH `0.4.0-rc.1`，`@deepseek-ai/cordis` `4.3.0`）的 `vendor/cordis/src`。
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
`inject` 的对象形态表示依赖及其 intercept 元数据，不能把 `{ service: false }` 当成可选依赖语法。在 Cordis `4.3.0`中，对象形态 `inject` 声明的元数据优先级最低，会被祖先或当前上下文的 `ctx.intercept()` 覆盖（与此前 `inject` 覆盖 `ctx.intercept()` 的优先级相反）。

来源：[服务文档](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/service)、[依赖类型源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/registry.ts)、[服务解析源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/reflect.ts)、[Cordis 升级指南](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.2.2-rc.2/cordis-root-and-intercept-metadata/guide.md)。

### 关联服务与 Timer

服务键使用冒号，如 `uiSession:sessionStatus`、`connection:authentication`、`remote:<namespace>`。属性访问仍用点号。旧点分关联键仅暂时兼容。Timer 的旧键 `timer` 已失效。组合中保留 `@deepseek-ai/cordis-plugin-timer`，消费方按下例声明依赖。

```ts
import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/cordis-plugin-timer'

export const inject = ['std:timer']
export function apply(ctx: Context) {
  ctx.std.timer.timeout(() => console.log('ready'), 1000)
}
```

`ctx.get('std:timer')` 可读取同一服务。`ctx.timeout`、`ctx.interval` 等混入方法也要求注入 `std:timer`。Loader 行的 `id` 可以保留原值。相关行为见[迁移指南](migration-0.4.md#cordis)。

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

如果服务支持调用方拦截元数据（`ctx.intercept(name, meta)` 或对象形态 `inject`），按 Cordis `4.3.0` 的命名约定实现：

- 使用 `declare [Service.metadata]: T` 声明拦截元数据类型，取代旧的 `Service.config`（全局符号 `Symbol.for('cordis.metadata')` 现归 `Service.metadata`，装饰器方法元数据迁至 `symbols.decorator` / `Symbol.for('cordis.decorator')`）。
- 调用无参 `this[Service.resolveIntercept]()` 读取当前调用方合并后的元数据，取代旧的 `[Service.resolveConfig](base?, head?)`。
- 需要自定义合并逻辑时覆写 `[Service.mergeIntercept](...values)`（参数按优先级从低到高传入：先是 `inject` 元数据，再按从根到近的 `ctx.intercept()` 顺序；默认实现为浅拷贝 `Object.assign({}, ...values)`），取代已不再调用的 `Config.merge`。

来源：[服务教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/cordis-tutorial/03-services)、[Service 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/service.ts)、[Reflect 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/reflect.ts)、[Cordis 升级指南](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.2.2-rc.2/cordis-root-and-intercept-metadata/guide.md)。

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
`ctx.emit()` 在 `0.4.0-rc.1` 中具备逐监听器错误隔离：所有在轮到自己时仍处于注册状态的监听器都会依次执行，前面监听器同步抛错不会中断后续监听器；全部跑完后若有同步异常，按监听器顺序汇总抛出一个 `AggregateError`（消息形如 `one or more listeners of event "<name>" failed`，各错误位于 `error.errors`）。若监听器返回 Promise 且发生拒绝，框架通过该监听器的 logger 以 error 级别记录，`ctx.emit()` 不会因此抛错，也不会继续冒泡为进程级 `unhandledRejection`。
`ctx.parallel()` 同样基于 `Promise.allSettled`，在全部监听器 settle 后把所有拒绝汇总为带事件名的 `AggregateError`。
**活跃派发中的移除跳过：** 一旦监听器在轮到自己前被撤销（例如由前一个监听器调用其 disposer 或销毁其所属 Fiber），`emit`、`parallel`、`serial`、`bail`、`waterfall` 及 `ctx.events.dispatch()` 都会跳过该监听器；在 `waterfall` 链中会自动继续执行下一个监听器（`internal/update` 同样委托给 `next`）。派发期间新注册的监听器仍等到下一次派发才参与。

来源：[事件教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/cordis-tutorial/04-events)、[事件源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/events.ts)、[emit 错误隔离升级指南](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.2.3-alpha.3/cordis-emit-error-isolation/guide.md)、[派发快照移除跳过指南](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.2.3-alpha.3/cordis-listener-removal-snapshot/guide.md)。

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
`options` 类型为 `{ prepend?: boolean, global?: boolean }`。Cordis 4.3 移除了布尔简写。需优先监听时使用 `ctx.on(name, listener, { prepend: true })`，`once` 同理。
`global: true` 绕过 Context filter，应只在已理解作用域契约时使用。
上例 waterfall 通过 next 保留其他插件与默认行为；明确负责拦截时才省略 next。

来源：[事件 API](https://deepseek-harness.github.io/deepseek-harness/en/reference/cordis-api/events)、[事件源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/events.ts)。

## Harness 事件与持久化 SessionEvent 的边界

`agent/pre-step`、`agent/request`、`tools/result`、`session/event` 是 Cordis 事件例子。
`turn/*`、`step/*`、`tool/call`、`tool/result`、`compaction/*` 是 SessionEvent 的记录类型。
观察后者应监听 `session/event` 并检查 `event.type`，不能注册虚构的同名 Cordis 事件。
每个事件的真实参数、this 绑定、派发模式应从所属 subsystem 的 `cordis-surface` 区域或导出 Events 核对。
若需要在 loop 调用前变更模型配置，研究 `agent/request`。每次模型请求尝试结束时使用 `agent/request-finish`，按 `reason.kind` 分支，见[事件迁移](migration-0.4.md#agents)。不要修改已冻结的 `llm/stream` loop 请求。

来源：[事件系统边界](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/events)、[LLM 事件源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/llm/llm/src/index.ts)。

## 验证要点

- 缺少必要服务时不执行，提供服务后加载；移除/替换 provider 后消费者释放并重载。
- 可选能力缺席仍可运行，能力重载后使用点取得新实例。
- 验证事件实际生产者、模式和参数类型，尤其是 serial/bail 的意外返回值。
- waterfall 至少覆盖继续执行与明确截断两种路径。
- 卸载后再次派发事件，确认旧监听器已移除。
