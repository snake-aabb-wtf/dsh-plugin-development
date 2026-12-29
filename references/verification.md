# 验证与故障排查

## 证据层级

| 检查 | 能证明 | 不能证明 |
| --- | --- | --- |
| JSON/语法检查 | 文件可解析 | 导入可解析、类型正确 |
| 本 Skill 的 audit_bundle.py | manifest 和本地路径的部分静态约束 | YAML 语义、npm 包内容、运行时成功 |
| TypeScript 检查 | 当前依赖/配置下的静态契约 | 真实服务就绪或 HMR 正确 |
| 真实 Schema/defineTool 行为测试 | 参数、配置、业务值和投影 | 整个执行管线和插件激活 |
| pack 文件表及干净安装 | 发布内容存在且可解析 | 所有目标 profile 支持 |
| 目标 DSH 挂载/调用/卸载 | 对应版本、profile 的集成行为 | 未测试版本的兼容性 |

源码 TS 的 `node --experimental-strip-types --check` 只做语法检查。不能写成“tsc 通过”。命令失败时记录失败阶段；测试文件加载失败意味着行为测试没有执行，不能把计划中的用例算成通过。

## 选择实际检查

普通工具最少覆盖：

- 合法必填参数产出正确规范值。
- 缺失参数、错误类型被真实参数验证器拒绝。
- 默认配置、自定义配置、错误配置。
- renderer 的真实文本/内容；如有对象输出则验证 schema 和 JSON 可序列化性。

对网络/文件 IO，加超时、拒绝、取消和边界输入；对修改状态的工具，加副作用失败后的状态约束；对可并发声明，加共享状态并发行为。对连接、监听器和定时任务，加卸载后停止和重载不重复注册。

模板的五个 Node 测试使用真实 Config 和 defineTool，只用小型注册捕获器拿到工具定义。它没有启动 ToolsService 和 Cordis；调用时只提供工具体实际用到的 signal，不能把这种测试 seam 复制成生产执行上下文。

测试 Native 根时分别省略 `allow`、设置 `[]`、只列出一个已注册工具。对每种情况核对当前 Agent 看到的工具和实际调用结果。若仅 Chat 返回 `UNKNOWN_TOOL`，用 Standard 新建会话复测，并检查[预设和作用域](tools.md#native-allow)。

## 版本和包准备

读取锁文件与目标已安装包的 package.json、exports、types。DSH `0.4.0-rc.1` 要求 Node `^24.22.3 || >=26.13.1`。若查询 registry，使用显式版本：

```sh
npm view @deepseek-ai/dsh-tools versions --json
npm view @deepseek-ai/dsh-tools@0.4.0-rc.1 peerDependencies dependencies --json
```

版本号仅为快照示例。默认 `npm view <package> version` 读取默认 dist-tag，可能落后于预发布版本列表；不要据此判定某个精确版本未发布。记录核实日期和 target，使用合适的包管理器与锁文件。

本 Skill 的 helpers 是 Python 标准库工具，不安装 Node 依赖。执行项目 dependency install 前检查该项目的 lifecycle scripts；评估时可先 `--ignore-scripts`，但如果依赖需要 native 构建，不应把跳过脚本后的运行失败当成插件业务错误。

## 典型命令

在插件项目目录，按已有 scripts 运行 check/test/build；模板提供：

```sh
npm run check
npm test
npm pack --dry-run
python "<skill-dir>/scripts/audit_bundle.py" . --require-built --json
```

真实 profile 验证采用 [profile-integration.md](profile-integration.md) 的独立 home/profile 路线；可先 dump-config 证实 layer，再通过实际 `ctx.tools.execute` 检查成功、`INVALID_ARGS` 和卸载后的 `UNKNOWN_TOOL`。文件 HMR 要记录真实 watcher 事件、同 PID/新实例、新行为和旧资源清理。在 `0.4.0-rc.1` 上，启用 HMR 后会原生监听 profile `cordis.patch.yml`、`$DSH_HOME/cordis.patch.yml` 以及命令行 `--patch` 文件；编辑后等待 `app-boot/config-reload` 并核实工具随后使用了新配置。退出码 0 还不足以证明自然清理，须结合 disposer 完成及自然退出证据。不要求所有任务都运行上游整个 monorepo 的完整测试；为改动选择必要检查，失败与未运行都如实披露。

## 定位顺序

1. 区分安装、解析、Schema、等待依赖、执行、渲染和卸载阶段。
2. 读实际错误及其因果链，复现最小例子；先查目标版本 API 和最终配置。
3. 注册缺失查 provider 与 inject；热重载泄漏查 effect 归属；类型冲突查导入路径与重复框架版本。
4. 为确认的缺陷写可观察回归；修正后运行同一检查，再覆盖受到影响的相邻行为。

避免通过 `as any`、空 catch、全局可变缓存、手动绕过策略管线或删除依赖声明来使错误表面消失。

## 交付说明

使用简短、可复现的结果记录：目标版本/commit；关键文件；加载和配置方式；已执行命令与结果；未执行检查和具体原因。只有语法检查时直接说语法检查；缺少 dsh 或凭据时说明未完成运行集成，不编造启动截图、调用结果或测试数量。

## Skill 自身维护

<!-- current-only -->
追踪后续官方 `dsh-vX.Y.Z-rc.N` 预发布版本时，按 [rc-release-workflow.md](rc-release-workflow.md) 的五阶段流程执行，并通过 [scripts/sync_rc.py](../scripts/sync_rc.py) 自动化完成标签发现（`discover`）、npm 版本核验（`inspect-npm`）、升级指南与核心改动面差异分析（`diff-guides`）以及 [assets/baseline.json](../assets/baseline.json) / [assets/versions.example.json](../assets/versions.example.json) 更新（`apply-versions`）。
<!-- /current-only -->

在项目工作区执行 `python -m unittest discover -s "<skill-dir>/tests" -v` 验证脚本行为。测试夹具默认写入当前目录的 `work/`；需要另选位置时设置 `DSH_SKILL_TEST_TMP`，无需向全局 Skill 目录写测试数据。修改模板后用 scaffold 实际生成项目，运行目标依赖下的 check/test 与审计；不要只测模板占位符替换的文本。更换 API 快照时重跑 [evals/evals.json](../evals/evals.json) 中相关场景，检查参考相对链接和 UI metadata。不要将评估中一次失败转化为对所有插件都适用的新限制。

还可用 Node `^24.22.3 || >=26.13.1` 运行 [source_contracts.test.mjs](../tests/source_contracts.test.mjs) 对目标源码做契约回归。先把环境变量 `DSH_SOURCE_ROOT` 设为本地 dsh checkout 的绝对路径，然后执行：

```sh
node --test "<skill-dir>/tests/source_contracts.test.mjs"
```

该测试只需 Node 标准库，不安装依赖，并兼容 Node 24.22.3+ 与 Node 26.13.1+。它先比对上游根 `package.json` 与基线版本，再执行提取的路径/manifest/jobs 源码函数及带有限上下文替身的方法，直接加载 Cordis/Cosmokit 源码验证事件撤销、同步抛错 `AggregateError` 隔离与监听移除快照，并校验 `ToolsService` / `SystemPrompt` / `SessionProjectionRegistry` 依赖链与根 `ToolRegistry` 契约。Native 根测试执行上游 `apply`，用简化的存储替身验证 `allow` 对按名查询、枚举和动态作用域的过滤。Shell 用例提取 `pwsh` 参数校验和 Web 终端模型，检查省略说明、绝对工作目录、超时转后台和显式后台启动。提权校验与溢出检测使用替身，未执行真实 Shell 命令。0.4 的用例还加载 Timer，验证 `std:timer`、Fiber 取消与释放顺序、对象式监听选项和任务分离，执行 Agent 启动参数检查，并核对持久化、工作区、PTC 与 LLM 扩展声明。未设置 `DSH_SOURCE_ROOT` 会明确跳过，不能算作源码验证通过。它不启动完整 launcher、真实 jobs producer、Web 或 profile。变更验证路线时，重跑相关 eval 的使用场景。
