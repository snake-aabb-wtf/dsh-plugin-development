# 插件运行时、Context 与资源生命周期

按需读取：编写 `apply`、管理连接/定时器、组合子插件、排查 PENDING、适配 HMR 时使用。
本文核对了官方开发文档及官方源码提交 `a27af8b2726eccfcbdbffc1c79b5100248bb81bc`（DSH `0.4.0-rc.1`，`@deepseek-ai/cordis` `4.3.0`）；实际项目安装版本的导出类型优先。
普通业务插件只需掌握下文公开调用，避免依赖 `_runner`、`_store` 等内部字段。

## 插件入口与一次运行实例

一个插件可采用函数、带 `apply(ctx, config)` 的对象、或构造函数类。
标准模块通常导出 `name`、`inject`、可选 `Config` 和 `apply`：

```ts
import type { Context } from '@deepseek-ai/cordis'

export const name = 'acme-heartbeat'

export function apply(ctx: Context) {
  ctx.effect(() => {
    const timer = setInterval(() => console.log('heartbeat'), 5_000)
    return () => clearInterval(timer)
  }, 'acme heartbeat')
}
```

直接传给 `ctx.plugin(fn)` 的函数本身就是入口，无需再给函数增加 `apply`。
每次挂载产生独立 Fiber；模块级变量会被该模块的多个实例共享，因此实例资源放在 `apply` 内。
这是从运行实例模型得出的实现建议，不代表框架会替模块全局资源兜底。

来源：[首个插件](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)、[Registry 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/registry.ts)。

## 生命周期与依赖恢复

| 状态 | 诊断含义 |
| --- | --- |
| `PENDING` | 等待必要服务，尚未执行入口 |
| `LOADING` | 正在配置校验/执行入口 |
| `ACTIVE` | 本次运行已就绪 |
| `FAILED` | 配置校验或启动抛错 |
| `UNLOADING` | 资源正在释放 |
| `DISPOSED` | 此 Fiber 已显式移除，不能再重启 |

`inject` 是持续依赖：服务消失会卸载消费者；服务恢复会重新运行消费者入口。
配置修改、HMR、手动 dispose 也会触发释放，因此每次 `apply` 必须可重新运行。
当前源码在依赖暂时缺失后保留 Fiber，回到 `PENDING`；显式 dispose 才把 uid 清为 null。
官方生命周期概览将依赖消失简写为 `ACTIVE → DISPOSED`，理解语义时应以本段区分为准。
失败实例不会仅因普通依赖通知就自动恢复；当前源码通过配置 update 清除错误后重试。
在 Cordis `4.3.0` 中，对非激活态 Fiber（例如 `FAILED` 或 `PENDING`）调用 `fiber.dispose()` 现会稳定收敛到 `FiberState.DISPOSED`。

没有日志不一定是启动崩溃：缺少服务时插件可一直 PENDING。
若整个组合没有其他存活任务，PENDING 本身不会维持 Node 事件循环，进程可能安静地以 0 退出。

来源：[生命周期教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/cordis-tutorial/02-lifecycle-and-effects)、[服务教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/cordis-tutorial/03-services)、[Fiber 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/fiber.ts)、[Cordis 升级指南](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.2.2-rc.2/cordis-root-and-intercept-metadata/guide.md)。

## effect 的获取与释放

`ctx.on()`、`ctx.plugin()`、服务提供，以及支持 Cordis 追踪的注册 API 已经绑定调用插件的生命周期。
例如 `ctx.tools.register()` 和 `ctx.llm.registerAdapter()` 会自动撤销；无需重复包装其注册。
原生 `setInterval`、文件 watcher、网络连接等外部资源应在 `ctx.effect()` 内获取，并返回 disposer。
不要把原生 Node 定时器误认为自动追踪的 Context API。

当前签名的核心形态如下；类型来自 Cordis，不要复制本地替代类型：

```ts
// 同步 effect 体返回 disposer，或迭代产生多个 disposer。
ctx.effect(() => () => release(), 'resource label')
// 异步获取也可返回 Promise<disposer>。
ctx.effect(async () => {
  const resource = await acquire()
  return () => resource.close()
}, 'async resource')
```

上面的 `acquire`/`release` 是应用自有函数占位，必须替换为实际实现。
effect 体在注册时立即执行；返回的 disposer 在提前释放或插件卸载时执行。
公开返回值可调用，重复调用无效；异步 effect 的返回值还可等待其注册完成。
当前 API 不接受随意形状的返回值：同步应是 disposer 或 disposer iterable；异步应解析为 disposer 或异步 iterable。
已被 dispose 的 Fiber 上创建 effect 会触发 `CordisError`，code 为 `INACTIVE_EFFECT`。

卸载按注册的逆序开始调用 disposer，但多个异步 disposer 会并发等待。
需要严格先后顺序的释放步骤应合并到同一个 disposer：

```ts
ctx.effect(() => {
  const controller = new AbortController()
  const task = runBackground(controller.signal)
  return async () => {
    controller.abort()
    await task
    await closeConnection()
  }
})
```

这里的任务函数也是应用自有占位；任务应响应 abort 并可靠 settle。
不要用多个 effect 的注册顺序推断它们异步完成的顺序。
当前源码还会先等待必要消费者完成卸载，再释放提供者资源，便于消费者在 teardown 中收尾。

来源：[Fiber API](https://deepseek-harness.github.io/deepseek-harness/en/reference/cordis-api/fiber)、[生命周期契约](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/)、[Fiber 实现](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/fiber.ts)。

### 让卸载等待异步任务

Cordis 4.3 的 `ctx.fiber.task(callback)` 立即运行回调并返回 Promise。任务应使用当前运行实例的 `ctx.fiber.signal` 配合取消，并由调用方处理失败。卸载开始后该信号会中止，Fiber 等待已登记的任务结算，再释放 effect。不要让任务等待自己的 effect disposer 才能退出，这会导致卸载无法完成。

```ts
// runBackground 是插件自己的异步函数，需响应 AbortSignal。
const signal = ctx.fiber.signal
const pending = ctx.fiber.task(() => runBackground(signal))
void pending.catch(error => {
  if (!signal.aborted) ctx.logger.warn(error)
})
```

对外提供可查询、可停止的后台工作时仍使用 [JobRegistry](tool-advanced.md)。`fiber.task` 只跟踪插件生命周期中的异步操作。

## 子插件与可等待句柄

`ctx.plugin(plugin, config?)` 返回 `Fiber & PromiseLike<Fiber>`；配置参数取决于目标插件类型。
`ctx.inject(deps, callback)` 是带依赖的临时子插件简写，也返回同类句柄。
保留句柄以手动移除；子插件也会随父插件递归释放：

```ts
const fiber = ctx.plugin(childPlugin, childConfig)
await fiber.await() // 等待当次生命周期工作，重抛已出现的启动/校验错误
await fiber.dispose() // 等待所有异步释放和子插件卸载
```

`childPlugin`、`childConfig` 是调用方真实导入/构造的对象。
`await fiber` 与 `fiber.await()` 会等待当前工作稳定，但没有必要服务时仍可能得到 PENDING，不能将其当作 ACTIVE 断言。
不要在 `apply` 内等待一个依赖于父插件尚未公开服务的子插件，以免自行造成启动依赖环。
`fiber.restart()` 用当前配置重启；低层 `fiber.update()` 是配置更新钩子入口，持久化管理优先使用公开配置管理流程。
不要把内存 update 当作已经写回 profile 的证据。

来源：[Registry API 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/registry.ts)、[Fiber 实现](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/fiber.ts)。

## Context 的作用域

Context 是服务解析代理，并非随意挂载共享状态的普通对象。
`ctx.extend(meta?)` 增加子作用域元数据；`ctx.isolate(name, label?)` 隔离指定服务；`ctx.intercept(name, config)` 增加服务专用配置。
这些调用返回子 Context，不修改父 Context。
相同 isolation label 可以显式共享隔离域；默认 label 是新 symbol。
常规插件使用现有注入服务即可，只有组合或提供可替换实例时才引入隔离。

使用 Cordis `4.3.0` 时，先检查[关联服务键、Timer 注入与事件选项](services-events.md)。另需注意以下运行时约束。

- **`ctx[Context.root]` 取代 `ctx.root`。** `ctx.root` 已移除，插件内读取 `ctx.root` 会抛出 `cannot get property "root" without inject`。需要访问根上下文时，须从 `@deepseek-ai/cordis` 值导入 `Context` 并读取 `ctx[Context.root]`（纯 JS 无导入场景可用 `ctx[Symbol.for('cordis.root')]`）。
- **`ctx.isolate(name)` 不再回退到外层已注入服务。** 在隔离上下文下启动的子插件，或该隔离域自身撤回 `name` 提供后的读取，都会抛出 `cannot get property "<name>" without inject`。若隔离域内仍需外层插件的同名服务，须在隔离上下文内显式提供或改用未隔离上下文。

来源：[Context API](https://deepseek-harness.github.io/deepseek-harness/en/reference/cordis-api/context)、[Context 源码](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/cordis/src/context.ts)、[Cordis 升级指南](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/docs/upgrade-guide/v0.2.2-rc.2/cordis-root-and-intercept-metadata/guide.md)。

## 完成前的生命周期检查

- 真实启动一次并确认实例 ACTIVE；对 PENDING 明确列出缺少的服务。
- 卸载后确认事件/工具/适配器不再可见，定时器、watcher、连接与后台任务已结束。
- 用同一组合重新加载，确认没有重复注册与残余模块全局状态。
- 若涉及异步释放，实际等待 `fiber.dispose()`，检查其结束后进程能正常退出。
- HMR 需要加载 `@deepseek-ai/dsh-hmr` 并配置实际加载文件的 watch root；`root: []` 仅监听配置（在 `0.4.0-rc.1` 中原生监听 profile/home 的 `cordis.patch.yml` 及所有 `--patch` overlay）。HMR 在扫描受影响插件时只读取已求值/正在求值的模块（已缓存 ESM namespace 与 CJS exports），不会为检查导出而求值未加载模块；重新组合时会清理链接或求值失败遗留的未求值模块，使修复后的文件无需重启即可生效。若入口是 lib JS，只改 src TS 不会自动编译。真实 watcher、appReady、退出及卸载验收见 [profile-integration.md](profile-integration.md)。

来源：[HMR 生命周期说明](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/)、[HMR 包说明](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/boot/hmr/README.md)。
