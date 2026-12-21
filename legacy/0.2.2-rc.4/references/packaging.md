# 打包、安装与配置组合

来源：[官方 Package and install](https://deepseek-harness.github.io/deepseek-harness/en/develop/basic/publish)、[CLI 行为参考](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/apps/cli/reference/README.md)。此页命令反映已核查快照，实际执行前检查目标 CLI 帮助。

## Bundle 与 Profile

bundle 是发布的 npm 包，描述贡献哪些配置层；profile 是 `$DSH_HOME/profiles/<name>` 中的运行组合，描述安装了哪些 bundle 及顺序。普通插件包通常只声明 bundle。当前公开 `DshManifest` 类型允许多个角色，相关 reader 不拒绝同一 manifest 同时出现 bundle/profile；不能仅凭共存判成无效。入门教程仍建议二者分开，这与更宽的类型/实现存在分歧，应将其作为创作约定提示，不能据此承诺或否定完整双角色激活。来源：[公开类型](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/packages/util/package-manifest/src/types.ts)。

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

`dsh.bundle.patch` 可以是按顺序应用的文件数组；空数组 `[]` 也被当前 `bundlePatchFiles` 接受，表示没有自身 patch 文件，不应仅因数组为空判错。声明了文件时仍须检查文件存在并进入最终 tarball。bundle 内 insert 项的 `./`、`../` 路径按各 patch 文件所在位置解析；按包名引用已导出的入口通常更易验证。来源：[列表读取实现](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/packages/boot/app-boot/src/profile.ts)。

仅限特定平台的 bundle 可声明 `dsh.bundle.platforms`。`rc.4` 接受 Node 平台名，也支持 `["wsl"]` 仅在 WSL 的 Linux host 上加载。面向所有平台时省略该字段。[rc.4 平台判断](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/packages/boot/app-boot/src/bundle-platform.ts)

## 依赖与版本

将必须与 host 共享实例的框架包列在 `peerDependencies` 和 `devDependencies`；例如模板中的 Cordis 和工具注册服务。前者表明运行时契约，后者支持独立开发和类型检查。Schemastery、无状态工具库及独立第三方库按实际实例要求使用 `dependencies`。

链接 checkout 的模块解析仍受导入位置、物理 node_modules 和 peer 声明层级影响。不要通过在某个文件夹随意加一份依赖来“修好”重复服务身份；检查同名包来自哪些路径。显式 `require.resolve(..., { paths })` 等探测也不等于运行时所有导入的解析行为。

用 `engines.dsh` 声明实际验证的 SemVer 范围。缺省时，launcher 回退到相关 dsh peer 的范围。本模板精确声明 `0.2.2-rc.4`，其他运行版本默认会跳过此 bundle。若安装成功但 dump 中缺少对应 row，先核对运行版本、生成包的 `engines.dsh` 和跳过原因。[兼容性判定](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/packages/boot/app-boot/src/plugin-compatibility.ts) · [profile 加载器](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/packages/boot/app-boot/src/profile.ts)

在 CLI 启动时查看标准错误中的 `skipping profile bundle`，该行包含包名和跳过原因。通过 `@deepseek-ai/dsh-app-boot` 加载 profile 时，可以直接读取 `loadProfileDirectory(...).skippedBundles` 中的 `packageName` 和 `reason`。随后用同一 profile 的 `--dump-config` 核对最终配置。[rc.4 诊断输出](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/packages/boot/app-boot/src/profile.ts)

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

`pluginManager.listBundles()` 读取可选的 `BundleInfo.update`。`registry` 表示可查询注册表版本，`git` 表示用同仓库目录的新提交替换，字段缺省表示不支持该更新方式。检查安装结果时处理 `unexpected-package`。 [管理器类型](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/packages/boot/plugin-manager/src/types.ts)

## 配置层的顺序

从空 root 开始，依次应用：

1. profile bundles 列表中的各 bundle patch，按列表顺序。
2. profile 自己的 `cordis.patch.yml`。
3. `$DSH_HOME/cordis.patch.yml`。
4. 命令行各 `--patch`，按参数出现顺序。

后层覆盖同 id row，row 的 `config` **整体替换**。修改某个字段的 patch 需要重述该 row 必须保留的配置；不要假定 object 深合并。工具审计和回归测试应检查最终 dump-config，而非只看单个源 patch。

共享基础组合在 `web.searchProvider` 指定 `deepseek-search-api`。独立 profile 可能覆盖或不加载这一行，以 `--dump-config` 为准。[基础配置](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/packages/bundle/base/cordis.patch.yml)

## 从 Git 安装

Git 包需要源码能独立构建。官方教程说明通过 `prepare` 建出发布入口；专用构建配置不能依赖未发布的兄弟工作区、开发者本机路径或仅 monorepo 才有的 tsconfig 引用。模板默认支持预构建 npm/tgz，未声称自带 Git 安装流程。

pnpm 新版本会限制 dependency build scripts。若选择 Git 安装，读取 pnpm 输出的精确包 key，确认源码与 commit，再按用户授权配置 profile 的 `allowBuilds` 并重试；不要全局开启所有构建脚本。预构建 npm/tgz 可避免安装时需要构建源码。

发布 npm、推送 Git、修改用户既有 profile 是不同动作，按任务授权范围执行。开发插件代码本身不要求自动执行这些操作。
