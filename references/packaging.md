# 打包、安装与配置组合

来源：[官方 Package and install](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/publish)、[CLI 行为参考](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/apps/cli/reference/README.md)。此页命令反映已核查快照（DSH `0.3.0-rc.5`，`42235f12`），实际执行前检查目标 CLI 帮助。

## Bundle 与 Profile

bundle 是发布的 npm 包，描述贡献哪些配置层；profile 是 `$DSH_HOME/profiles/<name>` 中的运行组合，描述安装了哪些 bundle 及顺序。普通插件包通常只声明 bundle。当前公开 `DshManifest` 类型允许多个角色，相关 reader 不拒绝同一 manifest 同时出现 bundle/profile；不能仅凭共存判成无效。入门教程仍建议二者分开，这与更宽的类型/实现存在分歧，应将其作为创作约定提示，不能据此承诺或否定完整双角色激活。来源：[公开类型](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/util/package-manifest/src/types.ts#L32)。

最小 bundle manifest：

```json
{
  "name": "dsh-example",
  "version": "0.1.0",
  "type": "module",
  "main": "./lib/index.js",
  "files": ["lib", "cordis.patch.yml"],
  "dsh": { "bundle": { "patch": "./cordis.patch.yml" } }
}
```

对应 patch：

```yaml
- insert:
    - id: example
      name: dsh-example
```

包安装成功但没有 `dsh.bundle` 时，它只是普通依赖，不会激活配置层。纯库包可以有意采用普通依赖形式；不能把所有没有 bundle 的库都判成错误。

`dsh.bundle.patch` 可以是按顺序应用的文件数组；空数组 `[]` 也被当前 `bundlePatchFiles` 接受，表示没有自身 patch 文件，不应仅因数组为空判错。声明了文件时仍须检查文件存在并进入最终 tarball。bundle 内 insert 项的 `./`、`../` 路径按各 patch 文件所在位置解析；按包名引用已导出的入口通常更易验证。来源：[列表读取实现](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/boot/app-boot/src/profile.ts#L56)。

仅限特定平台的 bundle 可声明 `dsh.bundle.platforms`。`0.3.0-rc.5` 接受 Node 平台名，也支持 `["wsl"]` 仅在 WSL 的 Linux host 上加载。面向所有平台时省略该字段。[平台判断](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/boot/app-boot/src/bundle-platform.ts#L20-L35)

## 展示元数据与图标清单

Plugin Manager 与 Settings 在不激活插件的前提下直接读取导出的 locale JSON 和图标文件，用于展示列表与详情页。正式发布或安装前按以下清单检查（仅一次性测试夹具可在交付说明中注明省略）：

- **Locale 文本**：在 `locale/en.json`（及用户语言如 `locale/zh.json`）中填写 `meta.title`、`meta.description` 与可选的 `meta.detail`（如 `"docs/DETAIL.md"`）。英文标题与 UI 标签使用 sentence case（仅首词与专有名词大写，如 `Git worktrees`）；`meta.detail` 损坏、指向不存在的文件或超过 `detailMaxBytes`（默认 1 MiB）时详情页会直接报错而不回退到 README。
- **导出与 `icon` 声明**：在 `exports` 中保留运行时入口的同时导出 `"./locale/*.json": "./locale/*.json"` 与 `"./icon": "./icon.svg"`。包根插件也可在 `package.json` 顶层声明相对路径 `icon`（优先级高于 `./icon`）；子路径插件（如 `my-plugins/search`）不读 `package.json`，改为导出 `./search/locale/*.json` 与 `./search/icon`。
- **图标格式与边界**：支持 SVG、PNG、JPEG、WebP，单文件不超过 256 KiB，路径必须留在包目录内（拒绝绝对路径、URL 或逃逸符号链接）。
- **`files` 白名单**：把 patch、locale、详情文档目录、图标及所有运行时产物都列入 `files`，并用 `npm pack --dry-run` 核对实际打包文件表（本地目录安装为链接形式，`files` 不会过滤链接目录）。

来源：[官方 Host 插件与展示元数据说明](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/preset/agent-preset/skills/dsh-doc/references/host-plugin.md)。

## 依赖与版本

将必须与 host 共享实例的框架包列在 `peerDependencies` 和 `devDependencies`；例如模板中的 Cordis 和工具注册服务。前者表明运行时契约，后者支持独立开发和类型检查。Schemastery、无状态工具库及独立第三方库按实际实例要求使用 `dependencies`。

**Bundle row 选包规则（`0.3.0-rc.5`）**：由某个 bundle 插入的插件 row（包括该 bundle 插入的 agent preset 中的 row），若该 bundle 的 `package.json` 在 `dependencies` 或 `optionalDependencies` 中声明了该包，运行时会直接从**该 bundle 自身的依赖**加载，而不是从 `<profile>/node_modules` 加载（多个 bundle 均插入并声明同名包时，以 `dsh.profile.bundles` 中先列出的为准）。只有在 `peerDependencies` / `devDependencies` 声明或未声明时，才会继续从 `<profile>/node_modules` 或 `dsh` 自带副本加载。因此，共享宿主包务必放在 `peerDependencies` + `devDependencies`（切勿放入 `dependencies`）；若确实要在 profile 中替换某个 bundle row 的实现，应在 `<profile>/cordis.patch.yml` 中禁用原 row 并用文件路径插入新 row。来源：[Bundle row 选包升级指南](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/docs/upgrade-guide/v0.2.3-alpha.2/bundle-row-package-selection/guide.md)。

链接 checkout 的模块解析仍受导入位置、物理 node_modules 和 peer 声明层级影响。不要通过在某个文件夹随意加一份依赖来“修好”重复服务身份；检查同名包来自哪些路径。显式 `require.resolve(..., { paths })` 等探测也不等于运行时所有导入的解析行为。

用 `engines.dsh` 声明实际验证的 SemVer 范围。`0.3.0-rc.5` 通过 `semver.satisfies(runtimeVersion, range, { includePrerelease: true })` 让预发布版本参与范围匹配：

- 使用下界含预发布后缀的 caret 范围 `^0.3.0-rc.5` 会接受 `0.3.0-rc.5`、后续同系列 RC、`0.3.0`、`0.3.x`，并排除 `0.4.0`；而 `^0.3.0` 会拒绝 `0.3.0-rc.5`。
- 精确锁死 `0.3.0-rc.4` 会拒绝 `0.3.0-rc.5`。已声明 `^0.3.0-rc.4` 的包可通过 rc.5 的版本检查。若要同时支持两版，分别验证运行行为，调用内置 `pwsh` 时统一传入非空白的 `description`。
- 存在 `engines.dsh` 时由它单独裁决（忽略 `peerDependencies` 中的 DSH 包）；为空、非法或使用 `workspace:` 协议的 `engines.dsh` 会拒绝所有版本。缺省 `engines.dsh` 时回退检查 `peerDependencies` 中每个 `@deepseek-ai/dsh` / `@deepseek-ai/dsh-*` 范围。
- 若安装成功但 dump 中缺少对应 row，先核对运行版本、生成包的 `engines.dsh` 和跳过原因。[兼容性判定](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/boot/app-boot/src/plugin-compatibility.ts#L51-L74) · [profile 加载器](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/boot/app-boot/src/profile.ts#L791-L816) · [版本声明说明](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/preset/agent-preset/skills/dsh-doc/references/dsh-version.md)

在 CLI 启动时查看标准错误中的 `skipping profile bundle`，该行包含包名和跳过原因。通过 `@deepseek-ai/dsh-app-boot` 加载 profile 时，可以直接读取 `loadProfileDirectory(...).skippedBundles` 中的 `packageName` 和 `reason`。随后用同一 profile 的 `--dump-config` 核对最终配置。[诊断输出](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/boot/app-boot/src/profile.ts#L116-L119)

升级 DSH 后若有已安装插件被版本检查拒绝，可按官方内置 `dsh-upgrade-plugin` Skill 排查并更新其范围或适配变更面。CLI 提供 `dsh plugin --profile <profile> allow-version <package@version> --dsh-version <runtime> --accept-risk`（以及 `version-exemptions` / `revoke-version`）记录单对版本的豁免，但豁免只是明确的风险接受机制，**绝不应作为自研插件的修复手段**。

发布到独立项目的依赖不保留 `workspace:*`。源码工作区的 manifest 使用 workspace 协议是正常情况，需要通过其发布流程转写；本 Skill 的独立脚手架直接要求用户提供目标版本。

## 构建和产物

模板使用 `tsc` 从 src 输出 lib；构建时保留 host peer 为外部导入，避免打包一套 Cordis 进插件。`exports` 的类型和 JS 文件都应存在，使用 Node ESM 的内部导入扩展名规则。若改用 tsdown/esbuild，显式核查 externals 与独立构建入口。

```sh
npm run check
npm test
npm pack --dry-run
```

最后一条不是发布；读取输出中的实际文件表。要验证安装内容，应再生成 tgz 并在干净目录/测试 profile 中检查它。`files`、ignore 文件和 npm 的默认包含规则共同影响包内容，静态审计不能代替 pack。

模板未擅自选择 license；发布前按用户项目要求加入合法的 license、作者和仓库元数据。

## 安装和激活

仅在用户要求本地运行或测试部署时使用隔离 profile。命令示意：

```sh
dsh plugin --profile plugin-dev add ./dsh-example
dsh --profile plugin-dev --dump-config
dsh --profile plugin-dev
dsh plugin --profile plugin-dev remove dsh-example
```

`dsh plugin` 维护 profile 依赖和 bundle 顺序，首次使用可初始化 base-backed profile；不要手写和覆盖现有 profile package.json。Web 场景应选择目标版本提供的 Web profile/surface，别假定 base profile 自带所有 UI 服务。

## 配置层的顺序

从空 root 开始，依次应用：

1. profile bundles 列表中的各 bundle patch，按列表顺序。
2. profile 自己的 `cordis.patch.yml`。
3. `$DSH_HOME/cordis.patch.yml`。
4. 命令行各 `--patch`，按参数出现顺序。

后层覆盖同 id row，row 的 `config` **整体替换**。修改某个字段的 patch 需要重述该 row 必须保留的配置；不要假定 object 深合并。工具审计和回归测试应检查最终 dump-config，而非只看单个源 patch。

<a id="cua-migration"></a>
### 从 rc.2 迁移电脑操作配置

在包含 `ui-cua` 的 macOS / Windows 配置中，`enabled` 现在默认开启。未显式配置的用户可能看到窗口预览和 `cua` 或 `cua_run_code` 工具，实际可见性仍受预设限制。保留用户已有选择和系统授权。需要保持关闭时，将以下行合入 profile patch，保留该行其他配置并重启验证。

```yaml
- id: ui-cua
  config:
    enabled: false
```

若只想继续使用用户目录的同名 `computer-use` 技能，在现有 `cua-macos` 或 `cua-windows` 提供方配置上设 `offerSkill: false`。提供方运行且挂载技能注册表时，默认的 `true` 使内置技能优先于同层用户目录和自定义目录，项目技能仍优先。新建会话核对技能来源。详见[版本记录](sources-and-versions.md#rc4)。

## 从 Git 安装与插件市场 Git 源

Git 包需要源码能独立构建。官方教程说明通过 `prepare` 建出发布入口；专用构建配置不能依赖未发布的兄弟工作区、开发者本机路径或仅 monorepo 才有的 tsconfig 引用。模板默认支持预构建 npm/tgz，未声称自带 Git 安装流程。

pnpm 新版本会限制 dependency build scripts。若选择 Git 安装，读取 pnpm 输出的精确包 key，确认源码与 commit，再按用户授权配置 profile 的 `allowBuilds` 并重试；不要全局开启所有构建脚本。预构建 npm/tgz 可避免安装时需要构建源码。

`0.3.0-rc.5` 的插件市场（`@deepseek-ai/dsh-plugin-market`）除直连 HTTP(S) `index.json` 外，还支持配置 Git 仓库作为索引源（如 `git+https://github.com/acme/plugins.git`、`git+ssh://git@git.example.com/platform/plugins.git`，并可通过 `?path=<rel>&ref=<branch-or-sha>` 指定索引文件路径与分支/40 位完整 commit），包括**私有仓库**：Host 复用运行用户的 Git credential helper（HTTPS）或 SSH 配置与密钥（SSH），不弹交互提示；安装自托管 Git 仓库插件时，`plugin-manager` 也会在 HTTPS 不可读时自动探测 `ssh://git@<host>/<path>`。来源：[Plugin Market 说明](https://github.com/deepseek-ai/deepseek-harness/blob/42235f1263a2e7bd2e07617d27f498dcbb77a261/packages/boot/plugin-market/README.md)。

发布 npm、推送 Git、修改用户既有 profile 是不同动作，按任务授权范围执行。开发插件代码本身不要求自动执行这些操作。
