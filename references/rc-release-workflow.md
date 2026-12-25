# 官方 RC 预发布同步流程

本手册定义每次上游 `deepseek-ai/deepseek-harness` 发布新的官方预发布标签 `dsh-vX.Y.Z-rc.N` 时，更新本 Skill 的标准五阶段作业流程（SOP）。所有自动化检查均通过随附的 [sync_rc.py](../scripts/sync_rc.py) 执行（仅依赖 Python 3.10+ 标准库，Windows 与 POSIX 均按 UTF-8 安全运行）。

## 通道边界与双锚点文件

- **仅跟踪官方 RC 通道。** 标签严格匹配 `^dsh-v(\d+)\.(\d+)\.(\d+)-rc\.(\d+)$`，自动忽略 `alpha`、`beta`、无 `dsh-` 前缀或非标准标签。
- **[assets/baseline.json](../assets/baseline.json)**：机器可读的发布锚点，记录 `repo`、`channel`、`releaseTag`、`version`、`commit`、`verifiedAt`、`dshRange` 与 `nodeRange`，供 `sync_rc.py discover` 和 `.github/workflows/rc-check.yml` 判定基线是否滞后。
- **[assets/versions.example.json](../assets/versions.example.json)**：脚手架 [scaffold.py](../scripts/scaffold.py) 使用的已核实依赖版本与引擎范围，供用户直接复制或按目标版本调整。

---

## 阶段 1：发现新 RC 标签并拉取浅克隆基线

### 1.1 检查上游最新 RC 标签

```sh
python scripts/sync_rc.py discover --json
```

关键返回字段：`upToDate`、`currentTag`、`latestTag`、`latestCommit`、`newerTags`、`commitMatches`。在 CI 或发布前门禁中可附加 `--fail-on-outdated`：存在更新的 RC 时退出码为 `2`，已最新时退出码为 `0`。

### 1.2 浅拉取旧/新两个发布标签

无需完整克隆整个历史，使用 blobless 浅拉取即可同时支持 `diff-guides` 与源码契约测试：

```sh
# 首次建立本地只读缓存仓（以目标新标签为例）
git clone --filter=blob:none --no-checkout --depth 1 --branch <new-tag> \
  https://github.com/deepseek-ai/deepseek-harness.git <dsh-repo>

# 已有缓存仓时，按需增量拉取旧标签与新标签
git -C <dsh-repo> fetch --depth 1 --filter=blob:none origin tag <old-tag> tag <new-tag>

# 检出目标新标签供契约测试与源码核对
git -C <dsh-repo> checkout <new-tag>
```

核实 `git -C <dsh-repo> rev-parse <new-tag>^{commit}` 与 `discover` 返回的 `latestCommit` 一致。

---

## 阶段 2：审计升级指南与核心插件接口变更

### 2.1 生成差异审计清单

```sh
# 输出 Markdown 升级检查清单
python scripts/sync_rc.py diff-guides \
  --source "<dsh-repo>" \
  --from <old-tag> \
  --to <new-tag>

# 输出结构化 JSON 供脚本或评审归档
python scripts/sync_rc.py diff-guides \
  --source "<dsh-repo>" \
  --from <old-tag> \
  --to <new-tag> \
  --json
```

### 2.2 遵循上游相邻版本升级规则

按上游 `packages/preset/agent-preset/skills/dsh-doc/references/upgrading.md` 的规定审阅 `docs/upgrade-guide/`：

1. **目录含义。** `docs/upgrade-guide/v<T>/` 描述的是**离开 `v<T>` 升往下一个版本**的破坏性变更；`v<T>` 是旧版本，不是目标版本。
2. **相邻区间 `[vA, vB)`。** 从已发布标签 `vA` 升至已发布标签 `vB` 时，按发布顺序逐段审阅从 `vA/` 起至 `vB/` 之前（不含 `vB/`）的每一个版本目录。`diff-guides` 会用 `inUpgradeWindow` 区分窗口内变更与对更早历史目录的回补修订。
3. **未发布提交与构建。** 若目标不是已冻结 tag，而是开发分支 checkout（根 `package.json` 版本为 `vB`），需额外逐条核对 `vB/` 目录下的指南是否已合入目标提交。
4. **检查遗漏。** `diff-guides` 只列出标签之间有变化的 `guide.md`。另行列出窗口内的目录，核对已在起点标签存在的指南（如 rc.2 的 `cua-native-cleanup`），并复查没有独立指南的源码变更。
5. **阅读正文。** 先读 frontmatter `description` 与中文标题，仅对触及插件接口面的条目通读 `guide.md` / `guide.zh.md`，记录采用与跳过的条目及理由。

### 2.3 核查核心插件接口面

`diff-guides` 同时对以下关键上游路径执行 `git diff --stat` / `--numstat` 汇总：

- `packages/bundle/web-app/presets`、`packages/bundle/sdk-preset/presets`、`packages/context/working-directory-context/src`
- `packages/interaction/user-questions/src`、`packages/shell/tool-bash/src`、`packages/shell/tool-pwsh/src` 和 `packages/client/` 下的 `ui-tool`、`ui-user-questions`、`ui-approval` 源码目录
- `packages/core/tools`、`packages/core/tool-registry-*`、`packages/core/tool-executor-*`
- `vendor/cordis/src`
- `packages/boot/app-boot`、`packages/boot/hmr`
- `packages/llm/llm`
- `packages/jobs`
- `packages/storage/storage-domain`
- `docs/user/develop`、`packages/preset/agent-preset/skills`

对有变动的目录，直接核对公开 `package.json` exports、TypeScript 类型签名与对应单元测试，不凭记忆或仅凭教程文案推断行为。

---

## 阶段 3：核查 npm 制品并更新版本锚点

### 3.1 查询 npm 注册表元数据

```sh
python scripts/sync_rc.py inspect-npm --version <ver> --json
```

该命令查询 `@deepseek-ai/dsh`、`@deepseek-ai/dsh-tools`、`@deepseek-ai/cordis` 与 `@deepseek-ai/schemastery`，提取 `engines.node`、解析匹配依赖版本，并自动输出 `recommendedVersions` 与 `warnings`。

### 3.2 `engines.dsh` 范围与 dist-tag 规则

- **`^X.Y.Z-rc.N` vs 精确固定。** 遵循上游 `dsh-doc/references/dsh-version.md`：
  - 默认采用带预发布后缀的插入符范围 `^X.Y.Z-rc.N`（例如 `^0.3.0-rc.5`），它接受 `0.3.0-rc.5`、后续同系列 `0.3.0-rc.N` 及 `0.3.x`，同时拒绝 `0.4.0`；注意 `^0.3.0` 会**拒绝** `0.3.0-rc.5`。
  - 仅在需要把示例或产物严格锁死到单一 RC 构建时，才向 `inspect-npm` 传入 `--exact-dsh`（写入 `X.Y.Z-rc.N`）。
  - 声明 `engines.dsh` 后由其单独决定兼容性，不再回退检查 `peerDependencies` 中的 DSH 包范围；禁止空值、`*`、`latest` 或 `workspace:`。
- **`@deepseek-ai/dsh-tools` `next` 标签陷阱。** `@deepseek-ai/dsh-tools` 的 npm `latest` 标签可能长期滞后于 `next`（例如 `latest` 停留在 `0.0.1-rc.1`，而 `next` 为 `0.3.0-rc.5`）。绝不能无版本号安装或依据 `@deepseek-ai/dsh` 的 `latest` 推断；始终核实目标版本已发布并显式写入精确版本。
- **Cordis / Schemastery / Node / TypeScript。** `@deepseek-ai/cordis` 与 `@deepseek-ai/schemastery` 的 `next` 可能停留在早于 `latest` 的旧 alpha，应以 `@deepseek-ai/dsh@<ver>` 的依赖范围解析结果为准；同步核对 `engines.node`（例如 `0.3.0-rc.5` 为 `^24.22.3 || >=26.13.1`）与上游根 `package.json` 的 `typescript` 版本。

### 3.3 在更新基线前归档现有版本

先在当前基线准备好迁移说明（Markdown）。归档命令默认只预览，`--write` 复制开发文件并登记 `legacy/index.json`，遇到同版本目录或索引记录会停止。只在准备切换版本时执行。历史快照独立维护，日常同步只修改根目录。

```sh
python scripts/sync_rc.py archive --notes ./migration.md
python scripts/sync_rc.py archive --notes ./migration.md --write
```

归档命令使用仓库已跟踪的文件清单，读取工作区内容。先检查 `git status`，将新增模板和文档纳入版本管理。根目录入口和参考中的 `<!-- current-only -->` 至 `<!-- /current-only -->` 区块只用于当前版本。归档后检查 `GUIDE.md` 和迁移说明，按[历史版本回归步骤](../legacy/README.md)独立生成并验证旧版插件。根目录版本更新后补充历史版本表，并对新旧版本运行测试。

### 3.4 预览并原子更新锚点文件

```sh
# 1) 默认 dry-run，仅打印 diff，不写文件
python scripts/sync_rc.py apply-versions \
  --tag <new-tag> \
  --version <ver> \
  --commit <full-sha> \
  --versions-json ./inspect-npm.json

# 2) 确认 diff 无误后加 --write 原子替换 baseline.json 与 versions.example.json
python scripts/sync_rc.py apply-versions \
  --tag <new-tag> \
  --version <ver> \
  --commit <full-sha> \
  --versions-json ./inspect-npm.json \
  --write
```

`apply-versions` 同时接受普通 6 键 `versions.example.json`、内联 JSON 字符串以及 `inspect-npm --json` 的完整输出（自动提取 `recommendedVersions`），并复用与 `scaffold.py` 一致的保守版本校验规则。`recommendedVersions` 提供解析出的精确版本。若沿用宿主对 Cordis 和 Schemastery 的 `~` 范围，先核对 `cordisDependency`、`schemasteryDependency`，将范围写入六键版本文件后再执行 `apply-versions`。

---

## 阶段 4：按影响面更新文档、模板、契约测试与评测集

根据阶段 2 的清单，仅更新确实受影响的文件，避免无根据改写或整篇照搬上游文档：

| 上游变更面 / 指南关键词 | 受影响的 Skill 文件 | 更新重点 |
| --- | --- | --- |
| `packages/core/tools`、`tool-registry-*`、`tool-executor-*`、`ptc` | [tools.md](tools.md)、[tool-advanced.md](tool-advanced.md)、`assets/tool-plugin/src/index.ts`、`assets/tool-plugin/tests/plugin.test.mjs` | `defineTool` 参数/输出 DSL、`render`、错误码、PTC / native registry 拆分、取消/策略/UI 契约 |
| `tool-bash`、`tool-pwsh`、`ui-tool` | [tool-advanced.md](tool-advanced.md)、`scripts/build_compatibility.py`、`tests/source_contracts.test.mjs` | 区分模型声明、执行与回放校验，检查工作目录、后台启动和超时转后台的结果展示 |
| `vendor/cordis/src`、`emit`、`loader`、`service`、`inject` | [runtime.md](runtime.md)、[services-events.md](services-events.md)、[basics-config.md](basics-config.md)、`tests/source_contracts.test.mjs` | `ctx.effect`、`inject`、事件签名、disposer、Cordis 源码契约测试 |
| `packages/boot/app-boot`、`bundle`、`profile`、`engines.node`、`engines.dsh` | [packaging.md](packaging.md)、[profile-integration.md](profile-integration.md)、`assets/versions.example.json`、`assets/baseline.json`、`scripts/audit_bundle.py`、`tests/source_contracts.test.mjs` | `dsh.bundle.patch`、相对路径锚定、`engines.dsh` 校验、`skippedBundles`、profile 解析契约 |
| `packages/boot/hmr`、`reload`、`watch` | [runtime.md](runtime.md)、[profile-integration.md](profile-integration.md) | `--patch` 文件监听、重载行为与资源释放要求 |
| `packages/llm/llm`、`agent`、`session`、`packages/storage/storage-domain` | [advanced-patterns.md](advanced-patterns.md) | LLM 适配器流/错误契约、会话组合、存储域所有权 |
| `packages/jobs`、`background`、`cancel` | [tool-advanced.md](tool-advanced.md)、[runtime.md](runtime.md)、`tests/source_contracts.test.mjs` | Job owner / SessionId、kill/teardown 等待契约 |
| `docs/user/develop`、`packages/preset/agent-preset/skills` | [SKILL.md](../SKILL.md)、[sources-and-versions.md](sources-and-versions.md)、[verification.md](verification.md)、[rc-release-workflow.md](rc-release-workflow.md) | 基线版本号、官方资料链接、已知差异表、升级与验证指引 |
| 任意公开契约或基线版本变更 | `evals/evals.json`、`README.md` | 更新评测提示词与断言中的目标版本、包名、API 与预期行为 |

---

## 阶段 5：三层验证门禁与发布提交检查清单

每层验证必须真实执行后才能宣称通过；未执行项须在提交说明或交付报告中明确列明。

### Tier 1：离线脚本与辅助工具单元测试

```sh
python -m unittest discover -s tests -v
```

覆盖 `tests/test_tools.py`（脚手架与静态审计）、`tests/test_legacy.py`（历史快照、版本选择与矩阵边界）及 `tests/test_sync_rc.py`（RC 标签解析排序、`discover`、frontmatter 与影响面映射、npm 载荷分析、`apply-versions` 原子写入）。若处于受限 Windows 沙箱，可先设置 `DSH_SKILL_TEST_TMP`。

### Tier 2：上游源码契约测试

```sh
# POSIX
DSH_SOURCE_ROOT="<dsh-repo>" node --test tests/source_contracts.test.mjs

# Windows PowerShell
$env:DSH_SOURCE_ROOT = "<dsh-repo>"; node --test tests/source_contracts.test.mjs
```

要求 Node 版本满足目标 `baseline.json` 的 `nodeRange`（例如当前 `0.3.0-rc.5` 为 `^24.22.3 || >=26.13.1`）。确认输出中所有契约用例实际运行通过，而不是因 `DSH_SOURCE_ROOT` 未设置被跳过（SKIP）。

### Tier 3：端到端脚手架、真实 npm 构建/打包、静态审计与隔离 profile 验证

1. **生成并验证模板插件：**
   ```sh
   python scripts/scaffold.py \
     --name @acme/dsh-rc-smoke \
     --output "./work/dsh-rc-smoke" \
     --versions "./assets/versions.example.json"
   ```
   进入 `./work/dsh-rc-smoke`，安装已核实依赖后执行：
   ```sh
   npm run check
   npm test
   npm pack --dry-run
   ```
2. **构建后静态审计：**
   ```sh
   python scripts/audit_bundle.py "./work/dsh-rc-smoke" --require-built --json
   ```
   确认返回 `"ok": true` 且无未解释的 error。
3. **隔离 profile 实机验证：** 按 [profile-integration.md](profile-integration.md) 在独立 `DSH_HOME` / 测试 profile 中验证 `--dump-config`、插件挂载、工具调用、卸载以及修改源文件触发的真实 HMR。

### 核对跨版本矩阵

更新根基线并完成旧版归档后，使用 [build_compatibility.py](../scripts/build_compatibility.py) 检查全部版本。上游仓库需要包含 `legacy/index.json` 中每个发行标签和当前标签的 Git 对象。若缺失，可按阶段 1 补取相应标签。脚本按完整 SHA 读取对象，不会切换上游工作树。

```sh
python scripts/build_compatibility.py --source "<dsh-repo>"
```

默认只检查，标签不符、关键声明无法识别或矩阵与计算结果不一致时退出非零。对新版本审阅源码、默认配置和测试后再生成，检查差异并重复只读核对。

```sh
python scripts/build_compatibility.py --source "<dsh-repo>" --write
git diff -- legacy/compatibility.json
python scripts/build_compatibility.py --source "<dsh-repo>"
python -m unittest discover -s tests -v
```

字段来自已知包路径和源码特征。重命名、移动文件或改写声明时要相应调整探测条件。矩阵校验与 CLI 行为验证分别执行。

### 发布提交检查清单（Release Commit Checklist）

- [ ] `assets/baseline.json` 与 `assets/versions.example.json` 版本号、commit SHA、`dshRange`、`nodeRange` 完全一致，且 `sync_rc.py discover --fail-on-outdated` 返回 `0`。
- [ ] `SKILL.md`、`README.md`、`references/sources-and-versions.md` 及受影响专题中的基线版本号、tag/commit 链接均已同步，无遗留过时声明。
- [ ] `docs/upgrade-guide/` 在 `[old-tag, new-tag)` 区间内所有影响插件面的指南均已核对并记录结论。
- [ ] Tier 1（`unittest`）、Tier 2（`source_contracts.test.mjs`）和 Tier 3（脚手架构建/测试/打包 + `audit_bundle.py --require-built` + 隔离 profile 核验）结果已如实记录；若某层因环境限制未执行，已在说明中标明剩余风险。
- [ ] [兼容性矩阵](../legacy/compatibility.json) 与所有版本的标签、提交、依赖清单和源码一致，已复核新增版本的能力边界。
- [ ] 清理临时生成目录（如 `./work/`），确认 `git status` 不含临时产物或 `node_modules`。
