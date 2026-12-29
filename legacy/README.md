# 历史版本开发包

根据目标运行版本选择一行。每个版本目录都可以单独复制到其他工作区使用。当前版本由根目录的 [baseline.json](../assets/baseline.json) 决定，历史版本清单见 [index.json](index.json)。

| DSH | 开发入口 | 迁移说明 | 主要兼容性差异 |
| --- | --- | --- | --- |
| `0.1.2-rc.1` | [完整指南](0.1.2-rc.1/GUIDE.md) | [变更](0.1.2-rc.1/CHANGELOG.md) | 单路径 patch，Windows overlay 使用 `./` 相对路径 |
| `0.1.5-rc.1` | [完整指南](0.1.5-rc.1/GUIDE.md) | [变更](0.1.5-rc.1/CHANGELOG.md) | 支持绝对路径锚定，新增 `loadProfileDirectory` |
| `0.1.5-rc.2` | [完整指南](0.1.5-rc.2/GUIDE.md) | [变更](0.1.5-rc.2/CHANGELOG.md) | 核对 ^ 范围解析结果，增删 bundle 后重启 |
| `0.1.5-rc.3` | [完整指南](0.1.5-rc.3/GUIDE.md) | [变更](0.1.5-rc.3/CHANGELOG.md) | CLI 固定 Cordis 4.0.2 与 Schemastery 3.18.2 |
| `0.1.7-rc.1` | [完整指南](0.1.7-rc.1/GUIDE.md) | [变更](0.1.7-rc.1/CHANGELOG.md) | 支持 patch 数组、peer 检查和 bundle 列表热更新，跳过原因写 stderr |
| `0.1.7-rc.2` | [完整指南](0.1.7-rc.2/GUIDE.md) | [变更](0.1.7-rc.2/CHANGELOG.md) | 增加 `skippedBundles`，由启动器报告跳过原因 |
| `0.2.0-rc.1` | [完整指南](0.2.0-rc.1/GUIDE.md) | [变更](0.2.0-rc.1/CHANGELOG.md) | `mode: both` 可用，按 DSH peer 判断兼容性 |
| `0.2.0-rc.2` | [完整指南](0.2.0-rc.2/GUIDE.md) | [变更](0.2.0-rc.2/CHANGELOG.md) | CLI 支持宿主传入包管理器，仍按 peer 检查 |
| `0.2.1-rc.1` | [完整指南](0.2.1-rc.1/GUIDE.md) | [变更](0.2.1-rc.1/CHANGELOG.md) | `mode` 限 native / ptc，优先检查 `engines.dsh` |
| `0.2.1-rc.2` | [完整指南](0.2.1-rc.2/GUIDE.md) | [变更](0.2.1-rc.2/CHANGELOG.md) | 新增搜索提供方，确认 profile 实际选择 |
| `0.2.1-rc.3` | [完整指南](0.2.1-rc.3/GUIDE.md) | [变更](0.2.1-rc.3/CHANGELOG.md) | 工作区新建会话可复用空白 Session |
| `0.2.1-rc.4` | [完整指南](0.2.1-rc.4/GUIDE.md) | [变更](0.2.1-rc.4/CHANGELOG.md) | MCP 未声明资源能力时返回空列表 |
| `0.2.1-rc.5` | [完整指南](0.2.1-rc.5/GUIDE.md) | [变更](0.2.1-rc.5/CHANGELOG.md) | 推理正文插槽区分 `text` 与 `rawText` |
| `0.2.2-rc.1` | [完整指南](0.2.2-rc.1/GUIDE.md) | [变更](0.2.2-rc.1/CHANGELOG.md) | guard 仅接受字符串拒绝原因，`LlmError` 直接接收自定义码 |
| `0.2.2-rc.2` | [完整指南](0.2.2-rc.2/GUIDE.md) | [变更](0.2.2-rc.2/CHANGELOG.md) | 结构化 guard、`LlmError.fromFailure`、`BundleInfo.update` 与 WSL 平台 |
| `0.2.2-rc.3` | [完整指南](0.2.2-rc.3/GUIDE.md) | [变更](0.2.2-rc.3/CHANGELOG.md) | 新增 `sidebar.session.action` 与 `workspace.picker` |
| `0.2.2-rc.4` | [完整指南](0.2.2-rc.4/GUIDE.md) | [变更](0.2.2-rc.4/CHANGELOG.md) | DeepSeek 流式拒答改报 `CONTENT_REFUSED` |
| `0.2.2-rc.5` | [完整指南](0.2.2-rc.5/GUIDE.md) | [变更](0.2.2-rc.5/CHANGELOG.md) | `tool-executor-native`，修改命令行 overlay 后需要重启 |
| `0.3.0-rc.1` | [完整指南](0.3.0-rc.1/GUIDE.md) | [变更](0.3.0-rc.1/CHANGELOG.md) | `tool-registry-native`，启用 HMR 后监听 `--patch` |
| `0.3.0-rc.2` | [完整指南](0.3.0-rc.2/GUIDE.md) | [变更](0.3.0-rc.2/CHANGELOG.md) | 电脑操作改为内置配置，Native 根尚无 `allow` |
| `0.3.0-rc.3` | [完整指南](0.3.0-rc.3/GUIDE.md) | [变更](0.3.0-rc.3/CHANGELOG.md) | 新增 `allow`，内置 Chat 限制工具，Bash 需要描述 |
| `0.3.0-rc.4` | [完整指南](0.3.0-rc.4/GUIDE.md) | [变更](0.3.0-rc.4/CHANGELOG.md) | 执行和回放一次性 `bash` 时可省略 `description`，`pwsh` 仍须提供 |
| `0.3.0-rc.5` | [完整指南](0.3.0-rc.5/GUIDE.md) | [变更](0.3.0-rc.5/CHANGELOG.md) | 一次性 `pwsh` 执行可省略说明，转后台不推断退出码。仍使用 `timer` 和 `agent/request-error` |

<a id="tool-versions"></a>
## 选择工具调用接口

| 系列 | `ctx.tools.execute` 输入与结果 | 工具组合 |
| --- | --- | --- |
| `0.1.x`（已收录 RC）、`0.2.0`、`0.2.1` | 单个 `ToolExecutionInput`，`arguments` 传对象，直接读取 `result.value` | `dsh-tools` 内置 Native 和 PTC，`mode` 默认 `native`。`0.1.x` 和 `0.2.0` 还支持 `both` |
| `0.2.2` | `ToolBatchInput`，`calls` 中的 `arguments` 传 JSON 字符串，读取 `results[i].result` | `tool-executor-native` 或 `tool-executor-ptc` |
| `0.3.0` | 同样采用批次 | `tool-registry-native` 或 `tool-registry-ptc` |
| `0.4.0` | 保留批次与根注册表 | 移除 `dsh-agent-tool-presentation` 选择器，直接声明注册表。Node PTC 固定为严格 `scoped-repl` |

从 0.3.0-rc.5 迁移到 0.4.0-rc.1 时，优先核对[迁移指南](../references/migration-0.4.md)。两个系列需要各自的运行时、依赖和配置。

`0.1.2` 和 `0.1.5` 的 profile 只接受单个 patch 路径，不做 DSH 版本筛选。`patchReload: live` 监听 profile 和 home 的用户 patch，增删 bundle 后需重启。后台任务用 `JobStart.owner = exec.agent`，PTC 使用 `ctx.codeRuntime`。

`0.1.7` 起支持有序 patch 数组，`dsh-hmr` 可监听 bundle 列表，后台任务用 `JobSpec.owner = exec.agent.id`，PTC 使用 `ctx.ptcRuntime`。`0.1.7` 和 `0.2.0` 的加载器只检查 DSH 的 peer 范围。`0.2.1` 起，存在 `engines.dsh` 时以它为准。CLI 包未声明 Node 范围的早期版本采用上游同标签根清单中的范围。源码契约测试工具另需支持模块钩子的 Node 版本。

## 查询兼容性矩阵

[compatibility.json](compatibility.json) 的 `current` 指向当前基线，`versions` 以完整版本号为键。每行包含发行标签、提交、脚手架的六项版本输入和从对应源码核对的能力。以下命令在仓库根目录运行，比较两个版本的 guard 与供应商错误处理。

```sh
python -c "import json, pathlib; rows=json.loads(pathlib.Path('legacy/compatibility.json').read_text(encoding='utf-8'))['versions']; print([(v, rows[v]['tools']['structuredGuardDenial'], rows[v]['llm']['fromFailure']) for v in ('0.2.2-rc.1','0.2.2-rc.2')])"
```

两个字段在 rc.1 均为 `false`，到 rc.2 均为 `true`。若同一插件需要支持两版，guard 可统一返回字符串。供应商错误的构造方式应按目标 API 分别处理。

| 字段 | 适用范围 |
| --- | --- |
| `scaffoldVersions` | 与对应快照的 `assets/versions.example.json` 一致。范围表示声明值，实际解析版本以锁文件为准。 |
| `tools` | Native 与 PTC 包、注册方法、`defineTool`、执行身份、guard、后台任务及调用限制。`nestedPresentationMeta` 表示嵌套 PTC 子调用是否会执行 `output.presentationMeta`，在已收录的 `0.1.x` 和 `0.2.0` 中为 `false`，从 `0.2.1` 开始为 `true`。`rootMethod: null` 表示工具服务内置调度。`toolsConfigModes` 只列 `dsh-tools` 自身的 `mode` 选项，空数组表示不使用该字段。`jobOwner` 和 `jobHandle` 描述 owner 类型及 `run` 是否接收句柄。`projectContent` 标识该投影钩子。`integratedPtcService` 表示内置调度使用的服务名，独立调度时为 `null`。`bashExecutionRequiresDescription` 和 `pwshExecutionRequiresDescription` 分别描述内置一次性 Bash 与 PowerShell 的执行校验。`pwshModelRequiresDescription` 单独记录模型侧的必填声明。 |
| `tools.jobDetach` | 支持附着的前台任务转后台及 `detached` 事件。`getRegistration` 表示可独立查询作用域中的注册定义。`agentToolPresentation` 表示上游包含旧选择器包。`ptcNodeSelectableMode` 表示 Node PTC 配置能否选择执行模式，`null` 表示该版本没有此配置文件。 |
| `agent` | `factoryStart` 表示工厂使用统一的 `start` 入口。`requestEvent` 为模型请求结束或失败事件名称。`subagentOutputSchema` 标记子代理的结构化输出参数。 |
| `session` | `persistenceDeletion` 标记持久化接口是否声明删除能力和预留方法，具体后端能否删除仍取决于 `capabilities()`。`workspaceEnvironment` 标记工作区是否使用 `defaultEnvironmentId`。 |
| `cordis` | `fiberTask` 表示 Fiber 暴露 `task` 和 `signal` 并在释放 effect 前等待任务。`timerService` 是 Timer 注入键，`booleanEventOptions` 标记 `on`、`once` 是否允许布尔简写。另记录 effect、异步释放和 `emit` 的同步错误行为。`fail-fast` 表示同步抛错会中断派发，`AggregateError` 表示派发后再汇总错误。 |
| `hmr` | `package` 是热重载插件包，`bundleList` 表示能否监听 profile 的 bundle 列表。`cliPatch` 专指运行期间编辑 `--patch` 文件，所有收录版本均可在启动时读取该文件。 |
| `plugins` | CLI 常用子命令、版本判定、平台、管理器字段及随附技能。`bundleInfoField: null` 表示没有 `updatable` 或 `update`。`bundlePlatforms` 标识加载器是否检查 bundle 平台清单。`pluginManager` 表示是否提供独立管理器，`bundlePatchArray` 表示是否支持路径数组，`skippedBundles` 表示返回对象是否有跳过清单。`versionCheck` 取值为 `none`、`peers` 或 `engines-or-peers`。未做版本检查时 `includePrerelease` 为 `null`。 |
| `llm` | `toolMessageSourceModule` 是工具包实际合并 `MessageSourceMap` 的模块，未发现其声明时为 `null`。另记录错误构造和 DeepSeek 流式拒答分类。`toolHistory` 标识生成选项能否传入工具历史。`deepseekRefusal: null` 表示早期 Chat Completions 使用 `finish_reason`，没有 Messages 的 `delta.stop_reason`。 |
| `client` | `workspaceHeaderAction` 标记工作区标题操作插槽。另记录侧栏、工作区扩展点和阻塞提问超时。`pwshOneShotFromRecordedCwd` 表示可凭结果记录的绝对工作目录识别省略说明的一次性 PowerShell。`shellPromotionWithoutExitStatus` 表示前台命令超时转后台后，终端视图不会推断退出码。`webChatAllow` 为 Web 内置 Chat 的显式允许列表，`null` 表示未发现此列表，不能据此推断工具全部可用。 |
| `baseSearchProvider`、`builtInCua` | `null` 分别表示基础组合没有固定搜索提供方、该版本未采用内置 CUA 迁移机制。开关值是配置默认值，用户覆盖与平台限制仍然有效。 |

矩阵描述发布源码中的接口和默认值。具体部署还需检查实际预设、插件依赖和运行时授权。查询未收录版本时应查该版发行源码。各版的实测范围见对应的 `references/sources-and-versions.md`。

## 生成和验证

在仓库根目录使用精确版本。该命令选择对应版本的脚本、模板和依赖，输出目录必须尚不存在。

```sh
python scripts/scaffold.py --target 0.3.0-rc.2 --name @acme/demo --output ./demo
```

也可以只复制一个版本文件夹，进入该目录，从头生成并验证。这条路线无需访问仓库根目录。以下命令与上一条任选一种生成方式，示例将测试项目放在版本目录外。

```sh
python scripts/scaffold.py --name @acme/demo --output ../demo --versions assets/versions.example.json
python -m unittest discover -s tests -v
npm --prefix ../demo install --ignore-scripts
npm --prefix ../demo run check
npm --prefix ../demo test
npm pack ../demo --dry-run --ignore-scripts
python scripts/audit_bundle.py ../demo --require-built --json
```

运行源码契约测试前，检出 `assets/baseline.json` 记录的上游标签，用 `git rev-parse HEAD` 核对完整提交。将 `DSH_SOURCE_ROOT` 设为该 checkout 的绝对路径，再执行 `node --test tests/source_contracts.test.mjs`。跳过的用例不计入通过。不同版本使用独立进程、依赖目录与 `DSH_HOME`。真实 CLI 挂载、执行、HMR 和卸载见各自的 `references/profile-integration.md`。

## 版本边界

- `--target` 选择同一快照下的生成器、模板和版本文件。安装前按上表核对目标加载器实际检查的版本字段。通过版本检查仅代表允许加载。支持多个版本时分别验证安装、注册、调用和卸载。
- 每份快照包含自己的 `GUIDE.md`、`CHANGELOG.md`、`assets/`、`references/`、`scripts/`、`tests/` 和 `evals/`。以对应发行版公开声明和源码为准。线上教程可能已经更新。
- 根目录统一负责技能发现和版本维护。旧目录不放嵌套的 `SKILL.md`。归档前先核对迁移说明和当前版本，参考[发布同步流程](../references/rc-release-workflow.md)。除勘误和兼容修复外，保留历史快照。
