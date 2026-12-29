# dsh-plugin-development

面向 [DeepSeek Harness（DSH）](https://github.com/deepseek-ai/deepseek-harness) 插件开发者的中文 Agent Skill，包含开发参考、TypeScript 工具插件脚手架、bundle 静态审计脚本与上游 RC 预发布同步工具。随附模板针对 DSH `0.4.0-rc.1`（提交 `a27af8b2`，核查日期 `2026-12-29`）验证，Node 要求 `^24.22.3 || >=26.13.1`，其他版本的依赖选择见[版本说明](references/sources-and-versions.md)。

DSH `0.4.0-rc.1` 内置了官方只读文档技能 `dsh-doc`、已安装插件升级技能 `dsh-upgrade-plugin` 及运行时探测工具 `cordis_inspect`。本 Skill 与之互补：在独立仓库或跨环境开发中提供中文专题参考、可运行脚手架、静态审计与 RC 跟踪能力；在 DSH 会话内工作时优先结合 `cordis_inspect` 与目标安装版本核验运行时契约。

从 [0.3.0-rc.5](legacy/0.3.0-rc.5/GUIDE.md) 升级请阅读 [0.4 迁移指南](references/migration-0.4.md)。普通 `defineTool` 插件仍使用原有的注册和批次调用方式。使用 Timer、PTC、Agent、JobRegistry、会话持久化或工作区的插件需要逐项核对接口。

验证 `greet` 请在 Standard 新建会话或使用隔离 profile。内置 Chat 只提供可用的 `web_search` 和 `web_fetch`。

## 安装到项目

在项目根目录运行以下命令，将 skill 安装到项目的 `.agents/skills/` 目录。

```sh
git clone https://github.com/snake-aabb-wtf/dsh-plugin-development.git .agents/skills/dsh-plugin-development
```

在 Codex 中可直接点名这个 skill。

> 使用 $dsh-plugin-development 为当前项目创建一个 greet 工具插件，用配置项定制问候语，并验证插件加载和卸载。

## 为旧版 DSH 开发

[历史版本目录](legacy/README.md)提供 23 份独立 RC 快照，最早支持 `0.1.2-rc.1`。[兼容性矩阵](legacy/compatibility.json)共收录 24 个版本，包含当前 `0.4.0-rc.1`，可对比工具、Agent、会话、生命周期、热重载、插件管理、LLM、界面与依赖版本。告诉 Agent 目标版本，或在 Skill 仓库根目录运行下面的命令。

```sh
python scripts/scaffold.py --target 0.3.0-rc.5 --name dsh-greet-demo --output ./dsh-greet-demo
python legacy/0.3.0-rc.5/scripts/audit_bundle.py ./dsh-greet-demo --json
```

已收录的 `0.1.x`、`0.2.0` 与 `0.2.1` 使用 `ToolRuntime` 单次执行接口，传入解析后的参数对象。升级到 `0.2.2` 时迁移至批次调用，`0.3.0` 和 `0.4.0` 还需检查根注册表。详见[版本边界](legacy/README.md#tool-versions)。

`0.1.2` 和 `0.1.5` 的 bundle 只接受单个 patch 文件路径，增删 bundle 后需重启。`0.1.7` 起支持路径数组和 DSH peer 检查。

`--target` 会调用相应版本自己的生成器及模板，也支持当前版本。它与手动指定的 `--versions` 互斥，未收录的版本会报错。

## 从脚手架开始

如果目标环境是 DSH `0.4.0-rc.1`，在项目根目录用 Python 3.10 或更高版本运行以下命令即可生成示例。

```sh
python .agents/skills/dsh-plugin-development/scripts/scaffold.py --name dsh-greet-demo --output ./dsh-greet-demo --versions .agents/skills/dsh-plugin-development/assets/versions.example.json
```

生成的目录包含 `defineTool` 工具、配置 Schema、bundle patch 和五项行为测试。安装开发依赖后，可在该目录运行 `npm run check` 和 `npm test`。

默认版本文件声明 `engines.dsh: ^0.4.0-rc.1`，允许后续同系列 RC 和 `0.4.x` 正式版。`^0.3.0-rc.5` 不覆盖 0.4，`^0.4.0` 也不覆盖此次预发布。示例固定 `@deepseek-ai/dsh-tools@0.4.0-rc.1`，搭配 Cordis `~4.3.0`、Schemastery `~3.21.0` 和 TypeScript `7.1.2`。升级基线时按 [RC 同步流程](references/rc-release-workflow.md)核对上游标签与实际发布包。

开发参考从 [SKILL.md](SKILL.md) 进入。发布前可按[打包指南](references/packaging.md)检查包内容，再用[隔离 profile 指南](references/profile-integration.md)验证真实加载、调用和卸载。

## 许可证

[MIT](LICENSE)
