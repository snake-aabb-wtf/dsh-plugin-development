# DSH 0.3.0-rc.3 兼容与迁移

[上游发布](https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.3) · [源码](https://github.com/deepseek-ai/deepseek-harness/tree/181d6850adc0aee018af2e4d66def7f42f23e3be) · [开发入口](GUIDE.md)

Native 根支持 `config.allow`。内置 Chat 只提供可用的 `web_search` 和 `web_fetch`，省略常规工作目录提示。用 Standard 新会话验证自定义工具。Windows 和 macOS 的 `ui-cua.enabled` 与原生提供方的 `offerSkill` 默认开启。

阻塞提问可指定 Host 超时。此版本的一次性 Bash 在执行时仍要求非空 `description`，回放旧调用时保留它。升级到 rc.4 后执行与回放可以省略该字段，模型声明仍要求提供。
