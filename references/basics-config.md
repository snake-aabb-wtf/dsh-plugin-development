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

基础教程的“必须绝对路径”说明与当前实现及 CLI 行为参考不一致；这里以核查提交的实际 loader 为准，其他版本仍需复核。来源：[路径锚定与解析](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/boot/app-boot/src/index.ts#L567)、[CLI 行为](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/apps/cli/reference/README.md#L55)。

源 checkout 首先完成官方 run-from-source 准备；`pnpm dsh` 不是一个无需安装依赖和准备构建即可使用的通用命令。已安装 CLI 使用 `dsh`，具体 surface 的启动方式以当前 CLI 帮助为准。

## 从模块走向交付

本地 TS 路径可加载不代表 npm 包可加载。发布需要 ESM JS 入口、正确 exports/types、包含构建产物的包和激活它的 bundle manifest。参见 [packaging.md](packaging.md)。

配置更改会替换实例，先卸载旧实例再加载新实例；所有资源清理要求同正常卸载。不要用配置变更事件绕开生命周期；高级动态/volatile 配置仅在目标框架契约已核实后采用。

## 对照检查

- 模块导出与 package exports 能被目标 loader 导入。
- `name`、row `id`、npm package name 和 tool name 是不同命名层次，分别检查唯一性。
- `inject` 包含所有必需服务，未把顺序偶然性当成保证。
- Schema 默认值与 TS 类型一致；无效配置在加载前被拒绝。
- overlay 路径来自实际文件系统，发布 patch 指向包名或受支持的包子路径。
- apply 中的所有注册和资源归属当前插件实例。
