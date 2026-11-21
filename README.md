# dsh-plugin-development

面向 [DeepSeek Harness（DSH）](https://github.com/deepseek-ai/deepseek-harness) 插件开发者的中文 Agent Skill，包含开发参考、TypeScript 工具插件脚手架和 bundle 检查脚本。随附模板针对 DSH `0.2.2-rc.5` 验证，其他版本的依赖选择见[版本说明](references/sources-and-versions.md)。

## 安装到项目

在项目根目录运行以下命令，将 skill 安装到项目的 `.agents/skills/` 目录。

```sh
git clone https://github.com/snake-aabb-wtf/dsh-plugin-development.git .agents/skills/dsh-plugin-development
```

在 Codex 中可直接点名这个 skill。

> 使用 $dsh-plugin-development 为当前项目创建一个 greet 工具插件，用配置项定制问候语，并验证插件加载和卸载。

## 从脚手架开始

如果目标环境是 DSH `0.2.2-rc.5`，在项目根目录用 Python 3.10 或更高版本运行以下命令即可生成示例。

```sh
python .agents/skills/dsh-plugin-development/scripts/scaffold.py --name dsh-greet-demo --output ./dsh-greet-demo --versions .agents/skills/dsh-plugin-development/assets/versions.example.json
```

生成的目录包含 `defineTool` 工具、配置 Schema、bundle patch 和五项行为测试。安装开发依赖后，可在该目录运行 `npm run check` 和 `npm test`。目标 DSH 版本变化时，复制版本文件并修改 `--versions` 指向的路径。

开发参考从 [SKILL.md](SKILL.md) 进入。发布前可按[打包指南](references/packaging.md)检查包内容，再用[隔离 profile 指南](references/profile-integration.md)验证真实加载、调用和卸载。

## 许可证

[MIT](LICENSE)
