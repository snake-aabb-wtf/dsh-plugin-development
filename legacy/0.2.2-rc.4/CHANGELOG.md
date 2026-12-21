# DSH 0.2.2-rc.4 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.2-rc.4) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/3f321d32bfe382212a8ed8785c1d47a5a300aa23) · [开发入口](GUIDE.md)

- [DeepSeek 流式拒答](https://github.com/deepseek-ai/deepseek-harness/blob/3f321d32bfe382212a8ed8785c1d47a5a300aa23/docs/upgrade-guide/v0.2.2-rc.3/deepseek-refusal-code/guide.zh.md)使用 `CONTENT_REFUSED`，检查 LLM 终止块与 `turn/end` 分类逻辑。
- 共享基础组合仍指定 `deepseek-search-api`。升级到 rc.5 时默认改为按模型路由选择。需要稳定保持原有搜索行为时显式配置 `web.searchProvider` 并核查最终配置。

[工具开发](references/tools.md) · [发布与安装](references/packaging.md) · [隔离验证](references/profile-integration.md)
