# DSH 0.2.2-rc.3 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.2.2-rc.3) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/38a6a5c965aa99ab525161efb7cc5cf1fe62fced) · [开发入口](GUIDE.md)

- Web Client 增加 `sidebar.session.action` 与 `workspace.picker`。前者是新会话行的 HOC，后者是可复用的组件工厂。见[侧栏](https://github.com/deepseek-ai/deepseek-harness/blob/38a6a5c965aa99ab525161efb7cc5cf1fe62fced/packages/client/ui-sidebar/src/client/contract/slots.ts)和[工作区](https://github.com/deepseek-ai/deepseek-harness/blob/38a6a5c965aa99ab525161efb7cc5cf1fe62fced/packages/client/ui-workspace/src/client/contract/slots.ts)。
- 核心 Native 执行器、工具契约和 Cordis 生命周期沿用 rc.2。DeepSeek 流式拒答仍归为 `MALFORMED_RESPONSE`。
- 升级到 rc.4 时单独处理 `CONTENT_REFUSED`，避免将拒答当成格式错误进行重试。

[工具开发](references/tools.md) · [发布与安装](references/packaging.md) · [隔离验证](references/profile-integration.md)
