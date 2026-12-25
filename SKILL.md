---
name: dsh-plugin-development
description: Use when creating, extending, debugging, reviewing, or packaging DeepSeek Harness (dsh) plugins, Cordis services, defineTool tools, LLM adapters, or dsh bundles and cordis.patch.yml layers. 适用于编写标准 dsh 插件、配置 Schema、生命周期与依赖注入、工具策略、插件打包及兼容性排查。
---

# DSH 插件开发

基于目标版本的官方契约交付可加载、可卸载、可验证的 DeepSeek Harness 插件。说明使用中文，代码及 API 名称保持上游命名。不要把 DeepSeek 模型 HTTP API 封装、其他产品的插件格式或通用 Cordis 经验当成 dsh 插件规范。

<!-- current-only -->
## 先选择开发版本

1. 优先使用用户指定的目标。否则核对实际运行版本、`package.json`、锁文件与 checkout 的标签和提交。`engines.dsh` 范围只能说明声明的支持范围。新项目无法判断版本时说明假设，默认使用根目录基线。
2. 当前 `0.3.0-rc.5` 继续阅读本页。旧版按 [legacy/index.json](legacy/index.json) 精确匹配，转到 `legacy/<版本>/GUIDE.md`。**到此停止读取本页的版本专属内容**，把该目录当作 `<skill-dir>`，只使用其中的参考、模板、脚本和测试。可从仓库根目录用 `python scripts/scaffold.py --target 0.3.0-rc.4 --name dsh-demo --output ./demo` 自动选择整套快照。
3. 已收录的 `0.1.x`、`0.2.0` 和 `0.2.1` 使用单次 `ToolExecutionInput`，`0.2.2` 使用独立执行器与批次，`0.3.0` 使用根注册表与批次。`0.1.2` 和 `0.1.5` 只接受单个 patch 路径，后台任务传 Agent 对象。跨版本任务先按精确版本读取[兼容性矩阵](legacy/compatibility.json)的 `versions` 条目，比较 `tools`、`cordis`、`hmr`、`plugins`、`llm`、`client` 和 `scaffoldVersions`。再分别查阅目标版本的开发指南，按共同能力实现或显式分支，逐版验证后再声明兼容范围。未收录的版本先核对该版本源码与 npm 包，禁止静默选用相邻版本。
<!-- /current-only -->

## 首先确定目标

检查用户已有仓库、`package.json`、锁文件、dsh 版本及相关声明文件，明确：

- 修改已有插件，还是新建工具、服务、适配器或组合 bundle。
- 目标是源码 checkout、已安装 CLI、Desktop 或 Web，以及实际版本/commit。
- 输出为本地 overlay、预构建 npm/tgz，还是从 Git 安装的源码包。
- 外部服务、凭据、持久化数据和用户可配置项有哪些。

能从现有项目得知的信息直接读取。缺失信息若不影响进展，写明假设继续；只有会改变接口或交付物时才提问。大功能先写简短设计和测试计划；已有明确需求时直接在授权范围内完成。

先核对目标安装包的公开类型和实现，再查同版本官方文档。本文以发行版 **`0.3.0-rc.5`**（提交 `42235f12`，核查日期 `2026-12-25`）为基线。开发源码 checkout 时同时记录 commit，确保参考的内部实现与目标版本一致。发行标签、源码和 npm 版本的对应关系见[来源与版本](references/sources-and-versions.md)。

处理内置 `bash`、`pwsh` 或终端卡片时，先读[一次性 Shell 的参数与回放](references/tool-advanced.md#rc5-shell)。区分模型必填字段和执行校验。前台超时转后台仅代表任务仍在运行，不能据此报告执行成功。

### 与 DSH 内置技能及 `cordis_inspect` 的分工

DSH `0.3.0-rc.5` 在 Standard、PTC、Creator 及 SDK 预设中随附了官方内置技能，Standard、Creator 与 SDK 预设同时提供只读运行时探测工具 `cordis_inspect`：

- **`cordis_inspect`**：在运行中的 DSH 会话内查询实时 Service 方法、事件派发模式、已挂载插件的 Config Schema、当前 Agent 可调用工具，以及通过 `{ platform: 'host', provider: 'Runtime', method: 'getVersion' }` 读取准确运行版本；可用时优先以实时探测结果核验运行时事实。
- **`dsh-doc`**：官方只读文档引导技能，负责定位当前已安装 DSH 的源码、参考文档与随附模板（如装饰 UI、MCP bundle），不负责修改文件或 profile。
- **`dsh-upgrade-plugin`**：官方已安装插件升级排障技能，负责定位因版本不兼容被跳过的 bundle 或被禁用的插件行，按相邻版本的 upgrade guide 分类并修复。
- **本 Skill（`dsh-plugin-development`）**：面向独立仓库或跨环境开发的中文工程参考、TypeScript 工具插件脚手架（`scaffold.py`）、静态包审计（`audit_bundle.py`）。在 DSH 会话内工作时可与上述内置能力配合，并始终以目标运行版本的契约为准。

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

目标为 `0.3.0-rc.5` 时，下方命令可直接使用[随附版本文件](assets/versions.example.json)（Node 要求 `^24.22.3 || >=26.13.1`）。其他版本先复制该文件，填写目标 DSH 与依赖的已核实版本，再把 `--versions` 指向副本。脚手架把 `dsh` 写入 `engines.dsh`：DSH 兼容性检查使用 `semver.satisfies(runtime, range, { includePrerelease: true })`，因此推荐写成带预发布下界的范围（如 `^0.3.0-rc.5`，同时接受 `0.3.0-rc.5`、后续同系列 RC、`0.3.0` 及 `0.3.x` 并排除 `0.4.0`）；若写成不带预发布后缀的 `^0.3.0` 会拒绝 `0.3.0-rc.5`，而精确锁死 `0.3.0-rc.5` 会在升级到后续 RC 时被默认加载器跳过整个 bundle。单独核对 `@deepseek-ai/dsh-tools` 的发布版本：其 npm `next` 标签指向 `0.3.0-rc.5`，而 `latest` 仍停留在 `0.0.1-rc.1`，切勿直接按 `@latest` 安装或从 DSH 主包标签推断。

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

<!-- current-only -->
### 跟踪与同步上游 RC 预发布

```sh
python "<skill-dir>/scripts/sync_rc.py" discover --json
python "<skill-dir>/scripts/sync_rc.py" inspect-npm --version 0.3.0-rc.5 --json
python "<skill-dir>/scripts/sync_rc.py" diff-guides --source "<dsh-repo>" --from dsh-v0.3.0-rc.4 --to dsh-v0.3.0-rc.5
```

`scripts/sync_rc.py` 基于 [assets/baseline.json](assets/baseline.json) 提供 `discover`（发现上游最新 `dsh-vX.Y.Z-rc.N` 标签）、`inspect-npm`（核验 npm 依赖版本与 dist-tag 陷阱）、`diff-guides`（汇总升级指南与核心接口变更并映射受影响的参考文档）以及 `apply-versions`（预览或原子更新基线与版本示例）。完整五阶段更新与验证 SOP 见 [rc-release-workflow.md](references/rc-release-workflow.md)。

升级根目录前先用 `archive` 归档当前版本，流程见[维护指南](references/rc-release-workflow.md)。
<!-- /current-only -->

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
| 插件安装了但没有生效 | 核对 `dsh.bundle` 和 profile 的 bundles 列表，再看 `skippedBundles` 的兼容性原因、`engines.dsh` 与实际 host 版本，以及 `--dump-config` 中是否出现该层 |
| `ctx.tools` 不存在或插件一直等待 | `inject`、实际 provider 是否挂载、目标 profile 类型 |
| 本地源文件找不到 | insert 相对路径是否以 patch 所在目录为基准，或绝对路径是否仍有效；源加载器是否已准备 |
| 参数类型推导不对 | 是否误用原始 JSON Schema；是否在字段声明 `required: true` |
| 插件已挂载，调用却返回 `UNKNOWN_TOOL` | 核对当前 Agent 的预设、最近的 Native 根 `config.allow` 和本步工具快照。内置 Chat 仅允许可用的 `web_search`、`web_fetch`，用 Standard 新建会话验证自定义工具。见[工具可见性](references/tools.md#native-allow) |
| 工具返回失败或 PTC 得到错误值 | `execute` 的规范值是否符合 output schema；是否错误返回工具结果 envelope |
| 热重载重复监听/连接 | 注册是否属于当前 ctx；原生资源是否有 effect disposer |
| 安装后缺少 lib | 是否先构建并检查 tarball；Git 包是否有自包含构建 |
| Web 没有专用卡片 | 目标客户端的 slot 注册是否实现，不能仅依赖 host presenter |

## 完成标准

交付源文件、必要的配置/patch、可复现验证命令及版本说明。最终说明应回答：能力做了什么、如何加载/配置/调用、已经验证到哪一层、哪些检查尚未运行。只有实际执行且结果通过时才称为“构建通过”“可安装”“已在目标 DSH 运行”。用户只要求本地开发时，不额外修改全局 profile 或发布注册表。
