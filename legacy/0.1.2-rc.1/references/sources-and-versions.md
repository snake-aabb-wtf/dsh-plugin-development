# 来源、版本与更新

核查日期为 2026-12-22。入门示例见 DeepSeek Harness 官方教程 [Your first plugin](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)。

## 版本锚点

- **发行版。** [官方标签](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.1.2-rc.1) 对应提交 `a66e4702047846cdaa10c66c9d3df3951f5ea70d`。CLI npm 清单未声明 Node 范围，示例采用[上游根清单](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/package.json)的 `^22.19.0 || >=24.0.0`。Cordis 使用 `4.0.2`、Schemastery 使用 `3.18.2`、TypeScript 固定 `6.0.3`。
- **版本复现。** 以[本地基线](../assets/baseline.json)和[依赖清单](../assets/versions.example.json)为准。`@deepseek-ai/dsh-tools@0.1.2-rc.1` 已发布。npm 标签会移动，请按精确版本检查制品。
- [相邻版本迁移](../CHANGELOG.md)。核对本版本时以发行标签为准。

实际开发先查目标锁文件/安装包和对应 tag/commit；发现快照与目标不同时，按目标契约调整实现。升级或迁移仅在任务要求或解决兼容问题确有必要时提出。

## 快照核验

在 Windows x64、Node `26.15.0` 上，脚手架解析到 `dsh-tools@0.1.2-rc.1`、Cordis `4.0.2`、Schemastery `3.18.2`。已完成类型检查、五项行为测试、打包预检和构建后审计。独立验证了生成的本地 TypeScript overlay 能直接加载并调用工具。使用锁文件中的 CLI、工具服务和 HMR 等必要 npm 包，在独立 `DSH_HOME` 验证添加、单次执行、参数错误、同进程 JS 热重载、配置禁用与恢复、移除、重启后工具消失和自然退出。测试运行时锁定同版 DSH 包并按完整性值复用公共依赖。脚手架的间接依赖仍须检查锁文件。没有验证完整应用安装、PTC、真实模型或图形界面。

## 官方资料索引

| 主题 | 官方文档与源代码 |
| --- | --- |
| 基础、配置、发布 | [basic](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/)、[config](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/config)、[publish](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/publish) |
| 工具教程 | [tool](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/tool) |
| 工具 DSL 与执行上下文 | [schema.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/packages/core/tools/src/schema.ts)、[ToolExecutionInput](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/packages/core/tools/src/index.ts) |
| 工具服务与事件 | [index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/packages/core/tools/src/index.ts)、[工具事件](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/packages/core/tools/src/index.ts) |
| Cordis 生命周期、服务、事件 | [vendor/cordis/src](https://github.com/deepseek-ai/deepseek-harness/tree/a66e4702047846cdaa10c66c9d3df3951f5ea70d/vendor/cordis/src) |
| 插件框架教程 | [framework](https://deepseek-harness.github.io/deepseek-harness/en/develop/framework/) |
| CLI 与 profile | [apps/cli/reference](https://github.com/deepseek-ai/deepseek-harness/blob/a66e4702047846cdaa10c66c9d3df3951f5ea70d/apps/cli/reference/README.md) |
| 具体高级主题 | 对应专题参考中包含已核实的文档与类型路径 |

参考文档均为面向开发的提炼与组合，不是上游文档镜像。API 代码片段用于解释和模板，权威定义仍是目标版本的公开契约。

## 已知差异与处理原则

| 差异 | 实施决定 |
| --- | --- |
| 工具与模式 | `dsh-tools` 内置 `native`、`ptc` 和 `both`，支持 `maxParallelSubCalls` 和 `presentAs` |
| 执行方式 | `ctx.tools.execute` 传入 `ToolExecutionInput`，参数已解析，直接返回一个结果 |
| 后台任务 | `JobStart.owner` 接受 Agent 对象，传 `exec.agent`。`run()` 无参数，输出由生产者维护 |
| PTC 展示 | 只有根调用会运行 `output.presentationMeta`，嵌套 PTC 子调用跳过此投影。 |
| Host presenters 与 Web UI 的实现范围不同 | 前端专用 slot 需要 client 插件；不承诺 host API 自动提供 Web 卡片 |
| LLM 教程与 runtime 错误归一化细节有差异 | 返回规范 adapter finish/error；查目标 LlmRuntime 与 adapter types |
| 基础教程要求 overlay 使用绝对路径，但当前 loader 会锚定相对 insert 名称 | `./`、`../` 按各 patch 文件目录解析；Windows 下请优先使用相对路径。非 insert 的 name 仍是字面断言 |
| 入门教程建议 bundle/profile 分开，但公开类型与 reader 接受多角色 | 普通包仍可分工；共存只作约定提示，不作为审计错误或完整激活保证 |
| bundle 路径 | 仅接受单个文件路径。空层可用内容为 `[]` 的 YAML 文件，不能将清单中的路径写为数组 |
| kill 请求与 owner/service teardown 的等待契约不同 | kill 可立即返回 stopping；资源复用须确认生产者 done/实际清理。teardown 可能强制失败记录，终态/settlement 本身不总能证明工作停止 |
| on/once 的公开 boolean disposer 声明与普通事件实现不一致 | effect 包装后的撤销可返回 undefined；按撤销行为使用，不依赖布尔结果 |

不要因为某项在此表出现就把所有旧版本视为错误；先固定目标，再决定旧接口是否仍正确。
