# 基础插件与配置

本页用于普通模块、配置和本地开发。来源：[基础教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)、[配置教程](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/config)。详细版本依据见 [来源说明](sources-and-versions.md)。

## 模块形态

默认采用具名导出的函数模块：`export const name` 与 `export function apply(ctx, config)`。框架调用 apply 并管理这个实例的注册。模块顶层只保留类型、Schema 和纯定义；连接与状态在实例内创建。对象形式可导出 `{ name, inject, apply }`；提供可被其他插件消费的服务时考虑 `Service` 类。

消费工具服务的最小骨架：

```ts
import type { Context } from '@deepseek-ai/cordis'
import { defineTool } from '@deepseek-ai/dsh-tools'

export const name = 'example-tool'
export const inject = ['tools']

export function apply(ctx: Context) {
  ctx.tools.register(defineTool({
    name: 'example',
    description: 'Return a short example value.',
    parameters: {},
    output: {
      schema: { type: 'string' },
      render: (_args, value) => [{ type: 'text', text: value }],
    },
    async execute() { return 'example' },
  }))
}
```

`@deepseek-ai/dsh-tools` 的公开导入同时使相应 Context 类型扩展可见。类型扩展不负责运行时 provider 的挂载。消费其他服务也应显式声明依赖，参见 [services-events.md](services-events.md)。

## Config 类型与可执行 Schema

```ts
import Schema from '@deepseek-ai/schemastery'

export interface Config {
  greeting: string
  timeoutMs: number
}

export const Config: Schema<Config> = Schema.object({
  greeting: Schema.string().default('Hello'),
  timeoutMs: Schema.number().default(30000),
})
```

在 `apply(ctx: Context, config: Config)` 中使用解析后的值。默认值放在 Schema，让配置、工具展示和运行时行为有同一来源。需要范围、互斥等约束时，核查目标 Schemastery 版本实际支持的方法并为无效值写测试；不要凭其他 Schema 库习惯添加链式调用。

普通对象和纯 TypeScript interface 不实现 Cordis 所需的运行时 Standard Schema 契约。配置加载期间应对自包含错误给出可操作的失败；依赖另一个服务或注册资源的检查放在依赖已就绪的阶段。

可调部署值如 endpoint、模型名、超时、重试、工作目录、开关由配置表达。稳定的协议常量可以保留为代码常量。凭据使用部署现有的注入机制，不提交真实密钥、不回显到工具结果或日志；引用环境变量的 YAML 语法先查目标 loader。

## 本地 overlay

在源码 checkout 中，教程约定从仓库根执行：

```sh
pnpm dsh web --patch ./scratch-plugin/cordis.yml
```

overlay 示意：

```yaml
- insert:
    - id: example-tool
      name: './src/index.ts'
      config:
        greeting: Hello
```

当前核查源码把 `--patch` 和 bundle patch 的 **insert 项**中以 `./`、`../` 开头的文件路径按该 patch 文件所在目录锚定，再转成 file URL。因此这个 overlay 与 `src/` 一起搬迁时仍可使用。绝对路径也支持；Windows 可使用带盘符的正斜杠路径，并用 JSON 字符串形式引用，兼容 YAML 的引号规则。

这个转换只作用于 insert 的插件名及其嵌套 group 子项；非 insert patch 上的 `name` 是字面断言，不能按文件路径改写。普通包名也保留给模块解析器。`scaffold.py` 仍自动生成使用绝对路径的 `cordis.local.yml`，这是开发便利选择；需要可搬迁目录时可改成上面的相对写法。

基础教程的“必须绝对路径”说明与当前实现及 CLI 行为参考不一致；这里以核查提交的实际 loader 为准，其他版本仍需复核。来源：[路径锚定与解析](https://github.com/deepseek-ai/deepseek-harness/blob/bb6cdc38265d7e445b9ae6e18ff025cc918a9b87/packages/boot/app-boot/src/index.ts#L566)、[CLI 行为](https://github.com/deepseek-ai/deepseek-harness/blob/bb6cdc38265d7e445b9ae6e18ff025cc918a9b87/apps/cli/reference/README.md#L56)。

## YAML 1.2 与严格条目选项校验

`0.3.0-rc.1` 使用的 `@deepseek-ai/cordis-plugin-loader` 和 `@deepseek-ai/cordis-plugin-include`（本次安装均为 `1.2.1`）采用 YAML 1.2 core schema，并在创建或更新条目前严格校验条目选项。

- **YAML 1.2 解析差异。** 二进制整数字面量（如 `0b101`）现在解析为字符串 `'0b101'`，需要数值时改写为十进制或十六进制；空 `!!js` 标量解析为空表达式并求值为 `undefined`，不再触发解析失败。
- **严格条目选项。** `name` 必须为字符串，`group` 为布尔值，`disabled` 为布尔值或 `!!js` 表达式；凡带 `group: true` 的条目**必须显式提供 `config` 列表**（即使子节点全部由 patch `insert` 插入，也要写 `config: []`）；`inject` 须为字符串列表或映射，`isolate` 须为值为 `true` 或字符串的映射。
- **定位与容错。** 解析、条目选项和配置校验错误均附带 `file:line:column` 位置信息；非必需条目校验失败时跳过该条并继续启动兄弟条目，必需条目失败则终止启动；Include 文件中若包含非映射条目则整文件拒绝。补丁替换某个 group 的 `config` 后，后续 patch 可寻址新子条目，被替换的旧子条目不再可被补丁。修改配置层前可用 `dsh --dump-config` 与 `dsh --dump-config-schema` 检查。

来源：[Loader 条目校验升级指南](https://github.com/deepseek-ai/deepseek-harness/blob/bb6cdc38265d7e445b9ae6e18ff025cc918a9b87/docs/upgrade-guide/v0.2.2-rc.3/cordis-loader-entry-validation/guide.md)。

源 checkout 首先完成官方 run-from-source 准备；`pnpm dsh` 不是一个无需安装依赖和准备构建即可使用的通用命令。已安装 CLI 使用 `dsh`，具体 surface 的启动方式以当前 CLI 帮助为准。

## Volatile 配置与前端配置读取

普通配置字段更改会替换插件实例，先卸载旧实例再重新执行 `apply`；不要用配置变更事件绕开生命周期，也不要直接读写用户 profile 的 `cordis.patch.yml`（需要插件在运行时持久化修改自身配置时，通过 `ctx.get('configEditor')?.edit(ctx.fiber.entry, current => ...)` 提交完整配置并接受校验）。

`0.3.0-rc.1` 支持通过顶层 `.volatile()` 字段实现原地热更新及向浏览器端同步：

- **Host 侧 volatile 字段。** 声明为 `.volatile()` 的顶层字段在配置更新时不会重启插件，业务代码在操作点通过 `config.field.get()` 读取当前冻结值。
- **前端（Client）配置同步。** 共享配置接口放在 `src/types.ts`，Schemastery `Config` Schema 仅保留在 Host 侧；Host 侧顶层 `.volatile()` 字段会随模块图同步到浏览器 Client 侧（普通字段与任意嵌套位置上的 `role('secret')` 均不会下发；非 owner Peer 只会收到由空配置解析出的默认值）。
- **Client 侧读取方式。** Client 入口**不导出** `Config` schema，在 `apply(ctx, config: SyncedConfig<Config>)` 中按 `@deepseek-ai/dsh-client-config/types` 接收每个同步字段的只读 `SyncedConfigRef`：可在代码中用 `config.field.get()` 读取，或将引用注入 slot 的 `hooks` 供 React 组件订阅；每个字段在读取时都可能为 `undefined`，须妥善处理缺省情况。读取其他包当前激活实例的同步配置可使用 `ctx.config.resolveConfigByPackage(packageName)`。若 Client 半侧导出了自己的 `Config` schema 且其图行同时携带同步值，激活将失败。

来源：[Client Modules 同步配置](https://github.com/deepseek-ai/deepseek-harness/blob/bb6cdc38265d7e445b9ae6e18ff025cc918a9b87/packages/client/modules/README.md#synced-plugin-configuration)、[Client Config 类型说明](https://github.com/deepseek-ai/deepseek-harness/blob/bb6cdc38265d7e445b9ae6e18ff025cc918a9b87/packages/client/config/README.md)。

## 从模块走向交付

本地 TS 路径可加载不代表 npm 包可加载。发布需要 ESM JS 入口、正确 exports/types、包含构建产物的包和激活它的 bundle manifest。参见 [packaging.md](packaging.md)。

## 对照检查

- 模块导出与 package exports 能被目标 loader 导入。
- `name`、row `id`、npm package name 和 tool name 是不同命名层次，分别检查唯一性。
- `inject` 包含所有必需服务，未把顺序偶然性当成保证。
- Schema 默认值与 TS 类型一致；无效配置在加载前被拒绝。
- overlay 路径来自实际文件系统，发布 patch 指向包名或受支持的包子路径。
- apply 中的所有注册和资源归属当前插件实例。
