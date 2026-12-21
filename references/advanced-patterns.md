# 能力分层、LLM 适配器与持久化

按需读取：实现可替换能力、新模型后端、可安装 profile bundle、或跨重启业务状态时使用。
本页以 DSH `0.3.0-rc.4`（`22a53e17f6b4c38096bfa655da76c46f2f9887b3`）为基线。其他版本请核对目标安装包的 TypeScript 声明。
代码片段是最小示意，不是已经完成 wire 协议与持久化迁移的生产实现。

## 三角色能力分层

当同一能力需要可替换实现时，划分 Service Definition、Service Provider、Consumer：

| 角色 | 拥有内容 | 官方 Bash 例子 |
| --- | --- | --- |
| Definition | 服务名、抽象方法、请求/响应类型 | `dsh-shell` |
| Provider | 实际执行、资源、安全边界、实现依赖 | `dsh-bash-local` |
| Consumer | 模型工具或其他调用入口、展示方式 | `dsh-tool-bash` |

Provider 和 Consumer 都依赖 Definition，二者不互相导入。
只有需要独立演进/替换时才拆包；官方允许同一包承担多个角色。
完整 capability 才是 seam，不能把每个角色单独叫 seam。

```ts
// Definition 的核心；另外用声明合并把 acmeLookup 加到 Context。
import { Service, type Context } from '@deepseek-ai/cordis'

export abstract class AcmeLookup extends Service {
  constructor(ctx: Context) { super(ctx, 'acmeLookup') }
  abstract lookup(query: string): Promise<string>
}
```

Provider 继承该抽象类并通过 `ctx.plugin(ConcreteProvider)` 挂载。
工具 Consumer 则声明 `inject = ['tools', 'acmeLookup']`，调用定义中的接口。
配置负责选择 Provider；Consumer 不直接 new Provider，也不绕过其 capability 接口。
当前内置 family 以官方 capability-seams 页面为准，避免复制一份易过时列表。

来源：[三角色教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/practice/)、[能力目录](https://deepseek-harness.github.io/deepseek-harness/en/reference/capability-seams)。

## LLM 适配器入口

适配器继承 `LlmAdapter`，唯一必须实现的方法是：

```ts
abstract stream(options: GenerateOptions): AsyncIterable<StreamChunk>
```

插件依赖 `llm`，用 `ctx.llm.registerAdapter(providers, adapter)` 注册 provider route。
`provider` 选适配器，`model` 是适配器拥有的模型 id；模型不需要生命周期注册。
当前源码返回可调用的 `AdapterRegistrationHandle`，随插件释放，另有 `replace(providers: string[]): void`。
初次注册不能空数组；replace 允许空数组；冲突检查是原子的，失败时旧路由保持。
释放后的 handle 再 replace 会抛 `REGISTRATION_DISPOSED`。

```ts
import type { Context } from '@deepseek-ai/cordis'
import { LlmAdapter, type GenerateOptions, type StreamChunk } from '@deepseek-ai/dsh-llm'

class EchoAdapter extends LlmAdapter {
  async *stream(_options: GenerateOptions): AsyncIterable<StreamChunk> {
    yield { type: 'block-start', index: 0, blockType: 'text' }
    yield { type: 'text-delta', index: 0, text: 'adapter smoke test' }
    yield { type: 'block-end', index: 0, block: { type: 'text', text: 'adapter smoke test' } }
    yield { type: 'finish', reason: { kind: 'stop' } }
  }
}

export const name = 'acme-echo-llm'
export const inject = ['llm']
export function apply(ctx: Context) {
  ctx.llm.registerAdapter(['acme-echo'], new EchoAdapter())
}
```

EchoAdapter 只验证注册与 chunk 消费链路；真实 adapter 必须完成请求映射、取消、错误与协议解析。
`listModels(provider): Promise<readonly LlmModelInfo[]>` 可选，默认空目录；GUI 选择器要求模型出现在目录中，`ctx.llm.isModelInCatalog(provider, model)` 用于判断目录归属，因此面向 GUI 的适配器必须实现 `listModels`。
`resolveModel(provider, model, signal?): Promise<LlmResolvedModelInfo>` 可选，提供精确 route 能力。
`imageRequestTarget(provider, model, image)` 返回 `{ width, height, maxImageBytes, imageTargetBytes }`（默认保留归一化后的原图尺寸与字节数；会缩放图片的适配器须覆写它）。
reasoning effort 是适配器拥有的不透明 id，不应硬编码为核心枚举；保留上游声明的可选列表及默认值。
有异步能力查询时响应 signal；context/defaultMaxTokens/reasoning 缺席各有语义，不要编造能力。
当前源码还有 `prepareCall(provider, model, signal?)`：动态适配器可将元数据与实际 dispatch 绑定到同一代配置。
稳定配置的简单适配器可使用基类实现；配置会在请求准备与派发间变化时，对照源码实现该契约。

来源：[适配器教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/practice/llm-adapter)、[当前 LlmAdapter/registry 源码](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/llm/llm/src/index.ts)、[LLM 包文档](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/llm/llm/README.md)。

## 请求、chunk 与 wire 规则

直接导入 `GenerateOptions` / `StreamChunk`，不要在插件里复制删减版接口。
请求涵盖 provider、model、messages、可选 system/tools/toolHistory、reasoningEffort、temperature、maxTokens、stop、signal，以及 session/purpose 元数据。
loop 请求的 system prompt 位于 messages 的 system 消息，`system` 留给 one-shot 调用；避免发送两次系统提示。
loop 的 `llm/stream` 请求已深冻结，监听器只读；该 waterfall 的 next 返回 AsyncIterable。

实现输出时逐条检查：

- 每个 `block-start` 有对应 `block-end`，index 从 0 递增并关联内容块。
- 文本用 `text-delta`；推理用 `reasoning-delta`；完成块在 `block-end.block` 携带完整内容。
- `tool-call-delta.argumentsDelta` 和完成块的 `arguments` 都是原始 JSON 字符串。
- ToolCallId 使用库导出的品牌类型与 `brandString<ToolCallId>(...)`，不要任意类型断言掩盖来源。
- 有 usage 时先发 usage，最后仅一个 finish，其后无任何 chunk。
- 缓存 token 分开计数：inputTokens 是未缓存输入，不是含 cache 的总 prompt 数。
- 响应 finish 的 `tool-calls` 要与实际工具调用对应；完整 reason union 以导出类型为准。

每个 provider HTTP 请求都合并 `attributionHeaders()`，并传递 `options.signal`，包括 SDK 的 header hook 路径。
对不支持的显式选项抛出 `LlmError`。在 `0.3.0-rc.4` 中，构造器的 `code` 类型是 `BuiltinLlmFailureCode`，接受 `LLM_FAILURE_CODES` 的键和形如 `HTTP_429` 的 HTTP 状态码。转抛供应商返回的自定义错误码时，用 `LlmError.fromFailure(failure)` 保留其 `code`、`message` 和已知的 `status` 等字段。
已完成工具调用的参数为非法 JSON 或非 JSON 对象时，错误码已从 `MALFORMED_RESPONSE` 拆分为 `INVALID_TOOL_ARGUMENTS`（默认重试策略的 `retryableCodes` 包含它），`MALFORMED_RESPONSE` 仅保留给流与协议违规。
`@deepseek-ai/dsh-llm` 已移除 `api-key.ts`（`normalizeApiKey` / `assertUsableApiKey`），请改用 `@deepseek-ai/dsh-credentials` 导出的 `normalizeApiKey(raw)`、`resolveCredentialRef(ctx, ref)` 与 `credentialRefConfigured(ctx, ref)`。
DeepSeek 模型路由与 Web provider 的鉴权已统一收口到 `@deepseek-ai/dsh-deepseek-auth` 提供的 `ctx.deepseekAuth`（替代已移除的 `llm-deepseek` 凭据 helper）；挂载 DeepSeek 路由插件的自定义组合必须挂载该服务。
若插件需要创建或恢复 Agent，`@deepseek-ai/dsh-agent-loop` 已移除声明式 `config.agents` 配置项以及 `AgentLoop.createAgent()` / `resume()` / `createFromData()` 工厂方法，应通过 `ctx.agents.create()`、`ctx.agents.resume()` 与 `ctx.agents.createFromData()` 编程管理生命周期，并用 `ctx.effect()` 绑定返回的 `AgentHandle.dispose()`。

```ts
import { LlmError, type LlmFailure } from '@deepseek-ai/dsh-llm'

// 已知此模型不支持显式 temperature。
function checkTemperature(temperature?: number) {
  if (temperature !== undefined) {
    throw new LlmError('This model does not support temperature', 'UNSUPPORTED_OPTION')
  }
}

// 上游返回的 failure 可以带有 ACME_REGION_DISABLED 等自定义 code。
function rethrowProviderFailure(failure: LlmFailure): never {
  throw LlmError.fromFailure(failure)
}
```

对外错误信息不得包含 API key；日志也不回显 key 片段。

教程的错误段落强调普通 Error 不会自动变成 LlmError；当前源码进一步把 adapter 抛错标准化为终止 `finish` 的 `error`/`aborted`。
因此仍应主动抛 LlmError 以保留稳定分类；消费 `ctx.llm.stream()` 时同时检查终止 reason，不能只靠 catch 判定失败。
该提交明确保留 middleware、nested call、cleanup 与 consumer 的抛错；不要从 adapter 标准化行为推断所有扩展错误均会转为 finish。

来源：[请求与 chunk 类型](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/llm/llm/src/types.ts)、[错误码类型](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/llm/llm/src/error.ts#L50-L77)、[LlmError 与 fromFailure](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/llm/llm/src/index.ts#L102-L148)、[AgentLoop 说明](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/core/agent-loop/README.md)、[官方适配器教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/practice/llm-adapter)。

## 用已发货适配器做契约对照

官方实现位于 `packages/llm/llm-deepseek/` 与 `packages/llm/llm-pi-ai/`。
前者直连 DeepSeek Messages API，后者说明同一 Harness 契约如何映射不同 API/SDK。
核对 wire 请求、模型能力、取消、usage、tool-call 聚合、错误映射；不要只拷贝配置字段。
验证至少覆盖文本、工具调用、取消、HTTP/协议失败、usage 与 finish 顺序。
工具协议和图片等能力只在确实支持时声明；未知能力不等于支持。

来源：[官方参考实现入口](https://deepseek-harness.github.io/deepseek-harness/en/develop/practice/llm-adapter)。

## “持久化插件”是 profile 组合

官方动态教程的目标是把插件配置保存在当前 profile，影响使用该 profile 的各 Session，并跨进程重启保留。
它不是把 `apply` 局部变量或服务实例自动序列化。
在 `0.3.0-rc.4` 中，Standard、PTC 和 Creator 三种模式均提供 `plugin_manager` 工具，可安装、启停与卸载 bundle（例如插入 MCP client 的 configuration-only bundle）；Standard 与 Creator 模式（以及 SDK profile）还提供 `cordis_inspect` 工具（替代已移除的 `cordis_inspect_list` 与 `cordis_inspect_query`：省略 `query` 返回 provider 目录，传入 `query: { platform, provider, method, input? }` 查询实时 Service / Event / Config / Slots 信息）。
官方同时随预设内置了 `dsh-doc`（权威开发与架构查询）和 `dsh-upgrade-plugin`（升级后排查被拒插件并指导迁移）两个内置 Skill。
有 HMR 时可在当前会话应用；判断成功应同时看到管理结果 `application: applied` 与实际能力调用成功。
`restart-required` 仅表示已保存、尚未在当前进程激活；失败应修复配置，不能宣称已经可用。
修改前读取 bundle patch；插件代码要在运行时持久化自身配置时应使用 `ctx.get('configEditor').edit(entry, change)`，不要手写覆写 profile 的 `cordis.patch.yml`；禁用/卸载优先用 Plugin Manager 的公开操作，遵守该 Host 的权限流程。
安装的 Host 代码在进程内执行；不要把业务工具的 workspace sandbox 等同于插件代码的执行隔离。

来源：[持久化插件实践](https://deepseek-harness.github.io/deepseek-harness/en/develop/practice/dynamic-cordis)、[Plugin Manager](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/boot/plugin-manager/README.md)、[内置 dsh-upgrade-plugin Skill](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/preset/agent-preset/skills/dsh-upgrade-plugin/SKILL.md)。

## 跨重启业务状态：storage domain

Session 事件日志与普通业务状态是不同持久化面；Session 因果/对话记录先查 session persistence。
非 Session 数据可使用可选 storage 能力：hub、JSON/SQLite backend、domain 数据形式。
产品插件消费 `ctx.storageDomain` 的类型 API，不直接操作 backend。
domain record schema 使用 zod；插件 Config 仍用 Schemastery，二者不要混淆。

```ts
import type { Context } from '@deepseek-ai/cordis'
import { z } from 'zod'
import { defineDomain } from '@deepseek-ai/dsh-storage-domain'

const spec = defineDomain({
  name: 'acme-settings',
  version: 1,
  global: { schema: z.object({ enabled: z.boolean() }), initial: { enabled: true } },
  tables: {},
})

export const inject = ['storageDomain']
export function apply(ctx: Context) {
  ctx.effect(async () => {
    const domain = await ctx.storageDomain.open(spec)
    console.log(domain.global.get())
    return () => domain.close()
  }, 'acme settings domain')
}
```

组合必须提供 storage hub、backend 与配置了 backend 路由的 domain 插件；不是所有 profile 默认加载它们。
同 facility 的 domain name 只能打开一次；共享业务状态由一个拥有者打开，再通过自有服务给消费者。
`open` 返回的 handle 由调用者负责 close，并不自动绑定消费 Fiber，故上例显式使用 effect。
domain/global/table 名和版本应按当前 spec 校验；global schema 不能接受 null，null 是未写入哨兵。
`put/delete/update/global.set` 按 domain 链排队，先达到介质 durability，再更新内存、发 `domain/changed`。
`global.set` 等写入仍应由调用者给出满足 schema 的值；不要误以为所有写入都重跑 zod 校验。
表记录读取返回原存储对象，无防御性拷贝；将其视为不可变值，用 `put/update` 替换，不能原地修改绕过持久化。
默认遇到损坏记录会拒绝打开；`backup-and-skip` 仅适合可丢弃派生数据，不作为权威数据的通用修复。
版本升级不是自动迁移系统；改变 schema/layout 时按导出 spec 和 backend 版本规则设计兼容策略。

来源：[Storage 参考](https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/storage)、[DomainFacility](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/storage/storage-domain/src/index.ts)、[spec](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/storage/storage-domain/src/spec.ts)、[domain](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/storage/storage-domain/src/domain.ts)。
