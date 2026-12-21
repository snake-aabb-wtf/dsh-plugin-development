# 历史版本开发包

根据目标运行版本选择一行。每个版本目录都可以单独复制到其他工作区使用。当前版本由根目录的 [baseline.json](../assets/baseline.json) 决定，历史版本清单见 [index.json](index.json)。

| DSH | 开发入口 | 迁移说明 | Native 工具与配置 |
| --- | --- | --- | --- |
| `0.2.2-rc.5` | [完整指南](0.2.2-rc.5/GUIDE.md) | [变更](0.2.2-rc.5/CHANGELOG.md) | `tool-executor-native`，修改命令行 overlay 后需要重启 |
| `0.3.0-rc.1` | [完整指南](0.3.0-rc.1/GUIDE.md) | [变更](0.3.0-rc.1/CHANGELOG.md) | `tool-registry-native`，启用 HMR 后监听 `--patch` |
| `0.3.0-rc.2` | [完整指南](0.3.0-rc.2/GUIDE.md) | [变更](0.3.0-rc.2/CHANGELOG.md) | 电脑操作改为内置配置，Native 根尚无 `allow` |
| `0.3.0-rc.3` | [完整指南](0.3.0-rc.3/GUIDE.md) | [变更](0.3.0-rc.3/CHANGELOG.md) | 新增 `allow`，内置 Chat 限制工具，Bash 需要描述 |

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

- `--target` 选择开发环境，生成包的 `engines.dsh` 仍采用该发行版模板的范围。通过版本检查仅代表允许加载。支持多个版本时分别验证安装、注册、调用和卸载。
- 每份快照包含自己的 `GUIDE.md`、`CHANGELOG.md`、`assets/`、`references/`、`scripts/`、`tests/` 和 `evals/`。以对应发行版公开声明和源码为准。线上教程可能已经更新。
- 根目录统一负责技能发现和版本维护。旧目录不放嵌套的 `SKILL.md`。归档前先核对迁移说明和当前版本，参考[发布同步流程](../references/rc-release-workflow.md)。除勘误和兼容修复外，保留历史快照。
