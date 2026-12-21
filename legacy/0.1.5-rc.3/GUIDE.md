# DSH 0.1.5-rc.3 插件开发

本目录是独立的历史快照。下文 `<skill-dir>` 指本目录。使用同目录的文档、脚本、模板和测试。先看[迁移要点](CHANGELOG.md)及[上游基线](assets/baseline.json)。

基于目标版本的官方契约交付可加载、可卸载、可验证的 DeepSeek Harness 插件。说明使用中文，代码及 API 名称保持上游命名。不要把 DeepSeek 模型 HTTP API 封装、其他产品的插件格式或通用 Cordis 经验当成 dsh 插件规范。

## 首先确定目标

检查用户已有仓库、`package.json`、锁文件、dsh 版本及相关声明文件，明确：

- 修改已有插件，还是新建工具、服务、适配器或组合 bundle。
- 目标是源码 checkout、已安装 CLI、Desktop 或 Web，以及实际版本/commit。
- 输出为本地 overlay、预构建 npm/tgz，还是从 Git 安装的源码包。
- 外部服务、凭据、持久化数据和用户可配置项有哪些。

能从现有项目得知的信息直接读取。缺失信息若不影响进展，写明假设继续；只有会改变接口或交付物时才提问。大功能先写简短设计和测试计划；已有明确需求时直接在授权范围内完成。

先核对目标安装包的公开类型和实现，再查同版本官方文档。本文以发行版 **`0.1.5-rc.3`** 为基线。开发源码 checkout 时同时记录 commit，特别是 `--patch` 的热重载行为会随提交变化。发行标签、源码和 npm 版本的对应关系见[来源与版本](references/sources-and-versions.md)。

## 本版接入要点

使用 `ToolRuntime` 的单次执行接口。工具通过 `ctx.tools.register(defineTool(...))` 注册。`ctx.tools.execute` 传入 `callId`、`name`、解析后的 `arguments` 和 `signal`。模式为 `native`、`ptc` 和 `both`，不要额外挂载后续版本的 Native 注册表或执行器。本版 profile 加载器不按 DSH peer 或 `engines.dsh` 筛选 bundle，也没有版本豁免命令。模板保留版本声明，须另行核对包管理器的解析结果和实际宿主。

CLI 清单将 Cordis 和 Schemastery 固定为 `4.0.2` 和 `3.18.2`。升级到 0.1.7 时将后台任务 owner 改为会话 ID，并重新检查版本声明、HMR 服务与 PTC 依赖。

`dsh.bundle.patch` 只填一个文件名。后台任务传 `exec.agent`，PTC 依赖 `ctx.codeRuntime`。修改 bundle 列表后重启。

## 按任务加载参考

| 任务 | 读取 |
| --- | --- |
| 新建模块、配置 Schema、本地加载 | [basics-config.md](references/basics-config.md) |
| 工具参数、规范返回值、render、调用上下文 | [tools.md](references/tools.md) |
| 取消、策略、后台任务、PTC、工具 UI | [tool-advanced.md](references/tool-advanced.md) |
| 启动、卸载、effect、异步资源与 HMR | [runtime.md](references/runtime.md) |
| 提供/消费服务、声明合并、事件派发 | [services-events.md](references/services-events.md) |
| 能力分层、LLM 适配器、跨会话组合与状态 | [advanced-patterns.md](references/advanced-patterns.md) |
| bundle、profile、CLI、发布与 Git 安装 | [packaging.md](references/packaging.md) |
| 真实隔离 profile 加载、调用、卸载与文件 HMR | [profile-integration.md](references/profile-integration.md) |
| 测试、验收、故障定位 | [verification.md](references/verification.md) |

只加载相关章节，不一次读取整个参考库。若可用，可借助 brainstorming、writing-plans、systematic-debugging、test-driven-development、requesting-code-review、verification-before-completion 等技能；本 Skill 的执行不依赖它们安装。

## 实施流程

1. **固定契约。** 列出实际消费与提供的服务、配置输入、工具输入输出、加载方式。遇到版本差异先查目标包的 exports/types 与测试，不凭记忆补字段。
2. **先定义验证行为。** 工具至少覆盖成功、必填参数缺失、类型错误、默认配置和自定义配置；含 IO 时增加取消与失败，含资源时增加卸载/重载。按改动范围选择真实测试，避免只匹配源码字符串。
3. **实现最小能力。** 普通插件用 `name`、`apply`；消费服务声明 `inject`。需要配置时导出同名 `Config` 类型与运行时 Schema。工具通过 `defineTool` 注册，`execute` 返回 `output.schema` 声明的规范值，`output.render` 投影模型可见内容。
4. **确定资源所有权。** 注册使用插件 `ctx`；自建连接、原生 timer 或第三方订阅用 `ctx.effect` 归还 disposer。避免 module-level 单例保存跨 profile 的实例状态。长任务转发取消信号并等待工作停止。
5. **实现配置层和发布边界。** 开发 overlay 的 insert 项可用按 patch 文件目录解析的 `./`、`../` 路径，也可用绝对源路径；安装 bundle 提供 `dsh.bundle.patch` 和可解析的包入口。导出可调整部署值，不手写用户 profile 清单。
6. **逐层验证并交付。** 类型检查、行为测试、构建、包内容审查，再在用户授权的独立 `DSH_HOME`/测试 profile 中实际挂载/调用/卸载。真实 HMR 要修改已加载文件并等待 watcher 事件；验收路线见 profile-integration 参考。报告实际通过与未执行的项目、目标版本、使用方式和剩余限制。

## 自带工具

脚本仅需 Python 3.10+ 标准库。下面 `<skill-dir>` 指本 Skill 安装目录，执行前解析为实际路径，不假设当前工作目录。

### 生成完整工具 bundle

使用[版本文件](assets/versions.example.json)生成面向 `0.1.5-rc.3` 的模板。按上游仓库根清单选择 Node `^22.19.0 || >=24.0.0`，`engines.dsh` 为 `0.1.5-rc.3`。`@deepseek-ai/dsh-tools` 固定为 `0.1.5-rc.3`，不要用移动标签替代。

```sh
python "<skill-dir>/scripts/scaffold.py" --name dsh-greet-demo --output "./dsh-greet-demo" --versions "<skill-dir>/assets/versions.example.json"
```

生成 ESM TypeScript 插件、Schema、必填参数工具、构建配置、五个行为测试、按包名解析的发布 patch，以及使用绝对路径的本地 overlay。绝对路径是此脚手架的选择；需要随目录搬迁时，可把 insert 项改为 `./src/index.ts`。支持 `@scope/name` 和带空格的输出路径。目标目录已存在时拒绝覆盖；工具不安装依赖、不改 profile、不发布包。

进入生成目录，按项目包管理器安装已核查依赖，再运行：

```sh
npm run check
npm test
npm pack --dry-run
```

`npm test` 会先构建；测试捕获真实 `defineTool` 定义并使用真实配置 Schema，属于插件行为测试，仍需补充目标 Cordis/DSH 的挂载、策略管线与卸载检查。模板中的 `greet` 工具名可按业务修改；多个实例共存时应避免工具名冲突。

### 静态审计 bundle

```sh
python "<skill-dir>/scripts/audit_bundle.py" "./dsh-greet-demo" --json
python "<skill-dir>/scripts/audit_bundle.py" "./dsh-greet-demo" --require-built --json
```

静态审计只读 manifest 和本地文件，检查 bundle 声明、patch 存在、路径边界、入口产物及不适合独立发布的依赖协议。它不解析执行 YAML、不运行 lifecycle scripts，也不能证明工具正确、npm 包含所需文件或实际 DSH 可启动。审计通过后仍执行 [verification.md](references/verification.md) 中适合本任务的检查。

## 不可省略的契约

- `@deepseek-ai/cordis`、`@deepseek-ai/schemastery` 与上游包名使用目标版本实际导出；不替换成同名社区包。
- `inject` 是就绪和生命周期依赖，不能仅靠 TypeScript 声明合并让服务在运行时出现。
- 普通对象不是合法的运行时 `Config` Schema；工具参数 DSL 也不是随意复制的原始 JSON Schema。
- `defineTool` 的参数根是字段映射；必填写在字段的 `required: true`。嵌套对象和规范输出的约束以目标 DSL 为准。
- 规范值、模型内容与 UI 展示是不同契约；不要从工具体返回随意构造的 `{ content: [...] }` 来绕过 `output.schema`。
- `dsh.bundle` 与 `dsh.profile` 分工不同。覆盖同一 row 的 `config` 是整体替换；不要假定递归深合并。
- 文档中的“持久插件”指安装配置在重启后保留；业务数据仍需要明确的存储服务和数据所有权。
- Git 安装的构建脚本和 pnpm `allowBuilds` 应依据用户选择及可信源码处理；不自动全局放开第三方脚本。

## 常见故障定位

| 现象 | 首先核实 |
| --- | --- |
| 插件安装了但没有生效 | 核对 `dsh.bundle` 和 profile 的 bundles 列表，检查包入口、单个 patch 文件和依赖解析，以及 `--dump-config` 中是否出现该层 |
| `ctx.tools` 不存在或插件一直等待 | `inject`、实际 provider 是否挂载、目标 profile 类型 |
| 本地源文件找不到 | insert 相对路径是否以 patch 所在目录为基准，或绝对路径是否仍有效；源加载器是否已准备 |
| 参数类型推导不对 | 是否误用原始 JSON Schema；是否在字段声明 `required: true` |
| 工具返回失败或 PTC 得到错误值 | `execute` 的规范值是否符合 output schema；是否错误返回工具结果 envelope |
| 热重载重复监听/连接 | 注册是否属于当前 ctx；原生资源是否有 effect disposer |
| 安装后缺少 lib | 是否先构建并检查 tarball；Git 包是否有自包含构建 |
| Web 没有专用卡片 | 目标客户端的 slot 注册是否实现，不能仅依赖 host presenter |

## 完成标准

交付源文件、必要的配置/patch、可复现验证命令及版本说明。最终说明应回答：能力做了什么、如何加载/配置/调用、已经验证到哪一层、哪些检查尚未运行。只有实际执行且结果通过时才称为“构建通过”“可安装”“已在目标 DSH 运行”。用户只要求本地开发时，不额外修改全局 profile 或发布注册表。
