# 真实 Profile 集成：加载、调用、HMR 与卸载

按需读取：需要把单元测试或静态审计提升为真实 CLI/profile 证据时使用。
本文给出可复用的验证路线，不代表使用者已经执行或通过其中任何检查。
本文以发行版 `0.4.0-rc.1`（`a27af8b2`）为基线。使用源码 checkout 时，同时记录 commit 并核对其 HMR 行为。
最小工具 profile 适合验证注册和资源生命周期；生产 profile 仍按实际依赖组合。

## 固定运行边界

1. 记录 Node、pnpm、`@deepseek-ai/dsh`、插件包及共享框架包的精确版本。
2. 在工作区新建独立的 `runtime/`、插件目录、专用 home、日志及证据目录。
3. 将 `DSH_HOME` 指向该专用 home；初始化、CLI add/remove 和运行进程必须使用同一值。
4. 使用独立 profile 名称，不复用用户正在工作的 profile。
5. 在 `runtime/` 本地安装 `@deepseek-ai/dsh@<target-version>`，通过该目录的 CLI 启动。
6. 通过 npm 安装的独立 CLI 会把 `dsh plugin` 包操作转给 `PATH` 中的 `pnpm`。使用 Desktop 自带的 CLI 时，由 Desktop 提供内置 `pnpm.mjs`。

本地 npm 安装运行时与 profile 内由 pnpm 管理插件是两个步骤，不能互相替代。
冷启动与每个测试阶段分别设有限预算；等待 appReady 信号，不用固定 sleep 猜就绪。若超时后才出现真实 ready，先记录耗时和日志、排除加载错误，再调整启动预算，不能把这次超时算作通过。
安装 CLI 时保留当前平台的可选依赖。Windows x64 上用 `--omit=optional` 精简安装 0.3.0-rc.4 时，`--dump-config` 仍能成功，但启动 Host 会因缺失 `node-addon-require-builtin-win32-x64-msvc` 报 `No usable native binding`。遇到该错误时，在独立运行时目录用 `npm install --include=optional --ignore-scripts` 恢复平台依赖，核对实际 Node 架构和原生包版本后再启动。
保留锁文件和安装日志，先检查安装脚本；不要为验证而全局放开第三方脚本。

来源：[独立 CLI 的包操作](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/apps/cli/src/plugin.ts)、[Desktop 的 pnpm 入口](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/apps/desktop-host/src/cli.ts)。

0.4 的 profile 若将 `credentials` 行标记为必需，该行激活失败会中止启动。检测到 `credentials (required)` 时先检查提供方与凭据存储的可用性，不要输出凭据内容。下面的最小 Native 测试使用空 profile，不依赖模型凭据。

## 用公开 API 创建空 Profile

希望排除 base、UI 和 LLM 依赖时，先由公开 API 初始化空 bundle 列表，再执行真实 CLI add。
将以下脚本保存为 `runtime/init-profile.mjs`，从已安装目标包的 `runtime/` 内运行；此时已设置专用 `DSH_HOME`：

```js
import { initProfile, resolveProfileDir } from '@deepseek-ai/dsh-app-boot'

const name = process.argv[2]
if (!name) throw new Error('A dedicated profile name is required')
initProfile(resolveProfileDir(name), [])
```

`initProfile` 创建缺失的 profile 文件和 pnpm 设置，已有文件不覆盖。
不要手写或替换 profile 的 `package.json` 来伪造安装状态。
若先对不存在的 profile 执行 `dsh plugin`，CLI 可能按模板或默认 bundle 初始化，带入额外服务。
将 `<cli>` 替换为本地安装包 `node_modules/@deepseek-ai/dsh/lib/bin.js` 的实际路径：

```sh
node init-profile.mjs plugin-integration
node <cli> plugin --profile plugin-integration add <plugin-directory-or-tgz>
node <cli> --profile plugin-integration --patch <harness.patch.yml> --dump-config
```

检查 add 的退出码、profile 依赖及有序 `dsh.profile.bundles`，再检查 dump 中实际出现的 row。
dump 只证明配置组合，不证明插件 ACTIVE、工具可调用或资源可释放。
源码：[profile 初始化](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/boot/app-boot/src/profile.ts)。

## 最小真实服务组合与观察器

在 `0.4.0-rc.1` 中，依赖链为 `ToolsService`（`inject = ['systemPrompt']`）→ `SystemPrompt`（`inject = ['sessionProjections']`）→ `SessionProjectionRegistry`（`inject = ['sessionData']`）。对仅依赖工具服务的插件，可在独立 harness patch 中插入以下 provider：

| 模块 | 验证中的职责 |
| --- | --- |
| `@deepseek-ai/dsh-session-data-persisted` | 提供 `sessionData`（不挂 persistence 后端时保持纯内存会话数据） |
| `@deepseek-ai/dsh-session-projection` | 提供 `sessionProjections`（依赖 `sessionData`） |
| `@deepseek-ai/dsh-system-prompt` | 提供 `systemPrompt`（依赖 `sessionProjections`），满足真实 ToolsService 的依赖 |
| `@deepseek-ai/dsh-tools` | 注册、查询及批量执行入口 |
| `@deepseek-ai/dsh-tool-registry-native` | 提供 Native 根 `ToolRegistry`。本测试省略 `config.allow`，或显式包含 `greet` |
| `@deepseek-ai/cordis-plugin-timer` | 提供 HMR 注入的 `std:timer`，由 `ctx.std.timer` 访问 |
| `@deepseek-ai/dsh-hmr` | 文件监听、模块替换及 profile 配置重组 |
| 自有观察器插件 | 记录就绪、调用结果、重载事件及生命周期证据 |

这只是此类工具测试的最小组合；消费其他服务的插件必须补齐其真实 provider。在挂载了 `cordis_inspect` 的 profile（如 Standard、Creator 或 SDK profile）中，也可用 `cordis_inspect({})` 列出实时 provider 目录，并通过 `cordis_inspect({ query: { platform, provider, method, input? } })`（替代已移除的 `cordis_inspect_list` / `cordis_inspect_query`）检查已挂载服务、事件与配置 schema。
观察器与这些 provider 放在将被删除的业务 bundle 之外，否则删除后会同时失去观察能力。
不要用假的 `tools.register`、自行调用工具体或手动 `fiber.restart()` 代替本节集成证据。
观察器属于测试设施，生产插件不必增加同样的 stdio 协议、诊断服务或生命周期事件。
真实依赖注入链见 [tools/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/index.ts)、[system-prompt/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/system-prompt/src/index.ts)、[session-projection/index.ts](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/session/session-projection/src/index.ts) 与 [session-data-persisted](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/session/session-data-persisted/README.md)。

## 等待应用就绪后执行真实批量调用

观察器的 `apply` 负责注册监听和 effect，然后返回；通过 `appReady.onReady` 启动测试命令处理。
不要在异步 `apply` 中等待 `ctx.loader.await()`：加载器可能还在等待该插件完成启动，形成自等待。
应用启动成功后 launcher 才 commit readiness；此时再等待本次 Loader 生命周期稳定并断言 ACTIVE。

```js
export function apply(ctx) {
  const ready = ctx.get('appReady')
  if (!ready) throw new Error('This observer needs the CLI readiness service')
  ctx.effect(() => ready.onReady(() => {
    // 启动应用自有命令处理；异步任务需捕获错误并由 effect 负责停止。
    startCommands()
  }), 'integration readiness')
}
```

就绪后的调用使用目标版本的真实批量契约，例如：

```js
import { randomUUID } from 'node:crypto'
import { ToolCallId } from '@deepseek-ai/dsh-llm'

const batch = await ctx.tools.execute({
  calls: [{
    type: 'tool-call', id: ToolCallId(randomUUID()), name: 'greet',
    arguments: JSON.stringify({ name: 'Ada' }),
  }],
  signal: controller.signal,
})
```

`controller` 是观察器拥有的 AbortController，卸载时 abort 并等待未完成任务。
上面启动片段的 `startCommands()` 表示观察器已经实现的命令循环，不是框架提供的 API；持续 HMR 测试需要保留该循环，并由最终的退出命令请求 appExit。
断言对应 result 的 `isError`、规范 `value` 和渲染 `content`，不只匹配 stdout 文本。
继续用缺失必填字段、错误类型验证 `INVALID_ARGS`；移除工具后验证 `UNKNOWN_TOOL`。
还可在 `--patch` 的 Native 根上依次设置 `config.allow: []`、`config.allow: [greet]`。每次写入后等待 `app-boot/config-reload`，再核对 `getAll()` 中的 `greet` 数量分别为 0、1，实际调用分别返回 `UNKNOWN_TOOL` 与正常问候语。
这些直接调用不需要向 LLM 发请求，但也不证明 agent、PTC、策略扩展或 UI 流程已通过。
来源：[readiness 与根树退出](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/apps/cli/src/profile-boot.ts)、[ToolRegistry 与批量执行契约](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/core/tools/src/registry.ts)。

要区分根过滤和卸载，在观察器中同时记录 `ctx.tools.getRegistration('greet')` 与 `ctx.tools.getAll()`。当 Native 根切换为 `allow: []` 时，注册仍在，根列表不含 `greet`，调用返回 `UNKNOWN_TOOL`。禁用或卸载示例插件后，同一作用域的注册查询应返回 `undefined`。恢复后重复正常调用。

## 真实文件 HMR 的准备与断言

先确认当前 Node 能提供目标 Loader 所需的 internals；HMR 在不可用时会启动失败。
Loader 可通过原生 addon 访问内部模块，也支持显式 `node --expose-internals <cli> ...` 的路径。
0.4.0-rc.1 的 [profile 解析器](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/boot/app-boot/src/profile-resolution/resolver.ts) 直接加载 `node-addon-require-builtin`。`--expose-internals` 无法替代这一步所需的平台二进制文件。
来源：[内部 Loader 探测](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/vendor/loader/src/internal.ts)、[HMR 初始化](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/boot/hmr/src/index.ts)。

配置 `hmr.base` 和 `hmr.root` 指向**实际加载文件**所在目录，并确认未被 `ignored` 排除。Windows 下可用 `pathToFileURL` 将目录转为带末尾斜杠的文件 URL，例如 `base: "file:///C:/dev/demo/"` 搭配 `root: [lib]`。
若包入口为 `lib/index.js`，监听 `lib/` 并编辑其中的 JS 或其静态导入依赖；只改 `src/*.ts` 不会自动编译。
要测源码开发链，另行启动编译 watch，并同时记录 TS 编译和 JS HMR 两段证据。
`ctx.hmr.getLinked(entryUrl)` 可帮助确认依赖链中包含待修改文件，不能单独证明重载发生。
链接包还要核对真实解析路径，默认忽略 `node_modules` 可能使所选监听范围无效。
HMR 在包配置失效时保留已求值（evaluated）模块，但在重组重试失败导入时会驱逐既未在求值中又未求值完成（unevaluated，如链接或求值失败留下的）模块，并在卸载或取消选择 bundle 后驱逐已丢弃映射目录下的模块；因此修正文件或补装依赖后无需重启即可在下次重组生效。

`root: []` 保留显式配置监听，不会启用模块目录监听。
`0.4.0-rc.1` 通过 `ProfileContext.overlayPaths` 记录命令行 overlay。启用 HMR 时会同时监听 profile `cordis.patch.yml`、`$DSH_HOME/cordis.patch.yml` 以及命令行传入的各个 `--patch` 文件（早期 0.2.x 发行版如 `0.2.2-rc.5` 不监听 `--patch`，编辑 overlay 需重启）。等 `appReady` 后，直接编辑上述任一 patch 或 overlay 文件，等待 `app-boot/config-reload`，即可在同一进程中再次调用工具并断言新配置已生效。[HMR 配置监听实现](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/boot/hmr/src/index.ts)

也可以通过调整 profile manifest 中的有序 `dsh.profile.bundles` 列表触发重组。仅修改普通依赖字段时，不会触发配置重载。[HMR 行为说明](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/packages/boot/hmr/README.md)

对一次真实 JS 编辑，保存修改前后的内容并使用有限超时等待以下可观察结果：

- 监听器发出 `hmr/reload`，对应入口或相关替换模块可核对。
- 修改前后 PID 相同，旧实例卸载、新实例标识不同，工具恰好注册一次。
- 新调用返回修改后的规范值和渲染内容，证明新实现已运行。
- 旧实例的 effect disposer 已执行；在记录的观察窗口内旧 timer 不再 tick，新 timer 持续工作。

用实例标识区分 timer，不把“暂时没看到输出”解释为永久无泄漏。
`app-boot/config-reload` 证明配置重组成功；它和源文件 `hmr/reload` 是不同证据，分别报告。
可另测 profile patch 禁用/恢复 row，检查工具消失/恢复且没有重复注册。

## 运行中删除 Bundle 与正常退出

保持 CLI 运行，通过另一个具有相同 `DSH_HOME` 的进程执行真实删除：

```sh
node <cli> plugin --profile plugin-integration remove <bundle-package-name>
```

记录包操作退出码，并检查 manifest 中依赖及 bundle 选择已按预期删除。
等待配置重组，再确认该 bundle 不再贡献配置层、业务 Loader entry 不存在、工具 schema 不存在。
对原工具名再次调用应返回 `UNKNOWN_TOOL`；同时检查该实例卸载及资源停止。
“disabled row 仍存在”与“删除 bundle 后 row 消失”是不同检查，不能互相替代。
最后由观察器取得并校验 `ctx.get('appExit')`，调用 `exit(0)` 请求 launcher 正常退出，并从父进程确认退出码。
该路径请求先释放根 Context 树，但 launcher 在超时或 disposer 拒绝后也可能强制以请求的码退出，因此退出码 0 本身不是清理成功证据。测试观察器可记录 disposer 完成，并在明确请求退出后通过 Node 的一次性 `beforeExit` 事件记录自然静止；`process.exit()` 不会触发该事件。结合这些标记与退出耗时验证，不能用直接 process.exit 或强杀成功代替清理。
给退出设有限超时；若只能强杀，保留日志并将正常退出检查记为失败或未完成。
来源：[有界退出控制器](https://github.com/deepseek-ai/deepseek-harness/blob/a27af8b2726eccfcbdbffc1c79b5100248bb81bc/apps/cli/src/process-shutdown.ts)。

## 有边界的验收记录

| 检查 | 最少保留的证据 |
| --- | --- |
| 准备与安装 | 精确版本、命令/退出码、专用 home/profile、包与锁文件 |
| 真实加载与调用 | ACTIVE、单一工具 schema、成功值/渲染、两个 INVALID_ARGS |
| JS 文件 HMR | 文件 diff、事件、同 PID/新实例、新结果、旧 timer 观察窗口 |
| 配置禁用/恢复 | 实际 patch、config-reload、工具消失/恢复及 UNKNOWN_TOOL |
| CLI 删除 | add/remove 回执、manifest 差异、层/entry/schema 消失、UNKNOWN_TOOL |
| 正常退出 | appExit 请求、释放记录、自然 beforeExit 或等效静止证据、最终退出码及强制退出区分 |

逐项标记“通过 / 失败 / 未运行”，记录超时与有限观察时长，不能把计划表当作通过报告。
通过结论只覆盖实际版本、平台、profile 组合和所测能力；网络服务、UI、生产策略及其他版本另行验证。
